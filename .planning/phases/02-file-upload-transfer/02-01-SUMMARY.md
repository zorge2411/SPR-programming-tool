---
phase: 02-file-upload-transfer
plan: "01"
subsystem: test-scaffold
tags: [pytest, tdd, fixtures, byte-protocol, questionary, rich]
dependency_graph:
  requires: []
  provides: [phase-2-test-scaffold, byte-fixtures, upload-stubs-RED]
  affects: [02-02, 02-03, 02-04]
tech_stack:
  added: [questionary>=2.1, rich>=14.0]
  patterns: [pytest-fail-as-red-stub, byte-exact-fixtures]
key_files:
  created:
    - tests/fixtures.py
    - tests/test_validation.py
  modified:
    - requirements.txt
    - pyproject.toml
    - tests/test_protocol.py
    - tests/test_usb_driver.py
    - tests/test_cli.py
decisions:
  - "questionary+rich UI stack (not textual) per D-08 — declared in both requirements.txt and pyproject.toml"
  - "Validation stubs use pytest.fail() helper so RED state is explicit and informative, not silent ImportError"
  - "is_compound_ack and _check_eof_response tested as named public symbols to give Wave 2/3 clear implementation targets"
metrics:
  duration_seconds: 226
  completed: "2026-05-29T15:08:09Z"
  tasks_completed: 3
  tasks_total: 3
  files_changed: 7
---

# Phase 02 Plan 01: Phase 2 Test Scaffold Summary

**One-liner:** Phase 2 test scaffold with questionary+rich deps, byte-exact capture fixtures (frames 1085–1145), and 18 RED stubs covering F2-a/b/c/d/e/f and F3-a/b/c/d/e/f/g/h/i/j/k/l.

---

## What Was Built

### Task 1 — Dependency manifests (commit e5ede24)
Added `questionary>=2.1` and `rich>=14.0` to both `requirements.txt` and `pyproject.toml`. Per D-08, `textual` is absent from both. Both packages verified importable (`python -c "import questionary, rich"`).

### Task 2 — Byte-exact fixtures (commit 43b76bf)
Created `tests/fixtures.py` with all upload frame constants byte-confirmed against `spr_prog_capture.json` frames 1085–1145:
- `FRAME_1085_HEADER`, `UPLOAD_CMD_XML` (upload command, 83 bytes total)
- `FRAME_1089` (CTRL_PRE, 12 bytes)
- `FRAME_1091_HEADER`, `SUCCEEDED_XML` (CTRL_RESPONSE, 104 bytes total)
- `FRAME_1093_HEADER` (first data chunk header)
- `FRAME_1095_PLAIN_ACK`, `FRAME_COMPOUND_ACK` (12-byte and 116-byte ACKs)
- `FRAME_1131_EOF`, `FRAME_1143_EOF_ACK`, `FRAME_1145_FINAL`, `FRAME_1136_SUCCEEDED`

Key correctness checks: `FRAME_1143_EOF_ACK == bytes.fromhex("2600000002000002")` (channel 02, not 03), `FRAME_1091_HEADER == bytes.fromhex("0100600003000002")` (no stray space), `len(FRAME_COMPOUND_ACK) == 116 > 12`.

### Task 3 — Failing test stubs (commit eb34a2f)
Added 18 RED stubs across 4 test files:

| File | Stubs Added | Requirements |
|------|-------------|--------------|
| tests/test_protocol.py | test_upload_cmd_frame, test_ctrl_pre_frame, test_ctrl_response_frame, test_data_chunk_frame, test_eof_frame, test_eof_ack_frame_channel, test_chunk_count_math, test_succeeded_detection | F3-a/b/c/d/e/f/g/k |
| tests/test_validation.py | test_zero_byte_file, test_oversized_file, test_size_drift_warns | F2-d/e/f |
| tests/test_usb_driver.py | test_ack_mismatch_raises, test_chunk_timeout_raises, test_compound_ack_detection, test_missing_eof_succeeded_raises | F3-h/i/j/l |
| tests/test_cli.py | test_upload_flag_wrong_ext, test_upload_flag_not_found, test_upload_no_tty | F2-a/b/c |

**Test result: 18 failed (RED), 16 passed (Phase 1 all green).**

UI-SPEC exact error strings present verbatim in test_cli.py:
- `ERROR: Not a .hcpa file: {path}`
- `ERROR: File not found:`
- `ERROR: Interactive file browser requires a terminal. Re-run with --upload <path>.`

---

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - Missing critical behavior] test_validation.py import guard pattern**
- **Found during:** Task 3 initial test run
- **Issue:** The plan's original import approach (`from spr_tool import validation` at module level) caused a collection error (`ImportError`) that stopped pytest from running any tests at all, rather than reporting RED failures.
- **Fix:** Used a `_get_validation()` helper that calls `pytest.fail()` when the module is absent, allowing pytest to collect all tests and report 18 failures (not 1 collection error + 17 uncollected tests).
- **Files modified:** tests/test_validation.py
- **Commit:** eb34a2f

---

## Known Stubs

None that prevent the plan's goal from being achieved. All stubs are intentionally RED per plan objective. The failing tests are the desired output — they will be turned GREEN by Waves 1-3 (plans 02-02 through 02-04).

---

## Self-Check: PASSED

| Item | Status |
|------|--------|
| tests/fixtures.py | FOUND |
| tests/test_validation.py | FOUND |
| Commit e5ede24 (deps) | FOUND |
| Commit 43b76bf (fixtures) | FOUND |
| Commit eb34a2f (stubs) | FOUND |
