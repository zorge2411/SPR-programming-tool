# Phase 10: Setup menu — remappable button keys - Context

**Gathered:** 2026-07-31
**Status:** Ready for planning

<domain>
## Phase Boundary

This phase makes two additions to the Raspberry Pi Zero appliance UI
(`spr_tool/pi_ui.py`):

1. A **Setup** screen that lets a technician **reassign which physical action button
   performs the Confirm and Cancel roles**, and **persist that mapping** across
   reboots and redeploys. The **D-pad (Up/Down/Left/Right) stays hardwired to
   navigation** and is never remappable.
2. A **Power Off** Home Menu item that cleanly shuts the Pi down from the device
   (safe SD-card shutdown for a field appliance with no keyboard/SSH in normal use).

This phase delivers:
- A new "Setup" entry on the Home Menu leading to a button-remap screen.
- Learn-mode capture: the tech presses the physical button they want for Confirm,
  then for Cancel; the appliance captures the pin that fires and applies it.
- Persistence of the mapping to a runtime JSON file outside the repo, surviving
  reboot and `deploy.sh` redeploys, with silent fallback to `pi_config` defaults.
- Making the D-05 upload-confirm gate consult the active mapping (physical buttons
  only — touch can never confirm).
- A "Power Off" Home Menu item → physical-button-confirmed clean OS shutdown, with
  the privilege plumbing (polkit/sudoers) installed by `deploy/deploy.sh`.

**Physical hardware reality (confirmed Phase 9, 09-02-SUMMARY.md):** the HAT is a
10-button gamepad layout with confirmed BCM pins — A=21, B=20, D-pad Up=5/Down=16/
Left=13/Right=6, and four currently-spare action keys **X=15, Y=12, Start=19,
Select=26**. `pi_config.py` today stores only 6 of these (A, B, D-pad); the four
spare pins are known but not yet in the config.

**Out of scope (do not build in this phase):**
- Remapping the D-pad or repurposing any D-pad direction (stays nav-only, fixed).
- New assignable actions/shortcuts beyond the existing Confirm/Cancel roles (e.g.
  "jump to Upload", "back to Home") — deferred, would be its own phase.
- Duplicate/multi-role bindings (one button triggering several roles, or one role on
  several buttons) — the model is strictly one-role-per-button.
- Any change to the upload/verify/diagnostics/radio-info flows other than routing
  Confirm/Cancel through the new mapping.
- Writing the mapping into `pi_config.py` or any repo-tracked file (violates D-07;
  would be clobbered on redeploy).

</domain>

<decisions>
## Implementation Decisions

### Roles & button pool
- **D-01:** Only two logical roles are remappable — **Confirm** and **Back/Cancel**
  (the two actions that exist in the appliance today). No new roles are introduced.
  The Home-menu "select" action stays equal to Confirm (not split out).
- **D-02:** The assignable pool is **all six action buttons** — A(21), B(20), X(15),
  Y(12), Start(19), Select(26). The four spare keys become eligible to be Confirm or
  Cancel. This requires adding the four confirmed spare pins to `pi_config.py` and
  constructing all six action buttons in `PiButtons`.
- **D-03:** **One role per button.** Each role maps to exactly one physical button;
  a button holds at most one role. Unassigned action keys simply do nothing.

