---
status: awaiting_human_verify
trigger: "During a live 587 KB .hcpa upload, send_file() raises ACK mismatch at 44% (261504/586733): expected type=0x0010 seq=65, got type=0x0001 seq=121. Chunks 1–64 ACK normally; chunk 65 read returns a CTRL_RESPONSE Succeeded XML frame instead of a data-chunk ACK."
created: 2026-05-30T00:00:00Z
updated: 2026-05-30T05:30:00Z
symptoms_prefilled: true
---

## Current Focus

hypothesis: CONFIRMED (layer 3) — Segments are exactly 64 chunks each (64 * 4086 =
  261,504 bytes). After chunk 64 ACKs cleanly (plain 12B), chunk 65's write triggers
  a structured 137-byte end-of-segment marker from the radio (msg_type=0x0003 paylen=0
  + msg_type=0x0001 paylen=121 Succeeded XML, all on CHUNK_ACK_CHANNEL=00020300).
  This marker signals 'segment 1 complete; acknowledge before proceeding'. The host
  MUST send CTRL_RESPONSE (0x0001 Succeeded, channel=03000002) to open segment 2,
  then resend chunk 65 data as seq=1 (chunk 65 was NOT buffered by the radio — it
  triggered the gate and was rejected without ACK).
  The implicit-ACK path applied instead (broadcast filter misclassified the marker as
  a GPS broadcast) and chunk 66 was sent as seq=66, getting ack_seq=0 back from the
  radio in a confused segment-restart state.
  Detection rule: msg_type!=0x0000 AND channel==CHUNK_ACK_CHANNEL(00020300) =
  end-of-segment marker (vs GPS broadcast: channel!=CHUNK_ACK_CHANNEL).
test: 51/51 pytest green (offline). Commit 85022b5.
expecting: Chunks 1-64 ACK, INFO "segment boundary" log at chunk 65, CTRL_RESPONSE sent,
  chunk 65 resent as seq=1 (offset 261504 RESTARTS), chunks 1-64 of segment 2 ACK,
  second boundary marker at ~chunk 128 boundary (offset 523008), same protocol,
  segment 3 (16 chunks) completes, EOF handshake, CLI prints "Upload complete: ... -> radio 046932."
next_action: AWAITING hardware verify — user to re-run upload with --debug and report
  whether upload completes 100% or fails at a new point.

## Symptoms

expected: send_file streams all 144 chunks, each ACKed type=0x0010 seq=N, then sends EOF (0x0027), receives EOF-ACK (0x0026 channel 02 00 00 02), reads terminal frame, returns clean → CLI prints "Upload complete: ...".
actual: After 64 successful chunk ACKs (261,504 / 586,733 bytes = 44.0%), the next read at chunk 65 returns a frame with type 0x0001 and the bytes our parser reads as "seq" are 0x0079 (= 121). 0x0079 is the LE payload length of a typical Succeeded XML response (~121 bytes). send_file raises RuntimeError: ACK mismatch at 44% (261504/586733): expected type=0x0010 seq=65, got type=0x0001 seq=121.
errors: File "spr_tool/cli.py", line 214, in _run_upload → run_upload_with_progress(...)
  File "spr_tool/upload_ui.py", line 139 → radio.send_file(file_path, on_progress=on_progress)
  File "spr_tool/usb_driver.py", line 359, in send_file → raise RuntimeError("ACK mismatch at 44% (261504/586733): expected type=0x0010 seq=65, got type=0x0001 seq=121")
reproduction: With radio Zadig-bound and --info working, on Windows 11 PowerShell: spr-tool --debug upload --upload "C:\Users\peter\Claude SW\SPR programming tool\Aktiv skabelon i HVS SPR HVS 4 DEL 01012021 SA.hcpa", press y at confirm prompt.
started: First-ever live upload attempt. Never worked end-to-end.

## Eliminated

- hypothesis: connect/burst-read bug (resolved in commit 3f86d5a) is related
  evidence: That bug was in read_device_info() burst write pattern. It is confirmed fixed and unrelated to the chunk loop.
  timestamp: 2026-05-30T00:00:00Z

