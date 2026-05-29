---
phase: 02-file-upload-transfer
plan: 04
subsystem: usb-driver
tags: [upload, tdd, stop-and-wait, f3, d-01, d-04, d-05, d-06, d-09]
dependency_graph:
  requires: [02-02]
  provides: [SPRRadio.send_file, is_compound_ack]
  affects: [spr_tool/usb_driver.py, tests/test_usb_driver.py]
tech_stack:
  added: []
  patterns:
    - stop-and-wait per-chunk ACK flow control (D-04)
    - RuntimeError with byte-offset/percentage context (D-01)
    - compound ACK detection for end-of-segment (>12 bytes)
key_files:
  created: []
  modified:
    - spr_tool/usb_driver.py
    - tests/test_usb_driver.py
decisions:
  - "is_compound_ack as module-level function (not method) — matches test_compound_ack_detection import pattern"
  - "_check_eof_response as instance method — allows independent test without full send_file path"
  - "eof_timeout = max(self.timeout_ms, 10000) — Pitfall 5 mitigation, radio takes ~1.45s post-EOF"
  - "test stub queue seeding fixed: test_ack_mismatch_raises seeds 4 items (auth+status+upload_cmd_response+wrong_ack)"
metrics:
  duration_s: 480
  completed: "2026-05-29"
  tasks_completed: 1
  tasks_total: 1
  files_changed: 2
---

# Phase 2 Plan 04: SPRRadio.send_file() Upload Driver Summary

**One-liner:** 10-step stop-and-wait USB upload with compound-ACK detection, fail-fast RuntimeErrors, and per-chunk on_progress callbacks over the already-open EP 0x04/0x84.

## What Was Built

Added `SPRRadio.send_file()` to `spr_tool/usb_driver.py` implementing the byte-confirmed 10-step upload sequence from `spr_prog_capture.json` frames 1077-1145. The upload uses the already-open `self.dev` (D-09) and enforces stop-and-wait per-chunk ACK flow control (D-04).

### New additions to spr_tool/usb_driver.py

**Module-level function:**
- `is_compound_ack(raw: bytes) -> bool` — returns True if `len(raw) > 12` (end-of-segment compound ACK detection per Pitfall 2)

**SPRRadio instance methods:**
- `_ep_write(frame, step, timeout)` — writes to EP 0x04, raises RuntimeError on short write
- `_ep_read(step, timeout)` — reads from EP 0x84, wraps `USBTimeoutError` and `USBError` as RuntimeError
- `_check_eof_response(raw)` — validates post-EOF Succeeded response (D-06 gate, testable independently)
- `send_file(file_path, on_progress=None)` — full 10-step upload sequence

### 10-step sequence (send_file):
1. AUTH write + read (upload session repeats auth — Pitfall 4)
2. STATUS write + read
3. UPLOAD_CMD write + read role response
4. CTRL_PRE write only (no read)
5. CTRL_RESPONSE write only (no read)
6. Chunk stream: `iter(lambda: f.read(CHUNK_DATA_SIZE), b"")` — write chunk, read ACK (stop-and-wait), validate ack_type/ack_seq, call on_progress, advance seq
7. EOF write + read Succeeded (requires `is_succeeded_response` — D-06)
8. EOF-ACK write + read terminal 8-byte response (requires len >= 8 — D-06)

### Error handling:
- Short write → RuntimeError "wrote N/M bytes on EP 0x04"
- Timeout on any read → RuntimeError "{step}: radio stopped responding (timeout) on EP 0x84"
- Short ACK (<12 bytes) → RuntimeError with seq + byte offset + percentage
- ACK mismatch (type or seq) → RuntimeError with percentage `at N% (sent/total)` (D-01)
- Compound ACK (>12 bytes) → accepted silently as end-of-segment (not an error — Pitfall 2)
- Missing Succeeded after EOF → RuntimeError "Upload failed: radio did not confirm Succeeded" (D-06)
- Short terminal ack → RuntimeError "short/no terminal ack" (D-06)

## Tests Updated

`tests/test_usb_driver.py` updated (RED → GREEN):

| Test | Status | Notes |
|------|--------|-------|
| test_ack_mismatch_raises | GREEN | Fixed queue seeding: 3 pre-chunk responses + wrong_seq_ack |
| test_chunk_timeout_raises | GREEN | Empty queue → USBTimeoutError on auth read → RuntimeError |
| test_compound_ack_detection | GREEN | Uses module-level `is_compound_ack` import at file top |
| test_missing_eof_succeeded_raises | GREEN | Calls `_check_eof_response()` directly |
| test_send_file_happy_path | GREEN | NEW: 2-chunk file, full queue, asserts on_progress x2 |

Phase 1 driver tests unchanged: all 5 still pass.

**Final test run:** `pytest tests/test_usb_driver.py -q` → 10 passed, 0 failed

## Commits

| Hash | Message |
|------|---------|
| c741706 | feat(02-04): implement SPRRadio.send_file() with stop-and-wait upload (F3) |

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Test stub test_ack_mismatch_raises had insufficient queue seeding**
- **Found during:** Task 1 (RED phase analysis)
- **Issue:** The plan's test stub only seeded 1 item (wrong_seq_ack) for the queue, but `send_file()` reads responses for steps 1-3 (auth, status, upload_cmd) before reaching the first chunk. The wrong_seq_ack would have been consumed by the auth read, raising RuntimeError "radio stopped responding" instead of "ACK".
- **Fix:** Updated test to seed 4 items: `_DUMMY_RESPONSE` x3 (auth+status+upload_cmd responses) + `wrong_seq_ack` for the chunk ACK. Also created `_DUMMY_RESPONSE` constant.
- **Files modified:** tests/test_usb_driver.py
- **Commit:** c741706

**2. [Rule 2 - Enhancement] test_ack_mismatch_raises and test_chunk_timeout_raises used non-existent file paths**
- **Found during:** Task 1 (GREEN phase)
- **Issue:** Original stubs called `radio.send_file("dummy.hcpa")` — a non-existent path. `send_file()` calls `os.path.getsize(file_path)` before starting, which raises `FileNotFoundError` before any USB operation.
- **Fix:** Updated both tests to use `tmp_path / "test.hcpa"` (pytest `tmp_path` fixture) with 16 bytes of file data. `test_chunk_timeout_raises` relies on the empty queue triggering RuntimeError on the auth read (before reaching the chunk) — works correctly.
- **Files modified:** tests/test_usb_driver.py
- **Commit:** c741706

## Known Stubs

None — `send_file()` is fully wired. The happy-path test seeds all queue entries and asserts `on_progress` counts. The multi-segment 0x0011/0x0015 protocol is out-of-scope for this plan (Open Question 1 in RESEARCH.md; `msg_type` is parameterized in `build_data_chunk_frame()` for future extension).

## Self-Check: PASSED
