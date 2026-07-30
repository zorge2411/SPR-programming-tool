import io
import os
import pytest
import struct
import sys
import tempfile
import unittest.mock
import warnings
import usb.core
import usb.backend.libusb1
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
    """Verify read_device_info successfully retrieves and parses all 42 extended fields.

    Phase 5: Now sends multiple status requests (radio, net_change, battery, info, gps)
    to collect all extended fields, then aggregates them into a single 42-field dict."""
    radio = SPRRadio()
    info = radio.read_device_info(mock_radio)

    # Verify mandatory field and key optional fields are present
    assert info["serial_num"] == "046932"
    assert info["control_software_version"] == "SPR_RELEASE_B_7_06_00"
    # Extended fields (Phase 5) should also be present
    assert "ipl_software_version" in info
    assert "frequency" in info
    # Check it's a 42-field dict (1 mandatory + 41 optional)
    assert len(info) == 42

    # Check that it wrote the correct frames to EP 0x04
    # Now expects: 1 auth write + 5 status writes (radio, net_change, battery, info, gps)
    calls = mock_radio.write.call_args_list
    assert len(calls) >= 2, f"Expected at least 2 writes (auth + status), got {len(calls)}"

    # First call is auth write
    assert calls[0][0][0] == protocol.EP_SPR_OUT
    auth_data = calls[0][0][1]
    assert auth_data[:8] == bytes.fromhex("20004f0010000002") # Auth header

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

    assert "serial_num" in str(exc.value).lower()


# ---------------------------------------------------------------------------
# Phase 2 upload-driver stubs (F3-h through F3-l)
# RED — SPRRadio.send_file() does not exist yet.
# These tests are intentionally failing until Wave 2 implements the upload driver.
# ---------------------------------------------------------------------------

from tests.fixtures import (
    FRAME_COMPOUND_ACK,
    FRAME_COMPOUND_ACK_193,
    FRAME_COMPOUND_ACK_123,
    FRAME_END_OF_SEGMENT,
    FRAME_1095_PLAIN_ACK,
    FRAME_1136_SUCCEEDED,
    FRAME_1145_FINAL,
    FRAME_NMEA_BROADCAST,
    SUCCEEDED_XML,
)


# ---------------------------------------------------------------------------
# Helper: minimal dummy frame to return for reads that don't need real content
# ---------------------------------------------------------------------------
_DUMMY_RESPONSE = bytes.fromhex("0000000000020300") + b"\x00" * 8  # 16 bytes, no meaningful payload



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


def test_skip_broadcast_then_read_ack(mock_radio, tmp_path):
    """
    F3-n: _read_chunk_ack skips one async NMEA broadcast and returns the real ACK.

    This is the core regression test for the chunk-65-ack-mismatch root cause:
    the radio sends FRAME_NMEA_BROADCAST (msg_type=0x0031, 111 B) on EP 0x84
    interleaved with chunk ACKs.  The old inline read treated it as an ACK and
    misparsed bytes [8:10]=0x0b67 as ack_type.  _read_chunk_ack must skip it.
    """
    dummy_file = tmp_path / "test.hcpa"
    dummy_file.write_bytes(b"\x00" * 16)

    mock_radio._read_queue.clear()
    mock_radio._read_queue.extend([
        _DUMMY_RESPONSE,          # auth response (step 1)
        _DUMMY_RESPONSE,          # status response (step 2)
        _DUMMY_RESPONSE,          # upload_cmd role response (step 3)
        FRAME_NMEA_BROADCAST,     # async broadcast — must be skipped
        FRAME_1095_PLAIN_ACK,     # real ACK for seq=1 — must be accepted
        FRAME_1136_SUCCEEDED,     # post-EOF Succeeded
        FRAME_1145_FINAL,         # terminal ack
    ])

    radio = SPRRadio()
    radio.dev = mock_radio

    # Must complete without raising — broadcast was skipped, real ACK accepted
    result = radio.send_file(str(dummy_file))
    assert result is None


def test_skip_multiple_broadcasts_then_ack(mock_radio, tmp_path):
    """
    F3-n2: _read_chunk_ack drains multiple async broadcasts before the real ACK.

    Verifies the while-loop in _read_chunk_ack handles N consecutive broadcasts
    before accepting the genuine 12-byte type=0x0000 ACK.
    """
    dummy_file = tmp_path / "test.hcpa"
    dummy_file.write_bytes(b"\x00" * 16)

    # Build a second distinct broadcast (different msg_type, still >12 B, non-ACK)
    broadcast_2 = bytes.fromhex("4200180000021500") + b"\xde\xad\xbe\xef" * 6  # type=0x0042, 32 B total

    mock_radio._read_queue.clear()
    mock_radio._read_queue.extend([
        _DUMMY_RESPONSE,          # auth response
        _DUMMY_RESPONSE,          # status response
        _DUMMY_RESPONSE,          # upload_cmd role response
        FRAME_NMEA_BROADCAST,     # first broadcast — skip
        broadcast_2,              # second broadcast — skip
        FRAME_1095_PLAIN_ACK,     # real ACK — accept
        FRAME_1136_SUCCEEDED,
        FRAME_1145_FINAL,
    ])

    radio = SPRRadio()
    radio.dev = mock_radio

    result = radio.send_file(str(dummy_file))
    assert result is None