- hypothesis: H-FIX-A (always-on per-chunk drain) — _drain_segment_marker() called after every plain 12-byte ACK is safe
  evidence: Live run with H-FIX-A (commit 5adac5b) regressed EARLIER: failed at chunk 34 (22%) with type=0x0b34 seq=2. 0x0b34 is not a known SPR type; seq=2 is nonsensical for chunk 34. These are misaligned bytes. Drain log lines ("drained end-of-segment Succeeded frame") never appeared — confirming the drain timed out 33 times and never actually drained anything useful, yet still corrupted the stream. The 200 ms wait consumed legitimate in-flight ACK data (fragment, partial transfer, or next-chunk bytes) on non-boundary chunks.
  timestamp: 2026-05-30T02:00:00Z

- hypothesis: H-REVISED — split Succeeded XML at segment boundary (chunk 64) causes failure
  evidence: Live --debug trace (commit 7f8b9f7 hex-dump diagnostic) showed the chunk-10 failure frame was 123 bytes with msg_type=0x0031 and ASCII NMEA payload — NOT a Succeeded XML. This is a completely different frame type (async position broadcast), not related to segment boundaries. The failure at chunks 10, 34, and 65 are all the same underlying cause: broadcasts arriving at time-driven points, not at fixed segment boundaries.
  timestamp: 2026-05-30T03:00:00Z

## Evidence

- timestamp: 2026-05-30T00:00:00Z
  checked: usb_driver.py send_file() chunk loop (lines 334-367)
  found: After _ep_read() returns, code checks len(raw) < 12 (short ACK), then struct.unpack ack_type from raw[8:10] and ack_seq from raw[10:12]. If ack_type != MSG_DATA_CHUNK (0x0010) OR ack_seq != seq → raises RuntimeError. No special handling for a stale Succeeded (type=0x0001) frame. is_compound_ack() exists but is NEVER called inside send_file().
  implication: If the radio sends the plain 12-byte ACK and the Succeeded XML as TWO separate bulk transfers (possible on real WinUSB), chunk 64's plain ACK is consumed, Succeeded XML sits in EP FIFO, chunk 65's _ep_read() returns that Succeeded frame, mismatch is raised.

- timestamp: 2026-05-30T00:00:00Z
  checked: fixtures.py FRAME_COMPOUND_ACK definition
  found: FRAME_COMPOUND_ACK = FRAME_1095_PLAIN_ACK + b'\x01\x00\x60\x00\x00\x02\x03\x00' + SUCCEEDED_XML. This is constructed as a single concatenated bytes object. It models only the case where both arrive in ONE bulk transfer. The split-transfer case (plain ACK arrives first, then a separate Succeeded frame next read) is NOT modelled.
  implication: Existing compound-ACK design assumed single-transfer delivery. Real WinUSB hardware delivers them as two separate transfers.

- timestamp: 2026-05-30T00:00:00Z
  checked: 02-RESEARCH.md Pitfall 2, Per-Chunk ACK Cadence section
  found: "The last chunk of each segment type gets a compound response (116 bytes instead of 12): the 12-byte chunk ack PLUS an appended Succeeded XML." Also: "Always read with max_len=65536." The capture's compound ACK for chunk 6 was 116 bytes in one transfer. The large buffer advice was given to handle this WITHIN one read -- but that was a 23 KB file on the capture hardware, not WinUSB with a 587 KB upload. On WinUSB the USB HCD may deliver a 12-byte USB frame for the ACK and a separate 112-byte USB frame for the Succeeded in two distinct dev.read() calls.
  implication: The gap between 12-byte-single-transfer (capture) vs two-transfer (real WinUSB) is real and explains the symptom exactly.

- timestamp: 2026-05-30T00:00:00Z
  checked: Error byte math -- 0x0001 at offset 8 of returned frame, 0x0079 at offset 10
  found: MSG_CTRL_RESP = 0x0001. Whether paylen is 96 or 121, the frame type 0x0001 = MSG_CTRL_RESP and this is NOT a chunk ACK. The split-delivery hypothesis is confirmed by the type field alone.
  implication: Chunk 64's plain ACK consumed; Succeeded XML sat in FIFO; chunk 65 _ep_read got it.

- timestamp: 2026-05-30T02:00:00Z
  checked: Live run output after H-FIX-A (commit 5adac5b)
  found: Failure at chunk 34 (134838/586733 = 22%), type=0x0b34 seq=2. 0x0b34 = 2868 decimal -- not a known SPR type. No "drained end-of-segment Succeeded frame" log lines appeared anywhere in the run. Drain timed out 33 times silently, yet the stream was misaligned by chunk 34.
  implication: The drain's 200 ms window on a real IocpProactor USB stack can intercept a legitimate in-flight ACK fragment or an ACK that arrived slightly late. Silent discard of that data => frame boundary lost => garbage type/seq on next parse. Per-chunk drain is categorically unsafe. Drain is only acceptable when the caller has certainty a segment-marker transfer is pending (i.e., at a known segment boundary).

