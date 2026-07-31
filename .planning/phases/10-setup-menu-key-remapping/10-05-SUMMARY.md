---
phase: 10-setup-menu-key-remapping
plan: 05
subsystem: pi_ui
tags: [mapping-aware, state-machine, power-off, pi-appliance]
dependency_graph:
  requires: [10-03, 10-04]
  provides: [STATE_SETUP, STATE_LEARN_CAPTURE, STATE_RESET_FEEDBACK, STATE_POWER_OFF_CONFIRM, STATE_SHUTTING_DOWN, mapping-aware-dispatch, power-off-flow]
  affects: [spr_tool/pi_ui.py, tests/test_pi_ui.py]
tech_stack:
  added: []
  patterns:
    - mapping-aware Confirm/Cancel via PiButtons.confirm_pressed()/cancel_pressed()
    - single-gate discipline (wait_for_confirm used twice, one PiButtons method)
    - pi_power injectable seam for safe test isolation
key_files:
  created: []
  modified:
    - spr_tool/pi_ui.py
    - tests/test_pi_ui.py
decisions:
  - "D-12 global: every dismiss/nav Confirm/Cancel in pi_ui resolves via PiButtons.confirm_pressed()/cancel_pressed(), not hardcoded button_a.is_pressed/button_b.is_pressed"
  - "wait_for_confirm call sites = 2 (upload + power-off), both routing through the one PiButtons method — single-gate discipline preserved (decision 43 carried forward)"
  - "Power Off confirm reuses wait_for_confirm() — no bespoke poll loop (anti-pattern avoided)"
  - "STATE_SETUP/LEARN_CAPTURE/RESET_FEEDBACK defined as shared contract for 10-06 — render/step dispatch for those states deferred to 10-06"
metrics:
  duration_s: 600
  completed_date: "2026-07-31"
  tasks_completed: 3
  tasks_total: 3
  files_changed: 2
---

# Phase 10 Plan 05: Mapping-Aware PiApp Dispatch + Power Off Flow Summary

Globally convert PiApp's Confirm/Cancel/dismiss logic to resolve via the active mapping (D-12 applies to ALL sites, not just the upload gate), route the two new 5-item Home Menu entries, and deliver the complete Power Off flow (S7 Confirm reusing wait_for_confirm(), S7a calling pi_power.poweroff()) with all shared state constants for 10-06.

## Tasks Completed

| # | Task | Commit | Files |
|---|------|--------|-------|
| 1 | State constants + mapping-aware nav/dismiss + dynamic S1 footer | 165ab2f | spr_tool/pi_ui.py, tests/test_pi_ui.py |
| 2 | Home Menu 5-item routing to Setup + Power Off | dad73d8 | spr_tool/pi_ui.py, tests/test_pi_ui.py |
| 3 | Power Off flow — S7 confirm gate reuse + S7a shutdown call | 7db3e26 | spr_tool/pi_ui.py, tests/test_pi_ui.py |

## What Was Built

**State constants (shared contract for 10-06):**
- `STATE_SETUP = "S6"`, `STATE_LEARN_CAPTURE = "S6a"`, `STATE_RESET_FEEDBACK = "S6b"`
- `STATE_POWER_OFF_CONFIRM = "S7"`, `STATE_SHUTTING_DOWN = "S7a"`

**Mapping-aware dispatch (D-12 — global conversion):**
- `_poll_nav_input()`: `button_a.is_pressed` → `buttons.confirm_pressed()`
- `_poll_nav_input_with_b()`: `button_b.is_pressed` → `buttons.cancel_pressed()`
- `_handle_error_input()`, `_handle_no_firmware_input()`, `_handle_upload_result_input()`: any-dismiss sites converted from `button_a.is_pressed or button_b.is_pressed` to `confirm_pressed() or cancel_pressed()`
- `_handle_upload_confirm_input()`: NOT changed — already routes through `wait_for_confirm()`

