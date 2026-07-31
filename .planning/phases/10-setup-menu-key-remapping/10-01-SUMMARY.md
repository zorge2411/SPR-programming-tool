---
phase: 10-setup-menu-key-remapping
plan: 01
subsystem: ui
tags: [raspberry-pi, gpio, pi_config, pi_button_map, pi_power, button-remapping, persistence]

# Dependency graph
requires:
  - phase: 09-rpi-button-and-lcd-test-script
    provides: confirmed BCM pin values in pi_config.py (BUTTON_A_PIN=21, BUTTON_B_PIN=20)
provides:
  - Four spare-key pin constants (BUTTON_X_PIN=15, BUTTON_Y_PIN=12, BUTTON_START_PIN=19, BUTTON_SELECT_PIN=26) in pi_config.py
  - BUTTON_PIN_LABELS dict mapping all 6 action-button BCM pins to HAT label strings
  - pi_button_map.py with load_mapping/save_mapping/default_mapping + D-09 fallback + D-10 distinct-button invariant
  - pi_power.py with injectable poweroff() shutdown seam (no sudo, no D-Bus dep)
affects: [10-02, 10-03, 10-04, 10-05, 10-06, 10-07, 08-07]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "tmp_path pytest override for file-based modules (mirrors pi_firmware_pointer pattern)"
    - "Atomic JSON write via .tmp sibling + replace() for SD-card-safe persistence"
    - "Broad except (OSError, ValueError, KeyError, TypeError) for silent D-09 fallback"
    - "Injectable subprocess seam: monkeypatch pi_power.subprocess.run in tests"

key-files:
  created:
    - spr_tool/pi_button_map.py
    - spr_tool/pi_power.py
    - tests/test_pi_button_map.py
    - tests/test_pi_power.py
  modified:
    - spr_tool/pi_config.py
    - tests/test_pi_hw.py

key-decisions:
  - "json.JSONDecodeError subclasses ValueError — broad except covers all JSON/key/type errors without explicit JSONDecodeError catch"
  - "No jsonschema/pydantic dependency — stdlib json + len(except) check sufficient for the 3-field mapping (D-10 research anti-pattern avoided)"
  - "poweroff() uses subprocess.run not D-Bus/pydbus — simpler, polkit authorizes via org.freedesktop.login1 same path"
  - "BUTTON_PIN_LABELS keyed by BCM int, not string label — callers do pi_config.BUTTON_PIN_LABELS[pin] for O(1) lookup at render time"

patterns-established:
  - "Spare-key pins follow same 'Confirmed on hardware' comment voice as BUTTON_A/B_PIN"
  - "All downstream Phase 10 modules import spare-key pins by name (BUTTON_X_PIN etc.) from pi_config to avoid magic numbers"

requirements-completed: [D-02, D-07, D-08, D-09, D-10, D-16]

# Metrics
duration: 3min
completed: 2026-07-31
---

# Phase 10 Plan 01: Foundation Modules Summary

**Spare-key pin constants (X=15, Y=12, Start=19, Select=26), BUTTON_PIN_LABELS lookup, atomic JSON button-mapping persistence (D-09/D-10), and injectable systemctl poweroff seam added as the leaf layer for all Phase 10 waves**

## Performance

- **Duration:** ~3 min
- **Started:** 2026-07-31T12:17:27Z
- **Completed:** 2026-07-31T12:20:28Z
- **Tasks:** 3/3
- **Files modified:** 6

## Accomplishments

- Added 4 spare-key BCM pin constants and `BUTTON_PIN_LABELS` dict to `pi_config.py`; extended 2 existing guard tests and added 1 new label-coverage test — all green
- Created `pi_button_map.py` (TDD): `load_mapping` validates confirm/cancel against the 6-pin pool, rejects duplicates (D-10), silently falls back to A/B defaults on any error (D-09), `save_mapping` writes atomically via `.tmp` rename (Pitfall 3), creates parent dir (D-07)
- Created `pi_power.py`: single injectable `poweroff()` shelling out to `systemctl poweroff` (no sudo, no D-Bus dependency), fully monkeypatchable for unit tests (D-16)

## Task Commits

Each task was committed atomically:

1. **Task 1: Add spare-key pins + BUTTON_PIN_LABELS + collision guard to pi_config.py** - `d0b1a19` (feat)
2. **Task 2 RED: Failing tests for pi_button_map** - `c836e90` (test)
3. **Task 2 GREEN: Implement pi_button_map load/save/validate** - `789f5fa` (feat)
4. **Task 3: Create injectable pi_power.py shutdown seam** - `d191bb7` (feat)

**Plan metadata:** (docs commit follows)

_Note: Task 2 used TDD with separate RED (test) and GREEN (feat) commits._

## Files Created/Modified

- `spr_tool/pi_config.py` - Added BUTTON_X/Y/START/SELECT_PIN constants + BUTTON_PIN_LABELS dict
- `spr_tool/pi_button_map.py` - New: load_mapping / save_mapping / default_mapping with D-09 fallback + D-10 invariant
- `spr_tool/pi_power.py` - New: injectable poweroff() seam
- `tests/test_pi_hw.py` - Extended 2 guard tests to include 4 spare pins; added label-coverage test
- `tests/test_pi_button_map.py` - New: 10 tests covering all behavior cases
- `tests/test_pi_power.py` - New: 1 test confirming subprocess.run call signature

## Decisions Made

- `json.JSONDecodeError` subclasses `ValueError` — the broad `except (OSError, ValueError, KeyError, TypeError)` in `load_mapping` covers all JSON/key/type failures without needing an explicit `JSONDecodeError` catch, making the fallback surface minimal and robust.
- No `jsonschema` or `pydantic` dependency added — the mapping has only 2 fields; a single `confirm == cancel` check plus pool membership validates all D-10 invariants with zero new dependencies.
- `poweroff()` uses `subprocess.run` not `dbus-python` / `pydbus` — polkit authorizes `systemctl poweroff` through the same `org.freedesktop.login1` path as a direct D-Bus `PowerOff()` call, so adding a D-Bus library would be pure complexity with no benefit.

## Deviations from Plan

None — plan executed exactly as written.

## Issues Encountered

None. The worktree was initialized on an older commit; fast-forward merged from master before execution to pick up Phase 9's confirmed pin values in `pi_config.py`.

## User Setup Required

None — no external service configuration required.

## Next Phase Readiness

- `pi_config.BUTTON_X_PIN`, `BUTTON_Y_PIN`, `BUTTON_START_PIN`, `BUTTON_SELECT_PIN` and `BUTTON_PIN_LABELS` are available for 10-02 onward
- `pi_button_map.load_mapping` / `save_mapping` ready for the Setup Menu screen (10-03) and the Home Menu footer (10-02)
- `pi_power.poweroff` ready for the Power Off Confirm screen (10-04)
- 26 new tests green; full suite still passing

---
*Phase: 10-setup-menu-key-remapping*
*Completed: 2026-07-31*
