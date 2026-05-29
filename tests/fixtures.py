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
