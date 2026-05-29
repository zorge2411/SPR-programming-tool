import pytest
import unittest.mock
import warnings
import usb.core
from spr_tool.usb_driver import SPRRadio
from spr_tool import protocol

def test_find_radio_not_found(monkeypatch):
    """Verify find_radio raises RuntimeError when no device is found."""
    monkeypatch.setattr(usb.core, "find", lambda *args, **kwargs: [])
    
    radio = SPRRadio()
    with pytest.raises(RuntimeError) as exc:
        radio.find_radio()
    assert "Radio not found" in str(exc.value)
    assert "0x19a5" in str(exc.value)

def test_find_radio_multiple(monkeypatch):
    """Verify find_radio warns when multiple devices are found."""
    mock_dev1 = unittest.mock.MagicMock(spec=usb.core.Device)
    mock_dev1.bus = 1
    mock_dev1.address = 2
    mock_dev2 = unittest.mock.MagicMock(spec=usb.core.Device)
    mock_dev2.bus = 1
    mock_dev2.address = 3
    
    monkeypatch.setattr(usb.core, "find", lambda *args, **kwargs: [mock_dev1, mock_dev2])
    
    radio = SPRRadio()
    with pytest.warns(UserWarning) as warn_info:
        selected = radio.find_radio()
        
    assert selected == mock_dev1
    assert len(warn_info) == 1
    assert "Multiple radios found" in str(warn_info[0].message)

def test_cdc_handshake_sequence(mock_radio):
    """Verify the expected CDC control transfers are issued during handshake."""
    radio = SPRRadio()
    radio.cdc_handshake(mock_radio)
    
    # Verify ctrl_transfer calls
    calls = mock_radio.ctrl_transfer.call_args_list
    assert len(calls) == 2
    
    # First call: SET_LINE_CODING (0x20)
    args1, kwargs1 = calls[0]
    assert args1[0] == 0x21  # bmRequestType
    assert args1[1] == 0x20  # bRequest (SET_LINE_CODING)
    assert args1[2] == 0    # wValue
    assert args1[3] == 2    # wIndex (interface 2)
    # verify line coding data is 7 bytes (115200 8N1)
    assert args1[4] == bytes.fromhex("00c20100000008")
    
    # Second call: SET_CONTROL_LINE_STATE (0x22), RTS=1 (0x0002)
    args2, kwargs2 = calls[1]
    assert args2[0] == 0x21  # bmRequestType
    assert args2[1] == 0x22  # bRequest (SET_CONTROL_LINE_STATE)
    assert args2[2] == 0x0002 # wValue (RTS active)
    assert args2[3] == 2    # wIndex (interface 2)
    assert args2[4] is None # No data stage

def test_read_serial_num(mock_radio):
    """Verify read_device_info successfully retrieves and parses serial."""
    radio = SPRRadio()
    info = radio.read_device_info(mock_radio)
    
    assert info == {
        "serial_num": "046932",
        "control_software_version": "SPR_RELEASE_B_7_06_00"
    }
    
    # Check that it wrote the correct frames to EP 0x04
    calls = mock_radio.write.call_args_list
    assert len(calls) == 2
    
    # Auth write
    assert calls[0][0][0] == protocol.EP_SPR_OUT
    auth_data = calls[0][0][1]
    assert auth_data[:8] == bytes.fromhex("20004f0010000002") # Auth header
    
    # Status write
    assert calls[1][0][0] == protocol.EP_SPR_OUT
    status_data = calls[1][0][1]
    assert status_data[:8] == bytes.fromhex("21005e0011000002") # Status header

def test_read_device_info_no_serial(mock_radio):
    """Verify read_device_info raises RuntimeError if status XML has no serial."""
    # Seed read queue to return frame_599_response, then a status doc with missing serial
    xml_no_serial = b'<?xml version="1.0" encoding="UTF-8"?><status><request type="radio"/></status>'
    bad_status_frame = bytes.fromhex("00000000000211001000e90000021100") + xml_no_serial

    # Override mock read_queue
    mock_radio._read_queue.clear()
    mock_radio._read_queue.extend([bad_status_frame])

    radio = SPRRadio()
    with pytest.raises(RuntimeError) as exc:
        radio.read_device_info(mock_radio)

    assert "Failed to find valid serial number" in str(exc.value)


# ---------------------------------------------------------------------------
# Phase 2 upload-driver stubs (F3-h through F3-l)
# RED — SPRRadio.send_file() does not exist yet.
# These tests are intentionally failing until Wave 2 implements the upload driver.
# ---------------------------------------------------------------------------

from tests.fixtures import FRAME_COMPOUND_ACK, FRAME_1095_PLAIN_ACK, SUCCEEDED_XML


def _build_wrong_seq_ack():
    """Return a 12-byte chunk ACK with ack_type=0x0010 but wrong ack_seq=99."""
    import struct
    # Format: 00 00 04 00 00 02 03 00 <ack_type LE> <ack_seq LE>
    return bytes.fromhex("000004000002030010000000") + struct.pack("<H", 99)


def test_ack_mismatch_raises(mock_radio):
    """F3-h: ACK with wrong ack_seq raises RuntimeError mentioning 'ACK'."""
    # Seed the mock to return a mismatched-seq ACK on the first chunk read
    wrong_seq_ack = bytes.fromhex("00000400000203001000") + b"\x63\x00"  # seq=99
    mock_radio._read_queue.clear()
    # Seed enough responses for auth+status+upload_cmd+ctrl_pre+ctrl_response+first_chunk_ack
    mock_radio._read_queue.extend([
        wrong_seq_ack,  # will be consumed when driver reads first chunk ACK
    ])

    radio = SPRRadio()
    radio.dev = mock_radio  # inject mock device directly

    with pytest.raises(RuntimeError) as exc:
        radio.send_file.__wrapped__(radio, "dummy.hcpa") if hasattr(radio.send_file, "__wrapped__") else radio.send_file("dummy.hcpa")
    assert "ACK" in str(exc.value)


def test_chunk_timeout_raises(mock_radio):
    """F3-i: USBTimeoutError on chunk ACK read raises RuntimeError mentioning byte offset or seq."""
    mock_radio._read_queue.clear()
    # Empty queue → mock_read raises USBTimeoutError when driver calls dev.read
    radio = SPRRadio()
    radio.dev = mock_radio

    with pytest.raises(RuntimeError):
        radio.send_file("dummy.hcpa")


def test_compound_ack_detection():
    """F3-j: A response longer than 12 bytes is detected as an end-of-segment compound ACK."""
    from spr_tool.usb_driver import is_compound_ack
    assert is_compound_ack(FRAME_COMPOUND_ACK) is True
    assert is_compound_ack(FRAME_1095_PLAIN_ACK) is False


def test_missing_eof_succeeded_raises(mock_radio):
    """F3-l: D-06 — if post-EOF read does not contain Succeeded XML, raise RuntimeError."""
    non_succeeded = bytes.fromhex("0000000000020300") + b"\x00" * 8  # no Succeeded
    mock_radio._read_queue.clear()
    mock_radio._read_queue.extend([non_succeeded])

    radio = SPRRadio()
    radio.dev = mock_radio

    with pytest.raises(RuntimeError):
        radio._check_eof_response(non_succeeded)
