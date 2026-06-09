import pytest
from spr_tool import protocol

def test_vid_pid_constants():
    """Verify VID and PID constants."""
    assert protocol.VENDOR_ID == 0x19a5
    assert protocol.PRODUCT_ID == 0x0012

def test_spr_out_header():
    """Verify OUT frame packing and header generation."""
    msg_type = 0x0020
    channel = b"\x10\x00\x00\x02"
    payload = b'<?xml version="1.0" encoding="utf-8" ?><auth><username name="" pass=""/></auth>'
    
    frame = protocol.pack_out_frame(msg_type, payload, channel)
    assert frame[:8] == bytes.fromhex("20004f0010000002")
    assert len(frame) == 87

def test_build_auth_frame_bytes():
    """Verify built auth frame matches hex and size expectations."""
    frame = protocol.build_auth_frame()
    assert frame[:8] == bytes.fromhex("20004f0010000002")
    assert len(frame) == 87
    assert len(protocol.AUTH_QUERY_XML) == 79

def test_extract_xml_from_inframe(frame_605_status):
    """Verify XML extraction from inbound frames."""
    docs = protocol.extract_xml_documents(frame_605_status)
    assert len(docs) == 1
    assert docs[0].startswith("<?xml")
    assert "<serial_num>046932</serial_num>" in docs[0]

def test_extract_xml_handles_bom(frame_613_role):
    """Verify that leading UTF-8 BOM is correctly handled and stripped."""
    docs = protocol.extract_xml_documents(frame_613_role)
    assert len(docs) == 1
    assert docs[0].startswith("<?xml")
    # Verify BOM stripped - no \ufeff at the start
    assert not docs[0].startswith("\ufeff")
    assert '<id name="46932"' in docs[0]

def test_extract_xml_multiframe(frame_599_response, frame_605_status):
    """Verify that multiple concatenated frames in a buffer are split correctly."""
    combined_buffer = frame_599_response + frame_605_status
    docs = protocol.extract_xml_documents(combined_buffer)
    assert len(docs) == 2
    assert docs[0].startswith("<?xml")
    assert "<response><result" in docs[0]
    assert docs[1].startswith("<?xml")
    assert "<status><request" in docs[1]

def test_parse_status_serial(frame_605_status):
    """Verify status XML response parses serial and version correctly."""
    docs = protocol.extract_xml_documents(frame_605_status)
    assert len(docs) == 1
    info = protocol.parse_status(docs[0])
    
    # Preserves leading zero string (D-10)
    assert info["serial_num"] == "046932"
    assert info["control_software_version"] == "SPR_RELEASE_B_7_06_00"

def test_parse_status_missing_serial():
    """Verify parse_status raises ValueError when serial number is missing."""
    xml_no_serial = '<?xml version="1.0" encoding="UTF-8"?><status><request type="radio"/></status>'
    with pytest.raises(ValueError) as exc:
        protocol.parse_status(xml_no_serial)
    assert "missing <serial_num>" in str(exc.value)


# ---------------------------------------------------------------------------
# Phase 2 upload-frame builder stubs (F3-a through F3-g, F3-k)
# RED — production code (protocol.build_upload_cmd_frame etc.) does not exist yet.
# These tests are intentionally failing until Wave 1 implements the upload builders.
# ---------------------------------------------------------------------------

import math
from tests.fixtures import (
    FRAME_1085_HEADER,
    FRAME_1089,
    FRAME_1091_HEADER,
    FRAME_1093_HEADER,
    FRAME_1131_EOF,
    FRAME_1143_EOF_ACK,
    SUCCEEDED_XML,
    UPLOAD_CMD_XML,
)


def test_upload_cmd_frame():
    """F3-a: build_upload_cmd_frame() header matches frame 1085 and total length is 83 bytes."""
    frame = protocol.build_upload_cmd_frame()
    assert frame[:8] == FRAME_1085_HEADER
    assert len(frame) == 83


def test_ctrl_pre_frame():
    """F3-b: build_ctrl_pre_frame() exact bytes match frame 1089 (12 bytes)."""
    frame = protocol.build_ctrl_pre_frame()
    assert frame == FRAME_1089


