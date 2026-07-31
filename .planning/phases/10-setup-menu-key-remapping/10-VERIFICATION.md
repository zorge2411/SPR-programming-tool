---
phase: 10-setup-menu-key-remapping
verified: 2026-07-31T14:32:57Z
status: passed
score: 17/17 decisions verified (D-01–D-17); 5/5 derived truths verified
---

# Phase 10: Setup menu — remappable button keys Verification Report

**Phase Goal:** Add a Setup menu to the Pi appliance UI that lets a technician remap the
physical action buttons (A, B, and the spare X/Y/Start/Select keys) to their logical roles
at runtime and persist the mapping — while the D-pad keys (Up/Down/Left/Right) remain fixed
for navigation. Also add a physical-confirm-gated "Power Off" Home Menu item for clean
on-device SD-card shutdown.
**Verified:** 2026-07-31T14:32:57Z
**Status:** passed
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | Technician can remap Confirm/Cancel to any of the 6 action buttons via a Setup screen, applied+persisted immediately | ✓ VERIFIED | `pi_ui.py` `_handle_setup_input`/`_handle_learn_capture`/`_apply_capture` → `PiButtons.set_mapping()` → `pi_button_map.save_mapping()`; hardware-checkpoint confirmed live remap of a spare key |
| 2 | D-pad (Up/Down/Left/Right) is never remappable and stays fixed navigation | ✓ VERIFIED | `pi_config.py` has no `BUTTON_PIN_LABELS` entry for D-pad pins; `PiButtons` never puts dpad pins in `_action_buttons`; `action_button_pins()` returns only the 6 action pins; `test_dpad_left_right_not_constructed` still passes; Left/Right never constructed at all |
| 3 | Mapping persists across reboot and redeploy (runtime file outside repo, silent fallback to defaults) | ✓ VERIFIED | `pi_button_map.py` writes atomically to `~/.config/spr-tool/button_map.json` (D-07), falls back silently on missing/corrupt/out-of-pool/duplicate (D-09/D-10); hardware checkpoint confirmed survival across `sudo reboot` |
| 4 | The D-05 upload-confirm gate (and all other Confirm/Cancel/dismiss sites) resolve via the active mapping, physical-buttons-only | ✓ VERIFIED | `wait_for_confirm()` delegates to `confirm_pressed()`/`cancel_pressed()`; `grep -c "wait_for_confirm" pi_ui.py` = 2 (upload + power-off, same single gate, decision 43 preserved); `grep -c "button_a.is_pressed"` = 0 in pi_ui.py; no touch handler exists anywhere |
| 5 | A physical-confirm-gated "Power Off" Home Menu item cleanly shuts the Pi down via a real OS-level command, non-root, with a "wait ~10s" screen first | ✓ VERIFIED | `HOME_MENU_ITEMS` 5th item; `STATE_POWER_OFF_CONFIRM` reuses `wait_for_confirm()`; `STATE_SHUTTING_DOWN` renders then calls `pi_power.poweroff()` → `systemctl poweroff`; polkit rule + deploy.sh install it; hardware checkpoint confirmed clean shutdown with no password prompt |

