---
phase: 08-raspberry-pi-deployment
plan: 01
subsystem: infra
tags: [pyusb, libusb, raspberry-pi, armv6l, platform-detection]

# Dependency graph
requires: []
provides:
  - "Platform-conditional libusb backend selection (_select_libusb_backend) in usb_driver.py"
  - "usb_diagnostics.py reusing usb_driver's single backend source of truth"
  - "pi optional-dependency group in pyproject.toml (gpiozero, luma.lcd)"
affects: [08-02, 08-03, 08-04, 08-05, 08-06, 08-07]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "platform.system()-branching helper function (testable via system= param) instead of a bare module-level conditional, so both OS branches are unit-testable without real hardware"

key-files:
  created: []
  modified:
    - spr_tool/usb_driver.py
    - spr_tool/usb_diagnostics.py
    - tests/test_usb_driver.py
    - pyproject.toml

key-decisions:
  - "_select_libusb_backend(system=None) added to usb_driver.py: Windows branch imports libusb internally (moved from top-level import) and builds backend with find_library override; Linux/default branch calls usb.backend.libusb1.get_backend() with no override, letting pyusb's own ctypes.util.find_library discover apt-installed system libusb-1.0-0"
  - "usb_diagnostics.py no longer builds its own backend — imports _LIBUSB1_BACKEND from usb_driver.py as single source of truth (removes prior duplicated Windows-only logic)"
  - "pyproject.toml pi extra scoped to gpiozero + luma.lcd only; spidev/Pillow/numpy deliberately excluded (must come from apt per 08-RESEARCH.md Pitfall 3, not PyPI/piwheels on armv6l)"

patterns-established:
  - "Backend/driver selection logic must live in exactly one module (usb_driver.py) and be imported by consumers (usb_diagnostics.py), not reimplemented"

requirements-completed: [D-01, D-08]

# Metrics
duration: 8min
completed: 2026-07-30
---

# Phase 8 Plan 01: Platform-Conditional libusb Backend Selection Summary

**Fixed `libusb` PyPI package's silent ImportError on Raspberry Pi Zero armv6l by making pyusb backend construction platform-conditional (Windows unchanged, Linux uses apt-installed system libusb-1.0-0).**

## Performance

- **Duration:** 8 min
- **Started:** 2026-07-30T08:19:00Z (approx, first tool call)
- **Completed:** 2026-07-30T08:27:08Z
- **Tasks:** 2/2 completed
- **Files modified:** 4

## Accomplishments
- `usb_driver.py` no longer imports the `libusb` PyPI package at module top-level — it is now imported only inside the Windows branch of `_select_libusb_backend()`, so importing `spr_tool.usb_driver` on Pi Zero armv6l never touches the package whose bundled binary is empty/broken on that architecture (08-RESEARCH.md Pitfall 1)
- `usb_diagnostics.py` now reuses `usb_driver._LIBUSB1_BACKEND` instead of duplicating backend-construction logic (DRY; previously two independently-drifting copies of the same Windows-only code existed)
- Two new unit tests (`test_backend_selection_linux`, `test_backend_selection_windows`) prove both platform branches via `monkeypatch`, without needing real Pi hardware
- `pyproject.toml` declares a `pi` optional-dependency extra (`gpiozero`, `luma.lcd`) for later Phase 8 plans, deliberately excluding packages that must come from apt on the Pi (spidev, Pillow, numpy)

## Task Commits

Each task was committed atomically:

1. **Task 1: Platform-conditional libusb backend selection** - `1a07df6` (feat)
2. **Task 2: Backend-selection unit tests + pi extras in pyproject.toml** - `a60c15b` (test)

_Note: Both tasks were marked `tdd="true"` in the plan, but the plan's own `<action>` blocks specified the full final implementation/tests directly rather than a separate RED-then-GREEN sequence per task; Task 1 delivered the implementation (verified against existing + new tests), Task 2 delivered the new tests plus the pyproject.toml change. Both tasks' verify commands passed on first attempt with no fix iterations needed._

## Files Created/Modified
- `spr_tool/usb_driver.py` - Added `_select_libusb_backend(system=None)`; removed top-level `import libusb`; `_LIBUSB1_BACKEND` now built via the helper
- `spr_tool/usb_diagnostics.py` - Removed duplicated backend construction; imports and uses `_LIBUSB1_BACKEND` from `usb_driver.py`
- `tests/test_usb_driver.py` - Added `import sys`, `import usb.backend.libusb1`; added `test_backend_selection_linux` and `test_backend_selection_windows`
- `pyproject.toml` - Added `pi` optional-dependency group (`gpiozero>=2.0`, `luma.lcd>=2.13`)

## Decisions Made
- Followed the plan's exact code as specified in `<action>` blocks — no deviation from the prescribed `_select_libusb_backend` implementation, import placement, or test content.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

None. Both `python -m pytest tests/test_usb_driver.py -x -q` (38 passed) and full suite `python -m pytest -q` (127 passed, 125 existing + 2 new) were green on first run. `python -c "import spr_tool.usb_driver"` and `import spr_tool.usb_diagnostics` both import cleanly on the Windows dev machine (Windows branch exercised, no behavior change). Grep confirmed no bare `import libusb` remains at module level in either file.

**Note on repo state at plan start:** This worktree's branch (`worktree-agent-a7a4fedefe78f352a`) was initially missing the Phase 8 planning commits (`08-01-PLAN.md` through `08-07-PLAN.md`, `08-RESEARCH.md`, `08-UI-SPEC.md`, `08-VALIDATION.md`) that existed on `master`. Since this worktree's HEAD was a strict ancestor of `master` with no divergent commits of its own, a fast-forward `git merge master --ff-only` was performed before execution to bring in the plan files. This was a repo-sync step, not a plan deviation.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness
- `usb_driver.py` and `usb_diagnostics.py` are now safe to import on the Pi Zero's armv6l architecture — unblocks every subsequent Phase 8 plan (08-02 through 08-07), which all depend on the driver importing successfully as a baseline.
- `pi` extra in `pyproject.toml` is ready for later plans (08-05/08-06, the touchscreen/button UI) to depend on without polluting the core/CLI install.
- No blockers identified for 08-02.

---
*Phase: 08-raspberry-pi-deployment*
*Completed: 2026-07-30*

## Self-Check: PASSED

All claimed files exist (spr_tool/usb_driver.py, spr_tool/usb_diagnostics.py, tests/test_usb_driver.py, pyproject.toml) and both task commits (1a07df6, a60c15b) are present in git history.
