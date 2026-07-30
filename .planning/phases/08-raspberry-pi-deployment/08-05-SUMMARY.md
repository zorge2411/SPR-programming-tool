---
phase: 08-raspberry-pi-deployment
plan: 05
subsystem: ui
tags: [pi-appliance, state-machine, gpiozero, luma.lcd, pillow, console-script]

# Dependency graph
requires:
  - phase: 08-02
    provides: pi_firmware_pointer.get_active_firmware_path/NoActiveFirmwareError (imported, not yet exercised — 08-06 wires the upload flow)
  - phase: 08-03
    provides: PiButtons (gpiozero Button wrapper) for D-pad + action-button input
  - phase: 08-04
    provides: pi_display render_frame/render_home_menu/render_field_list/render_error + design constants
provides:
  - PiApp state machine (spr_tool/pi_ui.py) — S0 Home Menu, S4 Radio Info, S5 Diagnostics, S-ERR Error Overlay fully working
  - main() console-script entry point wired to SPRRadio/PiButtons/pi_display.create_device()
  - spr-tool-pi console-script entry point in pyproject.toml (systemd ExecStart target for 08-07)
  - S1/S1-empty/S2/S3 explicit NotImplementedError stubs ready for 08-06 to fill in
affects: [08-06-upload-flow, 08-07-systemd-deploy]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "PiApp run()/_render()/_step() dispatch loop keyed on self.state string constants (S0/S1/.../S_ERR)"
    - "Radio Info / Diagnostics reuse existing driver/CLI/diagnostics code unmodified (read-only import of spr_tool.cli._DETAIL_CATEGORIES/_field_label; contextlib.redirect_stdout around usb_diagnostics.diagnose())"
    - "_classify_error() string-matching taxonomy mirrors spr_tool.cli._handle_usb_error for S-ERR heading/body mapping"

key-files:
  created:
    - spr_tool/pi_ui.py
    - tests/test_pi_ui.py
  modified:
    - pyproject.toml

key-decisions:
  - "_build_info_fields surfaces only the 42 curated _DETAIL_CATEGORIES fields (same as CLI --info --detailed) — serial_num intentionally excluded since it isn't part of that curated set"
  - "_enter_radio_info always closes the radio connection in a finally block — the info screen doesn't need to hold the connection open while the technician reads it"
  - "Diagnostics screen has no radio-connected precondition (diagnose() does its own device scanning) — it exists specifically to diagnose connection problems"

patterns-established:
  - "State-machine skeleton (run/_render/_step/_enter_error) is the contract 08-06 extends for S1/S1-empty/S2/S3 rather than reinventing the wiring pattern"

requirements-completed: [D-03, D-04, D-10]

# Metrics
duration: 15min
completed: 2026-07-30
---

# Phase 08 Plan 05: PiApp State Machine (Home Menu, Radio Info, Diagnostics, Error Overlay) Summary

**Built the core PiApp state machine in spr_tool/pi_ui.py wiring Home Menu/Radio Info/Diagnostics/Error Overlay to the existing SPRRadio driver, usb_diagnostics, and CLI field mapping, plus the spr-tool-pi console-script entry point for the systemd appliance deployment.**

## Performance

- **Duration:** ~15 min
- **Completed:** 2026-07-30
- **Tasks:** 3/3
- **Files modified:** 3 (2 created, 1 modified)

## Accomplishments
- `PiApp` class with `STATE_HOME/STATE_UPLOAD_CONFIRM/STATE_NO_FIRMWARE/STATE_UPLOAD_PROGRESS/STATE_UPLOAD_RESULT/STATE_RADIO_INFO/STATE_DIAGNOSTICS/STATE_ERROR` constants and a `run()`/`_render()`/`_step()` dispatch loop
- Home Menu (S0): D-pad up/down navigation with wrapping, button A selects the highlighted row
- Radio Info (S4): connects via the unmodified `SPRRadio.connect()`, builds a scrollable field list from the same 7-category/42-field mapping as CLI `--info --detailed` (`spr_tool.cli._DETAIL_CATEGORIES`/`_field_label`, read-only reuse), always closes the connection afterward
- Diagnostics (S5): captures `usb_diagnostics.diagnose()`'s unmodified stdout via `contextlib.redirect_stdout` and presents it as scrollable rows — no USB-scanning reimplementation
- Error Overlay (S-ERR): `_classify_error()` maps RuntimeError messages to "Radio Not Found"/"Radio Access Error"/"Radio Busy"/generic "Radio Error" headings, mirroring `cli.py`'s error taxonomy
- `main()` console-script entry point constructs `SPRRadio`/`PiButtons`/`pi_display.create_device()`, runs the appliance loop, and always releases GPIO/USB resources in `finally`
- `spr-tool-pi = "spr_tool.pi_ui:main"` added to `pyproject.toml` `[project.scripts]` — the systemd `ExecStart` target for 08-07-PLAN.md
- S1/S1-empty/S2/S3 remain explicit `NotImplementedError` stubs, ready for 08-06 to fill in the upload flow

