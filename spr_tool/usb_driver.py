"""
SPR 7800S USB Communication Driver.
Contains the SPRRadio class which manages device discovery, claiming interfaces,
performing the CDC line coding handshake, and querying status/reading serial.
"""

import logging
import os
import platform
import struct
import warnings
import usb.backend.libusb1
import usb.core
import usb.util
from spr_tool import protocol


def _select_libusb_backend(system: str | None = None):
    """Return the pyusb libusb1 backend appropriate for the current platform.

    On Windows, points pyusb at the `libusb` PyPI package's bundled DLL
    (find_library override) — Windows has no system libusb-1.0 on PATH.
    On Linux (including Raspberry Pi OS armhf on the Pi Zero), returns
    pyusb's default backend with NO find_library override, letting pyusb's
    own ctypes.util.find_library("usb-1.0") locate the apt-installed
    libusb-1.0-0 system library. The `libusb` PyPI package's bundled binary
    is deliberately NOT used on Linux: on armv6l it resolves to an empty
    binary slot and raises ImportError (08-RESEARCH.md Pitfall 1, HIGH
    confidence, root-caused via github.com/karpierz/libusb source inspection).

    Args:
      system: override for platform.system() (used by tests); if None,
              the real platform.system() is queried.
    """
    if system is None:
        system = platform.system()
    if system == "Windows":
        import libusb
        return usb.backend.libusb1.get_backend(
            find_library=lambda _candidate: libusb.dll._name
        )
    return usb.backend.libusb1.get_backend()


_LIBUSB1_BACKEND = _select_libusb_backend()

# Setup simple logger
logger = logging.getLogger("spr_tool.usb_driver")

# CDC Class Requests
SET_LINE_CODING = 0x20
SET_CONTROL_LINE_STATE = 0x22
CDC_OUT_REQTYPE = 0x21  # host->device, class, interface

# 115200 baud, 1 stop bit, no parity, 8 data bits (LE: 00 c2 01 00 00 00 08)
LINE_CODING_115200_8N1 = struct.pack("<IBBB", 115200, 0, 0, 8)
RTS_ON = 0x0002
RTS_OFF = 0x0000


def is_compound_ack(raw: bytes) -> bool:
    """
    Return True if the chunk ACK response is a compound (end-of-segment) ACK.

    A compound ACK is > 12 bytes: the standard 12-byte plain ACK followed by an
    appended Succeeded XML payload signalling end-of-segment (Pitfall 2).
    A plain ACK is exactly 12 bytes.
    """
    return len(raw) > 12