def test_ctrl_response_frame():
    """F3-c: build_ctrl_response_frame() header matches frame 1091 and total length is 104 bytes."""
    frame = protocol.build_ctrl_response_frame()
    assert frame[:8] == FRAME_1091_HEADER
    assert len(frame) == 104


def test_data_chunk_frame():
    """F3-d: build_data_chunk_frame(seq=1, data=4086 bytes) produces correct header, seq bytes, and length."""
    data = b"x" * 4086
    frame = protocol.build_data_chunk_frame(1, data)
    assert frame[:8] == FRAME_1093_HEADER
    assert frame[8:10] == b"\x01\x00"   # seq=1 LE
    assert len(frame) == 4096           # 8-byte header + 2-byte seq + 4086-byte data


def test_eof_frame():
    """F3-e: build_eof_frame() exact bytes match frame 1131 (8 bytes)."""
    frame = protocol.build_eof_frame()
    assert frame == FRAME_1131_EOF


def test_eof_ack_frame_channel():
    """F3-f: build_eof_ack_frame() exact bytes match frame 1143 (channel 02 00 00 02, NOT 03)."""
    frame = protocol.build_eof_ack_frame()
    assert frame == FRAME_1143_EOF_ACK


def test_chunk_count_math():
    """F3-g: Chunk count for 586733-byte file with CHUNK_DATA_SIZE=4086 is 144 chunks."""
    assert math.ceil(586733 / protocol.CHUNK_DATA_SIZE) == 144


def test_succeeded_detection():
    """F3-k: is_succeeded_response() returns True for Succeeded XML and False for garbage."""
    assert protocol.is_succeeded_response(SUCCEEDED_XML) is True
    assert protocol.is_succeeded_response(b"garbage") is False


# ---------------------------------------------------------------------------
# Phase 3 — F4-a..F4-d (protocol-layer primitives)
# ---------------------------------------------------------------------------

def test_is_failed_response():
    """F4-a — is_failed_response detects code != 0; returns False on code=0 and no-code."""
    from spr_tool.protocol import is_failed_response
    # code="2" → True
    assert is_failed_response(
        b'<?xml version="1.0"?><response><result code="2" string="Failed"/></response>'
    ) is True
    # code="0" with Succeeded string → False (this is a SUCCESS, not a failure)
    assert is_failed_response(
        b'<?xml version="1.0"?><response><result code="0" string="Succeeded"/></response>'
    ) is False
    # No code attribute at all → False (no opinion — not a failure indicator)
    assert is_failed_response(b"random bytes with no code attr at all") is False
    # Mixed: a benign code="0" followed by a real code="3" — must report failure.
    assert is_failed_response(b'first code="0" then code="3"') is True

def test_is_failed_response_bare_code_zero():
    """F4-b — Fact 6: bare <result code="0" /> (no string attribute) → False.

    Per spr_sus_capture.json f463, the host can emit <response><result code="0" />
    </response> without the string="Succeeded" attribute. is_failed_response MUST
    NOT flag this as a failure (the radio is reporting success, just verbosely-shorter).
    """
    from spr_tool.protocol import is_failed_response
    assert is_failed_response(b'<response><result code="0" /></response>') is False

def test_verify_failure_constants():
    """F4-c — D-04 named failure modes exist on protocol with exact strings."""
    from spr_tool import protocol
    assert protocol.VERIFY_FAILURE_SERIAL_MISMATCH    == "serial_mismatch"
    assert protocol.VERIFY_FAILURE_STATUS_TIMEOUT     == "status_timeout"
    assert protocol.VERIFY_FAILURE_POST_EOF_TIMEOUT   == "post_eof_timeout"
    assert protocol.VERIFY_FAILURE_ANOMALOUS_RESPONSE == "anomalous_response"
    assert protocol.VERIFY_FAILURE_MALFORMED_XML      == "malformed_xml"

def test_verify_timeouts_in_protocol_module():
    """F4-d — D-08: timeouts live in protocol.py with the documented defaults."""
    from spr_tool import protocol
    assert protocol.VERIFY_TIMEOUT_MS      == 5000
    assert protocol.VERIFY_DRAIN_WINDOW_MS == 1000


