---
phase: 02-file-upload-transfer
plan: 02
subsystem: protocol
tags: [protocol, tdd, upload, constants, builders]
dependency_graph:
  requires: [02-01]
  provides: [upload-frame-builders, is_succeeded_response, upload-constants]
  affects: [02-03, 02-04]
tech_stack:
  added: []
  patterns: [pack_out_frame-reuse, struct-pack-LE]
key_files:
  created: []
  modified:
    - spr_tool/protocol.py
decisions:
  - "Extend protocol.py with Phase 2 upload constants and builders — do not re-implement pack_out_frame"
  - "CHANNEL_EOF_ACK = b'\\x02\\x00\\x00\\x02' defined as a separate constant (distinct from CHANNEL_UPLOAD) per Pitfall 1"
  - "is_succeeded_response uses substring scan (b'Succeeded' + b'code=\"0\"') — robust to nested framing"
metrics:
  duration_seconds: 210
  completed_date: "2026-05-29"
  tasks_completed: 1
  tasks_total: 1
  files_changed: 1
---

# Phase 02 Plan 02: Upload Protocol Primitives Summary

## One-Liner

Upload message constants + 6 frame builders + Succeeded detector added to protocol.py, byte-exact to spr_prog_capture.json frames 1085-1145; all 8 RED stubs now GREEN (16/16 tests pass).

## What Was Built

Extended `spr_tool/protocol.py` (pure functions, no I/O) with:

**Constants added:**
- `MSG_UPLOAD_CMD = 0x0016`, `MSG_CTRL_PRE = 0x0000`, `MSG_CTRL_RESP = 0x0001`
- `MSG_DATA_CHUNK = 0x0010`, `MSG_DATA_CHUNK_2 = 0x0011`, `MSG_DATA_CHUNK_3 = 0x0015`
- `MSG_EOF = 0x0027`, `MSG_EOF_ACK = 0x0026`
- `CHANNEL_UPLOAD = b"\x03\x00\x00\x02"`, `CHANNEL_EOF_ACK = b"\x02\x00\x00\x02"`
- `CHUNK_DATA_SIZE = 4086`, `CHUNK_PAYLOAD_SIZE = 4088`
- `CTRL_PRE_PAYLOAD`, `SUCCEEDED_XML`, `UPLOAD_CMD_XML`

**Builders added (all reuse existing `pack_out_frame`):**
- `build_upload_cmd_frame()` — 83-byte frame matching capture frame 1085
- `build_ctrl_pre_frame()` — 12-byte frame matching capture frame 1089
- `build_ctrl_response_frame()` — 104-byte frame matching capture frame 1091
- `build_data_chunk_frame(seq, data, msg_type=MSG_DATA_CHUNK)` — 4096-byte frame for full chunks
- `build_eof_frame()` — 8-byte frame matching capture frame 1131
- `build_eof_ack_frame()` — 8-byte frame matching capture frame 1143 (channel `02 00 00 02`)

**Detector added:**
- `is_succeeded_response(raw)` — substring scan for `b"Succeeded"` and `b'code="0"'`

## Task Results

| Task | Name | Commit | Files Modified |
|------|------|--------|----------------|
| 1 | Upload protocol primitives (constants + builders + Succeeded detector) | 262f9af | spr_tool/protocol.py |

## Test Results

- **Before:** 8 FAIL (AttributeError — builders not yet defined), 8 PASS (Phase 1 tests)
- **After:** 16/16 PASS (8 upload stubs GREEN + 8 Phase 1 tests still GREEN)
- **Command:** `pytest tests/test_protocol.py -v`

## Deviations from Plan

None — plan executed exactly as written. Constants and builders match the plan verbatim. `pack_out_frame` was not modified.

## Decisions Made

1. **CHANNEL_EOF_ACK as separate constant:** Defined `b"\x02\x00\x00\x02"` as `CHANNEL_EOF_ACK` distinct from `CHANNEL_UPLOAD` (`b"\x03\x00\x00\x02"`). This is the critical pitfall from 02-RESEARCH.md — the EOF-ACK frame uses a different channel from all other upload frames.

2. **`is_succeeded_response` uses dual substring check:** Scanning for both `b"Succeeded"` and `b'code="0"'` guards against false positives from error responses that happen to contain the word "Succeeded".

## Known Stubs

None — all builders produce capture-exact bytes. No placeholder values remain.

## Self-Check: PASSED

| Check | Result |
|-------|--------|
| `spr_tool/protocol.py` exists | FOUND |
| commit 262f9af exists | FOUND |
| acceptance criteria assertions | ok |
| 16/16 pytest pass | PASS |