**Score:** 5/5 truths verified

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `spr_tool/pi_config.py` | 4 spare pins + `BUTTON_PIN_LABELS` | ✓ VERIFIED | `BUTTON_X_PIN=15`, `BUTTON_Y_PIN=12`, `BUTTON_START_PIN=19`, `BUTTON_SELECT_PIN=26`, `BUTTON_PIN_LABELS` dict present and used |
| `spr_tool/pi_button_map.py` | load/save/validate, D-07/D-08/D-09/D-10 | ✓ VERIFIED | `load_mapping`, `save_mapping`, `default_mapping`, `DEFAULT_MAPPING_PATH` all present; atomic tmp+replace write; pool + duplicate validation present |
| `spr_tool/pi_power.py` | injectable `poweroff()` | ✓ VERIFIED | `subprocess.run(["systemctl","poweroff"], check=True)`, no sudo, no D-Bus dep |
| `spr_tool/pi_buttons.py` | 6-button `PiButtons`, mapping-aware confirm/cancel | ✓ VERIFIED | `button_x/y/start/select` constructed; `_action_buttons` dict; `confirm_pressed`/`cancel_pressed`/`set_mapping`/`reset_to_defaults`/`action_button_pins`/`confirm_pin`/`cancel_pin` all present; `wait_for_confirm` single definition |
| `spr_tool/pi_display.py` | 5 new render_* + 5-item `HOME_MENU_ITEMS` + dynamic S1 footer | ✓ VERIFIED | `render_setup_menu`, `render_learn_capture`, `render_reset_feedback`, `render_power_off_confirm`, `render_shutting_down` all present; `HOME_MENU_ITEMS` = 5 ordered items; `render_upload_confirm` takes `confirm_label`/`cancel_label` |
| `spr_tool/pi_ui.py` | mapping-aware dispatch, Setup + Power Off state machine | ✓ VERIFIED | 5 new state constants; `_handle_setup_input`, `_enter_learn_capture`, `_handle_learn_capture`, `_apply_capture`, `_handle_reset_feedback`, `_handle_power_off_confirm_input`, `_handle_shutting_down` all present and wired into `_render`/`_step` dispatch |
| `deploy/polkit/49-spr-tool-poweroff.rules` | JS polkit rule authorizing `peter` | ✓ VERIFIED | Correct `.rules` JS format (not deprecated `.pkla`), grants `org.freedesktop.login1.power-off(-multiple-sessions)` to `subject.user == "peter"`; LF-pinned in `.gitattributes` |
| `deploy/deploy.sh` | Idempotent polkit install + polkitd apt step | ✓ VERIFIED | `polkitd` in apt list (step 3/7); step 6/7 scp+sudo-mv install + `chown root:root`/`chmod 644` + defensive `enable --now \|\| restart`; sudoers NOPASSWD fallback documented (commented) |

### Key Link Verification

| From | To | Via | Status | Details |
|------|-----|-----|--------|---------|
| `pi_button_map.py` | `pi_config.py` | valid-pin pool from `BUTTON_*_PIN` | ✓ WIRED | `_valid_pins()` references all 6 constants |
| `pi_buttons.py` | `pi_button_map.py` | `load_mapping()`@init, `save_mapping()`@set_mapping/reset | ✓ WIRED | Confirmed in `__init__`, `set_mapping`, `reset_to_defaults` |
| `pi_buttons.py` | `self._action_buttons` | pin-keyed dict resolves mapped Button | ✓ WIRED | `confirm_pressed`/`cancel_pressed` index by `_confirm_pin`/`_cancel_pin` |
| `pi_display.py` | `pi_config.BUTTON_PIN_LABELS` | pin→label lookup for dynamic footer/recap | ✓ WIRED | Callers in `pi_ui.py` resolve labels before calling `render_upload_confirm`/`render_setup_menu`/`render_power_off_confirm` |
| `pi_ui.py` | `self.buttons.confirm_pressed`/`cancel_pressed` | nav/dismiss helpers mapping-aware | ✓ WIRED | `_poll_nav_input`, `_poll_nav_input_with_b`, `_handle_error_input`, `_handle_no_firmware_input`, `_handle_upload_result_input`, `_handle_setup_input` all use these |
| `pi_ui.py` | `pi_power.py` | `poweroff()` called after Shutting Down renders | ✓ WIRED | `_handle_shutting_down()` calls `pi_power.poweroff()`, run() renders before stepping (render-then-act, decision 45) |
| `pi_ui.py` | `self.buttons.set_mapping` | valid learn-mode capture applies+persists | ✓ WIRED | `_apply_capture()` valid branch |
| `pi_ui.py` learn capture | `self.buttons.action_button_pins()` | poll only 6 action buttons, ignore D-pad | ✓ WIRED | `_handle_learn_capture()` loop; no `dpad_up`/`dpad_down` reference inside that method |
| `deploy/deploy.sh` | `/etc/polkit-1/rules.d/49-spr-tool-poweroff.rules` | scp to /tmp then sudo mv | ✓ WIRED | Step 6/7; hardware-checkpoint confirmed file present with correct ownership/mode |

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
|----------|---------------|--------|---------------------|--------|
| S6 Setup Menu recap | `confirm_label`/`cancel_label` | `pi_config.BUTTON_PIN_LABELS[self.buttons.confirm_pin()/cancel_pin()]`, pin read from `PiButtons._confirm_pin`/`_cancel_pin` (loaded from `pi_button_map.load_mapping()` at construction, mutated by `set_mapping`) | ✓ FLOWING | ✓ FLOWING — verified end-to-end on hardware: remap persisted to `button_map.json`, recap showed the new label |
| S1/S7 dynamic footer | `confirm_label`/`cancel_label` | Same resolution path as above | ✓ FLOWING | ✓ FLOWING |
| S6a Learn Capture conflict variant | `self.learn_conflict` tuple | Set by `_apply_capture()` from live `cancel_pin()`/`confirm_pin()` comparison, not hardcoded | ✓ FLOWING | ✓ FLOWING — hardware checkpoint observed the D-10 re-prompt live |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| Full test suite green | `python -m pytest -q` | 220 passed, 2 skipped (pre-existing Windows symlink-privilege skips, unrelated to Phase 10) | ✓ PASS |
| Phase-10 test files green | `python -m pytest tests/test_pi_ui.py tests/test_pi_buttons.py tests/test_pi_button_map.py tests/test_pi_display.py tests/test_pi_power.py tests/test_pi_hw.py -q` | 91 passed | ✓ PASS |
| `deploy.sh` syntax valid | `bash -n deploy/deploy.sh` | exits 0 | ✓ PASS |
| Real hardware: 5-item menu, remap, D-10 re-prompt, reboot persistence, reset, power-off (no password prompt) | Human checkpoint (10-07) | All 6 on-device tests passed; polkit primary mechanism worked, sudoers fallback not needed | ✓ PASS (human-verified, reported by orchestrator) |