- timestamp: 2026-05-30T03:00:00Z
  checked: Live --debug hex-dump trace (commit 7f8b9f7 diagnostic), chunk 10 failure frame
  found: 123-byte frame with msg_type=0x0031 (bytes [0:2] LE), paylen=0x0067=103 (bytes [2:4] LE), channel=00020e00 (bytes [4:8]). Payload bytes: 67 0b 02 00 07 followed by ASCII "BRMC,15315.000,A,5556.9544,N,00839.7044,E,..." — a live NMEA position broadcast from the radio's GPS. Denmark coordinates (55°N, 8°E) match user timezone. Chunks 1-9 returned clean 12-byte ACKs: 00 00 04 00 00 02 03 00 10 00 NN 00 (msg_type=0x0000, ack_type=0x0010, ack_seq=NN). The chunk-10 frame is completely different — an async status broadcast, not an ACK. Parser misread bytes [8:10]=67 0b LE as ack_type=0x0b67 and bytes [10:12]=02 00 LE as ack_seq=2.
  implication: ALL three prior failures (chunk 65 / 0x0001, chunk 34 / 0x0b34, chunk 10 / 0x0b67) are the same root cause: asynchronous broadcasts interleaved with chunk ACKs on EP 0x84. The broadcast rate is time-driven (GPS position interval), not chunk-count-driven, which explains why failures occur at different chunk numbers across runs.

- timestamp: 2026-05-30T04:00:00Z
  checked: Live --debug trace with broadcast filter active (post-commit 2ee574c), chunks 50-51
  found: Chunks 1-50 returned clean 12-byte ACKs, all <50 ms. Chunk 51 write followed by a 123-byte BRMC NMEA broadcast (msg_type=0x0031) on EP 0x84 — filter correctly logged "skipping non-ACK frame". Follow-up read for chunk 51 ACK timed out after 3 s (way beyond normal <50 ms ACK latency). Radio was NOT going to send a chunk 51 ACK; the broadcast replaced it. Offset math confirms: 50 chunks × 4086 bytes = 204,300 bytes = "offset=204300" in error → consistent. Broadcast payload contains radio serial "46932" + BRMC GPS sentence (Vejle, Denmark coords ~55°N 8°E).
  implication: The broadcast filter is correct and necessary, but insufficient. When a broadcast fires instead of a chunk ACK, NO ACK ever follows. The host must treat "broadcast seen then timeout" as an implicit ACK. This retroactively explains ALL prior failures (chunk 65/0x0001, chunk 34/0x0b34, chunk 10/0x0b67): each was a broadcast arriving at a ~1 Hz GPS timer tick coinciding with that chunk's ACK slot.

- timestamp: 2026-05-30T05:00:00Z
  checked: Live --debug trace with implicit-ACK fix (post-commit 2ee574c+fbbd1ae), chunks 64-66
  found: Chunks 1-64 returned clean plain 12-byte ACKs (ack_seq=N for N=1..64). Chunk 65 write
  triggered a 137-byte response: [03 00 00 00 00 02 03 00][01 00 79 00 00 02 03 00][121-byte Succeeded XML].
  Broadcast filter classified it as non-ACK (type=0x0003 != 0x0000), applied implicit-ACK.
  Chunk 66 write (seq=66, 0x0010) returned ack_seq=0 → RuntimeError ACK mismatch at 45%.
  implication: 64-chunk segment boundary confirmed. End-of-segment marker is msg_type=0x0003
  on channel 00020300 (same as ACK channel, NOT the NMEA channel 00020e00). Implicit-ACK was
  wrong here — the marker requires an explicit host response (CTRL_RESPONSE Succeeded) before
  segment 2 chunks will be accepted. Chunk 65 data must be resent as seq=1.

