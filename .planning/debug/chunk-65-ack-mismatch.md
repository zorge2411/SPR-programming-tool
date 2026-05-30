---
status: investigating
trigger: "During a live 587 KB .hcpa upload, send_file() raises ACK mismatch at 44% (261504/586733): expected type=0x0010 seq=65, got type=0x0001 seq=121. Chunks 1–64 ACK normally; chunk 65 read returns a CTRL_RESPONSE Succeeded XML frame instead of a data-chunk ACK."
created: 2026-05-30T00:00:00Z
updated: 2026-05-30T02:00:00Z
symptoms_prefilled: true
---

## Current Focus

hypothesis: H-REVISED — The always-on per-chunk drain (H-FIX-A) consumed legitimate in-flight ACK data on non-boundary chunks. The 200 ms drain window is not safe at every chunk: on a real WinUSB/IocpProactor stack a partial ACK fragment or the leading bytes of the next read can arrive within that window and be silently discarded, misaligning the frame stream. The original chunk-65 failure was a real end-of-segment Succeeded arriving split from the ACK, but that split only occurs at segment boundaries (chunk 64, 128, ...), not at every chunk. Applying the drain blindly after every 12-byte ACK introduced corruption earlier in the stream.
test: DIAGNOSTIC PHASE — revert per-chunk drain call in send_file (keep helper intact), add hex-dump DEBUG logging on every EP 0x84 read in the chunk loop, re-run live to capture raw bytes around the failure point and around chunk-64 boundary.
expecting: With drain removed the stream returns to original behavior (fails at chunk 65 / 44%). Hex-dump output will reveal exactly what the radio transmits at the chunk-64 boundary — a second Succeeded transfer or some other frame — letting us design a boundary-aware fix.
next_action: AWAITING hardware capture — user to run `spr-tool --debug upload ... 2>&1 | Tee-Object -FilePath upload-trace.log` and paste last ~50 chunk-loop lines.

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

## Resolution

root_cause: PARTIAL -- established that a split end-of-segment Succeeded transfer causes chunk-65 failure, AND that a blind per-chunk drain is unsafe (regresses to chunk-34 failure with garbage framing). True root cause detail -- whether the Succeeded arrives only at chunk 64 vs other boundaries, and what byte sequence the radio actually sends -- requires the diagnostic hex-dump capture from the next live run.
fix: PENDING -- reverted per-chunk drain call (keeping helper intact). Added per-read hex-dump diagnostic logging in the chunk loop (gated on DEBUG). test_compound_ack_split_across_reads repurposed to test _drain_segment_marker in isolation (helper is no longer wired into the chunk loop). Awaiting live trace to design boundary-aware fix.
verification: pytest 43/43 green with reverted drain + updated tests. Hardware capture pending.
files_changed: [spr_tool/usb_driver.py, tests/test_usb_driver.py]