### Requirements Coverage

No formal REQ-IDs exist for this phase (v1.1 add-on phase). Scope is governed entirely by
`10-CONTEXT.md`'s 17 locked decisions (D-01–D-17). Cross-referencing each against the
codebase:

| Decision | Description | Status | Evidence |
|----------|-------------|--------|----------|
| D-01 | Only Confirm/Cancel are remappable roles; Home-menu select = Confirm | ✓ SATISFIED | `pi_buttons.py` exposes only `confirm`/`cancel` roles in `set_mapping`; `_handle_home_input` row-select fires on `pressed == "a"` from `_poll_nav_input` (mapping-aware confirm) |
| D-02 | Assignable pool = all 6 action buttons (A/B/X/Y/Start/Select) | ✓ SATISFIED | `pi_config.py` 4 new pins; `PiButtons.__init__` constructs all 6; `_action_buttons` dict has 6 entries |
| D-03 | One role per button | ✓ SATISFIED | `set_mapping` assigns exactly one pin per role; D-10 duplicate check prevents overlap |
| D-04 | Learn mode (press-to-assign) | ✓ SATISFIED | `_handle_learn_capture` polls for the next action-button press; hardware-verified |
| D-05 | D-pad ignored during capture | ✓ SATISFIED | `_handle_learn_capture` loops only `action_button_pins()`; no dpad reference in that method |
| D-06 | Apply + persist immediately, no staging | ✓ SATISFIED | `set_mapping`/`reset_to_defaults` call `save_mapping` synchronously, no deferred flush |
| D-07 | Persists to `~/.config/spr-tool/button_map.json`, outside repo | ✓ SATISFIED | `DEFAULT_MAPPING_PATH = Path.home()/".config"/"spr-tool"/"button_map.json"`; creates parent dir on save |
| D-08 | File keyed by BCM pin, e.g. `{"confirm":21,"cancel":20}` | ✓ SATISFIED | `save_mapping`/`load_mapping` use exactly that schema |
| D-09 | Missing/corrupt file silently falls back to `pi_config` defaults | ✓ SATISFIED | `load_mapping`'s broad `except (OSError, ValueError, KeyError, TypeError)` → `default_mapping()` |
| D-10 | Confirm/Cancel must be distinct buttons; re-prompt on conflict | ✓ SATISFIED | `load_mapping` rejects `confirm==cancel`; `_apply_capture` re-prompts live without persisting; hardware-verified |
| D-11 | "Reset to Defaults" on-device escape hatch | ✓ SATISFIED | Setup row 2 → `reset_to_defaults()` → `STATE_RESET_FEEDBACK`; hardware-verified |
| D-12 | D-05 confirm gate (and all Confirm/Cancel/dismiss sites) follow active mapping | ✓ SATISFIED | `wait_for_confirm` + all dismiss/nav helpers route through `confirm_pressed()`/`cancel_pressed()`; zero hardcoded `button_a.is_pressed` remaining in pi_ui.py |
| D-13 | "Setup" added as 4th Home Menu item | ✓ SATISFIED | `HOME_MENU_ITEMS[3] == "Setup"`; hardware-verified order |
| D-14 | "Power Off" Home Menu item, listed last | ✓ SATISFIED | `HOME_MENU_ITEMS[4] == "Power Off"` |
| D-15 | Shutdown gated by physical-button confirm screen, reusing D-12 gate | ✓ SATISFIED | `_handle_power_off_confirm_input` reuses `wait_for_confirm()` — no bespoke poll loop (2 total call sites, both via the one PiButtons method) |
| D-16 | Real OS-level shutdown (`systemctl poweroff`), non-root via polkit, service stays non-root | ✓ SATISFIED | `pi_power.poweroff()` shells `systemctl poweroff` no-sudo; polkit `.rules` file + idempotent `deploy.sh` install; hardware-verified — polkit authorized `peter` with no password prompt, sudoers fallback not needed |
| D-17 | "Shutting down — wait ~10s" screen before shutdown command | ✓ SATISFIED | `render_shutting_down` + `_handle_shutting_down`; run()'s render-then-step loop guarantees the frame is drawn before `pi_power.poweroff()` is called |

