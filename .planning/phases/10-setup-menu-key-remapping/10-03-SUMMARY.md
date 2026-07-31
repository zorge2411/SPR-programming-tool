---
phase: 10-setup-menu-key-remapping
plan: "03"
subsystem: ui
tags: [gpiozero, pi_buttons, button-mapping, confirm-gate]

# Dependency graph
requires:
  - phase: 10-01
    provides: "pi_button_map.load_mapping/save_mapping/default_mapping; BUTTON_*_PIN + BUTTON_PIN_LABELS in pi_config"
provides:
  - "Six-button PiButtons with mapping-aware confirm/cancel resolution"
  - "confirm_pressed()/cancel_pressed() delegating to active _confirm_pin/_cancel_pin"
  - "set_mapping(role, pin) applying + persisting role immediately"
  - "reset_to_defaults() restoring A/B and persisting (D-11 escape hatch)"
  - "action_button_pins() returning the six assignable BCM pins (for learn-mode)"
  - "wait_for_confirm() as sole mapping-aware confirm gate (D-05/D-12)"
affects:
  - 10-04  # pi_ui setup menu + learn mode will call set_mapping/action_button_pins
  - 10-05  # setup-menu integration tests exercise these methods end-to-end

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Mapping loaded once at PiButtons construction, held in memory (_confirm_pin/_cancel_pin)"
    - "Write-through persistence: set_mapping/reset_to_defaults call save_mapping immediately"
    - "wait_for_confirm remains the single blocking gate; delegates to confirm_pressed()/cancel_pressed()"
    - "Fixture patches pi_button_map.load_mapping for hermetic PiButtons construction in tests"

key-files:
  created: []
  modified:
    - spr_tool/pi_buttons.py
    - tests/test_pi_buttons.py

key-decisions:
  - "All six action-button instances owned by PiButtons; _action_buttons pin-keyed dict resolves mapped Button at runtime (no second dict or lookup outside PiButtons)"
  - "confirm_pressed()/cancel_pressed() are thin wrappers; wait_for_confirm remains the sole blocking gate (STATE decision 43 preserved)"
  - "set_mapping() and reset_to_defaults() both persist immediately via pi_button_map.save_mapping — no deferred flush"
  - "test_wait_for_confirm_follows_remapped_confirm sets _confirm_pin directly to avoid calling save_mapping in the resolution test"

patterns-established:
  - "Pattern: Direct _confirm_pin/_cancel_pin mutation in tests for resolution assertions — avoids save_mapping side-effect"
  - "Pattern: Fixture monkeypatches load_mapping as lambda to guarantee hermetic PiButtons construction independent of ~/.config state"

requirements-completed: [D-02, D-11, D-12]

# Metrics
duration: 5min
completed: 2026-07-31
---

# Phase 10 Plan 03: Mapping-Aware PiButtons Summary

**PiButtons extended to own all six action buttons with mapping-aware confirm/cancel resolution via _action_buttons dict; set_mapping/reset_to_defaults provide write-through D-09 persistence; wait_for_confirm remains the single blocking gate (D-05/D-12)**

## Performance

- **Duration:** 5 min
- **Started:** 2026-07-31T00:30:55Z
- **Completed:** 2026-07-31T00:35:41Z
- **Tasks:** 2 (implemented atomically — same 2 files, committed together)
- **Files modified:** 2

## Accomplishments

- Extended `PiButtons.__init__` to construct `button_x`, `button_y`, `button_start`, `button_select` using BUTTON_*_PIN + BUTTON_BOUNCE_TIME_S from pi_config
- Built `_action_buttons` pin-to-Button dict; loads active mapping once at init via `pi_button_map.load_mapping()`
- Added `confirm_pressed()`/`cancel_pressed()` resolving via `_confirm_pin`/`_cancel_pin`, so the mapping drives every gate check
- Added `set_mapping(role, pin)`, `reset_to_defaults()`, `confirm_pin()`, `cancel_pin()`, `action_button_pins()` — complete public API for pi_ui (waves 3-4)
- Rewrote `wait_for_confirm()` to use `confirm_pressed()`/`cancel_pressed()` — single gate preserved, now mapping-aware
- Updated `close()` to release all eight owned buttons (6 action + dpad_up + dpad_down)
- Extended test suite: hermetic fixture patches `load_mapping`; 11 tests cover construction, close, remapped confirm/cancel, persistence, reset

## Task Commits

Both tasks implemented atomically in the same two files:

1. **Task 1+2: Six-button construction + mapping-aware API** - `035b5ee` (feat)

**Plan metadata:** (see final docs commit)

## Files Created/Modified

- `spr_tool/pi_buttons.py` — Extended with 4 new Button attrs, _action_buttons dict, load_mapping at init, confirm_pressed/cancel_pressed/set_mapping/reset_to_defaults/confirm_pin/cancel_pin/action_button_pins, rewired wait_for_confirm, updated close()
- `tests/test_pi_buttons.py` — Updated fixture to patch load_mapping; 6 new tests added (11 total, up from 5)

## Decisions Made

- **D-43 single-gate preserved**: `wait_for_confirm()` remains the only method that blocks for a destructive confirm; it now delegates to `confirm_pressed()` instead of checking `button_a.is_pressed` directly. No second authorization loop added.
- **Fixture patches load_mapping**: `monkeypatch.setattr("spr_tool.pi_buttons.pi_button_map.load_mapping", lambda: {"confirm": 21, "cancel": 20})` ensures PiButtons construction is hermetic — tests don't depend on `~/.config` contents on the dev host.
- **Direct pin mutation in resolution tests**: `test_wait_for_confirm_follows_remapped_confirm` sets `_confirm_pin = 19` directly rather than calling `set_mapping()`, avoiding a `save_mapping` side-effect inside a non-persistence test.

## Deviations from Plan

None - plan executed exactly as written.

## Issues Encountered

The acceptance criterion `grep -c "pi_button_map.save_mapping" spr_tool/pi_buttons.py` expected 2 (one per method). The initial class docstring mentioned `pi_button_map.save_mapping()` by name, yielding 3. Removed the explicit function name from the docstring so the grep count returns 2; tests still pass.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- `PiButtons` now exposes the full mapping API required by pi_ui (wave 3-4): `confirm_pressed()`, `cancel_pressed()`, `set_mapping()`, `reset_to_defaults()`, `action_button_pins()`
- `wait_for_confirm()` is mapping-aware and still the sole blocking confirm gate — safe to integrate into the setup menu flow
- No blockers for 10-04 (setup menu screen) or 10-05 (learn mode)

---
*Phase: 10-setup-menu-key-remapping*
*Completed: 2026-07-31*
