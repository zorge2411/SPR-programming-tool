# Phase 10: Setup menu — remappable button keys - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-07-31
**Phase:** 10-setup-menu-key-remapping
**Areas discussed:** Roles & button pool, Remap capture UX, Persistence & defaults, Safety & recovery, Power Off menu option (added mid-discussion)

---

## Area selection

| Option | Selected |
|--------|----------|
| Roles & button pool | ✓ |
| Remap capture UX | ✓ |
| Persistence & defaults | ✓ |
| Safety & recovery | ✓ |

**User's choice:** All four areas.

---

## Roles & button pool

| Question | Options | Selected |
|----------|---------|----------|
| Role set | Confirm + Cancel only / Confirm + Cancel + Home-select / Roles + new shortcut actions | **Confirm + Cancel only** |
| Button pool | All 6 action buttons / A-B swap only | **All 6 action buttons (A/B/X/Y/Start/Select)** |
| Multiplicity | One role per button / Allow duplicate bindings | **One role per button** |

**Notes:** Phase 9 (09-02-SUMMARY.md) confirmed a 10-button gamepad HAT with real BCM
pins including the four spare keys X=15, Y=12, Start=19, Select=26 — so remapping the
spare keys is feasible. New shortcut actions for spare keys deferred as potential scope
creep.

---

## Remap capture UX

| Question | Options | Selected |
|----------|---------|----------|
| Capture method | Press-to-assign (learn mode) / List-and-cycle | **Press-to-assign (learn mode)** |
| D-pad during capture | Ignore D-pad presses / D-pad cancels-backs out | **Ignore D-pad presses** |
| Apply timing | Apply + persist immediately / Review then confirm-save | **Apply + persist immediately** |

**Notes:** Learn mode is label-agnostic — works regardless of how physical keys are
printed; mirrors Phase 9's pin-discovery approach.

---

## Persistence & defaults

| Question | Options | Selected |
|----------|---------|----------|
| File location | ~/.config/spr-tool/ / Alongside ~/spr-firmware/ / /var/lib/spr-tool/ | **~/.config/spr-tool/button_map.json** |
| Key by | BCM pin / button label | **BCM pin** |
| Missing/corrupt file | Fall back to pi_config defaults / Fall back + surface notice | **Fall back to pi_config defaults (silent)** |

**Notes:** Location must survive both reboot and `deploy.sh` redeploy (which overwrites
the repo tree). `pi_config.py` stays the DEFAULT mapping; JSON is a runtime override.

---

## Safety & recovery

| Question | Options | Selected |
|----------|---------|----------|
| Distinct Confirm/Cancel | Yes — enforce distinct / No constraint | **Yes — enforce distinct** |
| Reset to defaults | Yes — on-screen reset / No reset action (SSH-only) | **Yes — Reset to Defaults** |
| D-05 gate behavior | Gate follows the mapping / Confirm-gate stays fixed to A/B | **Gate follows the mapping (physical-only preserved)** |

**Notes:** Distinct-button rule prevents an unusable state at the D-05 upload-confirm
gate. Reset is an on-device escape hatch (no laptop needed).

---

## Power Off menu option (added mid-discussion at user request)

| Question | Options | Selected |
|----------|---------|----------|
| Scope placement | Fold into Phase 10 / Separate phase (Phase 11) / Just note as deferred | **Fold into Phase 10** |
| Shutdown gate | Physical-button confirm screen / Immediate no-confirm / Touch confirm OK | **Physical-button confirm screen** |

**User's choice:** Add a "Power Off" Home Menu item to Phase 10, gated by a physical
Confirm button.

**Notes / best practice captured (D-14–D-17):** trigger a real OS shutdown
(`systemctl poweroff`/logind D-Bus, never just exit the UI); grant the non-root service
user power-off rights via a polkit rule (sudoers NOPASSWD fallback) installed by
`deploy/deploy.sh` — never run the service as root; show a "shutting down, wait ~10s"
screen before halting so the tech knows when it's safe to unplug. "Reboot" option
deferred (not requested).

## Claude's Discretion

- Exact Setup / learn-mode / power-off screen layout, copy, footer hints.
- New PiApp state names and dispatch wiring; button-map module shape/API.
- Learn-mode capture implementation (poll vs. callbacks).
- Power-off privilege mechanism specifics (polkit file vs. sudoers drop-in) and D-Bus
  vs. `systemctl` shell-out.

## Deferred Ideas

- New assignable shortcut actions for spare keys.
- Duplicate / multi-role bindings.
- Remapping the D-pad.
- On-screen "saved mapping failed to load" notice.
- Explicit review/confirm-save step before persisting.
- "Reboot" menu option alongside Power Off.
