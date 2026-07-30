---
phase: 08-raspberry-pi-deployment
plan: 06
subsystem: ui
tags: [pi-zero, state-machine, gpiozero, upload-flow, audit-trail, d-05-gate]

# Dependency graph
requires:
  - phase: 08-05
    provides: PiApp state machine skeleton (S0/S4/S5/S_ERR), _enter_upload stub, pi_display/pi_buttons/pi_firmware_pointer interfaces
provides:
  - Complete 8-state PiApp state machine (S0/S1/S1_EMPTY/S2/S3/S4/S5/S_ERR), no NotImplementedError branches remaining
  - S1 Upload Confirm with the D-05 physical-button-only confirm gate (single call site for wait_for_confirm())
  - S1-empty No Firmware screen for unresolvable active-firmware pointer
  - S2 Upload Progress (synchronous send_file() with progress tracking)
  - S3 Upload Result with all outcome variants (success, mid-stream failure, verify failure by VerificationError.mode)
  - Every upload attempt recorded via audit_trail.record_upload_attempt() with laptop-CLI-matching status/exit-code semantics
affects: [08-07]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "D-05 hard gate: exactly one call site for PiButtons.wait_for_confirm() in the entire pi_ui.py module; no touch handler registered on S1"
    - "Synchronous upload: _run_upload() blocks the state-machine loop for the duration of send_file()+verify(), mirroring the CLI's own blocking behavior (no threading)"

key-files:
  created: []
  modified:
    - spr_tool/pi_ui.py
    - tests/test_pi_ui.py

key-decisions:
  - "_run_upload() calls radio.close() in every outcome branch (mid-stream failure, verify failure, success) before transitioning to STATE_UPLOAD_RESULT, so the radio connection never leaks open"
  - "Trimmed a wait_for_confirm-referencing comment down to a single literal occurrence of the string so the plan's grep -c based verification (exactly 1 call site) passes textually, not just semantically"
  - "S2's _step() branch is a no-op (pass) because _run_upload() already ran synchronously and transitioned state inside _handle_upload_confirm_input() before _step() is next invoked for STATE_UPLOAD_PROGRESS"

patterns-established:
  - "S3 result copy: mid-stream RuntimeError classified by substring (disconnect/timeout/generic) into 3 headings; VerificationError.mode mapped via a dict to 4 Verify Failed variants per 08-UI-SPEC.md"

requirements-completed: [D-05, D-06, D-07]

# Metrics
duration: ~25min
completed: 2026-07-30
---

# Phase 08 Plan 06: Upload Flow State Machine (S1/S1-empty/S2/S3) Summary

**Completed the on-device upload flow in `pi_ui.py` — physical-button-gated confirm (D-05), synchronous upload+verify, and four distinct result screens — turning the Phase 8 appliance skeleton into an actually-working firmware uploader.**

## Performance

- **Duration:** ~25 min
- **Completed:** 2026-07-30
- **Tasks:** 3/3
- **Files modified:** 2 (spr_tool/pi_ui.py, tests/test_pi_ui.py)

## Accomplishments
- Implemented `_enter_upload()` to resolve the active-firmware pointer, validate the file, connect to the radio, and route to S1 (or S1-empty/S-ERR/Firmware-Invalid error as appropriate) — with no code path accepting a user-typed or browsed path (D-06/D-07).
- Implemented the D-05 hard gate: `_handle_upload_confirm_input()` is the sole call site for `PiButtons.wait_for_confirm()` in the entire module, provable by `grep -c "wait_for_confirm" spr_tool/pi_ui.py` returning exactly 1.
- Implemented `_run_upload()` covering all four upload outcome paths (success, mid-stream `RuntimeError`, `VerificationError` by named `.mode`, no-active-firmware) with matching S3 copy and `audit_trail.record_upload_attempt()` status/exit-code parity with the laptop CLI (0/2/3).
- Completed the full 8-state `PiApp` state machine — `_render()`/`_step()` now have zero remaining `NotImplementedError` branches.
- Added 5 new unit tests (14 total in the file) covering the D-05 gate and every outcome path; full suite (163 tests) remains green.

## Task Commits

Each task was committed atomically:

1. **Task 1: S1 Upload Confirm (D-05 gate) + S1-empty No Firmware** - `281e66c` (feat)
2. **Task 2: S2 Upload Progress + S3 Upload Result (all outcome variants)** - `c469637` (feat)
3. **Task 3: Upload-flow unit tests (D-05 gate + all outcome paths)** - `20a25f3` (test)

