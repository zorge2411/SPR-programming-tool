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
