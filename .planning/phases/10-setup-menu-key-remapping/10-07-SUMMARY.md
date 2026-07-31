---
plan: 10-07
phase: 10-setup-menu-key-remapping
wave: 5
status: complete
tasks_completed: 2/2
self_check: PASSED
date: 2026-07-31
---

# Plan 10-07 Summary — Hardware Bring-Up Checkpoint

## What Was Built / Verified

Hardware checkpoint for the full Phase 10 feature set on the real Pi Zero at
`192.168.68.117`. Confirms the parts that cannot run on the Windows dev host.

## Task Results

### Task 1: Deploy + polkit install (autonomous)

- `deploy.sh` completed exit 0 in ~5 min
- polkitd version: **126** (Trixie-era, `.rules` JS format confirmed)
- `/etc/polkit-1/rules.d/49-spr-tool-poweroff.rules` installed (root:root 644)
  — correct Trixie JavaScript `.rules` format (not deprecated `.pkla`)
  — grants `org.freedesktop.login1.power-off` + `power-off-multiple-sessions` to user `peter`
- `spr-tool-pi.service` active (running) immediately after restart
- `spr_tool 1.0.0` reinstalled into venv with all Phase 10 code

### Task 2: On-device verification (human checkpoint) — APPROVED

All five on-device tests passed:

1. **5-item Home Menu** — Upload Firmware / Radio Info / Diagnostics / Setup / Power Off
   rendered in correct D-13/D-14 order on the physical LCD.

2. **Learn-mode remap** — Spare key captured via press-to-assign; recap updated;
   `~/.config/spr-tool/button_map.json` persisted with new confirm pin (D-04/D-06/D-07).

3. **D-10 conflict re-prompt** — Pressing the already-mapped Confirm key during Cancel
   remap triggered the error re-prompt; duplicate mapping not persisted (D-10).

4. **Reboot persistence** — Remap survived `sudo reboot`; recap correct on next boot (D-07).

5. **Reset to Defaults** — S6b feedback screen appeared; recap returned to Confirm: A /
   Cancel: B (D-11).

6. **Power Off** — Physical-confirm-gated S7 → S7a "Shutting Down" → clean OS halt with
   **no password prompt** — polkit `.rules` file authorized non-root `peter` correctly.
   Sudoers fallback was NOT needed.

## Privilege Mechanism Record (D-16)

- **Primary mechanism used:** polkit `.rules` (JavaScript, `/etc/polkit-1/rules.d/49-spr-tool-poweroff.rules`)
- **polkitd version:** 126 (Debian Trixie)
- **Sudoers fallback:** Not required; documented in `deploy.sh` comment for reference
- **Service user:** `peter` (non-root, STATE decision 47 preserved)

## Key Files

- `deploy/polkit/49-spr-tool-poweroff.rules` — power-off privilege rule (D-16)
- `deploy/deploy.sh` — step [6/7] installs the rule idempotently
- `~/.config/spr-tool/button_map.json` — runtime mapping file on Pi (D-07/D-08)

## Deviations

None. Polkit `.rules` (primary mechanism) worked first time; no fallback needed.

## Phase 10 Field Status

All 17 locked decisions (D-01–D-17) verified on real hardware. Phase 10 is field-ready.