# ---------------------------------------------------------------------------
# Phase 5: Extended Status Parsing (parse_extended_status)
# ---------------------------------------------------------------------------

# The complete set of 42 field names returned by parse_extended_status().
# This is the single source of truth for field name spelling (D-03).
_EXPECTED_FIELD_NAMES = frozenset({
    # Mandatory
    "serial_num",
    # Firmware (2)
    "control_software_version",
    "ipl_software_version",
    # Network (11)
    "net_name",
    "frequency",
    "bandwidth",
    "radio_mode",
    "covert_mode",
    "beacon_mode",
    "plain_text_mode",
    "relay_net",
    "active_relay",
    "role_id",
    "echelon_id",
    # Battery (8)
    "battery_id",
    "voltage",
    "temperature",
    "design_capacity",
    "nominal_available_capacity",
    "last_measured_discharge",
    "compensated_available_capacity",
    "li_ion",
    # GPS (3)
    "gps_fix",
    "horizontal_accuracy",
    "space_vehicle_info",
    # RF (4)
    "signal_strength",
    "tx_status",
    "rx_status",
    "power",
    # Loaded Files (7)
    "fill_file_details",
    "key_file_details",
    "role_file_details",
    "system_config_file_details",
    "cam_vector_file_details",
    "crypto",
    "modem",
    # Audio (6)
    "headset",
    "usbaudio",
    "vol",
    "alc",
    "mic",
    "sidetone",
})


def test_parse_extended_status_all_keys_present():
    """Test 9: Returned dict has exactly 42 keys matching the D-03 field set."""
    from spr_tool.protocol import parse_extended_status
    minimal_xml = '<?xml version="1.0"?><status><serial_num>046932</serial_num></status>'
    result = parse_extended_status(minimal_xml)
    assert len(result) == 42, f"Expected 42 keys, got {len(result)}: {sorted(result.keys())}"
    assert set(result.keys()) == _EXPECTED_FIELD_NAMES, (
        f"Key mismatch.\nExtra: {set(result.keys()) - _EXPECTED_FIELD_NAMES}\n"
        f"Missing: {_EXPECTED_FIELD_NAMES - set(result.keys())}"
    )


def test_parse_extended_status_minimal_only_serial():
    """Test 2: Minimal XML with only serial_num returns dict with 42 keys, all optional fields None."""
    from spr_tool.protocol import parse_extended_status
    minimal_xml = '<?xml version="1.0"?><status><serial_num>046932</serial_num></status>'
    result = parse_extended_status(minimal_xml)
    assert isinstance(result, dict)
    assert len(result) == 42
    assert result["serial_num"] == "046932"
    # All optional fields should be None
    for key in _EXPECTED_FIELD_NAMES - {"serial_num"}:
        assert result[key] is None, f"Expected None for '{key}', got {result[key]!r}"


def test_parse_extended_status_missing_fields():
    """Test 3: Partial XML (Firmware + Network only) leaves GPS/Battery/RF fields as None."""
    from spr_tool.protocol import parse_extended_status
    partial_xml = '''<?xml version="1.0"?><status>
        <serial_num>046932</serial_num>
        <control_software_version>SPR_RELEASE_B_7_06_00</control_software_version>
        <ipl_software_version>04.05</ipl_software_version>
        <frequency>405.000</frequency>
        <bandwidth>25000</bandwidth>
        <radio_mode>normal</radio_mode>
    </status>'''
    result = parse_extended_status(partial_xml)
    assert len(result) == 42
    # Present fields have values
    assert result["serial_num"] == "046932"
    assert result["control_software_version"] == "SPR_RELEASE_B_7_06_00"
    assert result["frequency"] == "405.000"
    # Absent categories are None
    assert result["gps_fix"] is None
    assert result["voltage"] is None
    assert result["signal_strength"] is None
    assert result["headset"] is None
    assert result["fill_file_details"] is None