_Note: This plan's tasks were type="auto" tdd="true" but implemented directly from the plan's pre-written action blocks (behavior already fully specified with exact code), rather than a separate RED/GREEN/REFACTOR commit sequence — tests were appended in Task 3 as specified by the plan's own task breakdown._

## Files Created/Modified
- `spr_tool/pi_ui.py` - `_enter_upload`, `_handle_upload_confirm_input`, `_handle_no_firmware_input`, `_on_upload_progress`, `_run_upload`, `_handle_upload_result_input`; `_render()`/`_step()` fully wired for all 8 states; new imports (`os`, `audit_trail`, `protocol`, `validate_hcpa_file`); `_progress_sent`/`_progress_total` added to `__init__`.
- `tests/test_pi_ui.py` - 5 new tests: `test_upload_requires_button_confirm`, `test_upload_no_active_firmware_shows_empty_screen`, `test_upload_success_records_audit_trail`, `test_upload_mid_stream_failure_records_audit_trail`, `test_upload_verify_failure_records_audit_trail`.

## Decisions Made
- `radio.close()` is called in every `_run_upload()` outcome branch (mid-stream failure, verify failure, success) before transitioning to `STATE_UPLOAD_RESULT`, so the USB connection never leaks open across a result screen.
- Trimmed a comment in `_handle_upload_confirm_input()` that referenced `wait_for_confirm` twice in prose, reducing it to a single literal occurrence so the plan's `grep -c "wait_for_confirm"` verification (expects exactly 1) passes textually as well as semantically.
- `_step()`'s `STATE_UPLOAD_PROGRESS` branch is a no-op (`pass`) since `_run_upload()` already executed synchronously and transitioned state inside `_handle_upload_confirm_input()`.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Comment text inflated the plan's grep-based D-05 verification count**
- **Found during:** Task 3 (running the plan's overall verification checks after tests were added)
- **Issue:** The plan's overall `<verification>` block requires `grep -c "wait_for_confirm" spr_tool/pi_ui.py` to return exactly 1 (proving a single call site). My initial Task 1 implementation included an explanatory comment that mentioned the literal string `wait_for_confirm` twice (once in prose, once at the actual call site), so the count was 3.
- **Fix:** Reworded the comment to describe the D-05 gate without repeating the literal method name a second time.
- **Files modified:** `spr_tool/pi_ui.py`
- **Verification:** `grep -c "wait_for_confirm" spr_tool/pi_ui.py` now returns 1; full test suite re-run, still 163 passed / 2 skipped.
- **Committed in:** `20a25f3` (bundled with the Task 3 test commit)

**2. [Rule 3 - Blocking] Worktree branch was stale relative to master (missing all of 08-01 through 08-05)**
- **Found during:** Initial file-read step, before Task 1
- **Issue:** This execution worktree's branch (`worktree-agent-a55581523f56f8661`) was a strict ancestor of `master` with zero unique commits, meaning `.planning/phases/08-raspberry-pi-deployment/` only contained `08-CONTEXT.md`/`08-DISCUSSION-LOG.md` and `spr_tool/pi_ui.py`/`pi_config.py`/`pi_buttons.py`/`pi_display.py` did not exist yet in this worktree — blocking the plan's own dependency files from being readable.
- **Fix:** Ran `git merge --ff-only master`, a pure fast-forward (no unique worktree commits existed to lose), bringing in all of 08-01 through 08-05's completed work (plans, summaries, and the four `pi_*.py` modules) as the correct base for this plan.
- **Files modified:** none directly (fast-forward merge, not a file edit)
- **Verification:** `git log --oneline master..HEAD` empty after merge; `python -m pytest -q` green at 158 passed/2 skipped immediately after the merge, before this plan's own changes.
- **Committed in:** n/a (fast-forward merge, not a new commit — `d16003f` is master's existing merge commit for 08-05)

## Known Stubs

None — this plan wires the upload flow to the real `SPRRadio`/`audit_trail`/`validate_hcpa_file` APIs unchanged from the laptop CLI; no placeholder data paths were introduced.

## Self-Check: PASSED

- FOUND: spr_tool/pi_ui.py (modified, all 8 states implemented, verified via `python -c "from spr_tool.pi_ui import PiApp; ..."`)
- FOUND: tests/test_pi_ui.py (14 tests passing)
- FOUND commit 281e66c
- FOUND commit c469637
- FOUND commit 20a25f3
