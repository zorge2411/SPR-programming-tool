"""
SPR 7800S Pure Protocol Layer.
Contains Named constants, frame packing builders, XML extraction,
and XML status response parsing. No direct I/O.
"""

import struct
import xml.etree.ElementTree as ET

# Pinned Named Constants (D-05)
VENDOR_ID = 0x19a5
PRODUCT_ID = 0x0012

PROGRAMMING_CTRL_IFACE = 2   # CDC Comm interface
PROGRAMMING_DATA_IFACE = 3   # CDC Data interface

EP_SPR_OUT = 0x04            # Bulk OUT EP for programming/control
EP_SPR_IN = 0x84             # Bulk IN EP for status/reads

SPR_OUT_HEADER_LEN = 8

# Message type codes (LE uint16)
MSG_AUTH = 0x0020
MSG_STATUS = 0x0021

# Verbatim PCAP channels (4-byte routing)
CHANNEL_AUTH = b"\x10\x00\x00\x02"
CHANNEL_STATUS = b"\x11\x00\x00\x02"

# Exact XML Query Payloads verbatim from PCAP (frames 597 / 601)
# Lengths must be 79 and 94 bytes respectively
AUTH_QUERY_XML = b'<?xml version="1.0" encoding="utf-8" ?><auth><username name="" pass=""/></auth>'
STATUS_QUERY_XML = b'<?xml version="1.0" encoding="UTF-8"?> <status> <request type="radio" report="now"/> </status>'

def pack_out_frame(msg_type: int, payload: bytes, channel: bytes) -> bytes:
    """
    Pack an outbound frame with an 8-byte LE header.
    
    Header format:
      offset 0..1  uint16 LE  msg_type
      offset 2..3  uint16 LE  payload_len (excludes header)
      offset 4..7  4 bytes    channel
    """
    if len(channel) != 4:
        raise ValueError(f"Channel must be exactly 4 bytes (got {len(channel)} bytes)")
    
    header = struct.pack("<HH", msg_type, len(payload)) + channel
    return header + payload

def build_auth_frame() -> bytes:
    """Build the exact 87-byte auth login frame (frame 597)."""
    return pack_out_frame(MSG_AUTH, AUTH_QUERY_XML, CHANNEL_AUTH)

def build_status_frame() -> bytes:
    """Build the exact 102-byte status query frame (frame 601)."""
    return pack_out_frame(MSG_STATUS, STATUS_QUERY_XML, CHANNEL_STATUS)

def extract_xml_documents(buf: bytes) -> list[str]:
    """
    Locates and extracts XML documents from raw EP 0x84 inbound streams.
    
    Robustly scans for b'<?xml' sequences. Strips any leading UTF-8 BOM
    (\ufeff) and trims whitespace. Handles concatenated multi-frame buffers.
    """
    docs = []
    start_indices = []
    
    # Locate all occurrences of the <?xml sequence
    idx = buf.find(b"<?xml")
    while idx != -1:
        start_indices.append(idx)
        idx = buf.find(b"<?xml", idx + 1)
        
    for i, start in enumerate(start_indices):
        end = start_indices[i + 1] if i + 1 < len(start_indices) else len(buf)
        slice_bytes = buf[start:end]
        
        # Decode, handle invalid bytes gracefully, strip BOM
        doc_str = slice_bytes.decode("utf-8", errors="replace").lstrip("\ufeff").strip()
        if doc_str:
            docs.append(doc_str)
            
    return docs

# ---------------------------------------------------------------------------
# Phase 2 upload message types (byte-confirmed: spr_prog_capture.json 1085-1145)
# ---------------------------------------------------------------------------
MSG_UPLOAD_CMD   = 0x0016   # host->radio: <upload><file type="role"/>
MSG_CTRL_PRE     = 0x0000   # host->radio: 4-byte payload 15 00 01 00 (capture echoes radio challenge)
MSG_CTRL_RESP    = 0x0001   # host->radio: Succeeded XML (data-transfer gate)
MSG_DATA_CHUNK   = 0x0010   # host->radio: primary file-data chunk
MSG_DATA_CHUNK_2 = 0x0011   # host->radio: secondary segment (multi-segment; large-file open question)
MSG_DATA_CHUNK_3 = 0x0015   # host->radio: tertiary segment
MSG_EOF          = 0x0027   # host->radio: end of file (no payload)
MSG_EOF_ACK      = 0x0026   # host->radio: final ack (no payload) — SENT BY HOST, not received

CHANNEL_UPLOAD   = b"\x03\x00\x00\x02"   # steps 3-7
CHANNEL_EOF_ACK  = b"\x02\x00\x00\x02"   # step 8 ONLY (different channel — Pitfall 1)

# Expected channel bytes in a genuine chunk ACK response (bytes [4:8] of the inbound frame).
# Confirmed from live capture (chunks 1-9): 00 02 03 00
# Note: this is the *inbound* routing of the upload reply — different byte order from
# CHANNEL_UPLOAD which is the *outbound* channel field.
CHUNK_ACK_CHANNEL = b"\x00\x02\x03\x00"

# Async broadcast channel (bytes [4:8] of inbound frames from the radio's GPS/NMEA engine).
# Confirmed from live --debug trace (chunk-65-ack-mismatch, 2026-05-30): 00 02 0e 00.
# Used in _read_chunk_ack to distinguish GPS broadcasts from end-of-segment markers —
# both are non-ACK frames, but only the marker shares the upload ACK channel.
BROADCAST_CHANNEL = b"\x00\x02\x0e\x00"

# A genuine chunk ACK is always exactly 12 bytes (8-byte frame header + 4-byte payload).
CHUNK_ACK_FRAME_LEN = 12

