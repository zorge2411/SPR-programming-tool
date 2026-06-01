"""Byte-exact upload-frame fixtures from spr_prog_capture.json (frames 1085-1145).
All bytes are direct capture observations. See 02-RESEARCH.md 'Exact Frame Bytes'.
"""

# Frame 1085 UPLOAD_CMD (msg 0x0016, channel 03 00 00 02, paylen 75)
FRAME_1085_HEADER = bytes.fromhex("16004b0003000002")
UPLOAD_CMD_XML = b'<?xml version="1.0" encoding="utf-8" ?><upload><file type="role"/></upload>'
# full frame = header + UPLOAD_CMD_XML, total 83 bytes (8 + 75)

# Frame 1089 CTRL_PRE (msg 0x0000, channel 03 00 00 02, payload 15 00 01 00) — 12 bytes total
FRAME_1089 = bytes.fromhex("000004000300000215000100")

# Frame 1091 CTRL_RESPONSE (msg 0x0001, channel 03 00 00 02, paylen 96) — host sends Succeeded XML
FRAME_1091_HEADER = bytes.fromhex("0100600003000002")
SUCCEEDED_XML = b'<?xml version="1.0" encoding="UTF-8"?><response><result code="0" string="Succeeded"/></response>'
# full frame = FRAME_1091_HEADER + SUCCEEDED_XML, total 104 bytes (8 + 96)

# Frame 1093 first DATA_CHUNK header (msg 0x0010, channel 03 00 00 02, paylen 4088 = 0x0FF8), seq=1 follows
FRAME_1093_HEADER = bytes.fromhex("1000f80f03000002")  # then 01 00 (seq) then 4086 data bytes

# Frame 1095 plain chunk ACK (12 bytes): ack_type 0x0010 mirrors chunk, ack_seq 0x0001 mirrors seq
FRAME_1095_PLAIN_ACK = bytes.fromhex("000004000002030010000100")

# A compound (last-chunk-in-segment) ACK: >12 bytes = plain 12-byte ack + appended Succeeded XML.
# Construct from the plain ack header + a Succeeded XML body so len(raw) > 12.
FRAME_COMPOUND_ACK = FRAME_1095_PLAIN_ACK + b'\x01\x00\x60\x00\x00\x02\x03\x00' + SUCCEEDED_XML

# Frame 1131 EOF (msg 0x0027, channel 03 00 00 02, paylen 0) — 8 bytes
FRAME_1131_EOF = bytes.fromhex("2700000003000002")

# Frame 1143 EOF-ACK (msg 0x0026, channel 02 00 00 02 !!, paylen 0) — 8 bytes
FRAME_1143_EOF_ACK = bytes.fromhex("2600000002000002")

# Frame 1145 terminal 8-byte response (all zeros except routing)
FRAME_1145_FINAL = bytes.fromhex("0000000000020200")

# Post-EOF Succeeded response (frame 1136) — radio confirms file received; gate for sending EOF-ACK
FRAME_1136_SUCCEEDED = bytes.fromhex("0000000000020300") + bytes.fromhex("0100600000020300") + SUCCEEDED_XML

# ---------------------------------------------------------------------------
# End-of-segment marker — observed live at chunk 65 boundary (2026-05-30).
#
# After exactly 64 chunks of 0x0010 data, the radio's response to the 65th chunk
# write is this 137-byte compound notification on the UPLOAD ACK channel (00020300):
#
#   Frame A (8 bytes):  msg_type=0x0003  paylen=0   channel=00020300
#   Frame B (8 bytes):  msg_type=0x0001  paylen=121 channel=00020300
#   Payload (121 bytes): Succeeded XML variant
#
# Key distinguisher from GPS broadcasts: channel=00020300 (same as plain chunk ACKs),
# NOT 00020e00 (NMEA broadcast channel).
#
# NOTE: 0x0003 frames are ABSENT from spr_prog_capture.json — the capture's 23 KB file
# never crossed the 64-chunk segment boundary.  These bytes are from the live trace only.
#
# The Succeeded XML payload in this marker is 121 bytes (radio's variant is slightly
# longer than our 96-byte SUCCEEDED_XML constant, but contains the same semantic content).
# We reconstruct it here by padding to match the observed paylen=0x79=121.
_SEGMENT_MARKER_SUCCEEDED_XML = (
    b'<?xml version="1.0" encoding="UTF-8"?>'
    b'<response><result code="0" string="Succeeded"/></response>'
    + b' ' * (121 - len(
        b'<?xml version="1.0" encoding="UTF-8"?>'
        b'<response><result code="0" string="Succeeded"/></response>'
    ))
)
assert len(_SEGMENT_MARKER_SUCCEEDED_XML) == 121, (
    f"Segment marker XML must be 121 bytes, got {len(_SEGMENT_MARKER_SUCCEEDED_XML)}"
)

