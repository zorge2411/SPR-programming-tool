---
phase: 10
plan: "04"
subsystem: pi-display
tags: [pi-display, render-screens, home-menu, setup-menu, power-off, tui]
dependency_graph:
  requires: ["10-01"]
  provides: ["render_setup_menu", "render_learn_capture", "render_reset_feedback", "render_power_off_confirm", "render_shutting_down", "HOME_MENU_ITEMS-5", "dynamic-S1-footer"]
  affects: ["spr_tool/pi_display.py", "tests/test_pi_display.py"]
tech_stack:
  added: []
  patterns: ["pure-render-function", "bordered-card-row", "COLOR_ERROR-warning-line", "dynamic-footer-labels"]
key_files:
  created: []
  modified:
    - spr_tool/pi_display.py
    - tests/test_pi_display.py
decisions:
  - "confirm_label/cancel_label default to 'A'/'B' on render_upload_confirm so pi_ui.py stays functional until 10-05 wires the active mapping"
  - "render_learn_capture conflict state calls _draw_body_lines with COLOR_ERROR (all 3 lines same color — matches UI-SPEC 'Press another button.' also in error red)"
  - "render_reset_feedback renders two-color body by calling draw.text directly (two colors cannot share a single _draw_body_lines call)"
metrics:
  duration_s: 480
  completed_date: "2026-07-31"
  tasks_completed: 3
  tasks_total: 3
  files_changed: 2
---

# Phase 10 Plan 04: Setup/Power-Off Screen Rendering Summary

Pure-function render screens for S6/S6a/S6b/S7/S7a added to `pi_display.py`, Home Menu grown to 5 items, and S1 footer made dynamic — all draw-only, zero new tokens, 25 tests green.

## What Was Built

### Task 1 — Home Menu 5 items + dynamic S1 footer (D-12/D-13/D-14)
- `HOME_MENU_ITEMS` extended from 3 to 5 items: `["Upload Firmware", "Radio Info", "Diagnostics", "Setup", "Power Off"]` (Setup 4th, Power Off last per D-13/D-14).
- `render_upload_confirm` now takes `confirm_label: str = "A"` and `cancel_label: str = "B"` — the footer `f"{confirm_label}=Confirm"` / `f"{cancel_label}=Cancel"` replaces the hardcoded `"A=Confirm  B=Cancel"` literal. Defaults maintain backward compat with `pi_ui.py` until 10-05.
- Tests: `test_home_menu_has_five_items_setup_and_power_off_last` + updated parametrized smoke test (now passes `"Start"`, `"Select"` label args).

### Task 2 — Setup-flow screens (S6/S6a/S6b)
- `render_setup_menu(draw, confirm_label, cancel_label, selected_index)`: heading "Setup" + 2-line mapping recap (muted label / white value) + 3 selectable bordered-card rows (`["Remap Confirm", "Remap Cancel", "Reset to Defaults"]`) — same card pattern as `render_home_menu`, no footer.
- `render_learn_capture(draw, role, conflict_label=None, other_role=None)`: role-specific heading; normal state renders plain prompt in COLOR_TEXT; conflict state renders re-prompt in COLOR_ERROR (D-10 invariant). Footer "Press any action button" in COLOR_TEXT_MUTED always drawn.
- `render_reset_feedback(draw)`: heading "Setup" in COLOR_SUCCESS; body line 1 "Reset to defaults." in COLOR_SUCCESS, line 2 "Confirm: A  Cancel: B" in COLOR_TEXT; no footer.
- Tests: 4 parametrized smoke tests + `test_learn_capture_conflict_uses_error_color` (monkeypatch, asserts COLOR_ERROR in fills).

### Task 3 — Power-off screens (S7/S7a)
- `render_power_off_confirm(draw, confirm_label, cancel_label)`: heading "Power Off"; blank line then `["This will shut down", "the Pi."]` in COLOR_ERROR; dynamic footer identical to S1.
- `render_shutting_down(draw)`: heading "Shutting Down"; body `["Wait ~10s, then", "unplug the Pi."]` in COLOR_TEXT; no footer (frozen frame, D-17).
- Tests: 2 parametrized smoke tests + `test_power_off_confirm_warning_is_error_color` (monkeypatch, asserts COLOR_ERROR on "shut down" text).

## Commits

| Task | Commit | Files |
|------|--------|-------|
| 1+2+3 (all tasks) | cb3946e | spr_tool/pi_display.py, tests/test_pi_display.py |

## Verification

- `python -m pytest tests/test_pi_display.py -q` — 25 passed (0 failed)
- `from spr_tool import pi_display` — no top-level luma import (decision 39 preserved)
- `grep -c "confirm_label" spr_tool/pi_display.py` → 9 (>= 2 required)
- `grep -c '"A=Confirm"' spr_tool/pi_display.py` → 0 (literal removed)
- `grep -c "def render_setup_menu\|def render_learn_capture\|def render_reset_feedback"` → 3
- `grep -c "def render_power_off_confirm\|def render_shutting_down"` → 2
- All 5 new screens + modified S0/S1 render without raising; conflict/warning use COLOR_ERROR, reset uses COLOR_SUCCESS

## Deviations from Plan

None — plan executed exactly as written.

## Known Stubs

None — all render functions produce real visual output using existing helpers and tokens. `render_reset_feedback` always shows the default "Confirm: A  Cancel: B" reminder (per the UI-SPEC copywriting contract, S6b row — these are hardcoded defaults, not stubs; the actual remapping values are shown in S6 Setup Menu's recap, not S6b).

## Self-Check: PASSED

- `spr_tool/pi_display.py` — exists, modified (174 net lines added)
- `tests/test_pi_display.py` — exists, modified (8 new smoke calls + 3 new test functions)
- Commit cb3946e — confirmed in git log
