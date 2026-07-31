# Phase 9: RPI button and LCD test script - Context

**Gathered:** 2026-07-31
**Status:** Ready for planning

<domain>
## Phase Boundary

A standalone hardware bring-up script for the Raspberry Pi Zero appliance's button
HAT + 1.54" LCD (from Phase 8), used to **discover the real GPIO pin numbers** for
the buttons/D-pad and **prove the display driver works** on the physical unit —
independent of the full `pi_ui.py` appliance state machine. This directly unblocks
Phase 8's paused `08-07-PLAN.md` Task 3 hardware checkpoint (which needs the real
pin numbers before `spr_tool/pi_config.py`'s placeholder constants can be finalized
and the appliance considered field-ready).

This phase delivers:
- One combined script (`scripts/test_pi_hw.py`) that scans candidate GPIO pins,
  reports live button→pin mappings on the physical LCD as buttons are pressed, and
  reuses `spr_tool/pi_display.py`'s existing display driver/drawing code.
- Actually running that script against the real Pi Zero + HAT (via SSH deploy) to
  capture the real BCM pin numbers.
- Updating `spr_tool/pi_config.py`'s placeholder pin constants (`BUTTON_A_PIN`,
  `BUTTON_B_PIN`, `DPAD_UP_PIN`, `DPAD_DOWN_PIN`, `DISPLAY_GPIO_DC`,
  `DISPLAY_GPIO_RST`) with the confirmed real values, removing the
  "placeholder, hardware-gated" comments.

