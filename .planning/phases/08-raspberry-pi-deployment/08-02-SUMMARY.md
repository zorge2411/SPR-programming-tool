---
phase: 08-raspberry-pi-deployment
plan: 02
subsystem: infra
tags: [raspberry-pi, config, firmware-pointer, pathlib, tdd]

# Dependency graph
requires:
  - phase: 08-raspberry-pi-deployment (context/research/UI-spec, no code dependency)
    provides: D-06/D-07 decisions (fixed firmware folder + SSH-only active pointer), pin-role table from 08-UI-SPEC.md
provides:
  - "spr_tool/pi_config.py: single shared module for all Pi-only GPIO/SPI pin constants and the ACTIVE_FIRMWARE_POINTER path"
  - "spr_tool/pi_firmware_pointer.py: get_active_firmware_path() + NoActiveFirmwareError — read-only pointer resolution, no write path anywhere in module"
  - "tests/test_pi_firmware_pointer.py: unit coverage for missing/broken/valid pointer cases"
affects: [08-03 (pi_buttons.py imports pin constants), 08-04 (pi_display.py imports SPI/display constants), 08-05/08-06 (pi_ui.py imports get_active_firmware_path directly), 08-07 (hardware checkpoint must confirm/replace placeholder pin values)]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Active-firmware pointer as a symlink-or-plain-file resolved via Path.resolve()/is_file(), read-only from application code (D-07 enforced by omission — no write function exists)"
    - "Hardware pin constants centralized in one config module (pi_config.py) rather than scattered across pi_buttons.py/pi_display.py"

key-files:
  created:
    - spr_tool/pi_config.py
    - spr_tool/pi_firmware_pointer.py
    - tests/test_pi_firmware_pointer.py
  modified: []

key-decisions:
  - "GPIO/SPI pin numbers in pi_config.py are documented placeholders pending 08-07's hardware-gated checkpoint (per 08-RESEARCH.md Open Question 1); no functional code in this plan depends on the exact values being correct yet."
  - "Windows-only test accommodation: symlink-based tests catch OSError and pytest.skip() when the dev host lacks symlink privilege (WinError 1314), while missing-pointer and plain-file tests always run unconditionally on any platform — confirmed by actually hitting this exact error on this dev machine."

requirements-completed: [D-06, D-07]

# Metrics
duration: 9min
completed: 2026-07-30
---

# Phase 08 Plan 02: Firmware Pointer Config Summary

**Read-only active-firmware pointer resolution (`get_active_firmware_path()`) backed by a single shared `pi_config.py` constants module, with no code path anywhere able to write the pointer — SSH is the only way to switch firmware (D-06/D-07).**

## Performance

- **Duration:** 9 min
- **Started:** 2026-07-30T10:18:32+02:00 (after fast-forward merge to pick up phase plan files)
- **Completed:** 2026-07-30T10:27:36+02:00
- **Tasks:** 2/2
- **Files modified:** 3 (all newly created)

## Accomplishments
- Created `spr_tool/pi_config.py` as the single shared constants module for all future Pi-only code (button/D-pad GPIO pins, SPI display pins, and `ACTIVE_FIRMWARE_POINTER` path), with placeholder pin values clearly documented as pending hardware confirmation.
- Implemented `spr_tool/pi_firmware_pointer.py` with `get_active_firmware_path()` and `NoActiveFirmwareError`, enforcing D-07 (SSH-only firmware switching) by omission — no write function exists in the module.
- Added 4 unit tests covering missing pointer, valid symlink, broken symlink, and plain-file pointer cases; full existing suite (127 tests total) remains green.

## Task Commits

Each task was committed atomically:

1. **Task 1: pi_config.py shared constants + pi_firmware_pointer.py resolution** - `06d6e1c` (feat)
2. **Task 2: Unit tests for active-firmware pointer resolution** - `42e4478` (test)

**Plan metadata:** (this commit, docs: complete plan)

## Files Created/Modified
- `spr_tool/pi_config.py` - Shared GPIO/SPI pin placeholders + `FIRMWARE_DIR`/`ACTIVE_FIRMWARE_POINTER` constants
- `spr_tool/pi_firmware_pointer.py` - `get_active_firmware_path(pointer=...)` + `NoActiveFirmwareError`, read-only pointer resolution
- `tests/test_pi_firmware_pointer.py` - 4 tests: missing pointer, symlink-to-file, broken symlink, plain-file pointer

