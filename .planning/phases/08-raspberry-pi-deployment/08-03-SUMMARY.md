---
phase: 08-raspberry-pi-deployment
plan: 03
subsystem: infra
tags: [gpiozero, gpio, buttons, appliance-ui, safety-gate]

# Dependency graph
requires:
  - phase: 08-02
    provides: pi_config.py shared GPIO pin constants (BUTTON_A_PIN, BUTTON_B_PIN, DPAD_UP_PIN, DPAD_DOWN_PIN, BUTTON_BOUNCE_TIME_S)
provides:
  - PiButtons class wrapping gpiozero.Button for buttons A/B and D-pad Up/Down
  - wait_for_confirm() — the sole D-05 physical-button-only upload-confirm gate
affects: [08-05, 08-06, 08-07]

# Tech tracking
tech-stack:
  added: [gpiozero>=2.0]
  patterns:
    - "Physical-only confirm gate isolated in its own class so it is unit-testable without hardware and reusable unchanged by the UI layer"
    - "Fail-safe timeout: gate always resolves to False (cancel) rather than hanging when hardware/buttons don't respond"

key-files:
  created: [spr_tool/pi_buttons.py, tests/test_pi_buttons.py]
  modified: []

key-decisions:
  - "D-pad Left/Right pins are never constructed by PiButtons (not just unused) — matches 08-UI-SPEC.md 'reserved, unused this phase' contract literally at the code level"
  - "wait_for_confirm() polls at 20ms intervals via time.monotonic(), returns True only on button_a.is_pressed, False on button_b.is_pressed or timeout elapsed — no code path exists that could satisfy the True branch from a touchscreen event"

patterns-established:
  - "gpiozero.Button monkeypatched at the module attribute (spr_tool.pi_buttons.Button) in tests, so unit tests run on Windows dev machines with no real GPIO/SPI hardware"

requirements-completed: [D-05]

# Metrics
duration: 3min
completed: 2026-07-30
---

# Phase 08 Plan 03: Physical Button Wrapper (D-05 Confirm Gate) Summary

**PiButtons class wraps gpiozero.Button for A/B/D-pad Up/Down with wait_for_confirm() as the sole, unit-tested, fail-safe physical-only upload-confirm gate (D-05).**

## Performance

- **Duration:** 3 min
- **Started:** 2026-07-30T10:33:30+02:00
- **Completed:** 2026-07-30T10:36:07+02:00
- **Tasks:** 2/2 completed
- **Files modified:** 2 created

## Accomplishments
- `spr_tool/pi_buttons.py` created with `PiButtons` class owning 4 `gpiozero.Button` instances (button_a, button_b, dpad_up, dpad_down), importing pin/bounce-time constants from `pi_config` (08-02)
- `wait_for_confirm(timeout=None)` implemented as the single, provably fail-safe gate: returns `True` only when button A is pressed, `False` on button B press or timeout — never hangs, defaults to cancel on ambiguity
- D-pad Left/Right pins intentionally untouched by this class (no `Button` constructed for them), matching 08-UI-SPEC.md's "reserved, unused this phase" contract at the code level, not just the UI level
- `close()` releases all four owned GPIO resources
- 5 unit tests in `tests/test_pi_buttons.py` cover: button A confirm, button B cancel, fail-safe timeout (not a hang), close() releasing all four buttons, and dpad_left/dpad_right never constructed — all run via a monkeypatched `FakeButton`, no real GPIO/SPI hardware needed

## Task Commits

Each task was committed atomically (TDD RED → GREEN):

1. **Task 1: PiButtons class with D-05 confirm gate** — test commit `37a27b4` (RED, confirmed ImportError before module existed) → implementation commit `88f6d2b` (GREEN, all 5 tests pass)
2. **Task 2: Unit tests for wait_for_confirm gate logic** — covered by the same `37a27b4`/`88f6d2b` pair; the plan's Task 1/Task 2 test+implementation content maps to a single RED/GREEN cycle since both were fully specified together in the plan.

_Note: TDD tasks combined into one RED commit (test file) and one GREEN commit (module file) since the plan specified the exact test file content in Task 2 and exact implementation content in Task 1 as a matched pair._

## Files Created/Modified
- `spr_tool/pi_buttons.py` — `PiButtons` class: GPIO button wrapper, D-05 physical-confirm gate (`wait_for_confirm`), `close()`
- `tests/test_pi_buttons.py` — 5 unit tests using a monkeypatched `FakeButton` stand-in for `gpiozero.Button`

## Decisions Made
None - plan executed exactly as written (code matched the plan's `<action>` blocks verbatim for both files).

## Deviations from Plan

None - plan executed exactly as written. `gpiozero` was not yet installed in this Windows dev environment; installed via `pip install gpiozero` per the plan's own `<verification>` section instructions (not a deviation — explicitly anticipated by the plan).

## Issues Encountered
None.

## User Setup Required

None - no external service configuration required. (Real GPIO pin numbers remain placeholders per `pi_config.py`, to be confirmed during the 08-07 hardware-gated checkpoint — this is expected and already tracked in that module's docstring, not a gap introduced by this plan.)

## Next Phase Readiness
- `PiButtons.wait_for_confirm()` is ready for `pi_ui.py` (08-05/08-06) to call from the S1 Upload Confirm screen as the D-05 gate.
- Full test suite run after this plan: 134 passed, 2 skipped (pre-existing Windows symlink-privilege accommodation from 08-02, unrelated to this plan) — no regressions introduced.

---
*Phase: 08-raspberry-pi-deployment*
*Completed: 2026-07-30*

## Self-Check: PASSED

- FOUND: spr_tool/pi_buttons.py
- FOUND: tests/test_pi_buttons.py
- FOUND commit: 37a27b4 (test)
- FOUND commit: 88f6d2b (feat)