def test_parse_extended_status_missing_serial_num():
    """Test 4 (Phase 5): serial_num can be absent (returns None) for partial responses.

    Phase 5 supports multi-type requests where individual responses may lack serial_num
    (e.g., 'net_change' type only has network fields). serial_num only appears in
    'radio' type responses and is filled via aggregation."""
    from spr_tool.protocol import parse_extended_status
    xml_no_serial = '<?xml version="1.0"?><status><frequency>405.000</frequency></status>'
    result = parse_extended_status(xml_no_serial)
    assert result["serial_num"] is None, "serial_num should be None when absent"
    assert result["frequency"] == "405.000", "other fields should still parse"
    assert len(result) == 42, "should return full 42-key dict"


def test_parse_extended_status_invalid_xml():
    """Test 5: ValueError is raised for malformed XML (contains 'XML parsing error')."""
    from spr_tool.protocol import parse_extended_status
    with pytest.raises(ValueError) as exc:
        parse_extended_status("<status>unclosed")
    assert "XML parsing error" in str(exc.value)


def test_parse_extended_status_preserves_leading_zeros():
    """Test 6: Leading zeros in string fields are preserved (D-10, no int() coercion)."""
    from spr_tool.protocol import parse_extended_status
    xml = '''<?xml version="1.0"?><status>
        <serial_num>046932</serial_num>
        <ipl_software_version>04.05</ipl_software_version>
    </status>'''
    result = parse_extended_status(xml)
    assert result["serial_num"] == "046932", (
        f"Leading zero stripped from serial_num: got {result['serial_num']!r}"
    )
    assert result["ipl_software_version"] == "04.05", (
        f"Leading zero stripped from ipl_software_version: got {result['ipl_software_version']!r}"
    )
    # Ensure they are strings, not ints
    assert isinstance(result["serial_num"], str)
    assert isinstance(result["ipl_software_version"], str)


def test_parse_extended_status_handles_utf8_bom():
    """Test 7: UTF-8 BOM at start of XML is stripped and parsing succeeds."""
    from spr_tool.protocol import parse_extended_status
    # Prepend UTF-8 BOM (﻿)
    xml_with_bom = "﻿" + '<?xml version="1.0"?><status><serial_num>046932</serial_num></status>'
    result = parse_extended_status(xml_with_bom)
    assert result["serial_num"] == "046932"
    assert len(result) == 42


def test_safe_text_helper():
    """Test 8: _safe_text() returns text string, None for empty/None elements."""
    import xml.etree.ElementTree as ET
    from spr_tool.protocol import _safe_text

    # Element with text
    elem_with_text = ET.fromstring("<field>some_value</field>")
    assert _safe_text(elem_with_text) == "some_value"

    # Element with empty text
    elem_empty = ET.fromstring("<field></field>")
    assert _safe_text(elem_empty) is None

    # Element with whitespace-only text (should be treated as empty)
    elem_whitespace = ET.fromstring("<field>   </field>")
    assert _safe_text(elem_whitespace) is None

    # None input (element not found)
    assert _safe_text(None) is None


def test_parse_extended_status_all_fields_present():
    """Test 1: All 42 fields extracted from a fully-populated XML, at least 15 non-None."""
    from spr_tool.protocol import parse_extended_status
    full_xml = '''<?xml version="1.0" encoding="UTF-8"?><status>
        <serial_num>046932</serial_num>
        <control_software_version>SPR_RELEASE_B_7_06_00</control_software_version>
        <ipl_software_version>04.05</ipl_software_version>
        <net_name>HVS_NET</net_name>
        <frequency>405.000</frequency>
        <bandwidth>25000</bandwidth>
        <radio_mode>normal</radio_mode>
        <covert_mode>off</covert_mode>
        <beacon_mode>on</beacon_mode>
        <plain_text_mode>off</plain_text_mode>
        <relay_net>0</relay_net>
        <active_relay>0</active_relay>
        <role_id>1</role_id>
        <echelon_id>2</echelon_id>
        <li_ion>
        <status>ok</status>
        <battery_id>1</battery_id>
        <voltage>7.4</voltage>
        <temperature>25</temperature>
        <design_capacity>3000</design_capacity>
        <nominal_available_capacity>2800</nominal_available_capacity>
        <last_measured_discharge>2750</last_measured_discharge>
        <compensated_available_capacity>2700</compensated_available_capacity>
        </li_ion>
        <gps_fix value="locked"/>
        <horizontal_accuracy value="10.5"/>
        <space_vehicle_info>12</space_vehicle_info>
        <signal_strength>-100</signal_strength>
        <tx_status>idle</tx_status>
        <rx_status>active</rx_status>
        <power>high</power>
        <fill_file_details>loaded</fill_file_details>
        <key_file_details>loaded</key_file_details>
        <role_file_details>loaded</role_file_details>
        <system_config_file_details>loaded</system_config_file_details>
        <cam_vector_file_details>loaded</cam_vector_file_details>
        <crypto>enabled</crypto>
        <modem>active</modem>
        <headset>enabled</headset>
        <usbaudio>enabled</usbaudio>
        <vol>75</vol>
        <alc>on</alc>
        <mic>enabled</mic>
        <sidetone>off</sidetone>
    </status>'''
    result = parse_extended_status(full_xml)
    assert isinstance(result, dict)
    assert len(result) == 42
    assert result["serial_num"] == "046932"
    # All 42 fields should be non-None with this full XML
    non_none_count = sum(1 for v in result.values() if v is not None)
    assert non_none_count >= 20, f"Expected at least 20 non-None fields, got {non_none_count}"
    # Spot-check specific values
    assert result["frequency"] == "405.000"
    assert result["voltage"] == "7.4"
    assert result["gps_fix"] == "locked"
    assert result["headset"] == "enabled"