CHUNK_DATA_SIZE    = 4086   # file-data bytes per full chunk
CHUNK_PAYLOAD_SIZE = 4088   # = 2 seq bytes + CHUNK_DATA_SIZE (0x0FF8)

CTRL_PRE_PAYLOAD = b"\x15\x00\x01\x00"
SUCCEEDED_XML    = b'<?xml version="1.0" encoding="UTF-8"?><response><result code="0" string="Succeeded"/></response>'
UPLOAD_CMD_XML   = b'<?xml version="1.0" encoding="utf-8" ?><upload><file type="role"/></upload>'


def build_upload_cmd_frame() -> bytes:
    """Build the exact 83-byte upload command frame (frame 1085)."""
    return pack_out_frame(MSG_UPLOAD_CMD, UPLOAD_CMD_XML, CHANNEL_UPLOAD)


def build_ctrl_pre_frame() -> bytes:
    """Build the exact 12-byte CTRL_PRE handshake frame (frame 1089)."""
    return pack_out_frame(MSG_CTRL_PRE, CTRL_PRE_PAYLOAD, CHANNEL_UPLOAD)


def build_ctrl_response_frame() -> bytes:
    """Build the exact 104-byte CTRL_RESPONSE (Succeeded) frame (frame 1091)."""
    return pack_out_frame(MSG_CTRL_RESP, SUCCEEDED_XML, CHANNEL_UPLOAD)


def build_data_chunk_frame(seq: int, data: bytes, msg_type: int = MSG_DATA_CHUNK) -> bytes:
    """
    Build a data chunk frame with a 2-byte LE sequence prefix.
    seq=1, data=4086 bytes → 4096-byte frame (8-byte header + 4088-byte payload).
    """
    payload = struct.pack("<H", seq) + data
    return pack_out_frame(msg_type, payload, CHANNEL_UPLOAD)


def build_eof_frame() -> bytes:
    """Build the exact 8-byte EOF frame (frame 1131, channel 03 00 00 02)."""
    return pack_out_frame(MSG_EOF, b"", CHANNEL_UPLOAD)


def build_eof_ack_frame() -> bytes:
    """Build the exact 8-byte EOF-ACK frame (frame 1143, channel 02 00 00 02 — distinct from upload channel)."""
    return pack_out_frame(MSG_EOF_ACK, b"", CHANNEL_EOF_ACK)


def is_succeeded_response(raw: bytes) -> bool:
    """Return True iff the EP 0x84 response contains the Succeeded XML (b'Succeeded' AND b'code=\"0\"')."""
    return b"Succeeded" in raw and b'code="0"' in raw


def parse_status(xml_text: str) -> dict:
    """
    Parses a status XML document string.
    
    Returns a dict with serial_num (preserving leading zeros as a string)
    and control_software_version.
    
    Raises ValueError if <serial_num> is absent or empty (D-08).
    """
    xml_text = xml_text.lstrip("\ufeff").strip()
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as e:
        raise ValueError(f"Status XML parsing error: {e}") from e
        
    serial_elem = root.find("serial_num")
    if serial_elem is None or not serial_elem.text:
        raise ValueError("status response missing <serial_num> element (EP 0x84)")
        
    version_elem = root.find("control_software_version")
    version_text = version_elem.text if version_elem is not None else ""
    
    return {
        "serial_num": str(serial_elem.text),
        "control_software_version": str(version_text)
    }


# ---------------------------------------------------------------------------
# Phase 3 verification constants and helpers (D-04 / D-08)
# ---------------------------------------------------------------------------
import re as _re  # local re import — keep module top untouched

# Active status round-trip budget for SPRRadio.verify(). 5000 ms is ~165x the
# observed status RTT (~30 ms in spr_sus_capture.json) — generous default,
# field-tunable via the existing --timeout flag.
VERIFY_TIMEOUT_MS = 5000

# Bounded passive-read window after the status response. 1000 ms covers the
# observed 1 Hz GPS broadcast cadence (skipped via _classify_ep84_frame).
VERIFY_DRAIN_WINDOW_MS = 1000

# Named failure modes (D-04). Strings — keep these exact; CLI error copy and
# any future Phase 4 logging will key on these literals.
VERIFY_FAILURE_SERIAL_MISMATCH    = "serial_mismatch"
VERIFY_FAILURE_STATUS_TIMEOUT     = "status_timeout"
VERIFY_FAILURE_POST_EOF_TIMEOUT   = "post_eof_timeout"
VERIFY_FAILURE_ANOMALOUS_RESPONSE = "anomalous_response"
VERIFY_FAILURE_MALFORMED_XML      = "malformed_xml"

# Regex compiled once at import. Matches `code="N"` where N is one or more digits.
_CODE_PATTERN = _re.compile(rb'code="(\d+)"')


def is_failed_response(raw: bytes) -> bool:
    """Return True iff the EP 0x84 response contains a <result code="X"/> with X != 0.

    Returns False when no code attribute is present (no opinion — not a failure
    indicator). Mirrors is_succeeded_response() but detects failure via a non-zero
    code value rather than absence of "Succeeded" (per RESEARCH Fact 6: the radio
    can emit <result code="0" /> without a string attribute, so absence of
    "Succeeded" is NOT a reliable failure indicator).
    """
    for m in _CODE_PATTERN.finditer(raw):
        if m.group(1) != b"0":
            return True
    return False


class VerificationError(RuntimeError):
    """Raised by SPRRadio.verify() with a named failure mode.

    The `mode` attribute is one of the VERIFY_FAILURE_* constants above and is
    consumed by the CLI to choose the named-mode error copy line (D-04).
    """
    def __init__(self, mode: str, detail: str | None = None) -> None:
        self.mode = mode
        self.detail = detail
        message = f"verify failed: {mode}" + (f" — {detail}" if detail else "")
        super().__init__(message)
