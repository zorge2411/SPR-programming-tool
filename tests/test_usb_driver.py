import io
import os
import pytest
import struct
import tempfile
import unittest.mock
import warnings
import usb.core
from spr_tool.usb_driver import SPRRadio, is_compound_ack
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

def test_read_device_info_no_serial(mock_radio, frame_599_response):
    """Verify read_device_info raises RuntimeError if status XML has no serial.

    The queue must include the auth Succeeded response as the first entry
    (consumed by the mandatory auth-response discard read in the interleaved
    sequence) followed by the bad status frame for the status parse loop.
    """
    # Seed read queue to return frame_599_response, then a status doc with missing serial
    xml_no_serial = b'<?xml version="1.0" encoding="UTF-8"?><status><request type="radio"/></status>'
    bad_status_frame = bytes.fromhex("00000000000211001000e90000021100") + xml_no_serial

    # Override mock read_queue: auth discard read first, bad status second
    mock_radio._read_queue.clear()
    mock_radio._read_queue.extend([frame_599_response, bad_status_frame])

    radio = SPRRadio()
    with pytest.raises(RuntimeError) as exc:
        radio.read_device_info(mock_radio)

    assert "Failed to find valid serial number" in str(exc.value)


# ---------------------------------------------------------------------------
# Phase 2 upload-driver stubs (F3-h through F3-l)
# RED — SPRRadio.send_file() does not exist yet.
# These tests are intentionally failing until Wave 2 implements the upload driver.
# ---------------------------------------------------------------------------

from tests.fixtures import (
    FRAME_COMPOUND_ACK,
    FRAME_1095_PLAIN_ACK,
    FRAME_1136_SUCCEEDED,
    FRAME_1145_FINAL,
    SUCCEEDED_XML,
)


# ---------------------------------------------------------------------------
# Helper: minimal dummy frame to return for reads that don't need real content
# ---------------------------------------------------------------------------
_DUMMY_RESPONSE = bytes.fromhex("0000000000020300") + b"\x00" * 8  # 16 bytes, no meaningful payload


def _build_wrong_seq_ack():
    """Return a 12-byte chunk ACK with ack_type=0x0010 but wrong ack_seq=99."""
    # Format: 00 00 04 00 00 02 03 00 <ack_type LE> <ack_seq LE>
    return bytes.fromhex("000004000002030010000000") + struct.pack("<H", 99)


def test_ack_mismatch_raises(mock_radio, tmp_path):
    """F3-h: ACK with wrong ack_seq raises RuntimeError mentioning 'ACK'."""
    # Create a minimal non-empty file so the chunk loop fires exactly once
    dummy_file = tmp_path / "test.hcpa"
    dummy_file.write_bytes(b"\x00" * 16)

    wrong_seq_ack = bytes.fromhex("00000400000203001000") + b"\x63\x00"  # ack_seq=99

    mock_radio._read_queue.clear()
    # Seed: auth_resp, status_resp, upload_cmd_resp, then wrong ACK for first chunk
    mock_radio._read_queue.extend([
        _DUMMY_RESPONSE,   # auth response (step 1 read)
        _DUMMY_RESPONSE,   # status response (step 2 read)
        _DUMMY_RESPONSE,   # upload_cmd role response (step 3 read)
        wrong_seq_ack,     # first chunk ACK — mismatched seq triggers RuntimeError
    ])

    radio = SPRRadio()
    radio.dev = mock_radio

    with pytest.raises(RuntimeError) as exc:
        radio.send_file(str(dummy_file))
    assert "ACK" in str(exc.value)


def test_chunk_timeout_raises(mock_radio, tmp_path):
    """F3-i: USBTimeoutError on chunk ACK read raises RuntimeError."""
    dummy_file = tmp_path / "test.hcpa"
    dummy_file.write_bytes(b"\x00" * 16)

    mock_radio._read_queue.clear()
    # Empty queue → mock_read raises USBTimeoutError on the first _ep_read call
    radio = SPRRadio()
    radio.dev = mock_radio

    with pytest.raises(RuntimeError):
        radio.send_file(str(dummy_file))


def test_compound_ack_detection():
    """F3-j: A response longer than 12 bytes is detected as an end-of-segment compound ACK."""
    assert is_compound_ack(FRAME_COMPOUND_ACK) is True
    assert is_compound_ack(FRAME_1095_PLAIN_ACK) is False


def test_missing_eof_succeeded_raises(mock_radio):
    """F3-l: D-06 — if post-EOF read does not contain Succeeded XML, raise RuntimeError."""
    non_succeeded = bytes.fromhex("0000000000020300") + b"\x00" * 8  # no Succeeded

    radio = SPRRadio()
    radio.dev = mock_radio

    with pytest.raises(RuntimeError):
        radio._check_eof_response(non_succeeded)


