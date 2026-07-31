---
phase: 10
slug: setup-menu-key-remapping
status: planned
nyquist_compliant: true
wave_0_complete: false
created: 2026-07-31
---

# Phase 10 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 7.x (9.0.2 on dev host) |
| **Config file** | pyproject.toml `[tool.pytest.ini_options]` (existing) |
| **Quick run command** | `python -m pytest tests/ -q -k "button_map or pi_buttons or pi_display or pi_ui or pi_power"` |
| **Full suite command** | `python -m pytest -q` |
| **Estimated runtime** | ~30 seconds |

---

## Sampling Rate

- **After every task commit:** Run `python -m pytest tests/ -q -k "button_map or pi_buttons or pi_display or pi_ui or pi_power"`
- **After every plan wave:** Run `python -m pytest -q`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 30 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 10-01-T1 | 10-01 | 1 | D-02 | unit | `pytest tests/test_pi_hw.py -k "unique or collide or labels" -q` | ✅ (extend) | ⬜ pending |
| 10-01-T2 | 10-01 | 1 | D-07/D-08/D-09/D-10 | unit | `pytest tests/test_pi_button_map.py -q` | ⬜ Wave 0 (new) | ⬜ pending |
| 10-01-T3 | 10-01 | 1 | D-16 | unit | `pytest tests/test_pi_power.py -q` | ⬜ Wave 0 (new) | ⬜ pending |
| 10-02-T1 | 10-02 | 1 | D-16 | static | `grep -c "power-off" deploy/polkit/49-spr-tool-poweroff.rules` | ✅ (new file) | ⬜ pending |
| 10-02-T2 | 10-02 | 1 | D-16 | static | `bash -n deploy/deploy.sh && grep -c "polkit-1/rules.d" deploy/deploy.sh` | ✅ | ⬜ pending |
| 10-03-T1 | 10-03 | 2 | D-02 | unit | `pytest tests/test_pi_buttons.py -k "six or close or left_right" -q` | ✅ (extend) | ⬜ pending |
| 10-03-T2 | 10-03 | 2 | D-11/D-12 | unit | `pytest tests/test_pi_buttons.py -q` | ✅ (extend) | ⬜ pending |
| 10-04-T1 | 10-04 | 2 | D-12/D-13/D-14 | unit | `pytest tests/test_pi_display.py -k "home_menu or upload_confirm" -q` | ✅ (extend) | ⬜ pending |
| 10-04-T2 | 10-04 | 2 | D-11/D-13 | unit | `pytest tests/test_pi_display.py -k "setup or learn or reset" -q` | ✅ (extend) | ⬜ pending |
| 10-04-T3 | 10-04 | 2 | D-15/D-17 | unit | `pytest tests/test_pi_display.py -k "power_off or shutting" -q` | ✅ (extend) | ⬜ pending |
| 10-05-T1 | 10-05 | 3 | D-01/D-12 | unit | `pytest tests/test_pi_ui.py -q` | ✅ (extend) | ⬜ pending |
| 10-05-T2 | 10-05 | 3 | D-13/D-14 | unit | `pytest tests/test_pi_ui.py -k "row3 or row4" -q` | ✅ (extend) | ⬜ pending |
| 10-05-T3 | 10-05 | 3 | D-15/D-16/D-17 | unit | `pytest tests/test_pi_ui.py -k "power_off or shutting" -q` | ✅ (extend) | ⬜ pending |
| 10-06-T1 | 10-06 | 4 | D-01/D-11/D-13 | unit | `pytest tests/test_pi_ui.py -k "setup" -q` | ✅ (extend) | ⬜ pending |
| 10-06-T2 | 10-06 | 4 | D-03/D-04/D-05/D-06 | unit | `pytest tests/test_pi_ui.py -k "learn_capture" -q` | ✅ (extend) | ⬜ pending |
| 10-06-T3 | 10-06 | 4 | D-10/D-11 | unit | `pytest tests/test_pi_ui.py -q` | ✅ (extend) | ⬜ pending |
| 10-07-T1 | 10-07 | 5 | D-16 | manual (hardware) | `ssh peter@192.168.68.117 "systemctl is-active spr-tool-pi"` | N/A | ⬜ pending |
| 10-07-T2 | 10-07 | 5 | D-04/D-16 | manual (hardware checkpoint) | on-device remap + power-off (cannot automate on dev host) | N/A | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

New/extended test scaffolding created within the plans that introduce the code (each plan
builds its own tests alongside the source — no separate Wave-0-only plan needed):
- [ ] `tests/test_pi_button_map.py` — NEW (10-01 T2): load/save/validate + silent fallback + duplicate rejection + atomic write (D-07/D-08/D-09/D-10)
- [ ] `tests/test_pi_power.py` — NEW (10-01 T3): injectable shutdown seam is called; host never halts (D-16)
- [ ] `tests/test_pi_buttons.py` fixture — EXTEND (10-03): FakeButton fixture 4→6 action buttons + mapping-resolution assertions
- [ ] `tests/test_pi_ui.py` FakeButtons — EXTEND (10-05): 4→6 action buttons + confirm_pressed/cancel_pressed/set_mapping/reset_to_defaults/action_button_pins + new state constants
- [ ] `tests/test_pi_display.py` — EXTEND (10-04): 5 new render_* smoke + color-role tests
- Framework install: none — pytest already present, no new test dependency

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Real OS power-off on Pi | D-16 | Actually halts hardware | 10-07 checkpoint: press Power Off → physical Confirm → Pi shuts down cleanly, safe to unplug after ~10s |
| polkit rule authorizes non-root `systemctl poweroff` | D-16 | Needs real deployed Pi (polkitd Trixie) | 10-07 checkpoint: as `peter`, power-off succeeds without password/sudo prompt; else apply sudoers fallback |
| Learn-mode captures real spare-key pins | D-04 | Needs real GPIO HAT | 10-07 checkpoint: remap Confirm to a spare key, verify it then confirms; persists across reboot |

*Manual items are hardware-gated, mirroring Phase 9's pin-confirmation checkpoint pattern.*

---

## Validation Sign-Off

- [x] All tasks have `<automated>` verify or are explicit hardware checkpoints
- [x] Sampling continuity: no 3 consecutive tasks without automated verify (only 10-07 is manual, by hardware necessity)
- [x] Wave 0 covers all MISSING references (new test files + extended fixtures created in-plan)
- [x] No watch-mode flags
- [x] Feedback latency < 30s
- [x] `nyquist_compliant: true` set in frontmatter

**Approval:** planned — pending execution