FRAME_END_OF_SEGMENT = (
    bytes.fromhex("0300000000020300")    # Frame A: msg_type=0x0003 paylen=0 channel=00020300
    + bytes.fromhex("010079000002 0300".replace(" ", ""))  # Frame B header: 0x0001 paylen=121
    + _SEGMENT_MARKER_SUCCEEDED_XML      # 121-byte Succeeded XML
)
assert len(FRAME_END_OF_SEGMENT) == 137, (
    f"FRAME_END_OF_SEGMENT must be 137 bytes, got {len(FRAME_END_OF_SEGMENT)}"
)

# Async NMEA position broadcast captured live at chunk 10 (--debug trace, 2026-05-30).
# This is the root-cause frame for the chunk-N ACK mismatch bug:
#   msg_type  = 0x0031  (bytes [0:2] LE)  — NOT a chunk ACK (0x0000)
#   paylen    = 0x0067  (bytes [2:4] LE)  = 103 bytes
#   channel   = 00 02 0e 00               — different from upload ACK channel 00 02 03 00
#   payload   starts with 67 0b 02 00 07  then ASCII "BRMC,15315.000,A,5556.9544,N,00839.7044,E,..."
# The send_file loop used to misparse bytes [8:10] = 67 0b as ack_type=0x0b67 and
# bytes [10:12] = 02 00 as ack_seq=2, raising "ACK mismatch" instead of skipping the frame.
# Build a 103-byte payload:
#   5 bytes preamble + 61 bytes NMEA ASCII + 2 bytes checksum chars + 2 bytes CRLF = 70 bytes
#   + 33 bytes zero-padding = 103 bytes total
_NMEA_CORE = (
    bytes.fromhex("670b020007")                                            # 5 B preamble
    + b"BRMC,15315.000,A,5556.9544,N,00839.7044,E,0.0,0.0,290510,,,A*"   # 61 B NMEA
    + bytes.fromhex("3736")                                                # 2 B checksum "76"
    + bytes.fromhex("0d0a")                                                # 2 B CRLF
)  # 70 bytes
_NMEA_PAYLOAD = _NMEA_CORE + bytes(103 - len(_NMEA_CORE))  # pad to exactly 103 bytes

FRAME_NMEA_BROADCAST = (
    bytes.fromhex("31006700")      # msg_type=0x0031 LE, paylen=0x0067 LE (103)
    + bytes.fromhex("00020e00")    # channel bytes [4:8]
    + _NMEA_PAYLOAD                # exactly 103 payload bytes
)
# Sanity: total length must be 8 (header) + 103 (payload) = 111 bytes
assert len(FRAME_NMEA_BROADCAST) == 111, f"FRAME_NMEA_BROADCAST length={len(FRAME_NMEA_BROADCAST)}, expected 111"

