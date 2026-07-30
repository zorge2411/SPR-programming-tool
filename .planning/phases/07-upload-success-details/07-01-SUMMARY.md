---
phase: 07-upload-success-details
plan: 01
subsystem: cli-upload-ux
tags: [cli, upload, success-message, ux]
requirements: [Enhancement]
status: completed
dependency_graph:
  requires: [06-complete]
  provides: [frequency-in-success-message]
  affects: [spr_tool/cli.py, tests/test_cli.py]

tech_stack:
  patterns:
    - Reuse info dict already returned by radio.connect() (Phase 5 extended status) — no new USB request
    - Graceful "unavailable" fallback when frequency key is missing/None

key_files:
  modified:
    - spr_tool/cli.py
    - tests/test_cli.py

metrics:
  duration_s: ~120
  completed_date: "2026-06-09"
  tasks_completed: 2
  tasks_total: 2
  files_changed: 2
---

# Phase 7 Plan 01: Upload Success Details Summary

One-liner: Upload success message (verified and --skip-verify paths) now shows frequency in MHz alongside filename, size, and serial number; frequency sourced from the existing `info` dict returned by `connect()`.

## What Was Built

### Task 1 — Frequency in success message (spr_tool/cli.py)
- Verified-success line: `[OK] Uploaded and verified: {filename} ({total} bytes) -> radio {serial} @ {freq_str}.`
- `--skip-verify` line: `Upload complete (unverified): {filename} ({total} bytes) -> radio {serial} @ {freq_str}.`
- `freq_str` computed as `f"{frequency / 1_000_000:.1f} MHz"` when `info.get("frequency")` is truthy, else `"unavailable"` — no crash on radios/paths where frequency isn't returned.
- No new USB request added; reuses the `info` dict already captured during `connect()` in Step 3 of `_run_upload`.

### Task 2 — Test updates (tests/test_cli.py)
- Added `"frequency": 356000000` to the base `FakeRadio.connect()` fixture (inherited by `FakeRadioForVerify` and other subclasses), enabling deterministic `"356.0 MHz"` output in tests.
- `test_upload_happy_path`: added `assert "MHz" in captured.out`.
- `test_upload_verify_success_copy`: added `assert "MHz" in captured.out or "unavailable" in captured.out` (defensive — permits either outcome for future FakeRadio variants without frequency).

**Full offline suite: 125/125 tests passing.**

## Deviations from Plan

None — implemented exactly as specified in 07-01-PLAN.md.

## Self-Check

- `spr_tool/cli.py` contains `frequency` and `MHz` — FOUND
- `pytest tests/` exits 0, 125 passed — FOUND
- Manual format check: `[OK] Uploaded and verified: firmware.hcpa (586733 bytes) -> radio 047507 @ 356.0 MHz.` — matches acceptance criteria

## Self-Check: PASSED
