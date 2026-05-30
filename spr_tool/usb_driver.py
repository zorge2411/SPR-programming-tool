"""
SPR 7800S USB Communication Driver.
Contains the SPRRadio class which manages device discovery, claiming interfaces,
performing the CDC line coding handshake, and querying status/reading serial.
"""

import logging
import os
import struct
import warnings
import usb.backend.libusb1
import usb.core
import usb.util
import libusb
from spr_tool import protocol

# Build the libusb-1.0 backend once at import time, pointing pyusb at the
# pre-built DLL that ships inside the `libusb` wheel.  On every platform the
# `libusb` package locates the correct shared library for the running OS/arch
# and exposes it as libusb.dll; using _name gives us the filesystem path that
# usb.backend.libusb1.get_backend() needs via its find_library callback.
# Without this, pyusb's auto-discovery fails on Windows because libusb is not
# on the system PATH or in System32.
_LIBUSB1_BACKEND = usb.backend.libusb1.get_backend(
    find_library=lambda _candidate: libusb.dll._name
)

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
        Executes Auth and Status transaction queries, then parses the status doc.

        Follows the capture-confirmed interleaved sequence (frames 1077-1083):
          1. Write auth frame
          2. Read (and discard) auth response
          3. Write status frame
          4. Read up to 8 times looking for the status response with serial_num

        The interleaved pattern is required because the radio firmware is a strict
        request/response state machine: it will not process the status request until
        the host has consumed the auth response.  Sending both writes before any read
        (burst pattern) works on cold start but fails on warm-start (immediately after
        a prior session) where the radio enforces stricter sequencing.
        """
        auth_frame = protocol.build_auth_frame()
        status_frame = protocol.build_status_frame()

        # Step 1: Send Auth Login
        try:
            written = dev.write(protocol.EP_SPR_OUT, auth_frame, timeout=timeout_ms)
            if written != len(auth_frame):
                raise RuntimeError(
                    f"Auth frame write failed: wrote {written}/{len(auth_frame)} bytes on EP 0x04"
                )
        except usb.core.USBError as e:
            raise RuntimeError(f"USB write error on EP 0x04 during auth: {e}") from e

        # Step 2: Read (and discard) the auth Succeeded response before sending status.
        # This is mandatory: the radio will not respond to the subsequent status request
        # until the auth response has been consumed by the host (capture frames 1077-1079).
        try:
            dev.read(protocol.EP_SPR_IN, 65536, timeout=timeout_ms)
        except usb.core.USBTimeoutError as e:
            raise RuntimeError(
                f"Radio did not respond to auth on EP 0x84 within timeout: {e}"
            ) from e
        except usb.core.USBError as e:
            raise RuntimeError(f"USB read error on EP 0x84 during auth response: {e}") from e

        # Step 3: Send Status Request (only after auth response consumed)
        try:
            written = dev.write(protocol.EP_SPR_OUT, status_frame, timeout=timeout_ms)
            if written != len(status_frame):
                raise RuntimeError(
                    f"Status frame write failed: wrote {written}/{len(status_frame)} bytes on EP 0x04"
                )
        except usb.core.USBError as e:
            raise RuntimeError(f"USB write error on EP 0x04 during status: {e}") from e

        # Step 4: Read status response, accumulating across packets until serial found
        buf = b""
        max_reads = 8
        docs = []

        for read_idx in range(max_reads):
            try:
                raw = dev.read(protocol.EP_SPR_IN, 65536, timeout=timeout_ms)
                buf += bytes(raw)
            except usb.core.USBTimeoutError as e:
                # If we've already buffered some data, attempt a final parse. Else fail.
                if buf:
                    break
                raise RuntimeError(
                    f"Radio did not respond on EP 0x84 within timeout during status read: {e}"
                ) from e
            except usb.core.USBError as e:
                raise RuntimeError(f"USB read error on EP 0x84 during status read: {e}") from e

            docs = protocol.extract_xml_documents(buf)
            for doc in docs:
                try:
                    info = protocol.parse_status(doc)
                    return info
                except ValueError:
                    # Ignore partial/unrecognized XML documents in the buffer
                    pass

        # If the loop finished and we still don't have a valid serial number
        docs_summary = [d[:80] + "..." if len(d) > 80 else d for d in docs]
        raise RuntimeError(
            f"Failed to find valid serial number in SPR status responses (EP 0x84). "
            f"Documents seen: {docs_summary}"
        )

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
        """Write a frame to EP 0x04, raising RuntimeError on short write."""
        written = self.dev.write(protocol.EP_SPR_OUT, frame, timeout=timeout)
        if written != len(frame):
            raise RuntimeError(f"{step}: wrote {written}/{len(frame)} bytes on EP 0x04")

    def _ep_read(self, step: str, timeout: int) -> bytes:
        """Read from EP 0x84, wrapping USB exceptions as RuntimeError."""
        try:
            return bytes(self.dev.read(protocol.EP_SPR_IN, 65536, timeout=timeout))
        except usb.core.USBTimeoutError as e:
            raise RuntimeError(f"{step}: radio stopped responding (timeout) on EP 0x84") from e
        except usb.core.USBError as e:
            raise RuntimeError(f"{step}: USB error on EP 0x84: {e}") from e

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

    def _read_chunk_ack(self, seq: int, offset: int, timeout: int) -> tuple:
        """
        Read EP 0x84 until a genuine chunk ACK frame arrives, a broadcast was
        skipped and then a timeout follows, or an end-of-segment marker arrives.

        Root cause context (chunk-65-ack-mismatch, layers 2 & 3, 2026-05-30):
          Layer 2 — GPS broadcasts: The radio's GPS-timer-driven broadcast fires on
          EP 0x84 at ~1 Hz.  When it fires at the moment a chunk ACK is due, the
          broadcast REPLACES the ACK — no ACK is ever sent for that chunk.
          Treatment: "broadcast seen, then timeout" = implicit ACK for the current chunk.

          Layer 3 — Segment boundary: After exactly 64 chunks of 0x0010 data, the
          radio does NOT send a plain ACK for the 65th chunk write.  Instead it sends a
          structured 137-byte end-of-segment marker:
            [0x0003, paylen=0, channel=00020300] + [0x0001, paylen=121, Succeeded XML]
          The host MUST respond with CTRL_RESPONSE (0x0001 Succeeded, channel=03000002)
          to reopen the data gate for segment 2.  The chunk that triggered the marker
          was NOT buffered — it must be resent as seq=1.

        Classification (confirmed from live --debug traces, 2026-05-30):
          Genuine chunk ACK:        msg_type == 0x0000  AND  len == 12
          End-of-segment marker:    msg_type != 0x0000  AND  channel == CHUNK_ACK_CHANNEL
          Async GPS broadcast:      msg_type != 0x0000  AND  channel != CHUNK_ACK_CHANNEL

          The channel field (bytes [4:8]) is the key discriminator:
            ACK channel / marker:  00 02 03 00  (CHUNK_ACK_CHANNEL)
            NMEA GPS broadcast:    00 02 0e 00  (different — never matches ACK channel)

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

            if len(raw) < 12:
                raise RuntimeError(
                    f"Short read on EP 0x84 at chunk {seq}: {len(raw)} B"
                )

            msg_type = int.from_bytes(raw[0:2], "little")
            channel  = raw[4:8]

            if msg_type == 0x0000 and len(raw) == protocol.CHUNK_ACK_FRAME_LEN:
                # Looks like a genuine chunk ACK — belt-and-suspenders channel check.
                if channel != protocol.CHUNK_ACK_CHANNEL:
                    logger.warning(
                        "chunk %d: 12-byte type=0x0000 frame has unexpected channel %s "
                        "(expected %s) — accepting as ACK but flagging",
                        seq, channel.hex(), protocol.CHUNK_ACK_CHANNEL.hex(),
                    )
                return ("ack", raw)

            # Non-ACK frame — classify by channel.
            if channel == protocol.CHUNK_ACK_CHANNEL:
                # End-of-segment marker: radio signals segment complete on the upload
                # channel (00020300).  Confirmed live: msg_type=0x0003 followed by
                # embedded 0x0001 Succeeded XML, 137 bytes total.  This is NOT a GPS
                # broadcast (those use channel 00020e00).  Caller must respond with
                # CTRL_RESPONSE and resend this chunk as seq=1.
                logger.info(
                    "chunk %d: end-of-segment marker received "
                    "(type=0x%04x len=%d channel=%s) — segment boundary at seq=%d",
                    seq, msg_type, len(raw), channel.hex(), seq,
                )
                return ("segment_marker", raw)

            # Different channel → async broadcast (GPS/NMEA or other unsolicited frame).
            broadcasts_skipped += 1
            last_broadcast = raw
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

    def close(self) -> None:
        """Releases claimed interfaces and disposes of USB resources cleanly."""
        if self.dev is not None:
            try:
                usb.util.dispose_resources(self.dev)
            except Exception as e:
                logger.warning(f"Error during USB resource disposal: {e}")
            self.dev = None
