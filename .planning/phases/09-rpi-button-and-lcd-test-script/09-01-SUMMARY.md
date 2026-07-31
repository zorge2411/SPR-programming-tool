---
phase: 09-rpi-button-and-lcd-test-script
plan: 01
subsystem: infra
tags: [gpiozero, pillow, luma, cli, pi-zero, hardware-diagnostic]

# Dependency graph
requires:
  - phase: 08-raspberry-pi-deployment
    provides: spr_tool/pi_display.py render pipeline, spr_tool/pi_config.py shared constants, spr_tool/pi_buttons.py gpiozero.Button construction style
provides:
  - "scripts/test_pi_hw.py — standalone, non-installed CLI probe that scans the 13 vendor-recovered candidate BCM pins, shows the display-check screen first, then a live GPIO Pin Scan LCD readout, and prints a press-order summary table on exit"
  - "tests/test_pi_hw.py — 10 hardware-free unit tests (importlib path-load pattern) proving scan/dedup/readout/CLI-arg logic without GPIO/SPI/luma"
affects: [08-raspberry-pi-deployment (08-07 Task 3 hardware checkpoint), 09-02, 09-03]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "importlib.util.spec_from_file_location to unit-test an intentionally un-packaged scripts/ file under a non-colliding module alias"
    - "press-edge deduplication via set-difference between this-tick and last-tick is_pressed pins"
    - "redraw-only-on-change LCD loop (dirty flag) reusing pi_display.render_frame/create_device verbatim"

key-files:
  created:
    - scripts/test_pi_hw.py
    - tests/test_pi_hw.py
  modified: []

key-decisions:
  - "No new decisions beyond the plan — implementation followed 09-01-PLAN.md's literal code blocks for both tasks."

patterns-established:
  - "Pattern: hardware bring-up scripts live in scripts/ (plain directory, no __init__.py, no pyproject.toml entry) and reuse spr_tool's existing render/config modules rather than duplicating drawing primitives."

requirements-completed: [D-01, D-02, D-03, D-04, D-05, D-06, D-09]

# Metrics
duration: 8min
completed: 2026-07-31
---

# Phase 09 Plan 01: Candidate-pin scan + LCD readout bring-up probe Summary

**Standalone `scripts/test_pi_hw.py` scans 13 vendor-recovered candidate BCM pins with per-pin exception safety, dedupes held-button presses to one edge per press, and renders a live GPIO Pin Scan readout entirely through `pi_display.py`'s existing helpers/colors/fonts — zero new visual tokens.**

## Performance

- **Duration:** 8 min
- **Started:** 2026-07-31T06:01:50Z (approx, from prior commit)
- **Completed:** 2026-07-31T06:09:10Z
- **Tasks:** 2/2
- **Files modified:** 2

## Accomplishments
- `build_buttons()` constructs one `gpiozero.Button` per candidate pin, catching `GPIOZeroError` per-pin so one bad/in-use pin (e.g. the DC-line collision on pin 23) never aborts the scan
- `detect_new_presses()` performs press-edge deduplication via set difference, so a button held across multiple poll ticks fires exactly one recorded press
- `draw_display_check()` / `draw_scan_readout()` compose the LCD screens 100% from `pi_display._draw_heading_bar`/`_draw_body_lines`/`_draw_footer_hint`/`_font`/`_text_width`, capped at 5 history rows per 09-UI-SPEC.md's row-budget math
- `main()` sequences display-first-then-buttons (avoids the DC/RST-vs-candidate-pin collision being masked), redraws the LCD only when the press list changes, and prints a `format_summary()` press-order table on Ctrl+C for copying into `pi_config.py`
- CLI supports `--pins`, `--pull-down`, `--dc`/`--rst` overrides (no `pi_config.py` edit needed), and `--no-display` for stdout-only runs
- 10 hardware-free tests pass on this Windows dev machine with no GPIO/SPI/luma present; full suite is green at 173 passed / 2 skipped (163 prior + 10 new)

## Task Commits

Each task was committed atomically:

1. **Task 1: Candidate-pin scan core + LCD readout drawing + Wave 0 tests** - `17282fa` (feat)
2. **Task 2: CLI entry point, live poll/redraw loop, and exit summary** - `fde821f` (feat)

_Note: tdd="true" was declared on both tasks, but the plan supplied exact test+implementation content together per task rather than a separate RED-then-GREEN commit sequence, so each task landed as a single feat commit containing both the tests and the implementation they verify._

## Files Created/Modified
- `scripts/test_pi_hw.py` (267 lines) - Standalone Pi bring-up probe: candidate pin scan, edge-deduped press detection, display-check + pin-scan LCD screens, CLI (`--pins`/`--pull-down`/`--dc`/`--rst`/`--no-display`), poll/redraw loop, exit summary
- `tests/test_pi_hw.py` (175 lines) - 10 hardware-free unit tests covering scan-skip, edge dedup, readout composition/history-cap/placeholder, bounce-time defaults, summary formatting, and arg parsing

## Decisions Made
None - plan executed exactly as written. All code blocks in 09-01-PLAN.md's `<action>` sections were used verbatim.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered
None. `gpiozero`/`gpiozero.exc.GPIOZeroError` import cleanly on this Windows dev machine (confirmed before starting), so no pin-factory mocking beyond the plan's own `FakeButton`/`button_factory` parameter was needed.

## Known Stubs
None. The script is a complete, runnable diagnostic tool — no placeholder logic, hardcoded empty data, or "coming soon" text. It has not yet been *run against real hardware* (that is 09-02/09-03's job, which will consume this plan's output to confirm real BCM pin values in `spr_tool/pi_config.py`), but that is explicitly out of this plan's scope per its objective.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- `scripts/test_pi_hw.py` is ready to run on the real Pi Zero (per its own docstring: `~/spr-tool-venv/bin/python3 scripts/test_pi_hw.py`) to produce the real BCM pin numbers that unblock Phase 8's paused 08-07 Task 3 checkpoint.
- Plans 09-02 and 09-03 (per the phase's plan list) depend on this script existing and are expected to cover the hardware-gated run + `pi_config.py` confirmation.
- No blockers.

---
*Phase: 09-rpi-button-and-lcd-test-script*
*Completed: 2026-07-31*