def test_real_ack_seq_mismatch_still_raises(mock_radio, tmp_path):
    """
    F3-n3: A genuine 12-byte type=0x0000 ACK with wrong ack_seq still raises.

    Confirms that broadcast filtering does NOT suppress legitimate mismatch errors:
    if the radio sends a real ACK for the wrong sequence number, RuntimeError fires.
    """
    dummy_file = tmp_path / "test.hcpa"
    dummy_file.write_bytes(b"\x00" * 16)

    # Valid 12-byte type=0x0000 ACK: header(8) + ack_type=0x0010(2) + ack_seq=99(2)
    # Layout: msg_type(2) paylen(2) channel(4) ack_type(2) ack_seq(2) = 12 bytes total
    wrong_seq_ack = (
        bytes.fromhex("00000400")          # msg_type=0x0000, paylen=4
        + bytes.fromhex("00020300")        # channel (CHUNK_ACK_CHANNEL)
        + struct.pack("<H", protocol.MSG_DATA_CHUNK)   # ack_type=0x0010
        + struct.pack("<H", 99)            # ack_seq=99 (wrong — expect 1)
    )

    mock_radio._read_queue.clear()
    mock_radio._read_queue.extend([
        _DUMMY_RESPONSE,   # auth response
        _DUMMY_RESPONSE,   # status response
        _DUMMY_RESPONSE,   # upload_cmd role response
        wrong_seq_ack,     # genuine ACK format but wrong seq
    ])

    radio = SPRRadio()
    radio.dev = mock_radio

    with pytest.raises(RuntimeError) as exc:
        radio.send_file(str(dummy_file))
    assert "ACK mismatch" in str(exc.value)