# ---------------------------------------------------------------------------
# Compound ACK frames — observed live at multiple points during the 587 KB upload
# (chunk-65-ack-mismatch regression fix, 2026-05-30).
#
# A compound ACK is a SINGLE bulk transfer that begins with a valid 12-byte plain
# chunk ACK (msg_type=0x0000, paylen=4, ack_type=0x0010, ack_seq=N) immediately
# followed by an appended msg_type=0x0001 Succeeded XML frame on the same channel.
#
# This is DISTINCT from FRAME_END_OF_SEGMENT:
#   FRAME_END_OF_SEGMENT  starts with msg_type=0x0003  — NO plain ACK prefix
#   FRAME_COMPOUND_ACK_*  starts with msg_type=0x0000  — INCLUDES a valid ACK prefix
#
# Classification rule (in _classify_ep84_frame):
#   compound ACK:  raw[0:2]=0x0000  AND  raw[2:4]=0x0004 (paylen=4 matches plain ACK)
#                  AND  raw[8:10]=0x0010 (ack_type)  AND  len>12
#   Treatment: extract raw[:12] as the genuine chunk ACK; log+discard the trailing
#   Succeeded; return ("ack", raw[:12]) — do NOT rewind, do NOT send CTRL_RESPONSE.
#
# Two shapes observed live (both on channel CHUNK_ACK_CHANNEL = 00020300):
#
#   193-byte variant (last chunk of file, chunk 4 of segment 3):
#     bytes  0-11:  plain ACK (msg_type=0x0000 paylen=4 channel=00020300 ack_type=0x0010 ack_seq=4)
#     bytes 12-19:  appended header (msg_type=0x0001 paylen=0xAD=173 channel=00020300)
#     bytes 20-192: 173-byte Succeeded XML
#     total: 12 + 8 + 173 = 193 bytes
#
#   123-byte variant (mid-segment, chunk 13 of segment 2):
#     bytes  0-11:  plain ACK (msg_type=0x0000 paylen=4 channel=00020300 ack_type=0x0010 ack_seq=13)
#     bytes 12-19:  appended header (msg_type=0x0001 paylen=0x67=103 channel=00020300)
#     bytes 20-122: 103-byte Succeeded XML
#     total: 12 + 8 + 103 = 123 bytes
# ---------------------------------------------------------------------------

def _make_compound_ack(seq: int, xml_payload: bytes) -> bytes:
    """Build a compound ACK frame for the given seq number and Succeeded XML payload."""
    paylen = len(xml_payload)
    plain_ack = (
        bytes.fromhex("00000400")               # msg_type=0x0000 paylen=4
        + bytes.fromhex("00020300")             # channel=CHUNK_ACK_CHANNEL
        + bytes.fromhex("1000")                 # ack_type=0x0010
        + bytes([seq & 0xFF, (seq >> 8) & 0xFF])  # ack_seq LE
    )
    appended_header = (
        bytes.fromhex("0100")                          # msg_type=0x0001
        + bytes([paylen & 0xFF, (paylen >> 8) & 0xFF]) # paylen LE
        + bytes.fromhex("00020300")                    # channel=CHUNK_ACK_CHANNEL
    )
    return plain_ack + appended_header + xml_payload


# 173-byte Succeeded XML payload — radio's extended variant observed in the 193-byte frame.
# The canonical SUCCEEDED_XML (96 bytes) is padded to 173 bytes to match the observed paylen.
_COMPOUND_ACK_XML_173 = (
    b'<?xml version="1.0" encoding="UTF-8"?>'
    b'<response><result code="0" string="Succeeded"/></response>'
    + b' ' * (173 - len(
        b'<?xml version="1.0" encoding="UTF-8"?>'
        b'<response><result code="0" string="Succeeded"/></response>'
    ))
)
assert len(_COMPOUND_ACK_XML_173) == 173, (
    f"_COMPOUND_ACK_XML_173 must be 173 bytes, got {len(_COMPOUND_ACK_XML_173)}"
)

# 103-byte Succeeded XML payload — mid-segment variant observed in the 123-byte frame.
_COMPOUND_ACK_XML_103 = (
    b'<?xml version="1.0" encoding="UTF-8"?>'
    b'<response><result code="0" string="Succeeded"/></response>'
    + b' ' * (103 - len(
        b'<?xml version="1.0" encoding="UTF-8"?>'
        b'<response><result code="0" string="Succeeded"/></response>'
    ))
)
assert len(_COMPOUND_ACK_XML_103) == 103, (
    f"_COMPOUND_ACK_XML_103 must be 103 bytes, got {len(_COMPOUND_ACK_XML_103)}"
)

