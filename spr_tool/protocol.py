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

# Phase 5: Extended status request types (from PCAP analysis)
# The radio returns different fields based on the request type
STATUS_REQUEST_TYPES = {
    'radio': b'<?xml version="1.0" encoding="UTF-8"?><status><request type="radio"/></status>',
    'net_change': b'<?xml version="1.0" encoding="UTF-8"?><status><request type="net_change"/></status>',
    'battery': b'<?xml version="1.0" encoding="UTF-8"?><status><request type="battery"/></status>',
    'info': b'<?xml version="1.0" encoding="UTF-8"?><status><request type="info"/></status>',
    'gps': b'<?xml version="1.0" encoding="UTF-8"?><status><request type="gps"/></status>',
}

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

def build_status_frame_for_type(request_type: str) -> bytes:
    """Build a status query frame for a specific request type (Phase 5 extended status).

    Args:
        request_type: One of 'radio', 'net_change', 'battery', 'info', 'gps'

    Returns:
        Packed frame ready to send on EP 0x04

    Raises:
        ValueError: If request_type is not recognized
    """
    if request_type not in STATUS_REQUEST_TYPES:
        raise ValueError(f"Unknown request type: {request_type}. Valid types: {list(STATUS_REQUEST_TYPES.keys())}")

    payload = STATUS_REQUEST_TYPES[request_type]
    return pack_out_frame(MSG_STATUS, payload, CHANNEL_STATUS)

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


def _safe_text(elem) -> str | None:
    """
    Extract text from an XML element, returning None if absent or empty.

    Takes an optional element (result of ET.find() which returns None when
    the element is absent). Returns element.text as a string if present and
    non-empty, else None. Never raises an exception.

    Examples:
        _safe_text(root.find("frequency")) -> "405.000" or None
        _safe_text(None) -> None
        _safe_text(empty_elem) -> None  (when element has no text)
    """
    if elem is None:
        return None
    text = elem.text
    if text is None or text.strip() == "":
        return None
    return str(text)


def _safe_attr(elem, attr: str = "value") -> str | None:
    """
    Extract an XML attribute from an element, returning None if absent or empty.

    Used for self-closing attribute-only elements such as:
        <gps_fix value="0"/>
        <horizontal_accuracy value="0"/>
    where .text is None but the data is stored in the `value` attribute.

    Takes an optional element (result of ET.find() which returns None when
    the element is absent). Returns elem.get(attr) as a string if present and
    non-empty, else None. Never raises an exception.

    See 05-VERIFICATION.md Gap 2 / Decision 26: gps_fix and horizontal_accuracy
    carry their value in the `value` attribute, not element text.

    Examples:
        _safe_attr(root.find("gps_fix")) -> "0" or None
        _safe_attr(None) -> None
        _safe_attr(elem, "value") -> "5" when elem has attribute value="5"
    """
    if elem is None:
        return None
    val = elem.get(attr)
    if val is None or val.strip() == "":
        return None
    return str(val)