def test_compound_ack_split_across_reads(mock_radio, tmp_path):
    """
    F3-n: Split compound ACK — plain 12-byte ACK followed by a separate Succeeded
    frame in the next bulk transfer — must NOT raise and must not corrupt seq.

    Models the real WinUSB behaviour where the end-of-segment compound ACK arrives
    as two distinct dev.read() calls:
      read 1 → 12-byte plain ACK for chunk 1 (seq=1)
      read 2 → Succeeded XML frame (segment marker, drained by _drain_segment_marker)
      read 3 → 12-byte plain ACK for chunk 2 (seq=2)  [normal chunk]
      read 4 → timeout (no stale frame after chunk 2)

    send_file() must complete without raising and call on_progress twice.
    """
    file_data = b"\xAB" * (protocol.CHUNK_DATA_SIZE * 2)
    dummy_file = tmp_path / "firmware.hcpa"
    dummy_file.write_bytes(file_data)

    def _plain_ack(seq: int) -> bytes:
        return (
            bytes.fromhex("00000400000203")
            + bytes([0x00])
            + struct.pack("<H", protocol.MSG_DATA_CHUNK)
            + struct.pack("<H", seq)
        )

    # Build a Succeeded XML frame as the radio would send it (outer + inner header + XML)
    # Matches the shape of FRAME_1136_SUCCEEDED: outer-8 + inner-8 + SUCCEEDED_XML
    succeeded_frame = (
        bytes.fromhex("0000000000020300")  # outer 8-byte header
        + bytes.fromhex("0100600000020300")  # inner frame header (msg=0x0001, paylen=96)
        + SUCCEEDED_XML
    )

    mock_radio._read_queue.clear()
    mock_radio._read_queue.extend([
        _DUMMY_RESPONSE,       # auth response (step 1)
        _DUMMY_RESPONSE,       # status response (step 2)
        _DUMMY_RESPONSE,       # upload_cmd role response (step 3)
        _plain_ack(1),         # ACK for chunk 1 — plain 12 bytes (split delivery)
        succeeded_frame,       # stale end-of-segment Succeeded — must be drained
        _plain_ack(2),         # ACK for chunk 2 — normal plain ACK
        None,                  # drain read for chunk 2 → timeout (no stale frame)
        FRAME_1136_SUCCEEDED,  # post-EOF Succeeded (step 7)
        FRAME_1145_FINAL,      # terminal ack (step 8)
    ])

    progress_calls = []

    def on_progress(sent, total):
        progress_calls.append((sent, total))

    radio = SPRRadio()
    radio.dev = mock_radio

    result = radio.send_file(str(dummy_file), on_progress=on_progress)

    assert result is None
    assert len(progress_calls) == 2
    assert progress_calls[0] == (protocol.CHUNK_DATA_SIZE, len(file_data))
    assert progress_calls[1] == (len(file_data), len(file_data))


def test_send_file_happy_path(mock_radio, tmp_path):
    """
    F3-m (offline): Full send_file() happy path with mock radio.

    Seeds the read queue with:
      - auth response
      - status response
      - upload_cmd role response
      - one plain 12-byte ACK per data chunk, each followed by a None sentinel
        (None causes mock to raise USBTimeoutError, simulating the drain read
        finding no stale Succeeded frame — the normal case for non-boundary chunks)
      - post-EOF Succeeded response (FRAME_1136_SUCCEEDED)
      - terminal 8-byte response (FRAME_1145_FINAL)
    Asserts send_file() returns None and on_progress is called once per chunk.
    """
    # Create a file with exactly 2 full chunks of data
    file_data = b"\xAB" * (protocol.CHUNK_DATA_SIZE * 2)
    dummy_file = tmp_path / "firmware.hcpa"
    dummy_file.write_bytes(file_data)

    # Build a valid plain ACK for seq=1 and seq=2
    def _plain_ack(seq: int) -> bytes:
        # 12-byte ACK: status(2) + payload_len(2) + routing(4) + ack_type(2) + ack_seq(2)
        return (
            bytes.fromhex("00000400000203")
            + bytes([0x00])
            + struct.pack("<H", protocol.MSG_DATA_CHUNK)
            + struct.pack("<H", seq)
        )

    mock_radio._read_queue.clear()
    mock_radio._read_queue.extend([
        _DUMMY_RESPONSE,          # auth response (step 1)
        _DUMMY_RESPONSE,          # status response (step 2)
        _DUMMY_RESPONSE,          # upload_cmd role response (step 3)
        _plain_ack(1),            # ACK for chunk 1
        None,                     # drain read for chunk 1 → timeout (no stale frame)
        _plain_ack(2),            # ACK for chunk 2
        None,                     # drain read for chunk 2 → timeout (no stale frame)
        FRAME_1136_SUCCEEDED,     # post-EOF Succeeded (step 7)
        FRAME_1145_FINAL,         # terminal ack (step 8)
    ])

    progress_calls = []
    def on_progress(sent, total):
        progress_calls.append((sent, total))

    radio = SPRRadio()
    radio.dev = mock_radio

    result = radio.send_file(str(dummy_file), on_progress=on_progress)

    assert result is None
    # on_progress called once per chunk
    assert len(progress_calls) == 2
    # First call: one chunk's worth sent
    assert progress_calls[0] == (protocol.CHUNK_DATA_SIZE, len(file_data))
    # Second call: both chunks sent (= total file size)
    assert progress_calls[1] == (len(file_data), len(file_data))