**Out of scope (do not build in this phase):**
- Any change to `pi_ui.py`'s appliance state machine, `pi_buttons.py`'s
  `PiButtons` class, or the D-05 confirm-gate logic — this script is a separate
  bring-up tool, not a modification of the appliance itself (it may be used to
  *inform* `pi_config.py`'s values, which the appliance already reads).
- Finishing the *rest* of `08-07-PLAN.md` Task 3 (deploy idempotency re-run, full
  Home Menu display/touch bring-up, radio USB smoke test, D-05 gate check, reboot
  test) — those remain Phase 8's responsibility and can proceed once this phase's
  script has confirmed the pins.
- DPAD_LEFT_PIN / DPAD_RIGHT_PIN functional wiring — per 08-CONTEXT.md D-05/UI-SPEC,
  those pins are "reserved, unused this phase" at the appliance level; this script
  may still scan/report them (they're on the same HAT) but no appliance code should
  start consuming them here.

</domain>

<decisions>
## Implementation Decisions

### Pin Discovery
- **D-01:** **Discovery mode, not confirmation-only.** The script scans a list of
  candidate BCM pins (no assumption that `pi_config.py`'s current placeholder
  values are correct) and reports which candidate pin changes state when each
  physical button/D-pad direction is pressed. True reverse-engineering of the
  pinout, per 08-RESEARCH.md Open Question 1's recommended approach.
- **D-02:** The candidate pin list itself is a research-phase detail (see Claude's
  Discretion) — seed it from 08-RESEARCH.md's leads on visually-similar
  Spotpear/Waveshare "GamePi15-style" kits (ST7789V + XPT2046, vendor
  `key_test_gpiozero.py` demo scripts) if a closer pin reference isn't found first.

### Script Structure & Location
- **D-03:** **One combined script**, not separate button/LCD test scripts. Buttons
  and LCD are tested together — the LCD shows live feedback as pins are
  discovered, so the whole bring-up is a single on-screen readout.
- **D-04:** Lives at **`scripts/test_pi_hw.py`** (or equivalent `scripts/` path) —
  a standalone, dev-only script. **Not** part of the installed `spr_tool` package:
  no new console-script entry in `pyproject.toml`, no `pip install` step in
  `deploy/deploy.sh`. Run directly on the Pi via
  `python3 /path/to/test_pi_hw.py` after an ad-hoc `scp`/deploy of just this file
  (or via the existing `deploy/deploy.sh` code sync, without installing it as a
  package entry point).

### LCD Test Content
- **D-05:** The LCD shows a **live pin-scan readout**: as each button/D-pad
  direction is pressed, the screen updates with which BCM pin just fired, plus a
  running list of confirmed button→pin mappings — not a static color/gradient
  test pattern. This turns the whole bring-up into a single on-screen readout; no
  need to tail a separate SSH terminal for results (though printing to stdout too
  is reasonable belt-and-suspenders, at Claude's discretion).
- **D-06:** **Reuse `spr_tool/pi_display.py`'s existing drawing code** —
  `create_device()`, the `_font()` helper, and the established color constants
  (`COLOR_BG`, `COLOR_TEXT`, `COLOR_ACCENT`, etc.) — rather than writing
  independent/duplicate luma.lcd + Pillow setup code. This also means the script
  proves the *actual* display driver/pipeline the real appliance uses, not just
  "some luma code."

### Relation to Phase 8 Task 3 / Long-Term Fate
- **D-07:** This phase includes **actually running** the script against the
  physical Pi (deploy via SSH, execute, observe pin-scan results) — not just
  building it and leaving execution to a later phase. The plan must include a
  hardware-gated checkpoint task (same pattern as `08-07-PLAN.md`'s
  `checkpoint:human-verify`) to capture the real pin values from the user.
- **D-08:** Once real pins are confirmed, **update `spr_tool/pi_config.py`
  directly** in this phase — replace the placeholder values for `BUTTON_A_PIN`,
  `BUTTON_B_PIN`, `DPAD_UP_PIN`, `DPAD_DOWN_PIN`, `DISPLAY_GPIO_DC`,
  `DISPLAY_GPIO_RST` with the confirmed values and remove the
  "placeholder, hardware-gated" comments/docstring language. This is what
  unblocks `08-07-PLAN.md` Task 3's pin-related requirement.
- **D-09:** **Keep the script permanently** in the repo after use (do not delete
  once pins are confirmed) — it's a useful field diagnostic if a technician later
  suspects a faulty button or screen, or if the HAT is ever replaced/re-wired.

### Claude's Discretion
- Exact candidate BCM pin list to scan (seed from 08-RESEARCH.md leads; expand to
  a broader safe candidate set if those don't pan out on the real hardware).
- Whether results are also printed to stdout/SSH terminal in addition to the LCD
  readout (D-05 leaves this open — belt-and-suspenders logging is fine).
- Exact script internals: polling loop structure, how "which pin fired" detection
  is implemented (e.g. `gpiozero.Button` per-candidate vs raw GPIO edge
  detection), and how the on-screen readout is laid out (font size, line count,
  scrolling behavior if the candidate list is long).
- Whether DPAD_LEFT_PIN/DPAD_RIGHT_PIN get scanned/reported by this script even
  though they're functionally unused by the appliance (D-05 note in Domain above
  — reporting them is fine, wiring them into the appliance is not).

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Phase 8 context (this phase's direct dependency)
- `.planning/phases/08-raspberry-pi-deployment/08-CONTEXT.md` — D-01/D-02 (target
  hardware: Pi Zero v1.3, 1.54" resistive touchscreen + D-pad/button HAT), D-05
  (physical-button-only confirm gate — this script must not change that contract).
- `.planning/phases/08-raspberry-pi-deployment/08-RESEARCH.md` — Open Question 1
  (pin discovery recommendation: scan candidates + `gpiozero`'s `pinout` CLI),
  Pitfall 6 (some similar kits use `mk_arcade_joystick_rpi` kernel-module button
  drivers instead of direct GPIO — check for this on the real hardware), Standard
  Stack (gpiozero over RPi.GPIO — Bookworm kernel compatibility).
- `.planning/phases/08-raspberry-pi-deployment/08-07-PLAN.md` — Task 3 (the
  hardware-gated checkpoint this phase directly unblocks: pin confirmation is its
  step 1; the rest of Task 3's steps 2-6 remain Phase 8's responsibility after
  this phase's script confirms the pins).
- `.planning/phases/08-raspberry-pi-deployment/08-UI-SPEC.md` — Physical Input
  Contract (D-pad Left/Right reserved/unused — this script may still report them
  without violating that contract, per Domain/Discretion above).

### Existing code (reuse, don't modify)
- `spr_tool/pi_config.py` — the placeholder pin constants this phase's checkpoint
  will overwrite with real values (`BUTTON_A_PIN`, `BUTTON_B_PIN`, `DPAD_UP_PIN`,
  `DPAD_DOWN_PIN`, `DISPLAY_GPIO_DC`, `DISPLAY_GPIO_RST`).
- `spr_tool/pi_display.py` — `create_device()`, `_font()`, color constants
  (`COLOR_BG`, `COLOR_TEXT`, `COLOR_ACCENT`, etc.) — reuse per D-06, don't
  duplicate.
- `spr_tool/pi_buttons.py` — `PiButtons` class showing the existing
  `gpiozero.Button` usage pattern (bounce time, pin construction) that the new
  script's candidate-scanning code should follow stylistically, even though it
  can't use `PiButtons` directly (that class assumes fixed, already-known pins).
- `deploy/deploy.sh` / `deploy/spr-tool-pi.service` — existing SSH/SCP deploy
  path (D-04 note: this script does not need a new pyproject.toml entry, but may
  ride along on the existing code-sync step of `deploy.sh`, or be `scp`'d
  ad-hoc — planner's call).

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `pi_display.create_device()` — constructs the real ST7789 luma.lcd device;
  lazy-imported, hardware-only (per 08-04's design) — this script calls it
  directly rather than reimplementing device setup.
- `pi_display._font()` / color constants — text rendering helpers already tuned
  for the 240×240 display and DejaVu fonts installed via apt.
- `pi_config` module — single source of truth for pin constants; this script
  both reads it (to know what to test/replace) and this phase's checkpoint task
  writes the confirmed values back into it.

### Established Patterns
- `gpiozero.Button` (not `RPi.GPIO`) is the project's established GPIO library
  (08-RESEARCH.md Standard Stack, `pi_buttons.py`) — the new script's candidate
  scanning should use the same library for consistency, even though it will
  construct `Button` instances dynamically across a candidate list rather than
  fixed named attributes like `PiButtons` does.
- Hardware-gated checkpoint pattern (`checkpoint:human-verify` /
  `checkpoint:human-action` task types) established in `08-07-PLAN.md` — this
  phase's plan should follow the same structure for its pin-confirmation
  checkpoint.

### Integration Points
- This script is a **sibling** to the `spr_tool` package (lives in `scripts/`,
  imports from `spr_tool.pi_display`/`spr_tool.pi_config` but is not itself
  installed or given a console-script entry) — matches D-04.
- `spr_tool/pi_config.py` is the integration point back into Phase 8's code:
  once this phase's checkpoint confirms real pins, editing that one file is what
  "closes the loop" back to `pi_buttons.py` and `pi_display.py`, which already
  read from it.

</code_context>

<specifics>
## Specific Ideas

- The live on-screen readout should let a technician press each button once and
  immediately see confirmation on the LCD itself — no requirement to correlate
  an SSH terminal scrollback with physical button presses.
- Reuse-not-reimplement is a strong preference here: both the button-scanning
  style (mirror `pi_buttons.py`'s `gpiozero.Button` usage) and the
  display-drawing code (`pi_display.py`'s `create_device()`/`_font()`/colors)
  should look and feel like natural extensions of Phase 8's existing code, not a
  parallel one-off implementation.

</specifics>

<deferred>
## Deferred Ideas

- **Deleting/retiring the test script after hardware bring-up** — explicitly
  rejected (D-09): the script stays in the repo permanently as a field
  diagnostic tool.
- **Wiring DPAD_LEFT_PIN/DPAD_RIGHT_PIN into the appliance** — still out of
  scope per Phase 8's UI-SPEC (reserved/unused); this script may report their
  pin numbers if discovered, but no appliance behavior changes.
- **Finishing 08-07-PLAN.md Task 3 steps 2-6** (deploy idempotency re-run, full
  Home Menu bring-up, radio USB smoke test, D-05 gate check, reboot test) —
  remain Phase 8's responsibility once this phase's checkpoint confirms pins;
  not rebuilt or duplicated here.

### Reviewed Todos (not folded)
- None — `todo match-phase 9` returned zero matches.

</deferred>

---

*Phase: 09-rpi-button-and-lcd-test-script*
*Context gathered: 2026-07-31*