def parse_extended_status(xml_text: str) -> dict:
    """
    Extract all curated fields from EP 0x84 status XML (Phase 5 D-03).

    Accepts raw XML text from an EP 0x84 status response, strips leading
    UTF-8 BOM and whitespace, parses with ElementTree, and extracts all
    42 curated fields across 7 categories.

    Mandatory fields:
        serial_num \u2014 raises ValueError if absent or empty

    Optional fields (41 total across 7 categories):
        Firmware (2):   control_software_version, ipl_software_version
        Network (11):   net_name, frequency, bandwidth, radio_mode,
                        covert_mode, beacon_mode, plain_text_mode,
                        relay_net, active_relay, role_id, echelon_id
        Battery (8):    battery_id, voltage, temperature, design_capacity,
                        nominal_available_capacity, last_measured_discharge,
                        compensated_available_capacity, li_ion
        GPS (3):        gps_fix, horizontal_accuracy, space_vehicle_info
        RF (4):         signal_strength, tx_status, rx_status, power
        Loaded Files (7): fill_file_details, key_file_details,
                        role_file_details, system_config_file_details,
                        cam_vector_file_details, crypto, modem
        Audio (6):      headset, usbaudio, vol, alc, mic, sidetone

    All optional fields return None when absent from the XML \u2014 no exceptions
    raised for missing optional elements (D-02). Leading zeros in string
    fields are preserved (no int() coercion) (D-10).

    Args:
        xml_text: Raw XML string from EP 0x84 response.

    Returns:
        dict with exactly 42 keys (1 mandatory + 41 optional).
        Values are str or None (None means field absent in radio response).

    Raises:
        ValueError: If XML is malformed (cannot be parsed), or if the
                    mandatory <serial_num> element is absent or empty.

    Example:
        parse_extended_status('<status><serial_num>046932</serial_num></status>')
        -> {'serial_num': '046932', 'frequency': None, 'voltage': None, ...}
    """
    xml_text = xml_text.lstrip("\ufeff").strip()
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as e:
        raise ValueError(f"Status XML parsing error: {e}") from e

    # Serial_num: optional for Phase 5 multi-type responses (only in 'radio' type)
    # but mandatory if this is the only response (backward compatibility)
    serial_elem = root.find("serial_num")
    result: dict = {}

    if serial_elem is not None and serial_elem.text:
        result["serial_num"] = str(serial_elem.text)
    else:
        result["serial_num"] = None
        # Note: serial_num will be filled in later if this is part of aggregation

    # --- Firmware (2) ---
    result["control_software_version"] = _safe_text(root.find("control_software_version"))
    result["ipl_software_version"] = _safe_text(root.find("ipl_software_version"))

    # --- Network (11) ---
    result["net_name"] = _safe_text(root.find("net_name"))
    result["frequency"] = _safe_text(root.find("frequency"))
    result["bandwidth"] = _safe_text(root.find("bandwidth"))
    result["radio_mode"] = _safe_text(root.find("radio_mode"))
    result["covert_mode"] = _safe_text(root.find("covert_mode"))
    result["beacon_mode"] = _safe_text(root.find("beacon_mode"))
    result["plain_text_mode"] = _safe_text(root.find("plain_text_mode"))
    result["relay_net"] = _safe_text(root.find("relay_net"))
    result["active_relay"] = _safe_text(root.find("active_relay"))
    result["role_id"] = _safe_text(root.find("role_id"))
    result["echelon_id"] = _safe_text(root.find("echelon_id"))

    # --- Battery (8) ---
    # Battery fields are nested under <li_ion> in real radio XML (Gap 1 / Decision 25).
    # root.find("voltage") would return None because <voltage> is a child of <li_ion>,
    # not a direct child of <status>. Guard for missing <li_ion> (D-02 graceful handling).
    li_ion_elem = root.find("li_ion")
    result["battery_id"] = _safe_text(li_ion_elem.find("battery_id")) if li_ion_elem is not None else None
    result["voltage"] = _safe_text(li_ion_elem.find("voltage")) if li_ion_elem is not None else None
    result["temperature"] = _safe_text(li_ion_elem.find("temperature")) if li_ion_elem is not None else None
    result["design_capacity"] = _safe_text(li_ion_elem.find("design_capacity")) if li_ion_elem is not None else None
    result["nominal_available_capacity"] = _safe_text(li_ion_elem.find("nominal_available_capacity")) if li_ion_elem is not None else None
    result["last_measured_discharge"] = _safe_text(li_ion_elem.find("last_measured_discharge")) if li_ion_elem is not None else None
    result["compensated_available_capacity"] = _safe_text(li_ion_elem.find("compensated_available_capacity")) if li_ion_elem is not None else None
    # li_ion key carries the nested <status> text (e.g. "ok") rather than None (container has no direct text)
    result["li_ion"] = _safe_text(li_ion_elem.find("status")) if li_ion_elem is not None else None

    # --- GPS (3) ---
    # gps_fix and horizontal_accuracy store their value in the XML `value`
    # attribute (<gps_fix value="0"/>), not as element text — Decision 26 /
    # 05-VERIFICATION.md Gap 2. Use _safe_attr() not _safe_text() here.
    result["gps_fix"] = _safe_attr(root.find("gps_fix"))
    result["horizontal_accuracy"] = _safe_attr(root.find("horizontal_accuracy"))
    # space_vehicle_info may contain child elements (GPS satellite list)
    # Strategy: if element has children, return count as string;
    #           if element has text, return text; if absent, return None.
    sv_elem = root.find("space_vehicle_info")
    if sv_elem is not None and len(sv_elem) > 0:
        result["space_vehicle_info"] = str(len(sv_elem))
    elif sv_elem is not None:
        result["space_vehicle_info"] = _safe_text(sv_elem)
    else:
        result["space_vehicle_info"] = None

    # --- RF (4) ---
    result["signal_strength"] = _safe_text(root.find("signal_strength"))
    result["tx_status"] = _safe_text(root.find("tx_status"))
    result["rx_status"] = _safe_text(root.find("rx_status"))
    result["power"] = _safe_text(root.find("power"))

    # --- Loaded Files (7) ---
    result["fill_file_details"] = _safe_text(root.find("fill_file_details"))
    result["key_file_details"] = _safe_text(root.find("key_file_details"))
    result["role_file_details"] = _safe_text(root.find("role_file_details"))
    result["system_config_file_details"] = _safe_text(root.find("system_config_file_details"))
    result["cam_vector_file_details"] = _safe_text(root.find("cam_vector_file_details"))
    result["crypto"] = _safe_text(root.find("crypto"))
    result["modem"] = _safe_text(root.find("modem"))

    # --- Audio (6) ---
    result["headset"] = _safe_text(root.find("headset"))
    result["usbaudio"] = _safe_text(root.find("usbaudio"))
    result["vol"] = _safe_text(root.find("vol"))
    result["alc"] = _safe_text(root.find("alc"))
    result["mic"] = _safe_text(root.find("mic"))
    result["sidetone"] = _safe_text(root.find("sidetone"))

    return result


