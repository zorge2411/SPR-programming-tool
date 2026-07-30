---
phase: 8
slug: raspberry-pi-deployment
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-07-30
---

# Phase 8 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 8.x (per `requirements.txt`: `pytest>=8.0`; `pyproject.toml` dev extra: `pytest>=7.0`) |
| **Config file** | `pyproject.toml` `[tool.pytest.ini_options]` — `testpaths = ["tests"]` |
| **Quick run command** | `python -m pytest tests/ -k "pi_ui or pi_buttons or pi_firmware" -x` |
| **Full suite command** | `python -m pytest` (125 tests currently pass; run from repo root) |
| **Estimated runtime** | ~30 seconds (full suite, per existing project baseline) |

---

## Sampling Rate

- **After every task commit:** Run `python -m pytest tests/ -k "pi_"` (fast subset covering new Pi-side logic modules)
- **After every plan wave:** Run `python -m pytest` (full 125+ existing tests, ensures no regression to CLI/driver code)
- **Before `/gsd:verify-work`:** Full suite must be green, plus manual hardware-gated checkpoints (display bring-up, button pinout confirmation, systemd boot test, live deploy-script dry run against `192.168.68.117`) explicitly signed off
- **Max feedback latency:** 30 seconds

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 08-01-XX | TBD | 0 | D-01/Pitfall-1 | unit (mock `platform.system()`) | `pytest tests/test_usb_driver.py::test_backend_selection_linux -x` | ❌ W0 | ⬜ pending |
| 08-XX-XX | TBD | TBD | D-05 | unit (mock `gpiozero.Button`) | `pytest tests/test_pi_ui.py::test_upload_requires_button_confirm -x` | ❌ W0 | ⬜ pending |
| 08-XX-XX | TBD | TBD | D-06/D-07 | unit | `pytest tests/test_pi_firmware_pointer.py -x` | ❌ W0 | ⬜ pending |
| 08-XX-XX | TBD | TBD | D-04 | unit (reuse existing `mock_radio` fixture) | `pytest tests/test_pi_ui.py::test_info_screen_calls_read_device_info -x` | ❌ W0 | ⬜ pending |
| 08-XX-XX | TBD | TBD | D-02 (display/touch chip, button pinout) | manual-only, hardware-gated | — (physical verification once unit is in hand) | N/A | ⬜ pending |
| 08-XX-XX | TBD | TBD | D-10 (systemd autostart) | manual-only, hardware-gated (`systemctl status`, reboot test) | — | N/A | ⬜ pending |
| 08-XX-XX | TBD | TBD | D-09 (deploy script idempotency) | manual/integration, hardware-gated | — (run against real Pi once SSH auth established) | N/A | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*
*Exact task IDs/plan/wave to be filled in by the planner once PLAN.md files exist.*

---

## Wave 0 Requirements

- [ ] `tests/test_pi_ui.py` — covers D-04, D-05 (menu/confirm-gate logic, mocked SPRRadio via existing `mock_radio` fixture pattern)
- [ ] `tests/test_pi_firmware_pointer.py` — covers D-06/D-07 (active-file resolution logic)
- [ ] `tests/test_usb_driver.py::test_backend_selection_linux` (or similar) — covers the libusb/armv6l backend-selection fix (Pitfall 1); can run on any dev machine, doesn't need real hardware since it only tests branch logic
- [ ] SSH key-based auth to the Pi (`192.168.68.117`) — not a test file, but a literal environment prerequisite blocking any hardware-gated verification step; verified during research that publickey/password auth are both currently rejected — must be an explicit Wave 0 task, not assumed

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| SPI display + resistive touch bring-up | D-02 | Requires physical Pi Zero + touchscreen HAT; exact chipset/pinout unconfirmed (LOW confidence, product-family match only) | Flash Raspberry Pi OS, wire/seat the HAT, run display driver smoke test, confirm image renders and touch registers input |
| Physical button GPIO mapping and confirm-gate | D-05 | Depends on physical hardware pinout, unresolved in research | With hardware in hand, identify button GPIO pins (e.g. via `spotpear`-family `key_test_gpiozero.py`-style probe script), confirm each button maps correctly in code |
| systemd autostart on boot | D-10 | Requires a real boot cycle on the physical Pi | Deploy service, `sudo systemctl enable`, reboot Pi, confirm UI is live within expected time with no SSH login |
| Deploy script idempotency against real Pi | D-09 | Requires live SSH/SCP access to `192.168.68.117`, which is not yet configured (auth currently rejected) | Once SSH key auth is set up, run deploy script twice in a row, confirm both runs succeed with no errors |
| USB radio communication on Pi Zero's USB-OTG port | Goal (verification bullet) | Requires physical radio + Pi Zero; libusb backend fix must be verified against real hardware, not just unit-mocked | Connect SPR 7800S radio to Pi Zero USB-OTG port, run `spr-tool-pi` diagnostics/info screen, confirm device is detected and communicates |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 30s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
