---
phase: 8
slug: raspberry-pi-deployment
status: planned
nyquist_compliant: true
wave_0_complete: true
created: 2026-07-30
reconciled: 2026-07-30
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

Reconciled against the final `08-01-PLAN.md` through `08-07-PLAN.md` files (all 7 plans
now exist with concrete task/wave assignments). Every task's own `<verify><automated>`
command was checked for forward-references (targeting a test file/name that does not
yet exist at that point in the sequence) — see `08-02` through `08-06` revision notes;
all six identified forward-references were corrected to target only artifacts that
exist at that task's point in execution (import-checks, direct-call smoke tests, or
grep — never a `-k` filter selecting zero tests).

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 08-01-T2 | 08-01 | 1 | D-01/D-08 (Pitfall-1) | unit (mock `platform.system()` via monkeypatch) | `pytest tests/test_usb_driver.py -k test_backend_selection_linux -x -q` | ✅ created by 08-01 Task 2 | ⬜ pending execution |
| 08-06-T3 | 08-06 | 4 | D-05 | unit (mock `gpiozero.Button` via `FakeButtons`/`wait_for_confirm` mock) | `pytest tests/test_pi_ui.py -k test_upload_requires_button_confirm -x -q` | ✅ `tests/test_pi_ui.py` created by 08-05 Task 3, extended by 08-06 Task 3 | ⬜ pending execution |
| 08-02-T2 | 08-02 | 1 | D-06/D-07 | unit (tmp_path-based pointer fixtures) | `pytest tests/test_pi_firmware_pointer.py -x -q` | ✅ created by 08-02 Task 2 | ⬜ pending execution |
| 08-05-T3 | 08-05 | 3 | D-04 | unit (`unittest.mock.MagicMock` SPRRadio, mirrors existing `mock_radio` fixture pattern) | `pytest tests/test_pi_ui.py -k test_info_screen_calls_read_device_info -x -q` | ✅ created by 08-05 Task 3 | ⬜ pending execution |
| 08-07-T3(1,3) | 08-07 | 5 | D-02 | manual-only, hardware-gated | — (physical HAT pin confirmation + display/touch bring-up once unit is in hand) | N/A | ⬜ pending |
| 08-07-T3(6) | 08-07 | 5 | D-10 | manual-only, hardware-gated (`systemctl status`, reboot test) | — | N/A | ⬜ pending |
| 08-07-T2, T3(2) | 08-07 | 5 | D-09 (+ SSH prerequisite) | manual/checkpoint + integration, hardware-gated | `ssh -o BatchMode=yes -o ConnectTimeout=5 pi@192.168.68.117 "echo ok"` (Task 2), then live double-run of `./deploy/deploy.sh` (Task 3 step 2) | N/A | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*
*"⬜ pending execution" = plan is written and self-consistent; `/gsd:execute-phase 08` has not yet run. This is expected at planning time — sign-off below certifies plan quality, not runtime results.*

---

## Wave 0 Requirements

Absorbed into Wave 1 of the final plan set (no standalone Wave 0 plan was needed —
the two foundational fixes landed as ordinary Wave 1 plans with no cross-plan
dependencies):

- [x] `tests/test_pi_ui.py` — covers D-04, D-05 (menu/confirm-gate logic, mocked SPRRadio). Created by `08-05-PLAN.md` Task 3 (Wave 3), extended by `08-06-PLAN.md` Task 3 (Wave 4).
- [x] `tests/test_pi_firmware_pointer.py` — covers D-06/D-07 (active-file resolution logic). Created by `08-02-PLAN.md` Task 2 (Wave 1).
- [x] `tests/test_usb_driver.py::test_backend_selection_linux` — covers the libusb/armv6l backend-selection fix (Pitfall 1). Added by `08-01-PLAN.md` Task 2 (Wave 1); runs on any dev machine, no real hardware needed since it only tests branch logic.
- [x] SSH key-based auth to the Pi (`192.168.68.117`) — not a test file, but a literal environment prerequisite blocking any hardware-gated verification step. Formalized as `08-07-PLAN.md` Task 2, a `checkpoint:human-action` (Wave 5) — Claude cannot supply the Pi's password, so this is explicitly a human step, verified by Claude via non-interactive `ssh -o BatchMode=yes` before Task 3 proceeds.

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| SPI display + resistive touch bring-up | D-02 | Requires physical Pi Zero + touchscreen HAT; exact chipset/pinout unconfirmed (LOW confidence, product-family match only) | Flash Raspberry Pi OS, wire/seat the HAT, run display driver smoke test, confirm image renders and touch registers input |
| Physical button GPIO mapping and confirm-gate | D-05 | Depends on physical hardware pinout, unresolved in research | With hardware in hand, identify button GPIO pins (e.g. via `spotpear`-family `key_test_gpiozero.py`-style probe script), confirm each button maps correctly in code |
| systemd autostart on boot | D-10 | Requires a real boot cycle on the physical Pi | Deploy service, `sudo systemctl enable`, reboot Pi, confirm UI is live within expected time with no SSH login |
| Deploy script idempotency against real Pi | D-09 | Requires live SSH/SCP access to `192.168.68.117`, which is not yet configured (auth currently rejected) | Once SSH key auth is set up, run deploy script twice in a row, confirm both runs succeed with no errors |
| USB radio communication on Pi Zero's USB-OTG port | Goal (verification bullet) | Requires physical radio + Pi Zero; libusb backend fix must be verified against real hardware, not just unit-mocked | Connect SPR 7800S radio to Pi Zero USB-OTG port, run `spr-tool-pi` diagnostics/info screen, confirm device is detected and communicates |

All five rows above are executed as `08-07-PLAN.md` Task 3 (`checkpoint:human-verify`,
Wave 5), the phase's final hardware bring-up checkpoint; the SSH prerequisite for the
deploy-idempotency row is `08-07-PLAN.md` Task 2 (`checkpoint:human-action`, Wave 5).

---

## Validation Sign-Off

- [x] All tasks have `<automated>` verify or Wave 0 dependencies — every `auto` task across all 7 plans carries a self-consistent `<automated>` command (no forward-references to not-yet-created test files/names, confirmed by revision pass on 2026-07-30); the 3 `checkpoint:*` tasks (08-07 Task 2, Task 3) carry `<how-to-verify>` instead, per the checkpoint schema.
- [x] Sampling continuity: no 3 consecutive tasks without automated verify — only 2 consecutive checkpoint tasks exist (08-07 Tasks 2-3, both hardware-gated by necessity), preceded and followed by `auto` tasks with automated verify.
- [x] Wave 0 covers all MISSING references — no `<automated>MISSING — ...</automated>` placeholders remain anywhere in the 7 PLAN.md files; every verify command targets an artifact that exists at its point in the task sequence.
- [x] No watch-mode flags — confirmed, no `--watch`/`-w` flags in any verify command.
- [x] Feedback latency < 30s — all unit-test verify commands run in well under 30s (import-checks and single-module pytest runs); hardware-gated checkpoints are explicitly exempted (manual by nature).
- [x] `nyquist_compliant: true` set in frontmatter — set above.

**Approval:** Approved — reconciled against the final `08-01-PLAN.md` through
`08-07-PLAN.md` set on 2026-07-30, addressing gsd-plan-checker Warning 1
(forward-referencing verify commands in 08-02/08-03/08-04/08-05/08-06, corrected) and
Warning 2 (this file's tracking tables/frontmatter/sign-off, reconciled). Runtime
`⬜ pending` markers reflect that `/gsd:execute-phase 08` has not yet run — sign-off
here certifies plan quality/self-consistency, not execution results.
