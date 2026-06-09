---
phase: 03-status-verification
plan: "03"
subsystem: cli
tags: [tdd, verification, cli, exit-codes, skip-verify, hardware-uat]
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
  - "Hardware UAT run on serial 047507 (not 046932 from plan — different unit, same model SPR 7800S)"
metrics:
  duration_s: 480
  completed_date: "2026-06-09"
  tasks_completed: 2
  tasks_total: 2
  files_changed: 2
requirements: [F4]
---

# Phase 3 Plan 3: CLI Verify Wiring — Complete

**One-liner:** `--skip-verify` flag + auto-verify after `send_file()` with exit codes 0/2/3/4 and 5 named-mode error strings; hardware UAT F4-r/F4-s both PASS on real SPR 7800S radio 047507.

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
ERROR: Verification failed (anomalous_response). The radio reported a non-success status after the upload. Radio firmware state is uncertain — do not power-cycle the radio; reconnect and re-run the upload.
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

## Task 2: Hardware UAT — COMPLETE

Both F4-r and F4-s executed against real SPR 7800S radio serial 047507 (a different unit from the 046932 referenced in the plan — same model, see Deviations).

### F4-r — Upload + verify, no --skip-verify (PASS)

**Command:**
```
python -m spr_tool.cli upload --upload "Aktiv skabelon i HVS SPR HVS 4 DEL 01012021 SA.hcpa"
```

**Captured output:**
```
stdout: ✓ Uploaded and verified: Aktiv skabelon i HVS SPR HVS 4 DEL 01012021 SA.hcpa (586733 bytes) → radio 047507.
stderr: (empty)
exit code: 0
```

**Notes:**
- Total wall-clock ~22 seconds (upload ~21 s + verify well within 2 s budget)
- 2 segment boundary notifications at chunk 65 (×2 passes) are upload-phase artefacts, not verify
- Verify completed without timeout — status RTT confirmed fast as expected (~30 ms + drain window)

**Result: PASS** — exit 0, `✓ Uploaded and verified` copy, leading zero preserved on serial 047507.

### F4-s — Upload with --skip-verify (PASS)

**Command:**
```
python -m spr_tool.cli upload --upload "Aktiv skabelon i HVS SPR HVS 4 DEL 01012021 SA.hcpa" --skip-verify
```

**Captured output:**
```
stderr: WARNING: --skip-verify set; the upload was NOT verified against the radio.
stdout: Upload complete (unverified): Aktiv skabelon i HVS SPR HVS 4 DEL 01012021 SA.hcpa (586733 bytes) → radio 047507.
exit code: 4
```

**Result: PASS** — exit 4, WARNING on stderr (Pitfall 6 not silent), unverified copy on stdout, leading zero preserved.

### Verify wall-clock

Well within the 2 s budget. Total run including upload was ~22 s; the verify step itself was sub-second (no timeout, drain window completed cleanly).

## ROADMAP Phase 3 Acceptance Criteria — MET

| Criterion | Evidence |
|-----------|----------|
| Tool reads back data from radio | `SPRRadio.verify()` reads EP 0x84 post-upload status response (plan 03-02) |
| Successfully validates upload | Serial + control_software_version match at verify; clean drain window; F4-r exit 0 |
| Clear pass/fail status shown to user | `✓ Uploaded and verified` (pass), named-mode `ERROR:` + `do not power-cycle` (fail), `WARNING: --skip-verify` + exit 4 (skipped) |

Phase 3 contract is fully closed: all F4-a..F4-s acceptance criteria pass (F4-a..F4-q offline, F4-r..F4-s on real hardware).

## Deviations from Plan

### Unit substitution in hardware UAT (noted, not a defect)

**Found during:** Task 2 (hardware UAT)

**Issue:** The plan specified radio serial 046932 for F4-r/F4-s. The radio connected and tested was serial 047507 — a different unit of the same model (SPR 7800S).

**Impact:** None on the correctness of the test. The acceptance criteria are model-level, not unit-level. Both serials are SPR 7800S units with the same protocol behaviour. The leading-zero preservation contract was still validated (serial "047507" rendered correctly, not "47507").

**File size difference:** 586733 bytes observed vs. 601112 bytes in the plan's expected output. Same filename (`Aktiv skabelon i HVS SPR HVS 4 DEL 01012021 SA.hcpa`), slightly different file version. The CLI correctly reports the actual byte count — not a defect.

**Conclusion:** F4-r and F4-s acceptance criteria are met. The unit substitution is a test-environment note, not a plan deviation requiring re-execution.

## Known Stubs

None — all wired data paths are real. Hardware UAT confirmed end-to-end.

## Commits

| Hash | Description |
|------|-------------|
| `761f0cb` | feat(03-03): wire SPRRadio.verify() into cli._run_upload with --skip-verify |
| `7fee5d8` | docs(03-03): partial SUMMARY + STATE update — Task 1 complete, awaiting hardware UAT |

## Self-Check: PASSED

- `spr_tool/cli.py` exists and modified: FOUND
- `tests/test_cli.py` exists and modified: FOUND
- Commit `761f0cb` exists: FOUND (git log confirmed)
- 75 tests pass (offline suite): VERIFIED
- Hardware UAT F4-r PASS: exit 0, `✓ Uploaded and verified`, serial 047507 with leading zero
- Hardware UAT F4-s PASS: exit 4, WARNING on stderr, `Upload complete (unverified)`, serial 047507 with leading zero
