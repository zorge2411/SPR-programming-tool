---
phase: 03-status-verification
plan: "03"
subsystem: cli
tags: [tdd, verification, cli, exit-codes, skip-verify]
dependency_graph:
  requires: ["03-01", "03-02"]
  provides: ["--skip-verify flag", "cli verify wiring", "exit codes 0/2/3/4", "named-mode error copy"]
  affects: ["spr_tool/cli.py", "tests/test_cli.py"]
tech_stack:
  added: []
  patterns: ["named-failure-mode error copy", "escape-hatch flag with loud exit code"]
key_files:
  created: []
  modified:
    - spr_tool/cli.py
    - tests/test_cli.py
decisions:
  - "Exit code 2 for mid-upload RuntimeError per D-04 (was exit 1 in Phase 2)"
  - "radio.verify(info) called inside existing try/finally so radio stays open during verify"
  - "No-op verify() added to FakeRadio for Phase 2 test compatibility"
metrics:
  duration_s: ~420
  completed_date: "2026-06-01"
  tasks_completed: 1
  tasks_total: 2
  files_changed: 2
---

# Phase 3 Plan 3: CLI Verify Wiring Summary

**One-liner:** `--skip-verify` flag + auto-verify after `send_file()` with exit codes 0/2/3/4 and 5 named-mode error strings.

## Status: PARTIAL — Hardware UAT Checkpoint Pending

Task 1 (offline wiring) is complete and committed. Task 2 (Hardware UAT — F4-r and F4-s) requires human action with the real SPR 7800S radio.

## Task 1: CLI Wiring — COMPLETE (commit 761f0cb)

### Final structure of `cli._run_upload` (verify wiring location, exit-code mapping)

The existing `_run_upload` Step 5/6 block was restructured into a single `try/finally` wrapping Steps 5–6 with `radio.close()` in the `finally`:

```
Step 5: try: run_upload_with_progress()
          except RuntimeError → return 2   (D-04: upload failed)
        
Step 6: if args.skip_verify:
            print WARNING to stderr
            print "Upload complete (unverified): ..." to stdout
            return 4                        (D-03: skip escape hatch)
        
        try: radio.verify(info)
          except VerificationError → named-mode error copy to stderr → return 3
        
        print "✓ Uploaded and verified: ..." to stdout
        return 0                            (D-02: verified success)
        
        finally: radio.close()
```

Exit-code mapping (D-04):
- `0` — upload + verify both succeeded
- `1` — argument / file-validation error (Phase 1/2 unchanged)
- `2` — upload failed (mid-upload RuntimeError; was exit 1 in Phase 2)
- `3` — upload succeeded, verification failed
- `4` — upload succeeded, verification skipped (`--skip-verify`)

### The 5 named-mode error copy strings (verbatim — Phase 4 logging keys on these)

**serial_mismatch:**
```
ERROR: Verification failed (serial_mismatch). The radio's serial number changed between upload start and verification — the radio may not be the unit just programmed. Do not power-cycle the radio; reconnect and re-run the upload.
```

**status_timeout and post_eof_timeout:**
```
ERROR: Verification failed ({mode}). The radio did not respond to the post-upload status query. Radio firmware state is uncertain — do not power-cycle the radio; reconnect and re-run the upload.
```

**anomalous_response:**
```
ERROR: Verification failed (anomalous_response). The radio reported a non-success status after the upload. Radio firmware state is uncertain — do not power-cycle the radio; reconnect and re-run "the upload.
```

**malformed_xml:**
```
ERROR: Verification failed (malformed_xml). The radio's post-upload status response could not be parsed. Radio firmware state is uncertain — do not power-cycle the radio; reconnect and re-run the upload.
```

**Skip-verify WARNING (Pitfall 6 — not silent):**
```
WARNING: --skip-verify set; the upload was NOT verified against the radio.
```

### Phase 2 test updates

**D-1 (assertion update):** `test_upload_happy_path` assertion changed:
- Before: `assert "Upload complete:" in captured.out`
- After: `assert "✓ Uploaded and verified:" in captured.out`

**D-2 (no-op verify on FakeRadio):** Added `verify(self, initial_info)` returning `None` to the Phase 2 `FakeRadio` class so the new `radio.verify(info)` call in `_run_upload` does not fail against existing Phase 2 tests.

### Test results (offline suite)

```
75 passed in 0.72s
```

- F4-n (`test_upload_skip_verify_exit_4`): PASS — exit 4, verify() not called
- F4-o (`test_upload_verify_failure_modes`): PASS — 4 parametrized cases, exit 3, named mode in stderr, DO NOT POWER CYCLE
- F4-p (`test_upload_verify_success_copy`): PASS — exit 0, `✓ Uploaded and verified`, leading zero on `046932`
- F4-q (`test_skip_verify_warns_stderr`): PASS — `WARNING` and `--skip-verify` both in stderr
- `test_upload_happy_path`: PASS — Phase 2 test passes with updated assertion
- `test_upload_midstream_runtimeerror_exit_2`: PASS — mid-upload RuntimeError returns exit 2

## Task 2: Hardware UAT — PENDING

F4-r and F4-s must be run against the real SPR 7800S radio 046932. See the plan's `<how-to-verify>` section for exact steps.

**F4-r expected output:**
```
stdout: ✓ Uploaded and verified: Aktiv skabelon i HVS SPR HVS 4 DEL 01012021 SA.hcpa (601112 bytes) → radio 046932.
stderr: (empty)
exit code: 0
```

**F4-s expected output:**
```
stderr: WARNING: --skip-verify set; the upload was NOT verified against the radio.
stdout: Upload complete (unverified): Aktiv skabelon i HVS SPR HVS 4 DEL 01012021 SA.hcpa (601112 bytes) → radio 046932.
exit code: 4
```

Hardware UAT output will be recorded here after the checkpoint is resolved.

## Deviations from Plan

### Auto-fixed Issues

None — plan executed exactly as written for Task 1. The mid-upload `RuntimeError` exit code change from 1 to 2 was explicitly called out in the plan (`<behavior>` "Phase 2 behavior tightening" note) and a corresponding RED stub test (`test_upload_midstream_runtimeerror_exit_2`) was already in place.

## Known Stubs

None — all wired data paths are real.

## Self-Check: PASSED

- `spr_tool/cli.py` exists and modified: FOUND
- `tests/test_cli.py` exists and modified: FOUND
- Commit `761f0cb` exists: FOUND (git log confirmed)
- 75 tests pass (offline suite): VERIFIED