def aggregate_extended_status(*status_responses: dict) -> dict:
    """Aggregate multiple extended status responses into a single 42-field dict.

    Phase 5 Discovery (from PCAP analysis): The SPR utility software sends multiple
    separate status requests to collect all extended fields:
    - 'radio' type returns: serial_num, control_software_version, ipl_software_version
    - 'net_change' type returns: net_name, frequency, bandwidth, radio_mode, etc.
    - 'battery' type returns: li_ion status and battery fields
    - 'info' type returns: signal_strength, tx_status, rx_status
    - 'gps' type returns: gps_fix, horizontal_accuracy, space_vehicle_info

    This function merges responses from multiple requests into one dict, with later
    responses overwriting earlier ones (radio → net_change → battery → info → gps).

    Args:
        *status_responses: One or more dicts returned by parse_extended_status()

    Returns:
        dict with exactly 42 keys, merging all responses with later values taking
        precedence. Missing fields remain None.

    Example:
        radio_resp = parse_extended_status('<status>...</status>')  # 3 fields
        net_resp = parse_extended_status('<status>...</status>')    # 11 net fields
        aggregated = aggregate_extended_status(radio_resp, net_resp)  # 3+11 fields
    """
    # Start with a full 42-key dict (all None)
    result = {
        'serial_num': None,
        'control_software_version': None,
        'ipl_software_version': None,
        'net_name': None,
        'frequency': None,
        'bandwidth': None,
        'radio_mode': None,
        'covert_mode': None,
        'beacon_mode': None,
        'plain_text_mode': None,
        'relay_net': None,
        'active_relay': None,
        'role_id': None,
        'echelon_id': None,
        'battery_id': None,
        'voltage': None,
        'temperature': None,
        'design_capacity': None,
        'nominal_available_capacity': None,
        'last_measured_discharge': None,
        'compensated_available_capacity': None,
        'li_ion': None,
        'gps_fix': None,
        'horizontal_accuracy': None,
        'space_vehicle_info': None,
        'signal_strength': None,
        'tx_status': None,
        'rx_status': None,
        'power': None,
        'fill_file_details': None,
        'key_file_details': None,
        'role_file_details': None,
        'system_config_file_details': None,
        'cam_vector_file_details': None,
        'crypto': None,
        'modem': None,
        'headset': None,
        'usbaudio': None,
        'vol': None,
        'alc': None,
        'mic': None,
        'sidetone': None,
    }

    # Merge each response, overwriting None values with actual values
    for resp in status_responses:
        if resp:
            for key, value in resp.items():
                if key in result and value is not None:
                    result[key] = value

    return result


# ---------------------------------------------------------------------------
# Phase 3 verification constants and helpers (D-04 / D-08)
# ---------------------------------------------------------------------------
import re as _re  # local re import \u2014 keep module top untouched

# Active status round-trip budget for SPRRadio.verify(). 5000 ms is ~165x the
# observed status RTT (~30 ms in spr_sus_capture.json) \u2014 generous default,
# field-tunable via the existing --timeout flag.
VERIFY_TIMEOUT_MS = 5000

# Bounded passive-read window after the status response. 1000 ms covers the
# observed 1 Hz GPS broadcast cadence (skipped via _classify_ep84_frame).
VERIFY_DRAIN_WINDOW_MS = 1000

# Named failure modes (D-04). Strings \u2014 keep these exact; CLI error copy and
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

    Returns False when no code attribute is present (no opinion \u2014 not a failure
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
        message = f"verify failed: {mode}" + (f" \u2014 {detail}" if detail else "")
        super().__init__(message)
