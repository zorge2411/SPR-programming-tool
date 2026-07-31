---
phase: 10
slug: setup-menu-key-remapping
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-07-31
---

# Phase 10 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 7.x |
| **Config file** | pyproject.toml / pytest.ini (existing) |
| **Quick run command** | `pytest tests/ -q -k "button_map or pi_buttons or pi_display or power"` |
| **Full suite command** | `pytest -q` |
| **Estimated runtime** | ~30 seconds |

---

## Sampling Rate

- **After every task commit:** Run `pytest tests/ -q -k "button_map or pi_buttons or pi_display or power"`
- **After every plan wave:** Run `pytest -q`
- **Before `/gsd:verify-work`:** Full suite must be green
- **Max feedback latency:** 30 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| TBD | TBD | TBD | D-01–D-17 | unit | `pytest -q` | ⬜ TBD | ⬜ pending |

*Populated by gsd-planner during planning. Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

*To be determined by planner. Candidate test files:*
- [ ] `tests/test_pi_button_map.py` — load/save/validate + silent fallback (D-07/D-08/D-09/D-10)
- [ ] `tests/test_pi_power.py` — injectable shutdown seam is called, host never actually halts (D-16)
- [ ] existing `tests/conftest.py` — reuse FakeButton monkeypatch fixture (decision 36)

*If none: "Existing infrastructure covers all phase requirements."*

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Real OS power-off on Pi | D-16 | Actually halts hardware | Hardware checkpoint: on-device, press Power Off → physical Confirm → Pi shuts down cleanly, safe to unplug after ~10s |
| polkit rule authorizes non-root `systemctl poweroff` | D-16 | Needs real deployed Pi (polkitd Trixie) | Hardware checkpoint: as service user `peter`, `systemctl poweroff` succeeds without password/sudo prompt |
| Learn-mode captures real spare-key pins | D-04 | Needs real GPIO HAT | Hardware checkpoint: remap Confirm to a spare key, verify it then confirms |

*Manual items are hardware-gated, mirroring Phase 9's pin-confirmation checkpoint pattern.*

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 30s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