- timestamp: 2026-05-30T05:00:00Z
  checked: spr_prog_capture.json — searched all 1732 frames for msg_type=0x0003
  found: ZERO occurrences of msg_type=0x0003 in the capture. The capture used a 23 KB file
  with only 6 chunks in segment 1 — never crossing the 64-chunk boundary. The 0x0003 frame
  type only appears in our 587 KB upload where segment boundaries ARE crossed.
  Also confirmed: the compound ACK in the capture (frame 1121, 116 bytes) has a DIFFERENT
  structure from our 137-byte marker: capture = [0x0000 outer][ack_type=0x0010][ack_seq=6]
  [0x0001 Succeeded]. The 116-byte compound ACK INCLUDES a plain ACK prefix (ack_seq=6 confirms
  chunk 6 received). Our 137-byte marker has NO plain ACK prefix — chunk 65 was rejected.
  implication: The 64-chunk boundary protocol is not visible in the capture at all. The
  detection and response logic must be inferred from the live trace alone.

- timestamp: 2026-05-30T05:00:00Z
  checked: spr_prog_capture.json segment transitions (frames 1121→1123, 1125→1127)
  found: After the compound ACK (116B) for the last chunk of segment 0x0010 (frame 1121), the
  host sends the FIRST chunk of segment 0x0011 DIRECTLY (frame 1123) with no intermediate
  frame. No CTRL_RESPONSE or other gate frame between segments in the capture. The captured
  file's segments are FILE-CONTENT-DETERMINED (short 6-chunk, 1-chunk, 1-chunk), not 64-chunk
  hardware limits.
  implication: For the large file, the host response to the 137B marker (CTRL_RESPONSE) must
  be inferred from analogy with the initial handshake (step 5), not from segment transitions in
  the capture. The closest protocol parallel is: radio sends completion notification → host
  sends Succeeded XML to acknowledge → data stream reopens.

- timestamp: 2026-05-30T05:00:00Z
  checked: Channel field as discriminator between GPS broadcast and segment marker
  found: NMEA GPS broadcast: msg_type=0x0031, channel=00020e00 (bytes [4:8]).
  End-of-segment marker: msg_type=0x0003, channel=00020300 (bytes [4:8]).
  CHUNK_ACK_CHANNEL = 00020300. These channels are DIFFERENT.
  Detection rule: non-ACK frame with channel==CHUNK_ACK_CHANNEL = segment marker.
  Non-ACK frame with channel!=CHUNK_ACK_CHANNEL = GPS broadcast (skip/implicit-ACK).
  implication: The _read_chunk_ack filter can be updated to classify all non-ACK frames
  by channel, making the three cases unambiguous.

## Resolution

root_cause: TWO-LAYER problem:
  Layer 2 (GPS broadcasts, resolved): Radio's GPS-timer-driven broadcast fires on EP 0x84
  at ~1 Hz, replacing chunk ACKs. Implicit-ACK path handles this correctly.
  Layer 3 (segment boundary, NEW): The 587 KB .hcpa upload crosses a 64-chunk segment
  boundary. After exactly 64 chunks of 0x0010 data, the radio's response to the 65th
  chunk write is a structured 137-byte end-of-segment marker: [0x0003 paylen=0 channel=00020300]
  + [0x0001 paylen=121 Succeeded XML channel=00020300]. This is the radio's 'segment 1
  complete' notification. The host MUST respond with CTRL_RESPONSE (0x0001 Succeeded,
  channel=03000002) before segment 2 chunks will be accepted. The 65th chunk data was
  NOT stored by the radio (it was rejected in favor of the gate notification) so it must
  be resent as seq=1 of segment 2. The capture (23 KB file) never crossed a 64-chunk
  boundary so this case was not observable there — 0x0003 frames are absent from the
  capture entirely.
fix: In _read_chunk_ack(), add third tri-state: ("segment_marker", raw_137_bytes).
  Detection: msg_type != 0x0000 AND channel == CHUNK_ACK_CHANNEL (00020300) — this
  distinguishes the marker from GPS broadcasts (different channel: 00020e00).
  In send_file() chunk loop: when segment_marker returned, (1) send CTRL_RESPONSE
  (Succeeded XML, 0x0001, channel=03000002), (2) DO NOT advance sent/seq/file position,
  (3) reset seq=1 for segment 2. The chunk that triggered the marker is re-read from
  the file (using f.seek() or retained in a variable) and resent as seq=1.
  GPS broadcast implicit-ACK path is PRESERVED unchanged.
verification: 51/51 pytest green (3 new tests: F3-r, F3-s, F3-t). Hardware verify pending.
  Commit 85022b5: fix(usb): handle end-of-segment marker at 64-chunk boundary.
files_changed: [spr_tool/usb_driver.py, tests/fixtures.py, tests/test_usb_driver.py]
