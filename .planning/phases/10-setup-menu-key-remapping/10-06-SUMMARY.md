---
phase: 10
plan: "06"
subsystem: pi-ui
tags: [setup-menu, learn-capture, key-remapping, state-machine, d10-conflict]
dependency_graph:
  requires: [10-05]
  provides: [setup-ux-complete]
  affects: [pi_ui.py, tests/test_pi_ui.py]
tech_stack:
  added: []
  patterns: [module-level-time-import-for-monkeypatching, d10-conflict-tuple-state]
key_files:
  created: []
  modified:
    - spr_tool/pi_ui.py
    - tests/test_pi_ui.py
decisions:
  - "import time at module level so monkeypatch.setattr('spr_tool.pi_ui.time.sleep', ...) works in tests"
  - "learn_conflict stored as (label_str, role_str) tuple to pass both values to render_learn_capture in one read"
metrics:
  duration_s: 900
  completed_date: "2026-07-31"
  tasks_completed: 3
  files_changed: 2
---

# Phase 10 Plan 06: Setup Menu + Learn Capture UX Summary

Setup Menu (S6), Learn Capture (S6a), D-10 conflict re-prompt, and Reset Feedback (S6b) wired into PiApp state machine with 9 new tests — all green.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Setup Menu (S6) render + navigation + row activation | 6af7572 | spr_tool/pi_ui.py, tests/test_pi_ui.py |
| 2 | Learn Capture (S6a) — poll action buttons, apply + persist | 06b0aee | spr_tool/pi_ui.py, tests/test_pi_ui.py |
| 3 | D-10 conflict re-prompt + Reset Feedback (S6b) auto-transition | 285bc1d | spr_tool/pi_ui.py, tests/test_pi_ui.py |

## Implementation Details

### Task 1 — Setup Menu (S6)

Added to `spr_tool/pi_ui.py`:
- `import time` at module level (removes local imports from `_poll_nav_input` / `_poll_nav_input_with_b`; enables `monkeypatch.setattr("spr_tool.pi_ui.time.sleep", ...)` in tests)
- `self.learn_role = None` and `self.learn_conflict = None` instance attrs in `__init__`
- `_render` STATE_SETUP branch: resolves `confirm_label`/`cancel_label` from `pi_config.BUTTON_PIN_LABELS` then calls `pi_display.render_setup_menu`
- `_step` STATE_SETUP branch dispatches to `_handle_setup_input()`
- `_handle_setup_input()`: D-pad up/down over 3 rows, confirm activates row (→ `_enter_learn_capture` or reset), cancel returns to Home
- `_enter_learn_capture(role)`: sets `learn_role`, clears `learn_conflict`, enters `STATE_LEARN_CAPTURE`

Tests added: `test_setup_menu_dpad_down_moves_index`, `test_setup_row0_enters_learn_confirm`, `test_setup_row2_reset_calls_reset_and_shows_feedback`, `test_setup_cancel_returns_home`

### Task 2 — Learn Capture (S6a)

Added to `spr_tool/pi_ui.py`:
- `_render` STATE_LEARN_CAPTURE branch: normal variant when `learn_conflict is None`, conflict variant (passes `conflict_label`/`other_role`) when set
- `_step` STATE_LEARN_CAPTURE branch dispatches to `_handle_learn_capture()`
- `_handle_learn_capture()`: iterates `action_button_pins()` only — D-pad excluded by design; on press: `time.sleep(NAV_POLL_INTERVAL_S)` then `_apply_capture(pin)`
- `_apply_capture(pin)`: determines other-role pin; if `pin != other_pin` → `set_mapping`, clear `learn_conflict`, go to `STATE_SETUP`; else → set `learn_conflict` tuple, stay in `STATE_LEARN_CAPTURE`

Tests added: `test_learn_capture_ignores_dpad`, `test_learn_capture_captures_spare_key`

### Task 3 — D-10 Conflict + Reset Feedback (S6b)

The conflict branch was already complete in `_apply_capture` from Task 2. Task 3 added:
- `_render` STATE_RESET_FEEDBACK branch: calls `pi_display.render_reset_feedback`
- `_step` STATE_RESET_FEEDBACK branch dispatches to `_handle_reset_feedback()`
- `_handle_reset_feedback()`: `time.sleep(1.2)` then `self.state = STATE_SETUP`

Tests added: `test_learn_capture_conflict_reprompts`, `test_learn_capture_valid_after_conflict_clears_flag`, `test_reset_feedback_auto_returns_to_setup` (patches `spr_tool.pi_ui.time.sleep`)

## Verification Results

```
tests/test_pi_ui.py -q: 29 passed
tests/test_pi_ui.py tests/test_pi_buttons.py tests/test_pi_button_map.py tests/test_pi_display.py -q: 75 passed
Full suite: 220 passed, 2 skipped (pre-existing Windows symlink-privilege skips)
```

Acceptance-criteria checks:
- `grep -c "def _handle_setup_input|def _enter_learn_capture" spr_tool/pi_ui.py` → 2
- `grep -c "render_setup_menu" spr_tool/pi_ui.py` → 1
- `grep -c "reset_to_defaults" spr_tool/pi_ui.py` → 1
- `grep -c "def _handle_learn_capture|def _apply_capture" spr_tool/pi_ui.py` → 2
- `grep -c "action_button_pins" spr_tool/pi_ui.py` → 1
- `grep -c "set_mapping" spr_tool/pi_ui.py` → 2
- `grep -c "learn_conflict" spr_tool/pi_ui.py` → 8
- `grep -c "def _handle_reset_feedback" spr_tool/pi_ui.py` → 1
- `grep -c "1.2" spr_tool/pi_ui.py` → 2
- `grep -c "wait_for_confirm" spr_tool/pi_ui.py` → 2 (single-gate discipline unchanged)

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 2 - Missing] import time at module level**
- **Found during:** Task 1
- **Issue:** Plan's `_handle_learn_capture` and `_handle_reset_feedback` used local `import time`, but the test for `_handle_reset_feedback` requires `monkeypatch.setattr("spr_tool.pi_ui.time.sleep", ...)`, which only works when `time` is a module-level attribute of `spr_tool.pi_ui`.
- **Fix:** Added `import time` at module level; removed the local `import time` in `_poll_nav_input` and `_poll_nav_input_with_b` (same module object, no behavior change). New methods use module-level `time` directly.
- **Files modified:** spr_tool/pi_ui.py
- **Commit:** 6af7572

## Known Stubs

None — all three states (S6/S6a/S6b) render live data from the active mapping and invoke real PiButtons methods.

## Self-Check: PASSED

- spr_tool/pi_ui.py: FOUND
- tests/test_pi_ui.py: FOUND
- .planning/phases/10-setup-menu-key-remapping/10-06-SUMMARY.md: FOUND
- Commit 6af7572: FOUND
- Commit 06b0aee: FOUND
- Commit 285bc1d: FOUND
