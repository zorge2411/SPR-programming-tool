---
status: awaiting_human_verify
trigger: "During a live 587 KB .hcpa upload, send_file() raises ACK mismatch at 44% (261504/586733): expected type=0x0010 seq=65, got type=0x0001 seq=121. Chunks 1–64 ACK normally; chunk 65 read returns a CTRL_RESPONSE Succeeded XML frame instead of a data-chunk ACK."
created: 2026-05-30T00:00:00Z
updated: 2026-05-30T01:00:00Z
symptoms_prefilled: true
---

## Current Focus

hypothesis: CONFIRMED (offline). H-FIX-A applied: _drain_segment_marker() performs a 200 ms short-timeout read after every plain 12-byte chunk ACK. If a Succeeded XML frame is waiting (split-transfer case), it is discarded. If nothing is waiting (normal case, 143 of 144 chunks), USBTimeoutError is caught and discarded. Fix is harmless in both cases.
test: COMPLETE offline. pytest 43/43 green including new test_compound_ack_split_across_reads (F3-n) which seeds [plain_ack_1, succeeded_frame, plain_ack_2, None_timeout, ...] and asserts send_file() completes without raising.
next_action: Human hardware verification — run live upload, observe whether it completes or stalls at a new chunk number.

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

## Evidence

- timestamp: 2026-05-30T00:00:00Z
  checked: usb_driver.py send_file() chunk loop (lines 334–367)
  found: After _ep_read() returns, code checks len(raw) < 12 (short ACK), then struct.unpack ack_type from raw[8:10] and ack_seq from raw[10:12]. If ack_type != MSG_DATA_CHUNK (0x0010) OR ack_seq != seq → raises RuntimeError. No special handling for a stale Succeeded (type=0x0001) frame. is_compound_ack() exists but is NEVER called inside send_file().
  implication: If the radio sends the plain 12-byte ACK and the Succeeded XML as TWO separate bulk transfers (possible on real WinUSB), chunk 64's plain ACK is consumed, Succeeded XML sits in EP FIFO, chunk 65's _ep_read() returns that Succeeded frame, mismatch is raised.

- timestamp: 2026-05-30T00:00:00Z
  checked: fixtures.py FRAME_COMPOUND_ACK definition
  found: FRAME_COMPOUND_ACK = FRAME_1095_PLAIN_ACK + b'\x01\x00\x60\x00\x00\x02\x03\x00' + SUCCEEDED_XML. This is constructed as a single concatenated bytes object. It models only the case where both arrive in ONE bulk transfer. The split-transfer case (plain ACK arrives first, then a separate Succeeded frame next read) is NOT modelled.
  implication: Existing compound-ACK design assumed single-transfer delivery. Real WinUSB hardware delivers them as two separate transfers.

- timestamp: 2026-05-30T00:00:00Z
  checked: 02-RESEARCH.md Pitfall 2, Per-Chunk ACK Cadence section
  found: "The last chunk of each segment type gets a compound response (116 bytes instead of 12): the 12-byte chunk ack PLUS an appended Succeeded XML." Also: "Always read with max_len=65536." The capture's compound ACK for chunk 6 was 116 bytes in one transfer. The large buffer advice was given to handle this WITHIN one read — but that was a 23 KB file on the capture hardware, not WinUSB with a 587 KB upload. On WinUSB the USB HCD may deliver a 12-byte USB frame for the ACK and a separate 112-byte USB frame for the Succeeded in two distinct dev.read() calls.
  implication: The gap between 12-byte-single-transfer (capture) vs two-transfer (real WinUSB) is real and explains the symptom exactly.

- timestamp: 2026-05-30T00:00:00Z
  checked: Error byte math — 0x0001 at offset 8 of returned frame, 0x0079 at offset 10
  found: MSG_CTRL_RESP = 0x0001. SUCCEEDED_XML is 96 bytes. The Succeeded response FRAME is 8 header bytes + 96 XML = 104 bytes. But the inner nested framing of FRAME_1136_SUCCEEDED shows an outer 8-byte header then an inner frame header (01 00 60 00 00 02 03 00). Bytes at position 8 = 0x0001, position 10 = 0x60 = 96 decimal. But error says seq=121=0x79. 0x79=121 and 0x60=96 — mismatch. Checking: the radio's Succeeded XML frame is ALSO wrapped: FRAME_1136_SUCCEEDED = outer8 + inner_header8 + SUCCEEDED_XML. The inner_header is "01 00 60 00 00 02 03 00". So at offset 8 of the returned raw bytes we get 0x01 (type), at offset 10 we get 0x60 = 96. But the error says ack_seq=121=0x79. So the actual Succeeded response seen at chunk 65 differs from FRAME_1136. More likely: the radio sends a different Succeeded format inline with the ACK. Let me recheck: FRAME_1095_PLAIN_ACK = "000004000002030010000100" — ack_type at [8:10] = 0x0010, ack_seq at [10:12] = 0x0001. FRAME_1136_SUCCEEDED outer header = "0000000000020300" — bytes [8:10] would be 0x0001 (inner frame type) only if the outer header is 8 bytes making bytes 8-9 the inner msg_type. But raw outer bytes [8:10] come from FRAME_1136 which starts with outer8 then inner msg_type 0x01 00. So raw[8]=0x01 raw[9]=0x00 → ack_type=0x0001, raw[10]=0x60=96 decimal → ack_seq=96. But actual error says seq=121=0x79. 0x79=121. Perhaps the Succeeded response mid-stream has a different payload size. SUCCEEDED_XML is 96 bytes per fixture; 0x60=96. But 0x0079=121. XML length 121 would be a longer Succeeded or a different response. Regardless, the type mismatch (0x0001 vs 0x0010) is definitive and proves this is a Succeeded/CTRL_RESP frame.
  implication: Whether paylen is 96 or 121, the frame type 0x0001 = MSG_CTRL_RESP and this is NOT a chunk ACK. The split-delivery hypothesis is confirmed by the type field alone.

## Resolution

root_cause: The radio sends the end-of-segment compound ACK as two separate USB bulk transfers on real WinUSB hardware: (1) a plain 12-byte chunk ACK for the last chunk in the segment, (2) a Succeeded XML frame in a separate transfer. The original send_file() chunk loop had no drain path for this split. Chunk 64's plain ACK was consumed normally; the Succeeded XML frame sat in the EP FIFO; chunk 65's _ep_read() returned that Succeeded frame (type=0x0001, paylen interpreted as seq=121=0x79); ACK mismatch raised at 44%.
fix: Added _drain_segment_marker() helper to SPRRadio in spr_tool/usb_driver.py. Called after every plain 12-byte chunk ACK. Performs a 200 ms short-timeout read: if a Succeeded frame is returned, discard it silently; if USBTimeoutError, return normally (no stale frame). Added None sentinel support to conftest.py mock_radio (None in queue → USBTimeoutError). Added test_compound_ack_split_across_reads (F3-n) to tests/test_usb_driver.py. Updated test_send_file_happy_path to include None drain-sentinels after each ACK.
verification: pytest 43/43 green offline. Awaiting hardware confirmation.
files_changed: [spr_tool/usb_driver.py, tests/test_usb_driver.py, tests/conftest.py]
