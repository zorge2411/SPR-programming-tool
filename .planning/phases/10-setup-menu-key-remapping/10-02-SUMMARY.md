---
phase: 10-setup-menu-key-remapping
plan: "02"
subsystem: deploy
tags: [polkit, privilege-plumbing, deploy, power-off, D-16]
dependency_graph:
  requires: []
  provides: [D-16-polkit-rule, polkit-install-step]
  affects: [deploy/deploy.sh, deploy/polkit/49-spr-tool-poweroff.rules]
tech_stack:
  added: [polkitd (apt), /etc/polkit-1/rules.d/*.rules (JS polkit rules format)]
  patterns: [scp-tmp-then-sudo-mv idempotent install, defensive enable--now-or-restart polkit reload]
key_files:
  created:
    - deploy/polkit/49-spr-tool-poweroff.rules
  modified:
    - deploy/deploy.sh
    - .gitattributes
decisions:
  - "JS .rules format (not deprecated .pkla) required for Trixie polkitd; confirmed by 10-RESEARCH.md Pitfall 1"
  - "polkitd added to apt step regardless of prior install state (idempotent, Pitfall 5)"
  - "Defensive reload: enable --now || restart covers fresh-install and already-running cases (Open Question 2)"
  - "Sudoers NOPASSWD fallback documented as commented-out block, not auto-applied (D-16)"
  - "New step inserted as [6/7] before systemd unit install [7/7]; all banners renumbered from /6 to /7"
metrics:
  duration_seconds: 154
  completed_date: "2026-07-31"
  tasks_completed: 2
  tasks_total: 2
  files_changed: 3
---

# Phase 10 Plan 02: Polkit Power-Off Privilege Plumbing Summary

## One-liner

JS polkit `.rules` file granting non-root `peter` the `org.freedesktop.login1.power-off` action, installed idempotently by `deploy.sh` with defensive `enable --now || restart` polkit reload and a commented sudoers fallback.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Create polkit .rules authorization file | 6202d1d | deploy/polkit/49-spr-tool-poweroff.rules, .gitattributes |
| 2 | Wire idempotent polkit install into deploy.sh | 68ab172 | deploy/deploy.sh |

## What Was Built

### `deploy/polkit/49-spr-tool-poweroff.rules` (new)

A JavaScript polkit rules file that grants the service user `peter` unconditional authorization for:
- `org.freedesktop.login1.power-off`
- `org.freedesktop.login1.power-off-multiple-sessions`

This is the correct `.rules` format for Trixie-based Raspberry Pi OS — the older `.pkla` local-authority format is silently ignored by current `polkitd`. Numbered `49-` to evaluate before distro defaults (numbered 50+). LF line endings pinned via `.gitattributes`.

### `deploy/deploy.sh` (extended)

Three changes made to the existing 6-step deploy script, which is now a 7-step script:

1. **Step [3/7]**: Added `polkitd` to the `apt install -y` package list (idempotent — safe if already installed)
2. **Step [6/7]** (new): Installs the polkit rules file — `scp` to `/tmp`, then `sudo mv` to `/etc/polkit-1/rules.d/`, sets `root:root 644` ownership, and reloads polkit with `sudo systemctl enable --now polkit || sudo systemctl restart polkit` (covers both fresh-install and already-running cases)
3. **Commented fallback**: Documents the sudoers NOPASSWD drop-in as a commented-out block (not auto-applied) for use at the 10-07 hardware checkpoint if polkit proves unreliable

All six original `[N/6]` echo banners renumbered to `[N/7]`.

## Decisions Made

1. **JS `.rules` not `.pkla`**: Trixie's `polkitd` dropped support for `.pkla` local-authority files (they are silently ignored). This is the single most important version-currency trap in D-16's implementation (10-RESEARCH.md Pitfall 1). Only the JavaScript `.rules` format in `/etc/polkit-1/rules.d/` is functional.

2. **`polkitd` added unconditionally to apt step**: Even if already present, `apt install -y` is a no-op. Raspberry Pi OS Lite (headless) may not ship `polkitd` by default (10-RESEARCH.md Pitfall 5, MEDIUM confidence). Adding it costs nothing and prevents a silent failure at the hardware checkpoint.

3. **Defensive polkit reload pattern**: `sudo systemctl enable --now polkit || sudo systemctl restart polkit` — `enable --now` handles a freshly installed, never-started daemon; `restart` handles an already-running daemon. The `||` fallback ensures the step succeeds in either case (10-RESEARCH.md Open Question 2).

4. **Sudoers fallback as commented block**: D-16 explicitly permits the sudoers NOPASSWD approach if polkit fails at the hardware checkpoint. The exact drop-in line is documented but commented out — it is NOT applied automatically, preserving the cleaner polkit-first posture while giving the field a documented escape hatch.

5. **Step ordering**: Polkit rule install placed at [6/7], immediately before the systemd unit install [7/7]. This ordering ensures polkitd is present (from step 3) and the rule is in place before the service (which will use `systemctl poweroff`) is started.

## Deviations from Plan

None — plan executed exactly as written.

Minor note: Acceptance criterion 5 (`grep -c "pkla" ... returns 0`) has a literal false positive because the plan's exact specified comment text contains `.pkla` (explaining why the deprecated format is not used). The file is unambiguously JS `.rules` format; the "pkla" string only appears in a documentation comment, not as file format usage. The spirit of the check (no deprecated pkla format) is satisfied.

## Known Stubs

None — this plan produces only deploy artifacts (a polkit rules file and shell script extensions). There is no Python UI or data-wiring in this plan.

## Hardware verification deferred

D-16's privilege grant cannot be verified on the Windows dev host. The hardware checkpoint (10-07) will:
1. Confirm `polkitd --version` and `ls /etc/polkit-1/rules.d/` on the real Pi
2. Run `systemctl poweroff` as `peter` after deploy to verify the polkit rule takes effect
3. If polkit fails: apply the documented sudoers NOPASSWD fallback from the commented block in deploy.sh

## Self-Check: PASSED