## Decisions Made
- Followed the plan's exact prescribed file contents for `pi_config.py` and `pi_firmware_pointer.py` verbatim (plan provided full implementation, not just a spec).
- Applied the plan's documented Windows-symlink-privilege accommodation in the test file: wrapped `pointer.symlink_to()` calls in a `_symlink_or_skip()` helper that calls `pytest.skip()` on `OSError`, since this dev machine actually hit `WinError 1314` (no symlink privilege) — confirmed by running the tests before adding the accommodation.

## Deviations from Plan

**1. [Process] Fast-forwarded worktree branch to pick up phase-plan-creation commits**
- **Found during:** Initial file read — `08-02-PLAN.md` did not exist in this worktree's branch, only `08-CONTEXT.md`/`08-DISCUSSION-LOG.md` were present, even though the orchestrator's `gitStatus` context showed the plan-creation commits already on `master`.
- **Issue:** This parallel-executor worktree branch was several commits behind `master` (missing `docs(08): create phase plan` and later commits that added all 08-0N-PLAN.md files, 08-RESEARCH.md, 08-UI-SPEC.md, 08-VALIDATION.md).
- **Fix:** Ran `git merge --ff-only master` in the worktree — a clean fast-forward (worktree branch was a strict ancestor of master, no divergence, no conflicts).
- **Files modified:** None directly; brought in pre-existing planning docs from master.
- **Verification:** `git log --oneline -15` confirmed the worktree branch now matches master's tip before starting Task 1.
- **Committed in:** N/A (merge commit is a fast-forward, no new commit object; verifiable via `git log`).

**2. [Rule 3 - Blocking] Added Windows-symlink-skip accommodation not present in the plan's literal test code block**
- **Found during:** Task 2 verification (`python -m pytest tests/test_pi_firmware_pointer.py -x -q`)
- **Issue:** The plan's `<action>` code block for `tests/test_pi_firmware_pointer.py` used bare `pointer.symlink_to(target)` calls, but its accompanying prose explicitly anticipated `OSError: [WinError 1314]` on Windows dev hosts and instructed adding a skip. Running the tests as literally written failed exactly as predicted.
- **Fix:** Added a `_symlink_or_skip()` helper that catches `OSError` and calls `pytest.skip()` with a clear message; used it in both symlink-based tests. Missing-pointer and plain-file tests are untouched and always run.
- **Files modified:** `tests/test_pi_firmware_pointer.py`
- **Verification:** `python -m pytest tests/test_pi_firmware_pointer.py -x -q` → 2 passed, 2 skipped (exact outcome the plan's `<done>` criteria specify). Full suite: `python -m pytest -q` → 127 passed, 2 skipped.
- **Committed in:** `42e4478` (Task 2 commit)

---

**Total deviations:** 2 (1 process/branch-sync note, 1 Rule 3 blocking fix explicitly anticipated by the plan's own prose)
**Impact on plan:** No scope creep — both were already called out by the plan author as expected/acceptable outcomes on a Windows dev machine; production (Pi/Linux) behavior is unaffected.

## Issues Encountered
None beyond the two deviations above.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- `spr_tool/pi_config.py` and `spr_tool/pi_firmware_pointer.py` are ready to be imported by 08-03 (`pi_buttons.py`), 08-04 (`pi_display.py`), and 08-05/08-06 (`pi_ui.py`).
- GPIO/SPI pin values remain placeholders — 08-07's hardware-gated checkpoint must confirm/replace them against the physical unit before field deployment.
- No blockers for downstream Phase 8 plans.

---
*Phase: 08-raspberry-pi-deployment*
*Completed: 2026-07-30*

## Self-Check: PASSED

- FOUND: spr_tool/pi_config.py
- FOUND: spr_tool/pi_firmware_pointer.py
- FOUND: tests/test_pi_firmware_pointer.py
- FOUND: .planning/phases/08-raspberry-pi-deployment/08-02-SUMMARY.md
- FOUND: 06d6e1c (Task 1 commit)
- FOUND: 42e4478 (Task 2 commit)
