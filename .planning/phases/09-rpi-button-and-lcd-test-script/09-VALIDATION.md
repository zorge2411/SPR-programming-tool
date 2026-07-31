---
phase: 9
slug: rpi-button-and-lcd-test-script
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-07-31
---

# Phase 9 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 8.x (per `requirements.txt`/`pyproject.toml` dev extra) |
| **Config file** | `pyproject.toml` `[tool.pytest.ini_options]` — `testpaths = ["tests"]` |
| **Quick run command** | `python -m pytest tests/ -k "test_pi_hw" -x` (once `tests/test_pi_hw.py` exists — see Wave 0 Requirements) |
| **Full suite command** | `python -m pytest` (163 tests currently pass, 2 skipped per STATE.md) |
| **Estimated runtime** | ~30 seconds (full suite, per prior phase performance metrics) |

---

## Sampling Rate

- **After every task commit:** Run `python -m pytest tests/ -k "test_pi_hw" -x`
- **After every plan wave:** Run `python -m pytest` (full suite, ensures no regression to the rest of `spr_tool`)
- **Before `/gsd:verify-work`:** Full suite must be green, plus the hardware checkpoint (script run against the real Pi, pins confirmed, `pi_config.py` updated) signed off.
- **Max feedback latency:** 30 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 09-01-0X | 01 | 1 | D-01 | unit (monkeypatch `Button` to raise for specific pins) | `pytest tests/test_pi_hw.py::test_scan_skips_unavailable_pin -x` | ❌ W0 | ⬜ pending |
| 09-01-0X | 01 | 1 | D-01 | unit (fake Button with a scripted `is_pressed` sequence) | `pytest tests/test_pi_hw.py::test_edge_detection_dedupes_held_press -x` | ❌ W0 | ⬜ pending |
| 09-01-0X | 01 | 1 | D-05/D-06 | unit (fake `ImageDraw`-like object, assert helper calls/output shape) | `pytest tests/test_pi_hw.py::test_readout_uses_pi_display_helpers -x` | ❌ W0 | ⬜ pending |
| 09-0X-0X | TBD | TBD | D-07 | manual-only, hardware-gated (`checkpoint:human-verify`) | — | N/A | ⬜ pending |
| 09-0X-0X | TBD | TBD | D-08 | manual verification (grep) after the checkpoint | `grep -c "placeholder, hardware-gated" spr_tool/pi_config.py` (expect 0 for the confirmed constants) | N/A | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements

- [ ] `tests/test_pi_hw.py` — covers D-01 (safe candidate pin construction that
  skips a pin raising `GPIOZeroError` without crashing the scan, press-edge
  dedup logic so a held button doesn't fire repeatedly, and readout
  composition), using a `FakeButton` pattern mirroring
  `tests/test_pi_buttons.py`'s existing monkeypatch approach (STATE.md decision
  36) so the suite runs on this Windows dev machine with no real GPIO hardware.
- No new fixtures needed — `pi_display.py`'s existing pure-function design
  (Pillow-only, no hardware at import time) means a real `ImageDraw.Draw()`
  object can be used directly in tests without a fake device.

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Real BCM pin numbers for buttons/D-pad and display DC/RST | D-02, D-07 | Requires physical Pi Zero + HAT; candidate pin list (MEDIUM confidence) and DC/RST pins (LOW confidence, undocumented) can only be confirmed empirically | Run `scripts/test_pi_hw.py` on the real Pi via the deploy venv's Python (`~/spr-tool-venv/bin/python3 scripts/test_pi_hw.py`), press each button/D-pad direction in turn, read the live LCD readout, record confirmed pin per input. See 09-RESEARCH.md Open Questions 1-2 for the GPIO-23 display/button conflict and DC/RST empirical-trial order. |
| `pi_config.py` updated with confirmed values | D-08 | Requires the prior manual step's output | After the checkpoint, run `grep -c "placeholder, hardware-gated" spr_tool/pi_config.py` — expect 0 remaining matches for the 6 confirmed constants (`BUTTON_A_PIN`, `BUTTON_B_PIN`, `DPAD_UP_PIN`, `DPAD_DOWN_PIN`, `DISPLAY_GPIO_DC`, `DISPLAY_GPIO_RST`). |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 30s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