def test_parse_extended_status_with_extended_status_frame(extended_status_frame):
    """Test 1 (fixture): Uses extended_status_frame fixture from conftest (05-01).

    Decodes the frame bytes (XML at offset 16), calls parse_extended_status(),
    verifies the result dict has 42 keys, serial_num preserved, and battery fields
    are all non-None (tightened from >= 20 after Gap 1 / Decision 25 fix in 05-04).
    """
    from spr_tool.protocol import parse_extended_status
    # XML starts at offset 16 (after 16-byte USB prefix)
    xml_bytes = extended_status_frame[16:]
    xml_string = xml_bytes.decode("utf-8", errors="replace").lstrip("﻿").strip()
    result = parse_extended_status(xml_string)
    assert isinstance(result, dict)
    assert len(result) == 42, f"Expected 42 keys, got {len(result)}"
    assert result["serial_num"] == "046932", (
        f"serial_num mismatch: got {result['serial_num']!r}"
    )
    # Battery fields must be non-None (Gap 1 fix: nested under <li_ion> not root)
    battery_fields = [
        "voltage", "temperature", "battery_id", "design_capacity",
        "nominal_available_capacity", "last_measured_discharge",
        "compensated_available_capacity", "li_ion",
    ]
    for field in battery_fields:
        assert result[field] is not None, (
            f"Battery field '{field}' is None — li_ion nesting fix may be broken"
        )
    non_none_count = sum(1 for v in result.values() if v is not None)
    assert non_none_count >= 35, (
        f"Expected at least 35 non-None fields from fixture, got {non_none_count}"
    )


def test_parse_extended_status_battery_fields_from_li_ion(extended_status_frame):
    """Regression test (05-04): Battery fields extracted from nested <li_ion> element.

    Asserts exact fixture values for all 8 battery-related keys.
    Would fail if extraction regressed to root.find() (which returns None for nested fields).
    """
    from spr_tool.protocol import parse_extended_status
    # XML starts at offset 16 (after 16-byte USB prefix)
    xml_bytes = extended_status_frame[16:]
    xml_string = xml_bytes.decode("utf-8", errors="replace").lstrip("﻿").strip()
    result = parse_extended_status(xml_string)

    # Exact values from EXTENDED_STATUS_XML_DECODED in tests/fixtures.py
    assert result["voltage"] == "3720", f"voltage: {result['voltage']!r}"
    assert result["temperature"] == "2994", f"temperature: {result['temperature']!r}"
    assert result["battery_id"] == "5802FF4CFFFFFFFF", f"battery_id: {result['battery_id']!r}"
    assert result["design_capacity"] == "7750", f"design_capacity: {result['design_capacity']!r}"
    assert result["nominal_available_capacity"] == "62", (
        f"nominal_available_capacity: {result['nominal_available_capacity']!r}"
    )
    assert result["last_measured_discharge"] == "7325", (
        f"last_measured_discharge: {result['last_measured_discharge']!r}"
    )
    assert result["compensated_available_capacity"] == "4549", (
        f"compensated_available_capacity: {result['compensated_available_capacity']!r}"
    )
    assert result["li_ion"] == "ok", f"li_ion (nested status): {result['li_ion']!r}"