**All 17 decisions (D-01–D-17) satisfied — 17/17.**

### Anti-Patterns Found

None. Scanned all Phase 10 files (`pi_config.py`, `pi_button_map.py`, `pi_power.py`,
`pi_buttons.py`, `pi_display.py`, `pi_ui.py`, `deploy/deploy.sh`,
`deploy/polkit/49-spr-tool-poweroff.rules`) for TODO/FIXME/placeholder/stub markers,
empty handlers, and hardcoded-empty return values. Zero blocker or warning findings.
`render_reset_feedback`'s hardcoded "Confirm: A  Cancel: B" default reminder text is
intentional per the UI-SPEC copywriting contract (the live recap is shown on S6 Setup Menu,
not S6b) — not a stub, consistent with 10-04-SUMMARY.md's documented rationale.

### Human Verification Required

None outstanding. The one item that required physical hardware — polkit-authorized
non-root power-off, real spare-key GPIO capture, and reboot-survival of the persisted
mapping — was completed and approved in the 10-07 hardware checkpoint (human-verified,
per orchestrator report): 5-item Home Menu confirmed on the physical LCD, learn-mode
remap of a spare key persisted and survived reboot, D-10 conflict re-prompt observed,
Reset to Defaults worked, and Power Off cleanly shut down the Pi via the polkit-authorized
non-root path with no password prompt.

### Gaps Summary

No gaps found. All 17 locked decisions (D-01–D-17) from `10-CONTEXT.md` are implemented in
the codebase, not merely referenced in plan frontmatter. All 5 derived observable truths are
verified with wired, non-stub artifacts and confirmed data flow. The full test suite is
green (220 passed, 2 pre-existing unrelated skips), and the one hardware-gated checkpoint
(10-07) was completed and approved on the physical device.

---

_Verified: 2026-07-31T14:32:57Z_
_Verifier: Claude (gsd-verifier)_