class SPRRadio:
    """Manages raw USB CDC communication and protocol interaction with the SPR 7800S."""
    
    def __init__(self, timeout_ms: int = 3000):
        self.timeout_ms = timeout_ms
        self.dev = None

    def find_radio(self) -> usb.core.Device:
        """
        Scans all USB controllers for the target radio.
        
        Returns the first matching device, issuing warnings if multiple matching
        devices are found. Raises RuntimeError if zero devices are found.
        """
        devices = list(usb.core.find(idVendor=protocol.VENDOR_ID, idProduct=protocol.PRODUCT_ID, find_all=True, backend=_LIBUSB1_BACKEND))
        if not devices:
            raise RuntimeError(
                f"Radio not found (VID=0x{protocol.VENDOR_ID:04x} PID=0x{protocol.PRODUCT_ID:04x}). "
                "Check USB cable / connection."
            )
        
        if len(devices) > 1:
            msg = f"Multiple radios found ({len(devices)}); connecting to first."
            warnings.warn(msg, UserWarning)
            logger.warning(msg)
            
        return devices[0]

    def setup_device(self, dev: usb.core.Device) -> None:
        """
        Performs kernel driver detachment and claims CDC interfaces 2 & 3.

        On Windows, detaching is a silent no-op.
        """
        try:
            # Set the active configuration (idempotent call)
            dev.set_configuration()
        except usb.core.USBError as e:
            # Errno 2 = "Entity not found" — device was enumerated but can't be opened
            # Usually means Windows CDC driver is holding it or another app is using the COM port
            if e.errno == 2:
                raise RuntimeError(
                    f"Failed to open radio (device found but not accessible). "
                    f"This usually means:\n"
                    f"  1. SPR Utility software or another app is using the COM port\n"
                    f"  2. Windows CDC driver is blocking libusb (install WinUSB via Zadig)\n"
                    f"  3. Try unplugging and replugging the USB cable\n"
                    f"Underlying error: {e}"
                ) from e
            raise RuntimeError(f"Failed to set configuration on USB device: {e}") from e
            
        for iface in (protocol.PROGRAMMING_CTRL_IFACE, protocol.PROGRAMMING_DATA_IFACE):
            try:
                active = dev.is_kernel_driver_active(iface)
            except NotImplementedError:
                # Windows backend does not implement this, treated as inactive
                active = False
            except usb.core.USBError as e:
                raise RuntimeError(f"Failed to check kernel driver status on interface {iface}: {e}") from e
                
            if active:
                try:
                    dev.detach_kernel_driver(iface)
                except usb.core.USBError as e:
                    busy_hint = " ([Errno 16] Resource busy)" if e.errno == 16 else ""
                    raise RuntimeError(
                        f"Failed to detach kernel driver from interface {iface}{busy_hint}: {e}"
                    ) from e
            
            try:
                usb.util.claim_interface(dev, iface)
            except usb.core.USBError as e:
                busy_hint = " ([Errno 16] Resource busy)" if e.errno == 16 else ""
                raise RuntimeError(
                    f"Failed to claim interface {iface}{busy_hint}: {e}"
                ) from e

    def cdc_handshake(self, dev: usb.core.Device) -> None:
        """
        Issues line coding control transfers on interface 2 (CDC Comm).
        
        Uses the minimal viable sequence of SET_LINE_CODING and RTS=1 activation.
        """
        try:
            # Set line coding: 115200 8N1
            dev.ctrl_transfer(
                CDC_OUT_REQTYPE,
                SET_LINE_CODING,
                0,
                protocol.PROGRAMMING_CTRL_IFACE,
                LINE_CODING_115200_8N1,
                timeout=self.timeout_ms
            )
            # Set control line state: RTS=1, DTR=0
            dev.ctrl_transfer(
                CDC_OUT_REQTYPE,
                SET_CONTROL_LINE_STATE,
                RTS_ON,
                protocol.PROGRAMMING_CTRL_IFACE,
                None,
                timeout=self.timeout_ms
            )
        except usb.core.USBError as e:
            raise RuntimeError(
                f"CDC handshake failed (SET_LINE_CODING/SET_CONTROL_LINE_STATE on iface 2): {e}"
            ) from e

    def read_device_info(self, dev: usb.core.Device, timeout_ms: int = 5000) -> dict:
        """
        Executes Auth and multiple Status transaction queries to collect all extended fields.

        Returns a dict with all 42 extended radio state fields: serial_num (mandatory),
        plus 41 optional fields across 7 categories: firmware, network, battery, GPS,
        RF, loaded files, and audio. Fields absent from the radio response return None.

        Phase 5 Discovery (PCAP analysis): The radio splits extended information across
        multiple request types:
          - 'radio' type → serial_num, control_software_version, ipl_software_version
          - 'net_change' type → network fields (frequency, bandwidth, radio_mode, etc.)
          - 'battery' type → battery fields (voltage, temperature, etc.)
          - 'info' type → RF fields (signal_strength, tx_status, rx_status)
          - 'gps' type → GPS fields (gps_fix, horizontal_accuracy, space_vehicle_info)

        This method sends requests for each type and aggregates the responses.
        """
        auth_frame = protocol.build_auth_frame()

        # Step 1: Send Auth Login (once per connection)
        try:
            written = dev.write(protocol.EP_SPR_OUT, auth_frame, timeout=timeout_ms)
            if written != len(auth_frame):
                raise RuntimeError(
                    f"Auth frame write failed: wrote {written}/{len(auth_frame)} bytes on EP 0x04"
                )
        except usb.core.USBError as e:
            raise RuntimeError(f"USB write error on EP 0x04 during auth: {e}") from e

        # Step 2: Read (and discard) the auth response
        try:
            dev.read(protocol.EP_SPR_IN, 65536, timeout=timeout_ms)
        except usb.core.USBTimeoutError as e:
            raise RuntimeError(
                f"Radio did not respond to auth on EP 0x84 within timeout: {e}"
            ) from e
        except usb.core.USBError as e:
            raise RuntimeError(f"USB read error on EP 0x84 during auth response: {e}") from e

        # Step 3: Send requests for each status type and collect responses
        responses = []
        request_types = ['radio', 'net_change', 'battery', 'info', 'gps']

        for request_type in request_types:
            status_frame = protocol.build_status_frame_for_type(request_type)

            # Send status request
            try:
                written = dev.write(protocol.EP_SPR_OUT, status_frame, timeout=timeout_ms)
                if written != len(status_frame):
                    raise RuntimeError(
                        f"Status frame write failed: wrote {written}/{len(status_frame)} bytes on EP 0x04"
                    )
            except usb.core.USBError as e:
                raise RuntimeError(f"USB write error on EP 0x04 during status: {e}") from e

            # Read response for this type
            buf = b""
            max_reads = 8
            found = False

            for read_idx in range(max_reads):
                try:
                    raw = dev.read(protocol.EP_SPR_IN, 65536, timeout=timeout_ms)
                    buf += bytes(raw)
                except usb.core.USBTimeoutError:
                    if buf:
                        break
                    # Timeout on non-radio types is acceptable (radio may not have those fields)
                    break
                except usb.core.USBError as e:
                    raise RuntimeError(f"USB read error on EP 0x84 during status read: {e}") from e

                docs = protocol.extract_xml_documents(buf)
                for doc in docs:
                    try:
                        info = protocol.parse_extended_status(doc)
                        responses.append(info)
                        found = True
                        break
                    except ValueError:
                        # Ignore partial/unrecognized XML documents
                        pass

                if found:
                    break

        if not responses:
            raise RuntimeError(
                "Failed to get any status responses from radio. "
                "Could not retrieve serial_num or other radio information."
            )

        # Step 4: Aggregate all responses into one 42-field dict
        aggregated = protocol.aggregate_extended_status(*responses)

        # Validate mandatory field
        if not aggregated.get('serial_num'):
            raise RuntimeError(
                "Failed to retrieve serial_num from radio status responses. "
                "Radio may not be responding correctly."
            )

        return aggregated

    def connect(self) -> dict:
        """
        Orchestrates the complete connection handshake sequence.
        
        Discovers device, detaches drivers, claims interfaces, performs cdc handshake,
        and reads serial/version info. Endpoint handles are retained on self.dev.
        """
        self.dev = self.find_radio()
        try:
            self.setup_device(self.dev)
            self.cdc_handshake(self.dev)
            info = self.read_device_info(self.dev)
            return info
        except Exception:
            self.close()
            raise

    # ------------------------------------------------------------------
    # Low-level EP 0x04/0x84 helpers (shared by read_device_info and send_file)
    # ------------------------------------------------------------------

    def _ep_write(self, frame: bytes, step: str, timeout: int) -> None:
        """Write a frame to EP 0x04, raising RuntimeError on short write or disconnection."""
        try:
            written = self.dev.write(protocol.EP_SPR_OUT, frame, timeout=timeout)
        except usb.core.USBError as e:
            # Disconnection detection: errno 19 = LIBUSB_ERROR_NOT_FOUND (device disappeared)
            if e.errno == 19:
                raise RuntimeError(
                    f"Radio disconnected during upload (errno 19). "
                    f"Reconnect the USB cable and re-run."
                ) from e
            elif e.errno == 110:  # LIBUSB_ERROR_TIMEOUT
                raise RuntimeError(
                    f"Radio stopped responding during upload (timeout). "
                    f"Check the connection and re-run."
                ) from e
            else:
                # Other USB errors (permission, resource busy, etc.)
                raise RuntimeError(f"{step}: USB transfer error on EP 0x04: {e}") from e
        except usb.core.USBTimeoutError as e:
            raise RuntimeError(
                f"Radio stopped responding (timeout). "
                f"Check the connection and re-run."
            ) from e

        if written != len(frame):
            raise RuntimeError(f"{step}: wrote {written}/{len(frame)} bytes on EP 0x04")

    def _ep_read(self, step: str, timeout: int) -> bytes:
        """Read from EP 0x84, wrapping USB exceptions as RuntimeError with disconnection detection."""
        try:
            return bytes(self.dev.read(protocol.EP_SPR_IN, 65536, timeout=timeout))
        except usb.core.USBError as e:
            # Disconnection detection: errno 19 = LIBUSB_ERROR_NOT_FOUND (device disappeared)
            if e.errno == 19:
                raise RuntimeError(
                    f"Radio disconnected during upload (errno 19). "
                    f"Reconnect the USB cable and re-run."
                ) from e
            elif e.errno == 110:  # LIBUSB_ERROR_TIMEOUT
                raise RuntimeError(
                    f"Radio stopped responding during upload (timeout). "
                    f"Check the connection and re-run."
                ) from e
            else:
                raise RuntimeError(f"{step}: USB error on EP 0x84: {e}") from e
        except usb.core.USBTimeoutError as e:
            raise RuntimeError(f"{step}: radio stopped responding (timeout) on EP 0x84") from e

    # ------------------------------------------------------------------
    # Upload: EOF response validation helper (testable independently)
    # ------------------------------------------------------------------

    def _check_eof_response(self, raw: bytes) -> None:
        """
        Validate the post-EOF Succeeded response from EP 0x84.

        Raises RuntimeError if the response does not contain the Succeeded XML
        (D-06: missing EOF ack is a failure, not a warning).
        """
        if not protocol.is_succeeded_response(raw):
            raise RuntimeError(
                "Upload failed: radio did not confirm Succeeded after EOF (D-06)"
            )

    # ------------------------------------------------------------------
    # Main upload method: 10-step byte-confirmed sequence (D-04/D-05/D-06/D-09)
    # ------------------------------------------------------------------

    # Maximum number of consecutive non-ACK (broadcast) frames tolerated before
    # raising a "protocol out of sync" error.  This guards against H-ALT-2: if
    # the radio continuously sends broadcasts and never resumes sending chunk ACKs
    # (e.g. expecting the host to acknowledge the broadcast first), we fail loudly
    # within ~9 seconds rather than looping forever.
    _MAX_CONSECUTIVE_BROADCASTS = 3

    def _classify_ep84_frame(self, raw: bytes) -> str:
        """
        Classify a frame read from EP 0x84 during the chunk upload loop.

        Three live-confirmed frame shapes share the upload channel (00020300):

          1. Plain ACK (12 bytes):
               msg_type=0x0000  paylen=4  channel=00020300  ack_type=0x0010  ack_seq=N
             → "ack"

          2. Compound ACK (>12 bytes):
               SAME 12-byte plain ACK prefix, then appended msg_type=0x0001 Succeeded XML.
               Observed at end-of-file (193 B, seq=4) and mid-segment (123 B, seq=13).
               The radio attaches a Succeeded notification to the next ACK it was going
               to send anyway — the chunk IS acknowledged by the first 12 bytes.
             → "compound_ack"  (caller extracts raw[:12] as the ACK, logs+discards the rest)

          3. End-of-segment marker (137 bytes):
               msg_type=0x0003  paylen=0  channel=00020300
               + appended msg_type=0x0001 paylen=121 Succeeded XML
               NO plain ACK prefix — the triggering chunk was NOT buffered.
             → "segment_marker"  (caller sends CTRL_RESPONSE, rewinds, resends as seq=1)

          4. GPS/NMEA broadcast (various sizes):
               msg_type != 0x0000  AND  channel == 00020e00  (BROADCAST_CHANNEL)
             → "broadcast"  (caller skips; implicit-ACK after timeout)

        The critical discriminator between (2) and (3):
          Compound ACK:      raw[0:2] == 0x0000   (plain ACK msg_type at prefix)
          Segment marker:    raw[0:2] == 0x0003   (entirely different msg_type)

        Prior bug: the classifier keyed on len != 12 for "non-ACK on upload channel",
        which mis-classified compound ACKs (msg_type=0x0000, len=193) as segment markers,
        causing an infinite rewind loop at the last chunk of the file.

        Returns one of: "ack", "compound_ack", "segment_marker", "broadcast", "unknown".
        """
        if len(raw) < 8:
            return "unknown"

        msg_type = int.from_bytes(raw[0:2], "little")
        paylen   = int.from_bytes(raw[2:4], "little")
        channel  = raw[4:8]

        # Plain chunk ACK: msg_type=0x0000, exactly 12 bytes, upload channel.
        if (msg_type == 0x0000
                and len(raw) == protocol.CHUNK_ACK_FRAME_LEN
                and channel == protocol.CHUNK_ACK_CHANNEL):
            return "ack"

        # Compound ACK: starts with a valid plain-ACK prefix (msg_type=0x0000, paylen=4,
        # ack_type=0x0010 at bytes [8:10]), but longer — Succeeded XML is appended.
        # Observed live: 193 B (seq=4, last chunk) and 123 B (seq=13, mid-segment).
        if (msg_type == 0x0000
                and len(raw) > protocol.CHUNK_ACK_FRAME_LEN
                and channel == protocol.CHUNK_ACK_CHANNEL
                and paylen == 4                              # ACK payload is always 4 bytes
                and len(raw) >= 10
                and int.from_bytes(raw[8:10], "little") == protocol.MSG_DATA_CHUNK):
            return "compound_ack"

        # End-of-segment marker: msg_type=0x0003 on upload channel.
        # Observed live at chunk 65 boundary (137 B): radio signals segment complete;
        # triggering chunk was NOT buffered.
        if msg_type == 0x0003 and channel == protocol.CHUNK_ACK_CHANNEL:
            return "segment_marker"

        # GPS/NMEA broadcast: any frame on the broadcast channel (00020e00).
        if channel == protocol.BROADCAST_CHANNEL:
            return "broadcast"

        # Other non-ACK frame on a non-broadcast, non-upload channel — treat as broadcast
        # for safety (skip and apply implicit-ACK logic).
        return "broadcast"

    def _read_chunk_ack(self, seq: int, offset: int, timeout: int) -> tuple:
        """
        Read EP 0x84 until a genuine chunk ACK frame arrives, a broadcast was
        skipped and then a timeout follows, or an end-of-segment marker arrives.

        Root cause context (chunk-65-ack-mismatch, layers 2 & 3 & 4, 2026-05-30):
          Layer 2 — GPS broadcasts: The radio's GPS-timer-driven broadcast fires on
          EP 0x84 at ~1 Hz.  When it fires at the moment a chunk ACK is due, the
          broadcast REPLACES the ACK — no ACK is ever sent for that chunk.
          Treatment: "broadcast seen, then timeout" = implicit ACK for the current chunk.

          Layer 3 — Segment boundary (0x0003 marker): After exactly 64 chunks of
          0x0010 data, the radio sends a 137-byte end-of-segment marker with
          msg_type=0x0003.  The host MUST respond with CTRL_RESPONSE and resend
          the triggering chunk as seq=1 of the new segment.

          Layer 4 — Compound ACK (regression introduced by layer-3 fix):
          The radio sometimes sends a 12-byte plain ACK with an appended Succeeded XML
          in ONE bulk transfer (e.g. 193 B at the last chunk of the file, 123 B
          mid-segment).  The prior classifier mis-classified these as segment_marker
          because len > 12 AND channel == CHUNK_ACK_CHANNEL.  Fix: distinguish by
          msg_type — compound ACK has 0x0000 prefix; segment marker has 0x0003 prefix.

        Classification (delegates to _classify_ep84_frame):
          "ack"            — genuine 12-byte ACK; caller validates ack_type/ack_seq.
          "compound_ack"   — ACK + Succeeded appended; extract raw[:12] as ACK,
                             log Succeeded at DEBUG, continue normally.
          "segment_marker" — 0x0003-prefix marker; caller sends CTRL_RESPONSE + rewinds.
          "broadcast"      — GPS/NMEA or unknown unsolicited frame; skip/implicit-ACK.

        Returns:
          ("ack",      raw_12_bytes)    — genuine ACK; caller validates ack_type/ack_seq.
          ("implicit", last_broadcast) — broadcast(s) skipped, then radio went silent;
                                         treat as implicit ACK, skip validation.
          ("segment_marker", raw)      — end-of-segment marker; caller must send
                                         CTRL_RESPONSE and rewind to resend this chunk
                                         as seq=1 of the new segment.

        Raises RuntimeError on:
          - Timeout with no broadcasts seen (radio truly silent).
          - _MAX_CONSECUTIVE_BROADCASTS consecutive non-ACK frames without a timeout
            (protocol out of sync / H-ALT-2 scenario).
          - USB error (via _ep_read).
        """
        broadcasts_skipped = 0
        last_broadcast = None

        while True:
            try:
                raw = self._ep_read(f"DATA_CHUNK ACK seq={seq} offset={offset}", timeout)
            except RuntimeError:
                # Timeout path.
                if broadcasts_skipped > 0:
                    logger.info(
                        "chunk %d: %d broadcast(s) skipped, ACK timed out — "
                        "treating as implicit ACK (broadcast preempted chunk ACK)",
                        seq, broadcasts_skipped,
                    )
                    return ("implicit", last_broadcast)
                # No broadcasts seen — radio truly silent.
                raise

            if logger.isEnabledFor(logging.DEBUG):
                logger.debug(
                    "chunk %d ACK read: %d B, raw hex: %s",
                    seq, len(raw), raw[:64].hex(),
                )

            if len(raw) < 8:
                raise RuntimeError(
                    f"Short read on EP 0x84 at chunk {seq}: {len(raw)} B"
                )

            kind = self._classify_ep84_frame(raw)

            if kind == "ack":
                # Belt-and-suspenders channel check (already verified in classifier,
                # but flag unexpected routing for diagnostics).
                channel = raw[4:8]
                if channel != protocol.CHUNK_ACK_CHANNEL:
                    logger.warning(
                        "chunk %d: 12-byte type=0x0000 frame has unexpected channel %s "
                        "(expected %s) — accepting as ACK but flagging",
                        seq, channel.hex(), protocol.CHUNK_ACK_CHANNEL.hex(),
                    )
                return ("ack", raw)

            if kind == "compound_ack":
                # The first 12 bytes are a valid plain ACK; the remainder is an
                # appended Succeeded XML that the radio piggybacked onto this transfer.
                # Extract only the ACK portion; log the Succeeded at DEBUG.
                logger.debug(
                    "chunk %d: compound ACK accepted (plain ACK + Succeeded XML appended, "
                    "len=%d) — treating first 12 bytes as genuine ACK",
                    seq, len(raw),
                )
                return ("ack", raw[:12])

            if kind == "segment_marker":
                msg_type = int.from_bytes(raw[0:2], "little")
                channel  = raw[4:8]
                logger.info(
                    "chunk %d: end-of-segment marker received "
                    "(type=0x%04x len=%d channel=%s) — segment boundary at seq=%d",
                    seq, msg_type, len(raw), channel.hex(), seq,
                )
                return ("segment_marker", raw)

            # "broadcast" (or unknown mapped to broadcast): async unsolicited frame.
            broadcasts_skipped += 1
            last_broadcast = raw
            msg_type = int.from_bytes(raw[0:2], "little") if len(raw) >= 2 else 0
            channel  = raw[4:8] if len(raw) >= 8 else b"\x00" * 4
            logger.debug(
                "chunk %d: skipping non-ACK frame on EP 0x84 "
                "(type=0x%04x len=%d channel=%s)",
                seq, msg_type, len(raw), channel.hex(),
            )
            if broadcasts_skipped >= self._MAX_CONSECUTIVE_BROADCASTS:
                raise RuntimeError(
                    f"DATA_CHUNK ACK seq={seq} offset={offset}: "
                    f"{broadcasts_skipped} consecutive non-ACK frames — "
                    "protocol out of sync (radio may expect host action between broadcasts)"
                )

    def send_file(self, file_path: str, on_progress=None) -> None:
        """
        Execute the complete 10-step upload sequence for the .hcpa file.

        Reuses the already-open EP 0x04/0x84 on self.dev (D-09 — no re-open).
        Calls on_progress(sent_bytes, total_bytes) after each acknowledged chunk.
        Raises RuntimeError with byte offset / percentage on any failure (D-01/D-06).

        Steps (byte-confirmed from spr_prog_capture.json frames 1077-1145):
          1-2. Re-run AUTH + STATUS (upload session repeats these — Pitfall 4)
          3.   UPLOAD_CMD (0x0016) + read role response
          4.   CTRL_PRE (0x0000, 4-byte payload) — write only, no read
          5.   CTRL_RESPONSE (0x0001, Succeeded XML) — write only, no read
          6.   Stream file data as 0x0010 chunks (stop-and-wait per-chunk ACK)
          7.   EOF frame (0x0027); read and require Succeeded response
          8.   EOF-ACK frame (0x0026, channel 02 00 00 02); read terminal 8-byte response
        """
        if self.dev is None:
            raise RuntimeError("send_file called before connect(): no open device")

        total = os.path.getsize(file_path)
        # Post-EOF reads allow extra time: radio takes ~1.45 s (Pitfall 5)
        eof_timeout = max(self.timeout_ms, 10000)

        # Step 1: AUTH (upload session repeats auth — Pitfall 4)
        self._ep_write(protocol.build_auth_frame(), "AUTH (upload session)", self.timeout_ms)
        self._ep_read("AUTH response", self.timeout_ms)

        # Step 2: STATUS
        self._ep_write(protocol.build_status_frame(), "STATUS (upload session)", self.timeout_ms)
        self._ep_read("STATUS response", self.timeout_ms)

        # Step 3: UPLOAD_CMD + role response
        self._ep_write(protocol.build_upload_cmd_frame(), "UPLOAD_CMD", self.timeout_ms)
        self._ep_read("UPLOAD_CMD role response", self.timeout_ms)

        # Step 4: CTRL_PRE handshake — write only
        self._ep_write(protocol.build_ctrl_pre_frame(), "CTRL_PRE", self.timeout_ms)

        # Step 5: CTRL_RESPONSE (host sends Succeeded XML as data-transfer gate) — write only
        self._ep_write(protocol.build_ctrl_response_frame(), "CTRL_RESPONSE", self.timeout_ms)

        # Step 6: Stream file data (stop-and-wait, per-chunk ACK).
        # _read_chunk_ack() returns a tri-state:
        #   "ack"            — genuine ACK; validate and advance.
        #   "implicit"       — GPS broadcast preempted ACK; advance without validation.
        #   "segment_marker" — 64-chunk segment boundary; send CTRL_RESPONSE to reopen
        #                      the data gate, then resend the current chunk as seq=1.
        _debug = logger.isEnabledFor(logging.DEBUG)
        with open(file_path, "rb") as f:
            seq = 1
            sent = 0
            while True:
                chunk = f.read(protocol.CHUNK_DATA_SIZE)
                if not chunk:
                    break  # EOF — all file data sent and acknowledged
                frame = protocol.build_data_chunk_frame(seq, chunk, protocol.MSG_DATA_CHUNK)
                if _debug:
                    logger.debug(
                        "chunk %d write: %d B, first 16 hex: %s",
                        seq, len(frame), frame[:16].hex(),
                    )
                self._ep_write(
                    frame,
                    f"DATA_CHUNK seq={seq} offset={sent}",
                    self.timeout_ms,
                )
                ack_status, ack_raw = self._read_chunk_ack(seq, sent, self.timeout_ms)

                if ack_status == "segment_marker":
                    # End-of-segment boundary confirmed (layer 3 fix, 2026-05-30).
                    # The chunk we just wrote triggered the radio's segment-complete gate.
                    # The radio did NOT buffer that chunk — it must be resent as seq=1.
                    # Response: send CTRL_RESPONSE (Succeeded XML) to reopen the gate,
                    # then rewind the file so the same chunk bytes are sent again.
                    logger.info(
                        "chunk %d: segment boundary — sending CTRL_RESPONSE to reopen "
                        "data gate, resending chunk as seq=1",
                        seq,
                    )
                    self._ep_write(
                        protocol.build_ctrl_response_frame(),
                        "SEGMENT_BOUNDARY CTRL_RESPONSE",
                        self.timeout_ms,
                    )
                    # Rewind file to resend the same chunk data as seq=1 of new segment.
                    f.seek(-len(chunk), 1)
                    seq = 1
                    # Do NOT advance sent — the chunk data has not been acknowledged yet.
                    continue

                if ack_status == "ack":
                    ack_type = struct.unpack_from("<H", ack_raw, 8)[0]
                    ack_seq  = struct.unpack_from("<H", ack_raw, 10)[0]
                    if ack_type != protocol.MSG_DATA_CHUNK or ack_seq != seq:
                        pct = int(sent / total * 100) if total else 0
                        raise RuntimeError(
                            f"ACK mismatch at {pct}% ({sent}/{total}): expected "
                            f"type=0x{protocol.MSG_DATA_CHUNK:04x} seq={seq}, "
                            f"got type=0x{ack_type:04x} seq={ack_seq}"
                        )
                # "implicit": broadcast preempted the chunk ACK — radio received the
                # chunk; skip ACK validation and continue to the next chunk.
                sent += len(chunk)
                if on_progress:
                    on_progress(sent, total)
                seq += 1

        # Step 7: EOF + require Succeeded response (D-06)
        self._ep_write(protocol.build_eof_frame(), "EOF", self.timeout_ms)
        eof_resp = self._ep_read("EOF Succeeded", eof_timeout)
        self._check_eof_response(eof_resp)

        # Step 8: EOF-ACK (channel 02 00 00 02 — Pitfall 1) + terminal 8-byte response
        self._ep_write(protocol.build_eof_ack_frame(), "EOF_ACK", self.timeout_ms)
        final = self._ep_read("terminal acknowledgment", eof_timeout)
        if len(final) < 8:
            raise RuntimeError(
                f"Upload failed: short/no terminal ack ({len(final)} B) (D-06)"
            )

    # ------------------------------------------------------------------
    # Phase 3 — Post-upload verification (D-01 / D-07 / D-08)
    # ------------------------------------------------------------------

    def verify(self, initial_info: dict) -> None:
        """Confirm the radio still answers and reports the same identity post-upload.

        Implements D-01 (active status poll + bounded passive drain) on the
        already-open EP 0x04/0x84 (D-07 — does NOT call find_radio /
        setup_device / cdc_handshake / read_device_info; do NOT re-open).

        Args:
          initial_info: the dict returned by self.connect() before send_file().
                        Used to compare serial_num and control_software_version.

        Raises:
          RuntimeError: if self.dev is None (verify called before connect()).
          protocol.VerificationError: with .mode set to one of
            VERIFY_FAILURE_STATUS_TIMEOUT, VERIFY_FAILURE_MALFORMED_XML,
            VERIFY_FAILURE_SERIAL_MISMATCH, VERIFY_FAILURE_ANOMALOUS_RESPONSE.
        """
        # Pitfall 5 — guard before any I/O.
        if self.dev is None:
            raise RuntimeError(
                "verify called before connect(): no open device"
            )

        # Step 1 — Active: send <status type="radio"> on EP 0x04, read on EP 0x84.
        # _ep_write wraps short-write as RuntimeError; we map that to status_timeout.
        try:
            self._ep_write(
                protocol.build_status_frame(),
                "VERIFY status query",
                protocol.VERIFY_TIMEOUT_MS,
            )
        except RuntimeError as e:
            raise protocol.VerificationError(
                protocol.VERIFY_FAILURE_STATUS_TIMEOUT, str(e)
            ) from e
        try:
            raw = self._ep_read(
                "VERIFY status response", protocol.VERIFY_TIMEOUT_MS
            )
        except RuntimeError as e:
            raise protocol.VerificationError(
                protocol.VERIFY_FAILURE_STATUS_TIMEOUT, str(e)
            ) from e

        # Step 2 — Parse the status response (reuse Phase 1 helpers).
        docs = protocol.extract_xml_documents(raw)
        post_info = None
        for doc in docs:
            try:
                post_info = protocol.parse_status(doc)
                break
            except ValueError:
                # Could be a partial / non-status XML doc — keep looking.
                continue
        if post_info is None:
            raise protocol.VerificationError(
                protocol.VERIFY_FAILURE_MALFORMED_XML,
                f"could not parse any status XML from {len(raw)} B response",
            )

        # Step 3 — Compare identity. Phase 1 D-10 / Pitfall 2: STRING compare,
        # leading zero preserved. NEVER int() the serial.
        if post_info["serial_num"] != initial_info["serial_num"]:
            raise protocol.VerificationError(
                protocol.VERIFY_FAILURE_SERIAL_MISMATCH,
                f"serial_num pre={initial_info['serial_num']!r} "
                f"post={post_info['serial_num']!r}",
            )

        # control_software_version is optional (Pitfall 7) — compare ONLY if both
        # sides are non-empty. parse_status defaults missing element to "".
        pre_csv = initial_info.get("control_software_version", "") or ""
        post_csv = post_info.get("control_software_version", "") or ""
        if pre_csv and post_csv and pre_csv != post_csv:
            raise protocol.VerificationError(
                protocol.VERIFY_FAILURE_SERIAL_MISMATCH,
                f"control_software_version pre={pre_csv!r} post={post_csv!r}",
            )

        # Step 4 — Passive drain: bounded read window for any anomalous Failed XML.
        self._drain_post_verify_window(protocol.VERIFY_DRAIN_WINDOW_MS)

    def _drain_post_verify_window(self, window_ms: int) -> None:
        """Read EP 0x84 for up to `window_ms` total, skipping GPS broadcasts.

        Per RESEARCH Fact 3: in the normal case the radio is silent during this
        window and we exit via _ep_read raising RuntimeError (USBTimeoutError
        wrapped). Pitfall 3: GPS/NMEA broadcasts on channel BROADCAST_CHANNEL
        (00 02 0e 00) MAY fire at ~1 Hz — they MUST be skipped, not treated as
        anomalies. Any non-broadcast frame is inspected; protocol.is_failed_response
        (code != "0") signals an anomaly (VERIFY_FAILURE_ANOMALOUS_RESPONSE).

        Args:
          window_ms: total drain budget in milliseconds. Loop slice = min(remaining, 200).
        """
        remaining_ms = window_ms
        while remaining_ms > 0:
            slice_ms = min(remaining_ms, 200)
            try:
                raw = self._ep_read("VERIFY drain", slice_ms)
            except RuntimeError:
                # Timeout — radio went silent; clean drain, normal case.
                return

            # Classify the frame. Use the channel bytes directly to determine whether
            # this is a genuine GPS broadcast (channel 00 02 0e 00) to skip, because
            # the Phase 2 _classify_ep84_frame fallback returns "broadcast" for ANY
            # unknown-channel frame — which would wrongly skip Failed XML on non-NMEA
            # channels (e.g. 00 02 11 00 = status channel).
            if len(raw) >= 8 and raw[4:8] == protocol.BROADCAST_CHANNEL:
                # GPS / NMEA broadcast on channel 00 02 0e 00 — skip per Pitfall 3.
                logger.debug(
                    "VERIFY drain: skipping broadcast frame (%d B)", len(raw)
                )
                remaining_ms -= slice_ms
                continue

            # Non-broadcast frame in the drain window — inspect for Failed XML.
            if protocol.is_failed_response(raw):
                raise protocol.VerificationError(
                    protocol.VERIFY_FAILURE_ANOMALOUS_RESPONSE,
                    f"radio reported non-zero <result code=...> during verify drain "
                    f"({len(raw)} B): {raw[:120].hex()}",
                )

            # Unexpected but not Failed — log at DEBUG and continue draining.
            kind = self._classify_ep84_frame(raw)
            logger.debug(
                "VERIFY drain: ignoring %d B frame kind=%s (no failure code)",
                len(raw), kind,
            )
            remaining_ms -= slice_ms

    def close(self) -> None:
        """Releases claimed interfaces and disposes of USB resources cleanly."""
        if self.dev is not None:
            try:
                usb.util.dispose_resources(self.dev)
            except Exception as e:
                logger.warning(f"Error during USB resource disposal: {e}")
            self.dev = None
