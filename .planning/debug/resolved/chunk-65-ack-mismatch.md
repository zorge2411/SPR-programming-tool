---
status: resolved
trigger: "During a live 587 KB .hcpa upload, send_file() raises ACK mismatch at 44% (261504/586733): expected type=0x0010 seq=65, got type=0x0001 seq=121. Chunks 1–64 ACK normally; chunk 65 read returns a CTRL_RESPONSE Succeeded XML frame instead of a data-chunk ACK."
created: 2026-05-30T00:00:00Z
updated: 2026-05-30T08:00:00Z
resolved: 2026-05-30T08:00:00Z
symptoms_prefilled: true
resolution: "Live verified end-to-end on hardware: full 587 KB upload completed, radio 046932 accepted firmware. RESEARCH Open Question 1 / Pitfall 7 answered: segments are 64 chunks; end-of-segment marker is a structured 0x0003 + 0x0001+Succeeded XML frame on the upload channel; host responds with CTRL_RESPONSE and resends the boundary chunk as seq=1 of the next segment. Compound ACKs (12B plain ACK + appended Succeeded XML in one bulk transfer) must be distinguished from segment markers by msg_type prefix structure, not just length. Async NMEA broadcasts on channel 02 0e 00 00 are skipped via implicit ACK fallback. Fix layers: e1d30db (libusb backend), 3f86d5a (interleaved auth/status), 2ee574c (broadcast filter), fbbd1ae (implicit ACK), 85022b5 (segment-restart), b9249f3 (compound-ACK classifier)."
---

## Current Focus

hypothesis: CONFIRMED (layer 4) — The layer-3 segment-restart fix (0x0003 marker
  detection) introduced a regression: the classifier keyed on `msg_type == 0x0000 AND
  len == 12` for plain ACK, then `channel == CHUNK_ACK_CHANNEL` for anything else.
  This correctly caught the 0x0003 segment marker but also mis-caught compound ACKs
  (msg_type=0x0000, len=193 or 123, channel=CHUNK_ACK_CHANNEL). Compound ACKs are
  single bulk transfers that START with a valid 12-byte plain ACK prefix and have a
  0x0001 Succeeded XML appended — the radio attaches a Succeeded notification to the
  next ACK it sends (observed at the last chunk of the file AND mid-segment at chunk 13
  of seg 2, so they are NOT deterministically tied to boundaries). The fix: classify
  by msg_type PREFIX — compound_ack = 0x0000 prefix, segment_marker = 0x0003 prefix.
  Implemented in _classify_ep84_frame() with precise field checks (msg_type, paylen,
  ack_type fields). Compound ACK → extract raw[:12], log Succeeded at DEBUG, return
  ("ack", raw[:12]). No CTRL_RESPONSE, no rewind, no infinite loop.
test: 54/54 pytest green (51 original + 3 new: F3-u, F3-v, F3-w). Layer-3 tests
  (F3-r, F3-s, F3-t) still pass — 0x0003 segment marker logic preserved.
expecting: Segments 1→2→3 boundaries fire correctly (INFO "segment boundary" at each
  64-chunk crossing). At chunk 4 of segment 3 (last data chunk, 2445 B), compound ACK
  is accepted normally (DEBUG "compound ACK accepted, len=193"). Then EOF (0x0027) is
  sent, EOF-ACK (0x0026) is read, terminal frame read. Stdout: "Upload complete:
  Aktiv skabelon ... (586733 bytes) → radio 046932."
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

- timestamp: 2026-05-30T07:00:00Z
  checked: Live --debug trace with layer-3 segment-restart fix active (commit 85022b5)
  found: Segment 1→2 boundary (chunk 65) fired correctly (INFO "segment boundary",
  CTRL_RESPONSE sent, chunk 65 resent as seq=1). Segment 2→3 also fired correctly.
  But at chunk 4 of segment 3 (2445 B, last chunk, 92% through), the radio sent a
  193-byte response with msg_type=0x0000 prefix (plain ACK) + appended 0x0001 Succeeded
  XML. The layer-3 classifier matched `channel==CHUNK_ACK_CHANNEL AND len!=12` and
  returned "segment_marker" — incorrect. Driver sent CTRL_RESPONSE + rewound to seq=1,
  radio responded with the SAME 193-byte compound ACK again → infinite rewind loop.
  A 123-byte compound ACK was also observed at chunk 13 of segment 2 (mid-segment),
  confirming compound ACKs are NOT deterministically tied to boundary positions.
  implication: The layer-3 classifier was too broad. Two frame shapes share
  CHUNK_ACK_CHANNEL AND len>12: (1) 0x0003-prefix segment marker (NO ACK prefix),
  (2) 0x0000-prefix compound ACK (VALID ACK in first 12 bytes). Must discriminate
  by msg_type at bytes [0:2], not by length alone.

## Resolution

root_cause: THREE-LAYER problem:
  Layer 2 (GPS broadcasts, resolved): Radio's GPS-timer-driven broadcast fires on EP 0x84
  at ~1 Hz, replacing chunk ACKs. Implicit-ACK path handles this correctly.
  Layer 3 (segment boundary, resolved): The 587 KB .hcpa upload crosses a 64-chunk
  segment boundary. After exactly 64 chunks of 0x0010 data, the radio sends a 137-byte
  end-of-segment marker: [0x0003 paylen=0 channel=00020300] + [0x0001 paylen=121 Succeeded
  XML]. Resolved by detecting msg_type=0x0003 + CHUNK_ACK_CHANNEL, sending CTRL_RESPONSE,
  rewinding file, resending as seq=1. Commits 85022b5 (layer-3 fix).
  Layer 4 (compound ACK regression, NEW): The layer-3 classifier was too broad: it
  matched any frame with `msg_type==0x0000 AND len!=12 AND channel==CHUNK_ACK_CHANNEL`
  as a segment_marker. Compound ACKs (msg_type=0x0000 prefix + len>12 + Succeeded XML
  appended) were mis-classified as segment_markers, triggering infinite rewind loops.
  Compound ACKs observed at: (a) chunk 4 of segment 3 (193 B, last chunk of file),
  (b) chunk 13 of segment 2 (123 B, mid-segment asynchronous). The radio attaches
  Succeeded XML to whatever ACK it sends next — not deterministically tied to boundaries.
fix: Replaced the binary classifier with _classify_ep84_frame() which distinguishes by
  msg_type PREFIX at bytes [0:2]:
    0x0000 + len==12   → "ack"
    0x0000 + len>12 + paylen==4 + ack_type==0x0010  → "compound_ack" (extract raw[:12])
    0x0003             → "segment_marker" (rewind + CTRL_RESPONSE)
    BROADCAST_CHANNEL  → "broadcast" (skip + implicit-ACK)
  Added protocol.BROADCAST_CHANNEL = b"\x00\x02\x0e\x00" constant.
  Added FRAME_COMPOUND_ACK_193 and FRAME_COMPOUND_ACK_123 fixtures in tests/fixtures.py.
verification: 54/54 pytest green (51 original + 3 new: F3-u, F3-v, F3-w).
  Layer-3 tests (F3-r, F3-s, F3-t) still pass.
  Hardware verify pending.
files_changed: [spr_tool/usb_driver.py, spr_tool/protocol.py, tests/fixtures.py, tests/test_usb_driver.py, .planning/debug/chunk-65-ack-mismatch.md]