### Remap capture UX
- **D-04:** **Learn mode (press-to-assign).** The screen prompts "Press the button
  for CONFIRM", captures whichever action-button pin fires next, then prompts for
  CANCEL. No requirement for the appliance to know printed button labels — it works
  off captured pins (mirrors Phase 9's discovery approach).
- **D-05:** During capture, **D-pad presses are ignored** — only the six action
  buttons are captured. The D-pad remains permanently navigation-only.
- **D-06:** **Apply + persist immediately.** Each captured assignment takes effect
  and is written to disk right away; no staging / "unsaved changes" / explicit-save
  step. The Setup screen reflects the current live mapping.

### Persistence & defaults
- **D-07:** The mapping persists to **`~/.config/spr-tool/button_map.json`** (XDG
  user-config dir for the service user). This lives outside the repo tree, so it
  survives both reboots and `deploy.sh` redeploys (which overwrite the checked-out
  code). Create the directory on first save if absent.
- **D-08:** The file stores roles **keyed by BCM pin**, e.g.
  `{"confirm": 21, "cancel": 20}`. Learn-mode captures a pin directly, and
  `gpiozero.Button` consumes a pin, so no label↔pin indirection is needed.
  `pi_config.py` still names which pins are valid action buttons (the allowed pool).
- **D-09:** If the file is **missing or corrupt/invalid at startup, silently fall
  back to `pi_config` defaults** (A=Confirm, B=Cancel) — the appliance always boots
  usable. A corrupt file is ignored and overwritten on the next successful save. No
  on-screen error notice required. `pi_config.py` remains the source of the DEFAULT
  mapping; the JSON is a runtime OVERRIDE only.

### Safety & recovery
- **D-10:** **Confirm and Cancel must be distinct physical buttons.** Learn-mode must
  not let Cancel be the same button just captured for Confirm (and vice versa) — it
  re-prompts. This prevents an unusable state where the tech cannot back out of the
  D-05 upload-confirm gate. Loading a persisted mapping that (somehow) violates this
  should be treated as invalid → fall back to defaults (D-09).
- **D-11:** The Setup screen includes a **"Reset to Defaults"** action that restores
  A=Confirm / B=Cancel and deletes/rewrites the mapping file — an on-device escape
  hatch so a badly-mapped unit can recover without SSH.
- **D-12:** The **D-05 confirm gate follows the active mapping.** `PiButtons.
  wait_for_confirm()` (and the other Confirm/Cancel call sites in `pi_ui.py`) resolve
  Confirm/Cancel from the current mapping instead of hardcoding `button_a`/`button_b`
  — still **physical buttons only, never touch** (D-05 from Phase 8 preserved).
  Remapping Confirm to, e.g., Start means Start then confirms uploads.

### Setup screen entry (assumed default, user-approved)
- **D-13:** Add **"Setup"** as a fourth Home Menu item
  (`pi_display.HOME_MENU_ITEMS`). The Setup screen offers **Remap Confirm** /
  **Remap Cancel** / **Reset to Defaults**. Exact wording, layout, and whether Setup
  is later grown into a general settings container are at Claude's discretion within
  this structure.

### Power off (folded into this phase)
- **D-14:** Add a **"Power Off"** Home Menu item (listed **last**) that triggers a
  clean OS shutdown of the Pi. It exists because the appliance runs off an SD card
  with no keyboard/SSH in normal field use — pulling power without a clean shutdown
  risks filesystem corruption, so an on-device safe-shutdown path is required.
- **D-15:** Shutdown is gated by a **physical-button confirm screen** ("Power off?
  Press Confirm to shut down") — reusing the same mapping-aware physical Confirm
  gate (D-12), consistent with D-05's anti-accidental-touch rationale. Touch can
  never trigger shutdown; Cancel/Back returns to Home.
- **D-16:** On confirm, the appliance **triggers a real OS-level shutdown**
  (`systemctl poweroff` or the logind D-Bus `PowerOff`) — never merely exits the UI
  process — so the filesystem syncs. **Recommended privilege mechanism:** a **polkit
  rule** granting the service user (`peter`) the `org.freedesktop.login1.power-off`
  action (no password, no sudo, service stays non-root), installed by
  `deploy/deploy.sh` alongside the systemd unit. A scoped `sudoers` NOPASSWD line for
  `systemctl poweroff` is an acceptable fallback. Running the service as root is
  rejected. Exact mechanism is a research/planning decision within these bounds.
- **D-17:** Before issuing the shutdown command, show a brief **"Shutting down — wait
  ~10s, then unplug"** screen so the tech knows when it is safe to pull power (the
  SPI display freezes once the app halts).

### Claude's Discretion
- Exact Setup / learn-mode / power-off screen layout, copy, and footer hints (follow
  08-UI-SPEC.md tokens and `pi_display.py` render-function conventions).
- Power-off privilege mechanism specifics (polkit rule file contents vs. sudoers
  drop-in) and how `deploy/deploy.sh` installs it idempotently.
- Whether power-off shells out to `systemctl poweroff` or calls logind over D-Bus.
- New `PiApp` state name(s) for the Setup + learn-mode screens and their dispatch
  wiring in `_render()` / `_step()`.
- Internal shape of the mapping module (new `pi_button_map.py` vs. helpers in
  `pi_config`/`pi_buttons`) and its load/save/validate API.
- How learn-mode capture is implemented (poll loop over the six action buttons vs.
  gpiozero callbacks), consistent with the existing polling style in `pi_ui.py`.
- Whether `PiButtons` constructs all six action buttons eagerly or lazily.
- JSON schema details beyond the `{"confirm": <pin>, "cancel": <pin>}` core.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Phase 8 — appliance UI & locked constraints (direct dependency)
- `.planning/phases/08-raspberry-pi-deployment/08-CONTEXT.md` — **D-05**
  (physical-button-only confirm gate — Phase 10 must preserve this: remapping may
  change *which* physical button confirms, never allow touch), **D-07** (no code
  writes `pi_config.py` / repo-tracked config — the mapping must be a separate
  runtime file), operating-model context.
- `.planning/phases/08-raspberry-pi-deployment/08-UI-SPEC.md` — Design Contract
  (color/typography/spacing tokens, screen-inventory conventions) the new Setup /
  learn-mode screens must follow; Physical Input Contract (D-pad Left/Right
  reserved/unused, D-pad = navigation).

### Phase 9 — confirmed hardware pinout
- `.planning/phases/09-rpi-button-and-lcd-test-script/09-02-SUMMARY.md` — the
  confirmed 10-button pin table incl. the four spare keys **X=15, Y=12, Start=19,
  Select=26** that D-02 adds to `pi_config.py`. Also `scripts/test_pi_hw.py` remains
  the field diagnostic for re-discovering pins if the HAT is re-wired.

### Existing code (reuse / extend, don't fork)
- `spr_tool/pi_config.py` — single source of truth for pins & defaults; add the four
  spare-key pin constants; keep it as the DEFAULT Confirm/Cancel mapping.
- `spr_tool/pi_buttons.py` — `PiButtons`; today constructs only A/B/D-pad-U/D and
  `wait_for_confirm()` hardcodes `button_a`/`button_b` (the D-05 gate). Phase 10
  extends it to construct all six action buttons and resolve Confirm/Cancel from the
  active mapping.
- `spr_tool/pi_ui.py` — `PiApp` state machine (`_render`/`_step` dispatch, Home Menu
  handling, `_poll_nav_input`, `_handle_upload_confirm_input` — the D-05 call site).
  Add the Setup + learn-mode states here; route Confirm/Cancel through the mapping.
- `spr_tool/pi_display.py` — `HOME_MENU_ITEMS`, `render_frame`, `render_home_menu`,
  `_font()`, color/spacing tokens, and the `_draw_heading_bar`/`_draw_footer_hint`/
  `_draw_body_lines` helpers — add a `render_*` for the Setup / learn-mode screens in
  the same pure-function style (draw-only, unit-testable, no hardware).
- `spr_tool/pi_firmware_pointer.py` — precedent for the "runtime state outside the
  repo, read-only-by-config-convention" pattern (D-07). The button-map module is a
  writable sibling concern (it *does* write, but to `~/.config`, not the repo).
- `deploy/deploy.sh` + `deploy/spr-tool-pi.service` — the SSH/SCP deploy path and
  systemd unit (service user `peter`, non-root — STATE.md decision 47). Power-off
  (D-16) adds a polkit rule / sudoers drop-in installed here so the non-root service
  may call `systemctl poweroff`. Follow the existing idempotent-install style in
  `deploy.sh` and its `.gitattributes` LF handling (decision 46).

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `pi_display._font()` + color/spacing tokens + `_draw_heading_bar`/`_draw_footer_hint`/
  `_draw_body_lines` — build the Setup and learn-mode screens from these, matching
  the existing 8 screens' look.
- `PiApp._poll_nav_input()` / `_poll_nav_input_with_b()` — the established
  single-shot polling pattern for D-pad + A/B; learn-mode capture should follow the
  same non-blocking-poll style.
- `pi_config` constants module — extend with the four confirmed spare pins; keep it
  as the DEFAULT mapping so D-09 fallback is a plain read of these constants.

### Established Patterns
- `gpiozero.Button` (not `RPi.GPIO`) is the project GPIO library; construct the
  spare action buttons the same way `PiButtons.__init__` builds A/B with
  `bounce_time=pi_config.BUTTON_BOUNCE_TIME_S`.
- **D-05 single-gate discipline (Phase 8, decision 43 in STATE.md):**
  `wait_for_confirm()` is the ONLY method that may authorize an upload confirm, and a
  `grep -c "wait_for_confirm"` count was used to prove no alternate path. Phase 10
  must keep that single-gate property while making the gate mapping-aware — do not
  introduce a second confirm path.
- Pure-function `render_*` design in `pi_display.py` (draw-only, no SPI/gpiozero) —
  keeps new screens unit-testable on the Windows dev host.
- Test doubles: `FakeButton` monkeypatch pattern (decision 36) lets the button/UI
  suite run with no real GPIO; learn-mode capture tests should reuse it.

### Integration Points
- **`pi_config.py`** — add spare pins + remains the DEFAULT mapping (D-09 fallback).
- New **button-map module** (name at Claude's discretion) — load/save/validate the
  `~/.config/spr-tool/button_map.json` file (D-07/D-08/D-09/D-10).
- **`PiButtons`** — constructs all six action buttons; `wait_for_confirm()` +
  Confirm/Cancel resolution consult the active mapping (D-12).
- **`PiApp` / `pi_display`** — new Setup Home-menu item (D-13), Setup screen,
  learn-mode capture screen(s), plus a **"Power Off" Home-menu item (D-14)**, its
  physical-confirm screen (D-15), and a "shutting down" screen (D-17).
- **`deploy/deploy.sh`** — install the power-off privilege file (polkit/sudoers,
  D-16) so the non-root service can shut the Pi down.
- **Power-off action** — shells out to `systemctl poweroff` (or logind D-Bus); keep
  it isolated/injectable so `PiApp` stays unit-testable without actually halting the
  test host (reuse the `FakeButton`-style seam for the shutdown call).

</code_context>

<specifics>
## Specific Ideas

- The whole motivation is ergonomic: the HAT is a gamepad layout (A/B/X/Y + Start/
  Select), and a tech may find A/B awkwardly placed for Confirm/Cancel in the field.
  Learn-mode ("press the button you want") is deliberately label-agnostic so it works
  regardless of how the physical keys are printed or oriented.
- Keep `pi_config.py` as the canonical DEFAULT and the JSON as a pure runtime
  override — same spirit as the firmware pointer (fixed config + a small mutable
  runtime pointer), so the appliance is always bootable to a known-good default.

</specifics>

<deferred>
## Deferred Ideas

- **New assignable shortcut actions** for the spare keys (e.g. "jump to Upload",
  "back to Home from anywhere") — considered under Area 1; deferred as its own future
  phase since it introduces new appliance behaviors rather than remapping existing
  roles.
- **Duplicate / multi-role bindings** (one role on several buttons, or one button
  triggering several roles) — rejected in favor of one-role-per-button (D-03).
- **Remapping the D-pad** or repurposing D-pad Left/Right (currently reserved) —
  explicitly out of scope; D-pad stays fixed navigation.
- **On-screen 'saved mapping failed to load' notice** — considered under Area 3;
  chose silent fallback (D-09) instead.
- **Explicit review/confirm-save step** before persisting — considered under Area 2;
  chose apply-immediately (D-06).
- **"Reboot" menu option** alongside Power Off — not requested; only clean shutdown
  (D-14) is in scope. Could be added later with the same privilege plumbing
  (`systemctl reboot`).

### Reviewed Todos (not folded)
- None — `todo match-phase 10` returned zero matches.

</deferred>

---

*Phase: 10-setup-menu-key-remapping*
*Context gathered: 2026-07-31*