def test_parse_extended_status_battery_absent_returns_none():
    """D-02 graceful handling: absent <li_ion> yields None for all 8 battery keys."""
    from spr_tool.protocol import parse_extended_status
    # Minimal XML with serial_num but no <li_ion> element
    minimal_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<status>'
        '<request type="radio"/>'
        '<serial_num>012345</serial_num>'
        '</status>'
    )
    result = parse_extended_status(minimal_xml)
    battery_fields = [
        "battery_id", "voltage", "temperature", "design_capacity",
        "nominal_available_capacity", "last_measured_discharge",
        "compensated_available_capacity", "li_ion",
    ]
    for field in battery_fields:
        assert result[field] is None, (
            f"Expected None for '{field}' when <li_ion> absent, got {result[field]!r}"
        )
    # Dict must still have exactly 42 keys even with minimal XML
    assert len(result) == 42, f"Expected 42 keys, got {len(result)}"


def test_parse_extended_status_gps_from_value_attribute(extended_status_frame):
    """Test (05-05): GPS fields from real-radio attribute format via fixture.

    Decodes the extended_status_frame fixture (XML at offset 16) and verifies
    that gps_fix and horizontal_accuracy are populated from the XML value
    attribute (<gps_fix value="0"/>), not from element text.  Also confirms
    space_vehicle_info still returns the child-element count ("2").

    This test would have caught Gap 2 — it fails if _safe_text() is used
    because .text is None for self-closing attribute-only elements.
    """
    from spr_tool.protocol import parse_extended_status
    xml_bytes = extended_status_frame[16:]
    xml_string = xml_bytes.decode("utf-8", errors="replace").lstrip("﻿").strip()
    result = parse_extended_status(xml_string)
    assert result["gps_fix"] == "0", (
        f"gps_fix must be '0' from value attribute, got {result['gps_fix']!r}"
    )
    assert result["horizontal_accuracy"] == "0", (
        f"horizontal_accuracy must be '0' from value attribute, got {result['horizontal_accuracy']!r}"
    )
    assert result["space_vehicle_info"] == "2", (
        f"space_vehicle_info must be '2' (child count), got {result['space_vehicle_info']!r}"
    )


def test_parse_extended_status_gps_absent_returns_none():
    """Test (05-05): GPS fields absent from XML return None without exception (D-02).

    Parses a minimal XML that contains serial_num but no GPS elements.
    Both gps_fix and horizontal_accuracy must be None — no KeyError or
    AttributeError raised.
    """
    from spr_tool.protocol import parse_extended_status
    xml = "<status><serial_num>000001</serial_num></status>"
    result = parse_extended_status(xml)
    assert result["gps_fix"] is None, (
        f"gps_fix must be None when element absent, got {result['gps_fix']!r}"
    )
    assert result["horizontal_accuracy"] is None, (
        f"horizontal_accuracy must be None when element absent, got {result['horizontal_accuracy']!r}"
    )


def test_parse_extended_status_gps_value_attribute_inline():
    """Test (05-05): GPS attribute extraction independent of the fixture.

    Parses a small inline XML with non-zero values to prove _safe_attr()
    reads the value attribute correctly and is not tied to the "0" fixture
    values.
    """
    from spr_tool.protocol import parse_extended_status
    xml = (
        "<status>"
        "<serial_num>099999</serial_num>"
        '<gps_fix value="3"/>'
        '<horizontal_accuracy value="12"/>'
        "</status>"
    )
    result = parse_extended_status(xml)
    assert result["gps_fix"] == "3", (
        f"gps_fix must be '3' from value attribute, got {result['gps_fix']!r}"
    )
    assert result["horizontal_accuracy"] == "12", (
        f"horizontal_accuracy must be '12' from value attribute, got {result['horizontal_accuracy']!r}"
    )
