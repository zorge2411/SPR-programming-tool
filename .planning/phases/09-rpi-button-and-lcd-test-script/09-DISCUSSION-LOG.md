# Phase 9: RPI button and LCD test script - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-07-31
**Phase:** 09-rpi-button-and-lcd-test-script
**Areas discussed:** Pin discovery vs confirmation, Script structure & location, LCD test content, Relation to Phase 8 Task 3 + long-term fate

---

## Pin discovery vs confirmation

| Option | Description | Selected |
|--------|-------------|----------|
| Scan candidate pins | Watch a list of likely BCM pins, print which one changes state per button press — true discovery, no assumption about correct pins | ✓ |
| Exercise configured pins only | Read pi_config.py's current placeholder pins and just report press/release on those exact pins | |
| Both | Discovery mode and confirm mode in the same tool | |

**User's choice:** Scan candidate pins (recommended option)
**Notes:** Candidate BCM pin list is a research-phase detail, seeded from 08-RESEARCH.md's leads on similar Spotpear/Waveshare kits.

---

## Script structure & location

**Combined vs separate scripts:**

| Option | Description | Selected |
|--------|-------------|----------|
| Two separate scripts | test_pi_buttons.py and test_pi_lcd.py, run independently | |
| One combined script | Single script tests buttons and LCD together, LCD shows live feedback as buttons are pressed | ✓ |

**User's choice:** One combined script

**Where the script(s) live:**

| Option | Description | Selected |
|--------|-------------|----------|
| scripts/ dev-only, not installed | Standalone script, run directly via python3, no pyproject.toml/console-entry changes | ✓ |
| spr_tool module + console-script entry | New module with its own entry point, installed via deploy.sh like spr-tool-pi | |

**User's choice:** scripts/ dev-only, not installed

---

## LCD test content

**What the LCD shows:**

| Option | Description | Selected |
|--------|-------------|----------|
| Live pin-scan readout | LCD shows which BCM pin just fired plus a running list of confirmed button→pin mappings | ✓ |
| Static test pattern only | Fixed color-bar/gradient pattern; button results printed to SSH terminal only | |
| Both, in sequence | Static pattern first, then live pin-scan readout | |

**User's choice:** Live pin-scan readout (recommended)

**Reuse existing display code or write standalone:**

| Option | Description | Selected |
|--------|-------------|----------|
| Reuse pi_display.py | Call create_device(), use existing _font()/color constants | ✓ |
| Standalone minimal display code | Own self-contained luma.lcd + Pillow setup, decoupled from pi_display.py | |

**User's choice:** Reuse pi_display.py (recommended)

---

## Relation to Phase 8 Task 3 + long-term fate

**Run against real hardware now, or build-only:**

| Option | Description | Selected |
|--------|-------------|----------|
| Yes — build AND run it now | Plan includes a hardware-gated checkpoint: deploy via SSH, run on real Pi, capture real pins, update pi_config.py | ✓ |
| No — build only, run later | Script delivered and unit-tested only; running it on physical Pi is a separate follow-up | |

**User's choice:** Yes — build AND run it now (recommended)

**Script's fate after pins are confirmed:**

| Option | Description | Selected |
|--------|-------------|----------|
| Keep it | Leave scripts/test_pi_hw.py in the repo as a permanent diagnostic tool | ✓ |
| Delete it after use | One-time bring-up tool, removed once pi_config.py is updated | |

**User's choice:** Keep it (recommended)

---

## Claude's Discretion

- Exact candidate BCM pin list to scan
- Whether results are also printed to stdout in addition to the LCD readout
- Script internals: polling loop structure, per-candidate pin detection mechanism, on-screen layout details
- Whether DPAD_LEFT_PIN/DPAD_RIGHT_PIN get scanned/reported (reporting is fine; wiring into the appliance is not)

## Deferred Ideas

- Deleting/retiring the test script after hardware bring-up (rejected — kept permanently)
- Wiring DPAD_LEFT_PIN/DPAD_RIGHT_PIN into the appliance (still out of scope per Phase 8 UI-SPEC)
- Finishing 08-07-PLAN.md Task 3 steps 2-6 (remains Phase 8's responsibility)