def test_send_file_happy_path(mock_radio, tmp_path):
    """
    F3-m (offline): Full send_file() happy path with mock radio.

    Seeds the read queue with:
      - auth response
      - status response
      - upload_cmd role response
      - one plain 12-byte ACK per data chunk (no drain sentinels — per-chunk
        drain was reverted after H-FIX-A caused regression at chunk 34 on live hw)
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
        _plain_ack(2),            # ACK for chunk 2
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


def test_broadcast_then_timeout_treated_as_implicit_ack(mock_radio, tmp_path):
    """
    F3-o: Broadcast followed by timeout is treated as implicit ACK — upload continues.

    Simulates the live chunk-51 scenario: one NMEA broadcast arrives instead of
    the chunk ACK, then EP 0x84 goes silent (None sentinel → USBTimeoutError).
    send_file() must NOT raise; the next chunk write must happen (upload continues).

    This validates H-IMPLICIT-ACK: the radio received the chunk correctly but its
    GPS-timer broadcast preempted the ACK emission.
    """
    # Two chunks: chunk 1 gets broadcast+timeout (implicit ACK), chunk 2 gets real ACK.
    file_data = b"\xAB" * (protocol.CHUNK_DATA_SIZE * 2)
    dummy_file = tmp_path / "implicit.hcpa"
    dummy_file.write_bytes(file_data)

    def _plain_ack(seq: int) -> bytes:
        return (
            bytes.fromhex("00000400000203")
            + bytes([0x00])
            + struct.pack("<H", protocol.MSG_DATA_CHUNK)
            + struct.pack("<H", seq)
        )

    mock_radio._read_queue.clear()
    mock_radio._read_queue.extend([
        _DUMMY_RESPONSE,          # auth response
        _DUMMY_RESPONSE,          # status response
        _DUMMY_RESPONSE,          # upload_cmd role response
        FRAME_NMEA_BROADCAST,     # chunk 1: broadcast arrives instead of ACK
        None,                     # chunk 1: timeout → implicit ACK
        _plain_ack(2),            # chunk 2: genuine ACK
        FRAME_1136_SUCCEEDED,     # post-EOF Succeeded
        FRAME_1145_FINAL,         # terminal ack
    ])

    radio = SPRRadio()
    radio.dev = mock_radio

    # Must not raise — implicit ACK accepted for chunk 1, real ACK for chunk 2
    result = radio.send_file(str(dummy_file))
    assert result is None


def test_three_consecutive_broadcasts_raises(mock_radio, tmp_path):
    """
    F3-p: Three consecutive non-ACK broadcasts (safety cap) raises RuntimeError.

    Guards against H-ALT-2: if the radio keeps sending broadcasts without ever
    emitting a chunk ACK (e.g. it expects the host to acknowledge each broadcast
    first), we must fail loudly rather than looping forever.  The cap is 3.
    """
    dummy_file = tmp_path / "cap.hcpa"
    dummy_file.write_bytes(b"\x00" * 16)

    broadcast_2 = bytes.fromhex("4200180000021500") + b"\xde\xad\xbe\xef" * 6  # type=0x0042
    broadcast_3 = bytes.fromhex("5500200000021500") + b"\xca\xfe\xba\xbe" * 8  # type=0x0055

    mock_radio._read_queue.clear()
    mock_radio._read_queue.extend([
        _DUMMY_RESPONSE,          # auth response
        _DUMMY_RESPONSE,          # status response
        _DUMMY_RESPONSE,          # upload_cmd role response
        FRAME_NMEA_BROADCAST,     # broadcast 1
        broadcast_2,              # broadcast 2
        broadcast_3,              # broadcast 3 → hits cap → RuntimeError
    ])

    radio = SPRRadio()
    radio.dev = mock_radio

    with pytest.raises(RuntimeError) as exc:
        radio.send_file(str(dummy_file))
    assert "consecutive non-ACK frames" in str(exc.value)


def test_broadcast_then_real_ack_still_works(mock_radio, tmp_path):
    """
    F3-q: Broadcast followed by a genuine ACK completes normally (prior fix preserved).

    Regression guard for commit 2ee574c: the broadcast filter must still work when
    the radio DOES send a real ACK after the broadcast.  The implicit-ACK path must
    not activate when a genuine ACK arrives.
    """
    dummy_file = tmp_path / "bc_then_ack.hcpa"
    dummy_file.write_bytes(b"\x00" * 16)

    mock_radio._read_queue.clear()
    mock_radio._read_queue.extend([
        _DUMMY_RESPONSE,          # auth response
        _DUMMY_RESPONSE,          # status response
        _DUMMY_RESPONSE,          # upload_cmd role response
        FRAME_NMEA_BROADCAST,     # broadcast — must be skipped
        FRAME_1095_PLAIN_ACK,     # genuine ACK — must be accepted (no implicit path)
        FRAME_1136_SUCCEEDED,
        FRAME_1145_FINAL,
    ])

    radio = SPRRadio()
    radio.dev = mock_radio

    result = radio.send_file(str(dummy_file))
    assert result is None


def test_segment_boundary_triggers_ctrl_response_and_rewinds(mock_radio, tmp_path):
    """
    F3-r: End-of-segment marker at chunk boundary triggers CTRL_RESPONSE and
    causes the triggering chunk to be resent as seq=1 of the new segment.

    This is the layer-3 fix for chunk-65-ack-mismatch (2026-05-30).

    Scenario: file is exactly 2 chunks.  Chunk 1's ACK slot returns
    FRAME_END_OF_SEGMENT (137 bytes, msg_type=0x0003, channel=00020300 —
    the upload ACK channel) instead of a plain ACK.  The driver must:
      1. Classify as segment_marker (channel == CHUNK_ACK_CHANNEL).
      2. Send CTRL_RESPONSE (Succeeded XML, 0x0001) to reopen the data gate.
      3. Rewind the file; resend chunk 1 data as seq=1 of segment 2.
      4. Accept the plain ACK for seq=1.
      5. Send chunk 2 as seq=2, accept its ACK.
      6. Complete EOF handshake.
    """
    file_data = b"\xCD" * (protocol.CHUNK_DATA_SIZE * 2)
    dummy_file = tmp_path / "seg_boundary.hcpa"
    dummy_file.write_bytes(file_data)

    def _plain_ack(seq: int) -> bytes:
        return (
            bytes.fromhex("00000400000203")
            + bytes([0x00])
            + struct.pack("<H", protocol.MSG_DATA_CHUNK)
            + struct.pack("<H", seq)
        )

    mock_radio._read_queue.clear()
    mock_radio._read_queue.extend([
        _DUMMY_RESPONSE,          # auth response
        _DUMMY_RESPONSE,          # status response
        _DUMMY_RESPONSE,          # upload_cmd role response
        FRAME_END_OF_SEGMENT,     # chunk 1: segment marker — triggers rewind
        _plain_ack(1),            # chunk 1 resent as seq=1 — genuine ACK
        _plain_ack(2),            # chunk 2: seq=2 — genuine ACK
        FRAME_1136_SUCCEEDED,     # post-EOF Succeeded
        FRAME_1145_FINAL,         # terminal ack
    ])

    radio = SPRRadio()
    radio.dev = mock_radio

    result = radio.send_file(str(dummy_file))
    assert result is None

    # Verify write call sequence on EP 0x04:
    #   [0] auth, [1] status, [2] upload_cmd, [3] ctrl_pre, [4] ctrl_response (initial)
    #   [5] chunk 1 first write, [6] ctrl_response (segment gate), [7] chunk 1 resend (seq=1)
    #   [8] chunk 2, [9] eof, [10] eof_ack
    write_calls = mock_radio.write.call_args_list
    assert len(write_calls) == 11, (
        f"Expected 11 EP 0x04 writes, got {len(write_calls)}"
    )
    ctrl_resp_write = write_calls[6][0][1]
    ctrl_resp_mt = int.from_bytes(ctrl_resp_write[0:2], "little")
    assert ctrl_resp_mt == 0x0001, (
        f"Expected CTRL_RESPONSE (0x0001) at write[6], got 0x{ctrl_resp_mt:04x}"
    )
    chunk_resent = write_calls[7][0][1]
    chunk_resent_seq = struct.unpack_from("<H", chunk_resent, 8)[0]
    assert chunk_resent_seq == 1, (
        f"Resent chunk must have seq=1, got {chunk_resent_seq}"
    )
    # Same file data in both writes (offset 10 skips 8-byte header + 2-byte seq)
    assert chunk_resent[10:] == write_calls[5][0][1][10:], (
        "Resent chunk must carry the same file data as the original chunk 1 write"
    )


def test_segment_marker_not_confused_with_gps_broadcast(mock_radio, tmp_path):
    """
    F3-s: FRAME_END_OF_SEGMENT (channel=00020300) is classified as segment_marker,
    NOT as a GPS broadcast.  The channel is the discriminator:
      - ACK channel 00020300 -> segment marker
      - NMEA channel 00020e00 -> GPS broadcast (implicit-ACK path)
    """
    dummy_file = tmp_path / "marker_vs_broadcast.hcpa"
    dummy_file.write_bytes(b"\x00" * 16)

    def _plain_ack(seq: int) -> bytes:
        return (
            bytes.fromhex("00000400000203")
            + bytes([0x00])
            + struct.pack("<H", protocol.MSG_DATA_CHUNK)
            + struct.pack("<H", seq)
        )

    mock_radio._read_queue.clear()
    mock_radio._read_queue.extend([
        _DUMMY_RESPONSE,
        _DUMMY_RESPONSE,
        _DUMMY_RESPONSE,
        FRAME_END_OF_SEGMENT,     # must trigger segment_marker path, NOT broadcast counter
        _plain_ack(1),            # resent chunk as seq=1
        FRAME_1136_SUCCEEDED,
        FRAME_1145_FINAL,
    ])

    radio = SPRRadio()
    radio.dev = mock_radio

    # If misclassified as broadcast, cap at 3 -> RuntimeError "consecutive non-ACK frames".
    # Completing without error proves it was classified as segment_marker.
    result = radio.send_file(str(dummy_file))
    assert result is None


def test_gps_broadcast_path_preserved_after_segment_fix(mock_radio, tmp_path):
    """
    F3-t: GPS broadcast (channel=00020e00) still uses implicit-ACK path after
    the segment-boundary fix.  Regression guard for the layer-2 fix.
    """
    dummy_file = tmp_path / "broadcast_regression.hcpa"
    dummy_file.write_bytes(b"\x00" * 16)

    mock_radio._read_queue.clear()
    mock_radio._read_queue.extend([
        _DUMMY_RESPONSE,
        _DUMMY_RESPONSE,
        _DUMMY_RESPONSE,
        FRAME_NMEA_BROADCAST,     # GPS broadcast, channel=00020e00 -- must be skipped
        None,                     # timeout -> implicit ACK
        FRAME_1136_SUCCEEDED,
        FRAME_1145_FINAL,
    ])

    radio = SPRRadio()
    radio.dev = mock_radio

    result = radio.send_file(str(dummy_file))
    assert result is None


# ---------------------------------------------------------------------------
# Layer-4 fix tests: compound ACK (12B plain ACK + Succeeded XML appended)
# must NOT be misclassified as an end-of-segment marker.
# Root cause: prior classifier keyed on len > 12 AND channel == CHUNK_ACK_CHANNEL,
# which matched both compound ACKs and segment markers.  Fix: distinguish by
# msg_type prefix — compound ACK = 0x0000, segment marker = 0x0003.
# ---------------------------------------------------------------------------

def test_compound_ack_accepted_as_normal_ack(mock_radio, tmp_path):
    """
    F3-u: Compound ACK with matching seq accepted as normal ACK — no rewind.

    FRAME_COMPOUND_ACK_193 has ack_seq=4.  For a 2-chunk file, chunk 2 expects seq=2.
    This test uses a correctly-sequenced compound ACK built inline.
    """
    from tests.fixtures import _make_compound_ack, _COMPOUND_ACK_XML_173

    file_data = b"\xAB" * (protocol.CHUNK_DATA_SIZE * 2)
    dummy_file = tmp_path / "compound_ack.hcpa"
    dummy_file.write_bytes(file_data)

    def _plain_ack(seq: int) -> bytes:
        return (
            bytes.fromhex("00000400000203")
            + bytes([0x00])
            + struct.pack("<H", protocol.MSG_DATA_CHUNK)
            + struct.pack("<H", seq)
        )

    compound_ack_seq2 = _make_compound_ack(seq=2, xml_payload=_COMPOUND_ACK_XML_173)

    mock_radio._read_queue.clear()
    mock_radio._read_queue.extend([
        _DUMMY_RESPONSE,              # auth response
        _DUMMY_RESPONSE,              # status response
        _DUMMY_RESPONSE,              # upload_cmd role response
        _plain_ack(1),                # chunk 1: plain ACK
        compound_ack_seq2,            # chunk 2: compound ACK, seq=2 — accepted as ACK
        FRAME_1136_SUCCEEDED,         # post-EOF Succeeded
        FRAME_1145_FINAL,             # terminal ack
    ])

    radio = SPRRadio()
    radio.dev = mock_radio

    # Must complete without raising — compound ACK treated as plain ACK, no rewind
    result = radio.send_file(str(dummy_file))
    assert result is None

    # 9 writes: auth status upload_cmd ctrl_pre ctrl_resp chunk1 chunk2 eof eof_ack
    write_calls = mock_radio.write.call_args_list
    assert len(write_calls) == 9, (
        f"Expected 9 writes (no CTRL_RESPONSE reissue), got {len(write_calls)}"
    )


def test_compound_ack_at_last_chunk_proceeds_to_eof(mock_radio, tmp_path):
    """
    F3-v: Compound ACK at the last data chunk of the file leads directly to EOF
    send — no rewind, no CTRL_RESPONSE, upload completes normally.

    This models the exact live failure: chunk 4 of segment 3 (2445 B, end of
    587 KB file) returns a 193-byte compound ACK.  The prior code entered an
    infinite rewind loop; the fix must accept it and fall through to step 7 (EOF).

    Scenario: 2-chunk file (small proxy for the end-of-file case).
    chunk 1 → plain ACK.  chunk 2 → compound ACK (last chunk).
    Then EOF → FRAME_1136_SUCCEEDED → terminal ack.
    """
    from tests.fixtures import _make_compound_ack, _COMPOUND_ACK_XML_173

    file_data = b"\xCD" * (protocol.CHUNK_DATA_SIZE + 512)  # 1 full chunk + partial
    dummy_file = tmp_path / "last_chunk_compound.hcpa"
    dummy_file.write_bytes(file_data)

    def _plain_ack(seq: int) -> bytes:
        return (
            bytes.fromhex("00000400000203")
            + bytes([0x00])
            + struct.pack("<H", protocol.MSG_DATA_CHUNK)
            + struct.pack("<H", seq)
        )

    compound_last = _make_compound_ack(seq=2, xml_payload=_COMPOUND_ACK_XML_173)

    mock_radio._read_queue.clear()
    mock_radio._read_queue.extend([
        _DUMMY_RESPONSE,          # auth response
        _DUMMY_RESPONSE,          # status response
        _DUMMY_RESPONSE,          # upload_cmd role response
        _plain_ack(1),            # chunk 1: plain ACK
        compound_last,            # chunk 2 (last): compound ACK — must proceed to EOF
        FRAME_1136_SUCCEEDED,     # post-EOF Succeeded (step 7)
        FRAME_1145_FINAL,         # terminal ack (step 8)
    ])

    radio = SPRRadio()
    radio.dev = mock_radio

    # Must complete — no RuntimeError, no infinite loop
    result = radio.send_file(str(dummy_file))
    assert result is None

    # Verify EOF write was reached (write[7] = eof frame 0x0027)
    write_calls = mock_radio.write.call_args_list
    assert len(write_calls) == 9, (
        f"Expected 9 writes (no rewind loop), got {len(write_calls)}"
    )
    eof_write = write_calls[7][0][1]
    eof_mt = int.from_bytes(eof_write[0:2], "little")
    assert eof_mt == protocol.MSG_EOF, (
        f"write[7] should be EOF (0x{protocol.MSG_EOF:04x}), got 0x{eof_mt:04x}"
    )


def test_compound_ack_mid_segment_does_not_restart(mock_radio, tmp_path):
    """
    F3-w: Compound ACK arriving mid-segment (not at a 64-chunk boundary) does
    NOT trigger a seq=1 restart.

    Models the live observation: chunk 13 of segment 2 returned a 123-byte compound
    ACK (msg_type=0x0000, len=123, channel=00020300).  The radio apparently
    asynchronously attaches a Succeeded notification to whichever ACK it happens to
    send next — this is not deterministically tied to segment boundaries.

    Scenario: 20-chunk file; chunk 13 returns FRAME_COMPOUND_ACK_123 (ack_seq=13);
    all other chunks return plain ACKs.  No rewind must occur.
    """
    from tests.fixtures import _make_compound_ack, _COMPOUND_ACK_XML_103

    n_chunks = 20
    file_data = b"\xBB" * (protocol.CHUNK_DATA_SIZE * n_chunks)
    dummy_file = tmp_path / "mid_segment_compound.hcpa"
    dummy_file.write_bytes(file_data)

    def _plain_ack(seq: int) -> bytes:
        return (
            bytes.fromhex("00000400000203")
            + bytes([0x00])
            + struct.pack("<H", protocol.MSG_DATA_CHUNK)
            + struct.pack("<H", seq)
        )

    compound_13 = _make_compound_ack(seq=13, xml_payload=_COMPOUND_ACK_XML_103)

    acks = []
    for i in range(1, n_chunks + 1):
        acks.append(compound_13 if i == 13 else _plain_ack(i))

    mock_radio._read_queue.clear()
    mock_radio._read_queue.extend([
        _DUMMY_RESPONSE,    # auth response
        _DUMMY_RESPONSE,    # status response
        _DUMMY_RESPONSE,    # upload_cmd role response
        *acks,              # 20 ACKs — chunk 13 is compound, rest are plain
        FRAME_1136_SUCCEEDED,
        FRAME_1145_FINAL,
    ])

    radio = SPRRadio()
    radio.dev = mock_radio

    result = radio.send_file(str(dummy_file))
    assert result is None

    # 5 setup writes + 20 chunk writes + eof + eof_ack = 27
    write_calls = mock_radio.write.call_args_list
    assert len(write_calls) == 27, (
        f"Expected 27 writes (20 chunks, no restart), got {len(write_calls)}"
    )


# ---------------------------------------------------------------------------
# Phase 3 — F4-e..F4-m (SPRRadio.verify() unit tests, mock-driven)
#
# These tests are RED until Wave 1 (plan 03-02) implements SPRRadio.verify().
# They define the contract: name, signature, raise modes, no device re-open.
# ---------------------------------------------------------------------------

import pytest as _pytest
from tests.fixtures import (
    FRAME_SUS_155_STATUS_RADIO,
    FRAME_SYNTH_FAILED_STATUS,
    FRAME_NMEA_BROADCAST,
)


def _make_radio_with_dev(mock_radio):
    """Helper — build an SPRRadio whose .dev is the conftest mock (no real connect)."""
    radio = SPRRadio(timeout_ms=3000)
    radio.dev = mock_radio
    return radio


def test_verify_happy_path(mock_radio):
    """F4-e — status response matches initial info; drain times out cleanly → no raise."""
    radio = _make_radio_with_dev(mock_radio)
    # Seed: status response then drain timeout (None sentinel → USBTimeoutError).
    mock_radio._read_queue.clear()
    mock_radio._read_queue.extend([FRAME_SUS_155_STATUS_RADIO, None])
    initial = {
        "serial_num": "046932",
        "control_software_version": "SPR_RELEASE_B_7_06_00",
    }
    radio.verify(initial)  # MUST NOT raise


def test_verify_serial_mismatch(mock_radio):
    """F4-f — post serial differs → VerificationError(serial_mismatch)."""
    radio = _make_radio_with_dev(mock_radio)
    # Synthesize a status response with serial 146932 instead of 046932.
    mismatched = FRAME_SUS_155_STATUS_RADIO.replace(b"046932", b"146932", 1)
    mock_radio._read_queue.clear()
    mock_radio._read_queue.extend([mismatched, None])
    initial = {"serial_num": "046932", "control_software_version": ""}
    with _pytest.raises(protocol.VerificationError) as exc_info:
        radio.verify(initial)
    assert exc_info.value.mode == protocol.VERIFY_FAILURE_SERIAL_MISMATCH


def test_verify_leading_zero_mismatch(mock_radio):
    """F4-g — Pitfall 2: leading-zero string compare ("046932" vs "46932") must fail.

    int("046932") == int("46932") in Python — an int compare would silently MASK
    this mismatch. verify MUST use string compare per Phase 1 D-10.
    """
    radio = _make_radio_with_dev(mock_radio)
    # Replace the literal byte sequence for the serial in the XML payload.
    # The fixture contains "<serial_num>046932</serial_num>". Patch to "46932 ".
    # Same-length substitution preserves the inner header's paylen field.
    no_lz = FRAME_SUS_155_STATUS_RADIO.replace(b"<serial_num>046932</serial_num>",
                                               b"<serial_num>46932</serial_num> ", 1)
    mock_radio._read_queue.clear()
    mock_radio._read_queue.extend([no_lz, None])
    initial = {"serial_num": "046932", "control_software_version": ""}
    with _pytest.raises(protocol.VerificationError) as exc_info:
        radio.verify(initial)
    assert exc_info.value.mode == protocol.VERIFY_FAILURE_SERIAL_MISMATCH


def test_verify_status_timeout(mock_radio):
    """F4-h — status read times out → VerificationError(status_timeout)."""
    radio = _make_radio_with_dev(mock_radio)
    mock_radio._read_queue.clear()
    mock_radio._read_queue.append(None)  # immediate timeout
    initial = {"serial_num": "046932", "control_software_version": ""}
    with _pytest.raises(protocol.VerificationError) as exc_info:
        radio.verify(initial)
    assert exc_info.value.mode == protocol.VERIFY_FAILURE_STATUS_TIMEOUT


def test_verify_malformed_xml(mock_radio):
    """F4-i — status response unparseable → VerificationError(malformed_xml)."""
    radio = _make_radio_with_dev(mock_radio)
    # Garbage bytes that contain no <?xml document
    mock_radio._read_queue.clear()
    mock_radio._read_queue.extend([b"\x00" * 64, None])
    initial = {"serial_num": "046932", "control_software_version": ""}
    with _pytest.raises(protocol.VerificationError) as exc_info:
        radio.verify(initial)
    assert exc_info.value.mode == protocol.VERIFY_FAILURE_MALFORMED_XML


def test_verify_anomalous_drain(mock_radio):
    """F4-j — drain sees Failed XML (code != 0) → VerificationError(anomalous_response)."""
    radio = _make_radio_with_dev(mock_radio)
    mock_radio._read_queue.clear()
    # Happy status, then Failed XML during drain.
    mock_radio._read_queue.extend([FRAME_SUS_155_STATUS_RADIO, FRAME_SYNTH_FAILED_STATUS, None])
    initial = {"serial_num": "046932", "control_software_version": "SPR_RELEASE_B_7_06_00"}
    with _pytest.raises(protocol.VerificationError) as exc_info:
        radio.verify(initial)
    assert exc_info.value.mode == protocol.VERIFY_FAILURE_ANOMALOUS_RESPONSE


def test_verify_drain_skips_gps_broadcast(mock_radio):
    """F4-k — drain sees GPS broadcast (channel 00 02 0e 00) then timeout → no raise (Pitfall 3)."""
    radio = _make_radio_with_dev(mock_radio)
    mock_radio._read_queue.clear()
    # Happy status, then NMEA broadcast (must be skipped), then drain timeout.
    mock_radio._read_queue.extend([FRAME_SUS_155_STATUS_RADIO, FRAME_NMEA_BROADCAST, None])
    initial = {"serial_num": "046932", "control_software_version": "SPR_RELEASE_B_7_06_00"}
    radio.verify(initial)  # MUST NOT raise


def test_verify_without_connect_raises():
    """F4-l — Pitfall 5: verify() before connect() → RuntimeError, NOT AttributeError."""
    radio = SPRRadio(timeout_ms=3000)
    assert radio.dev is None
    with _pytest.raises(RuntimeError) as exc_info:
        radio.verify({"serial_num": "046932", "control_software_version": ""})
    assert "no open device" in str(exc_info.value).lower() or \
           "connect" in str(exc_info.value).lower()


def test_verify_reuses_open_device(mock_radio, monkeypatch):
    """F4-m — D-07: verify() must NOT call find_radio / setup_device / cdc_handshake."""
    radio = _make_radio_with_dev(mock_radio)
    mock_radio._read_queue.clear()
    mock_radio._read_queue.extend([FRAME_SUS_155_STATUS_RADIO, None])

    called = {"find_radio": 0, "setup_device": 0, "cdc_handshake": 0, "read_device_info": 0}

    def _track(name):
        def _fake(*args, **kwargs):
            called[name] += 1
            raise AssertionError(f"verify() must not call {name}() — D-07")
        return _fake

    monkeypatch.setattr(radio, "find_radio", _track("find_radio"))
    monkeypatch.setattr(radio, "setup_device", _track("setup_device"))
    monkeypatch.setattr(radio, "cdc_handshake", _track("cdc_handshake"))
    monkeypatch.setattr(radio, "read_device_info", _track("read_device_info"))

    initial = {"serial_num": "046932", "control_software_version": "SPR_RELEASE_B_7_06_00"}
    radio.verify(initial)
    assert called == {"find_radio": 0, "setup_device": 0, "cdc_handshake": 0, "read_device_info": 0}


# ---------------------------------------------------------------------------
# USB Disconnection Detection (errno 19) — Task 1 tests
# ---------------------------------------------------------------------------

def test_send_file_disconnection_errno_19_on_write(mock_radio, tmp_path):
    """Task 1: USB disconnection (errno 19) during write raises RuntimeError with 'disconnected'."""
    dummy_file = tmp_path / "test.hcpa"
    dummy_file.write_bytes(b"\x00" * 16)

    # Make write() raise USBError with errno=19
    def write_with_disconnection(endpoint, data, timeout=None):
        error = usb.core.USBError("usb_ep_claim_failed")
        error.errno = 19
        raise error

    mock_radio.write.side_effect = write_with_disconnection

    radio = SPRRadio()
    radio.dev = mock_radio

    with pytest.raises(RuntimeError) as exc:
        radio.send_file(str(dummy_file))
    assert "disconnected" in str(exc.value).lower()
    assert "Reconnect" in str(exc.value)


def test_send_file_disconnection_errno_19_on_read(mock_radio, tmp_path):
    """Task 1: USB disconnection (errno 19) during read raises RuntimeError with 'disconnected'."""
    dummy_file = tmp_path / "test.hcpa"
    dummy_file.write_bytes(b"\x00" * 16)

    # Make read() raise USBError with errno=19 after some successful writes
    read_count = [0]
    def read_with_disconnection(endpoint, size, timeout=None):
        read_count[0] += 1
        if read_count[0] >= 3:  # Fail on 3rd read (after auth and status)
            error = usb.core.USBError("usb_ep_claim_failed")
            error.errno = 19
            raise error
        return mock_radio._read_queue.pop(0) if mock_radio._read_queue else b"\x00" * 16

    mock_radio.read.side_effect = read_with_disconnection

    radio = SPRRadio()
    radio.dev = mock_radio

    with pytest.raises(RuntimeError) as exc:
        radio.send_file(str(dummy_file))
    assert "disconnected" in str(exc.value).lower()


def test_send_file_timeout_errno_110(mock_radio, tmp_path):
    """Task 1: USB timeout (errno 110) during write raises RuntimeError with 'stopped responding'."""
    dummy_file = tmp_path / "test.hcpa"
    dummy_file.write_bytes(b"\x00" * 16)

    # Make write() raise USBError with errno=110
    def write_with_timeout(endpoint, data, timeout=None):
        error = usb.core.USBError("timed out")
        error.errno = 110
        raise error

    mock_radio.write.side_effect = write_with_timeout

    radio = SPRRadio()
    radio.dev = mock_radio

    with pytest.raises(RuntimeError) as exc:
        radio.send_file(str(dummy_file))
    assert "stopped responding" in str(exc.value).lower() or "timeout" in str(exc.value).lower()


def test_ep_write_handles_disconnection(mock_radio):
    """Task 1: _ep_write() detects errno 19 and maps to 'disconnected' message."""
    def write_with_disconnect(endpoint, data, timeout=None):
        error = usb.core.USBError("disconnected")
        error.errno = 19
        raise error

    mock_radio.write.side_effect = write_with_disconnect

    radio = SPRRadio()
    radio.dev = mock_radio

    with pytest.raises(RuntimeError) as exc:
        radio._ep_write(b"test", "TEST", 1000)
    assert "disconnected" in str(exc.value).lower()


def test_ep_read_handles_disconnection(mock_radio):
    """Task 1: _ep_read() detects errno 19 and maps to 'disconnected' message."""
    def read_with_disconnect(endpoint, size, timeout=None):
        error = usb.core.USBError("disconnected")
        error.errno = 19
        raise error

    mock_radio.read.side_effect = read_with_disconnect

    radio = SPRRadio()
    radio.dev = mock_radio

    with pytest.raises(RuntimeError) as exc:
        radio._ep_read("TEST", 1000)
    assert "disconnected" in str(exc.value).lower()


# ---------------------------------------------------------------------------
# 08-01 Task 2: platform-conditional libusb backend selection
# ---------------------------------------------------------------------------

def test_backend_selection_linux(monkeypatch):
    """Linux must use pyusb's default backend discovery — no find_library override,
    so the broken `libusb` PyPI armv6l binary path is never touched (Pitfall 1)."""
    captured = {}

    def fake_get_backend(find_library=None):
        captured["find_library"] = find_library
        return "fake-linux-backend"

    monkeypatch.setattr(usb.backend.libusb1, "get_backend", fake_get_backend)
    from spr_tool.usb_driver import _select_libusb_backend

    backend = _select_libusb_backend(system="Linux")

    assert backend == "fake-linux-backend"
    assert captured["find_library"] is None


def test_backend_selection_windows(monkeypatch):
    """Windows must keep using the libusb wheel's bundled DLL path (unchanged)."""
    captured = {}

    def fake_get_backend(find_library=None):
        captured["find_library"] = find_library
        return "fake-windows-backend"

    monkeypatch.setattr(usb.backend.libusb1, "get_backend", fake_get_backend)

    fake_libusb_module = unittest.mock.MagicMock()
    fake_libusb_module.dll._name = "libusb-1.0.dll"
    monkeypatch.setitem(sys.modules, "libusb", fake_libusb_module)

    from spr_tool.usb_driver import _select_libusb_backend

    backend = _select_libusb_backend(system="Windows")

    assert backend == "fake-windows-backend"
    assert captured["find_library"] is not None
    assert captured["find_library"](None) == "libusb-1.0.dll"