**Dynamic S1 footer:** `confirm_label`/`cancel_label` resolved from `pi_config.BUTTON_PIN_LABELS[self.buttons.confirm_pin()]` before calling `render_upload_confirm()`

**Home Menu routing:**
- Row 3 → `STATE_SETUP` + reset `setup_index = 0`
- Row 4 → `STATE_POWER_OFF_CONFIRM`
- `setup_index = 0` added to `__init__` as shared cursor contract for 10-06

**Power Off flow (S7/S7a):**
- `_render`: `STATE_POWER_OFF_CONFIRM` → `render_power_off_confirm(d, confirm_label, cancel_label)` (dynamic labels, same pattern as S1)
- `_render`: `STATE_SHUTTING_DOWN` → `render_shutting_down(d)` (frozen final frame)
- `_step`: dispatch to `_handle_power_off_confirm_input()` and `_handle_shutting_down()`
- `_handle_power_off_confirm_input()`: calls `wait_for_confirm(timeout=None)` — same gate as upload confirm; Confirm → S7a, Cancel → HOME
- `_handle_shutting_down()`: calls `pi_power.poweroff()` via injectable seam (D-16)

**FakeButtons extended** with full PiButtons API: 6 action buttons, `_confirm_pin`/`_cancel_pin` (default A=21/B=20), `confirm_pressed()`, `cancel_pressed()`, `confirm_pin()`, `cancel_pin()`, `wait_for_confirm()`, `set_mapping()`, `reset_to_defaults()`, `action_button_pins()`

**New tests (6 added):**
- `test_home_menu_select_uses_mapped_confirm`: Start-remapped confirm selects Diagnostics row
- `test_home_row3_enters_setup`: menu_index=3 → STATE_SETUP
- `test_home_row4_enters_power_off_confirm`: menu_index=4 → STATE_POWER_OFF_CONFIRM
- `test_power_off_confirm_yes_transitions_to_shutting_down`: wait_for_confirm True → S7a
- `test_power_off_confirm_cancel_returns_home`: wait_for_confirm False → HOME
- `test_shutting_down_calls_poweroff`: pi_power.poweroff called once

## Verification Results

```
python -m pytest tests/test_pi_ui.py -q
20 passed in 0.83s  (was 14 before this plan — 6 new tests added)

grep -c "wait_for_confirm" spr_tool/pi_ui.py
2  (upload gate + power-off gate, both via PiButtons.wait_for_confirm())

grep -c "buttons.confirm_pressed\|buttons.cancel_pressed" spr_tool/pi_ui.py
5  (>= 4 required)

grep -c "button_a.is_pressed or self.buttons.button_b.is_pressed" spr_tool/pi_ui.py
0  (all dismiss sites converted)
```

Full suite: 196 passed, 2 skipped (symlink privilege on Windows — pre-existing).

## Deviations from Plan

None — plan executed exactly as written. The worktree required a `git merge master` at execution start to pull in Phase 8-10 source files that didn't exist in the worktree's base commit; this is a normal parallel-agent initialization step, not a deviation from the plan's scope.

## Known Stubs

None. All new behavior is fully wired:
- S7 Power Off Confirm renders live dynamic labels and uses wait_for_confirm() gate
- S7a Shutting Down calls pi_power.poweroff() via the real injectable seam
- STATE_SETUP/LEARN_CAPTURE/RESET_FEEDBACK are constants only (render/step dispatch deferred to 10-06 by design, not stubs — plan explicitly states this)

## Self-Check: PASSED

Files exist:
- FOUND: spr_tool/pi_ui.py (modified)
- FOUND: tests/test_pi_ui.py (modified)
- FOUND: .planning/phases/10-setup-menu-key-remapping/10-05-SUMMARY.md

Commits exist:
- 165ab2f feat(10-05): add state constants, mapping-aware nav/dismiss, dynamic S1 footer
- dad73d8 feat(10-05): route Home Menu rows 3+4 to Setup and Power Off Confirm states
- 7db3e26 feat(10-05): add Power Off flow — S7 confirm gate reuse + S7a shutdown call
