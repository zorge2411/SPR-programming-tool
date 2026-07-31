---
phase: 09-rpi-button-and-lcd-test-script
plan: 03
subsystem: infra
tags: [gpiozero, raspberry-pi, gpio, config, regression-test]

# Dependency graph
requires:
  - phase: 09-rpi-button-and-lcd-test-script (Plan 09-02)
    provides: Hardware-confirmed BCM pin numbers from the physical bring-up run on 2026-07-31 (09-02-SUMMARY.md)
provides:
  - Real, hardware-confirmed BCM pin constants in spr_tool/pi_config.py (BUTTON_A_PIN=21, BUTTON_B_PIN=20, DPAD_UP_PIN=5, DPAD_DOWN_PIN=16, DPAD_LEFT_PIN=13, DPAD_RIGHT_PIN=6, DISPLAY_GPIO_DC=22, DISPLAY_GPIO_RST=27)
  - Regression guard tests preventing the GPIO-23 class of pin-collision bug and SPI-bus collisions
  - Satisfaction of Phase 8's 08-07 Task 3 step 1 (pin confirmation), unblocking that paused checkpoint
affects: [08-raspberry-pi-deployment]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "pi_config.py as the single hardware-confirmed source of truth for GPIO pin numbers, with dated provenance comments pointing at the discovering script and evidence summary"

key-files:
  created: []
  modified:
    - spr_tool/pi_config.py
    - spr_tool/pi_buttons.py
    - spr_tool/pi_display.py
    - tests/test_pi_hw.py

key-decisions:
  - "DC/RST confirmed as 22/27 (a working alternate pair), not the old 23/24 placeholders — used the 'DC/RST confirmed' comment branch verbatim per 09-02-SUMMARY.md's verdict."
  - "D-pad Left/Right both have physical keys on this HAT (pins 13 and 6) — neither constant was set to None."

patterns-established:
  - "GPIO pin constants module carries a dated 'CONFIRMED against the physical unit' docstring plus a pointer to the discovering script (scripts/test_pi_hw.py) and evidence file (09-02-SUMMARY.md), instead of ad hoc placeholder comments."

requirements-completed: [D-08]

# Metrics
duration: 22min
completed: 2026-07-31
---

# Phase 09 Plan 03: Write confirmed pins into pi_config.py + guard tests Summary

**Replaced all six placeholder BCM pin guesses in `spr_tool/pi_config.py` with hardware-confirmed values from Plan 09-02's physical bring-up, and added three regression tests (D-08) that fail if any two GPIO constants ever collide or a button pin lands on the SPI bus.**

## Performance

- **Duration:** 22 min
- **Started:** 2026-07-31T06:31:00Z (approx, from prior commit e8eb550)
- **Completed:** 2026-07-31T06:53:07Z
- **Tasks:** 2/2
- **Files modified:** 4

## Accomplishments
- `spr_tool/pi_config.py` now holds real, hardware-confirmed BCM pin numbers (BUTTON_A_PIN=21, BUTTON_B_PIN=20, DPAD_UP_PIN=5, DPAD_DOWN_PIN=16, DPAD_LEFT_PIN=13, DPAD_RIGHT_PIN=6, DISPLAY_GPIO_DC=22, DISPLAY_GPIO_RST=27), with a dated docstring stating they are CONFIRMED and pointing at `scripts/test_pi_hw.py` and 09-02-SUMMARY.md.
- All "placeholder, hardware-gated", "TBD", and "Open Q1" language removed from `spr_tool/pi_config.py`, `spr_tool/pi_buttons.py`, and `spr_tool/pi_display.py`.
- Three new guard tests appended to `tests/test_pi_hw.py`: no-placeholder-language check, GPIO pin uniqueness check (the GPIO-23 class of bug), and button-pin/SPI-bus collision check.
- Full test suite green: 177 passed, 2 skipped (pre-existing Windows symlink-privilege accommodation) — no regressions from the pin-value change.
- Phase 8's 08-07 Task 3 step 1 (pin confirmation) is now satisfied.

## Task Commits

Each task was committed atomically:

1. **Task 1: Write confirmed pin values into pi_config.py** - `a443278` (feat)
2. **Task 2: Guard tests + clear stale placeholder language from pi_buttons.py and pi_display.py** - `f613da4` (test)

_Note: Task 2 combined a docstring-only edit to pi_buttons.py/pi_display.py with test-file additions in a single commit, matching the plan's `<files>` grouping for that task._

## Files Created/Modified
- `spr_tool/pi_config.py` - Rewrote module docstring and both pin blocks with hardware-confirmed BCM values, dated provenance, and no placeholder language.
- `spr_tool/pi_buttons.py` - Updated one stale docstring sentence to state pins are confirmed via `scripts/test_pi_hw.py`; no executable line changed.
- `spr_tool/pi_display.py` - Updated `create_device()`'s docstring sentence to state DC/RST pins are confirmed via `scripts/test_pi_hw.py`; no executable line changed.
- `tests/test_pi_hw.py` - Appended `test_pi_config_has_no_placeholder_language`, `test_pi_config_gpio_pins_are_unique`, `test_button_pins_never_collide_with_spi_bus`.

## Decisions Made
- DC/RST confirmed as 22/27 (a working alternate pair, per 09-02-SUMMARY.md's verdict), not the original 23/24 placeholders — used the plan's "DC/RST confirmed" comment-block branch verbatim.
- D-pad Left/Right both have physical keys on this HAT (pins 13 and 6 respectively) — neither constant was set to `None`; both remain commented "reserved/unused by the appliance (08-UI-SPEC.md)" since `pi_buttons.py` still never constructs them.

## Deviations from Plan

None - plan executed exactly as written. All acceptance criteria (placeholder/TBD/Open-Q1 grep counts, docstring provenance counts, pin-value prints, non-pin-constant integrity checks, guard-test presence, and docstring-only diff scope for pi_buttons.py/pi_display.py) were verified and passed before each commit.

## Issues Encountered
None.

## User Setup Required
None - no external service configuration required.

## Next Phase Readiness
- `spr_tool/pi_config.py` is field-ready with real, hardware-confirmed pin values; the appliance is no longer running a guessed pinout in source.
- Phase 8's 08-07 Task 3 step 1 (pin confirmation) is satisfied — that paused checkpoint can resume at step 2 (redeploy to the Pi, restart the `spr-tool-pi` systemd service with the corrected `pi_config.py`, and continue the remaining hardware bring-up steps: idempotent redeploy, D-pad/display re-check, radio USB smoke test, D-05 confirm-gate check, boot-to-UI test).
- Phase 9's own scope (test_pi_hw.py implementation, hardware bring-up, and pin-value write-back) is now complete across Plans 09-01/09-02/09-03.

---
*Phase: 09-rpi-button-and-lcd-test-script*
*Completed: 2026-07-31*

## Self-Check: PASSED

- FOUND: spr_tool/pi_config.py
- FOUND: tests/test_pi_hw.py
- FOUND: .planning/phases/09-rpi-button-and-lcd-test-script/09-03-SUMMARY.md
- FOUND: a443278
- FOUND: f613da4