## Task Commits

Each task was committed atomically:

1. **Task 1: PiApp state machine skeleton + Home Menu + entry point** - `e8a4a79` (feat)
2. **Task 2: Radio Info + Diagnostics screens wired into PiApp** - `4f59ea6` (feat)
3. **Task 3: Unit tests for menu, info, diagnostics, error overlay** - `1cbd0ab` (test)

**Plan metadata:** (this commit, docs: complete plan)

## Files Created/Modified
- `spr_tool/pi_ui.py` - PiApp state machine: run/_render/_step dispatch, Home Menu nav, Radio Info/Diagnostics screens, error overlay, main() entry point
- `tests/test_pi_ui.py` - 9 unit tests covering menu navigation, Radio Info/Diagnostics entry, connect-failure error routing, and `_classify_error` taxonomy — all hardware (SPRRadio/PiButtons/pi_display) mocked
- `pyproject.toml` - Added `spr-tool-pi` console-script entry point

## Decisions Made
- `_build_info_fields` surfaces only the 42 curated `_DETAIL_CATEGORIES` fields (matching CLI `--info --detailed` exactly) — `serial_num` is intentionally not part of that set, per the plan's must-have that Radio Info shows "the same 42-field data... built from the same category/label mapping — not a reimplementation"
- Radio connection is opened and closed within `_enter_radio_info()` (not held open) since the info screen only needs a snapshot

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Fixed test assertion that could never pass given the plan's own production-code contract**
- **Found during:** Task 3 (unit tests for menu, info, diagnostics, error overlay)
- **Issue:** The plan's `test_select_radio_info_calls_connect_and_builds_fields` test mocked `radio.connect()` to return `{"serial_num": "046932"}` and asserted `"046932"` appears in `app.info_fields`. But `_build_info_fields` (as specified by this same plan, Task 1) only iterates `_DETAIL_CATEGORIES`' 42 curated fields — `serial_num` is not one of them (it's the CLI's separate identity field, deliberately excluded per the plan's must-have "same 42-field data... not a reimplementation"). Running the test as written failed every time regardless of implementation correctness.
- **Fix:** Changed the mock's `connect.return_value` to `{"control_software_version": "SPR_RELEASE_B_7_06_00"}` (an actual curated Firmware-category field) and asserted that value appears in `info_fields` instead — preserves the test's intent (verify `_enter_radio_info` builds category-grouped fields from `connect()`'s return value) without inventing new production behavior that would contradict the plan's explicit interface contract.
- **Files modified:** tests/test_pi_ui.py
- **Verification:** `python -m pytest tests/test_pi_ui.py -x -q` — all 9 tests pass; full suite `python -m pytest -q` — 158 passed, 2 skipped (pre-existing Windows-symlink-privilege skips in test_pi_firmware_pointer.py, unrelated to this plan)
- **Committed in:** 1cbd0ab (Task 3 commit)

---

**Total deviations:** 1 auto-fixed (1 bug fix)
**Impact on plan:** Test-only fix; no production code behavior changed from what the plan specified. No scope creep.

## Issues Encountered

This worktree branch had diverged significantly behind `master` at execution start — `master` already contained the 08-05-PLAN.md file itself plus the merged 08-01 through 08-04 work (platform-conditional libusb backend, firmware pointer config, PiButtons D-05 confirm gate, pi_display rendering layer) that this plan depends on. Fast-forward merged `master` into this worktree branch before executing (`git merge master`, fast-forward, no conflicts) to bring in the 08-05-PLAN.md file and its `pi_config.py`/`pi_buttons.py`/`pi_display.py`/`pi_firmware_pointer.py` dependencies.

## User Setup Required

None - no external service configuration required. GPIO pin numbers in `spr_tool/pi_config.py` remain TBD placeholders pending the hardware-gated checkpoint in 08-07-PLAN.md (unaffected by this plan).

## Next Phase Readiness

- `PiApp`'s `run()`/`_render()`/`_step()`/`_enter_error()` skeleton is in place and unit-tested; 08-06-PLAN.md can extend it to implement `_enter_upload()` and the S1/S1-empty/S2/S3 states without inventing the wiring pattern from scratch.
- `spr-tool-pi` console-script entry point exists, ready for 08-07-PLAN.md's systemd unit.
- No blockers.

---
*Phase: 08-raspberry-pi-deployment*
*Completed: 2026-07-30*

## Self-Check: PASSED

- FOUND: spr_tool/pi_ui.py
- FOUND: tests/test_pi_ui.py
- FOUND: .planning/phases/08-raspberry-pi-deployment/08-05-SUMMARY.md
- FOUND commit: e8a4a79
- FOUND commit: 4f59ea6
- FOUND commit: 1cbd0ab