# 193-byte compound ACK for seq=4 (last chunk of segment 3, end-of-file scenario).
FRAME_COMPOUND_ACK_193 = _make_compound_ack(seq=4, xml_payload=_COMPOUND_ACK_XML_173)
assert len(FRAME_COMPOUND_ACK_193) == 193, (
    f"FRAME_COMPOUND_ACK_193 must be 193 bytes, got {len(FRAME_COMPOUND_ACK_193)}"
)

# 123-byte compound ACK for seq=13 (mid-segment scenario, chunk 13 of segment 2).
FRAME_COMPOUND_ACK_123 = _make_compound_ack(seq=13, xml_payload=_COMPOUND_ACK_XML_103)
assert len(FRAME_COMPOUND_ACK_123) == 123, (
    f"FRAME_COMPOUND_ACK_123 must be 123 bytes, got {len(FRAME_COMPOUND_ACK_123)}"
)

# ---------------------------------------------------------------------------
# Phase 3 fixtures (verification path — spr_sus_capture.json)
# ---------------------------------------------------------------------------
#
# FRAME_SUS_155_STATUS_RADIO — byte-exact from spr_sus_capture.json frame 155.
# 249 B total. Outer 8 B header (00 00 00 00 00 02 11 00) + inner 8 B header
# (01 00 e9 00 00 02 11 00, msg=0x0001 paylen=0xe9=233 channel=00021100)
# + 233 B of status XML carrying <serial_num>046932</serial_num>,
# <control_software_version>SPR_RELEASE_B_7_06_00</control_software_version>,
# and <ipl_software_version>04.05</ipl_software_version>.
#
# Used by Wave 1 SPRRadio.verify() tests as the happy-path status response.
FRAME_SUS_155_STATUS_RADIO = bytes.fromhex(
    "00000000000211002300e90000021100"  # outer + inner header (16 B)
    "3c3f786d6c2076657273696f6e3d22312e302220656e636f64696e673d22"
    "5554462d38223f3e3c7374617475733e3c7265717565737420747970653d"
    "22726164696f222f3e3c73657269616c5f6e756d3e3034363933323c2f73"
    "657269616c5f6e756d3e3c636f6e74726f6c5f736f6674776172655f7665"
    "7273696f6e3e5350525f52454c454153455f425f375f30365f30303c2f63"
    "6f6e74726f6c5f736f6674776172655f76657273696f6e3e3c69706c5f73"
    "6f6674776172655f76657273696f6e3e30342e30353c2f69706c5f736f66"
    "74776172655f76657273696f6e3e3c2f7374617475733e"
)
assert len(FRAME_SUS_155_STATUS_RADIO) == 249, (
    f"FRAME_SUS_155_STATUS_RADIO must be 249 bytes, got {len(FRAME_SUS_155_STATUS_RADIO)}"
)

# FRAME_SYNTH_FAILED_STATUS — synthesized failure variant of frame 155.
# No Failed XML appears in either capture (RESEARCH Fact 5); the radio's exact
# Failed bytes are unobserved. This synth fixture exercises is_failed_response()
# (code != "0") and the verify-drain anomalous_response branch.
_SYNTH_FAILED_XML = (
    b'<?xml version="1.0" encoding="UTF-8"?>'
    b'<response><result code="2" string="Failed"/></response>'
)
# paylen LE (uint16) for the inner frame body:
_SYNTH_PAYLEN = len(_SYNTH_FAILED_XML)
_SYNTH_PAYLEN_LE = bytes([_SYNTH_PAYLEN & 0xFF, (_SYNTH_PAYLEN >> 8) & 0xFF])
FRAME_SYNTH_FAILED_STATUS = (
    bytes.fromhex("0000000000021100")          # outer 8 B header
    + bytes.fromhex("0100") + _SYNTH_PAYLEN_LE  # inner: msg=0x0001, paylen LE
    + bytes.fromhex("00021100")                # inner channel
    + _SYNTH_FAILED_XML                        # payload
)
assert b'code="2"' in FRAME_SYNTH_FAILED_STATUS
assert b'Failed' in FRAME_SYNTH_FAILED_STATUS
