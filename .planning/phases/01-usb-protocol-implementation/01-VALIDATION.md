---
phase: 1
slug: usb-protocol-implementation
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-05-29
---

# Phase 1 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest (latest; not yet installed — Wave 0 installs) |
| **Config file** | `pyproject.toml` `[tool.pytest.ini_options]` (Wave 0 creates) |
| **Quick run command** | `pytest tests/ -x -q` |
| **Full suite command** | `pytest tests/ -v` |
| **Estimated runtime** | ~5 seconds (all offline/mocked) |

---

## Sampling Rate

- **After every task commit:** Run `pytest tests/ -x -q`
- **After every plan wave:** Run `pytest tests/ -v`
- **Before `/gsd:verify-work`:** Full offline suite green + CLI smoke test on real radio
- **Max feedback latency:** 10 seconds (offline tests)

---

## Per-Task Verification Map

Test names match the function names declared in the plans (01-01..01-04).

| Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|------|------|-------------|-----------|-------------------|-------------|--------|
| 01-01 | 0 | infra | n/a | `pytest --collect-only -q tests` exits 0 (≥7 collected) | ❌ W0 | ⬜ pending |
| 01-02 | 1 | F1/F3 (VID/PID + EP consts) | unit | `pytest tests/test_protocol.py::test_vid_pid_constants -x` | ❌ W0 | ⬜ pending |
| 01-02 | 1 | F3 (OUT frame header pack) | unit | `pytest tests/test_protocol.py::test_spr_out_header -x` | ❌ W0 | ⬜ pending |
| 01-02 | 1 | F3 (auth frame bytes) | unit | `pytest tests/test_protocol.py::test_build_auth_frame_bytes -x` | ❌ W0 | ⬜ pending |
| 01-02 | 1 | F1 (IN frame XML scan) | unit | `pytest tests/test_protocol.py::test_extract_xml_from_inframe -x` | ❌ W0 | ⬜ pending |
| 01-02 | 1 | F1 (multi-frame buffer) | unit | `pytest tests/test_protocol.py::test_extract_xml_multiframe -x` | ❌ W0 | ⬜ pending |
| 01-02 | 1 | F1 (BOM handling) | unit | `pytest tests/test_protocol.py::test_extract_xml_handles_bom -x` | ❌ W0 | ⬜ pending |
| 01-02 | 1 | F1 (serial_num 046932 string) | unit (fixture) | `pytest tests/test_protocol.py::test_parse_status_serial -x` | ❌ W0 | ⬜ pending |
| 01-02 | 1 | F1 (missing serial error) | unit | `pytest tests/test_protocol.py::test_parse_status_missing_serial -x` | ❌ W0 | ⬜ pending |
| 01-03 | 2 | F1 (device not found) | unit (mock) | `pytest tests/test_usb_driver.py::test_find_radio_not_found -x` | ❌ W0 | ⬜ pending |
| 01-03 | 2 | F1 (multiple devices warn) | unit (mock) | `pytest tests/test_usb_driver.py::test_find_radio_multiple -x` | ❌ W0 | ⬜ pending |
| 01-03 | 2 | F3 (CDC handshake calls) | unit (mock) | `pytest tests/test_usb_driver.py::test_cdc_handshake_sequence -x` | ❌ W0 | ⬜ pending |
| 01-03 | 2 | F1 (read serial via XML) | unit (fixture) | `pytest tests/test_usb_driver.py::test_read_serial_num -x` | ❌ W0 | ⬜ pending |
| 01-03 | 2 | F1 (no-serial error path) | unit (mock) | `pytest tests/test_usb_driver.py::test_read_device_info_no_serial -x` | ❌ W0 | ⬜ pending |
| 01-04 | 3 | F1 (CLI prints serial) | unit (mock) | `pytest tests/test_cli.py::test_cli_info_prints_serial -x` | ❌ W0 | ⬜ pending |
| 01-04 | 3 | F1/D-10 (serial leading zero) | unit (mock) | `pytest tests/test_cli.py::test_cli_serial_is_string_with_leading_zero -x` | ❌ W0 | ⬜ pending |
| 01-04 | 3 | F1 (not-found nonzero exit) | unit (mock) | `pytest tests/test_cli.py::test_cli_not_found_exit_nonzero -x` | ❌ W0 | ⬜ pending |
| 01-04 | 3 | F1/F3 (real-radio smoke) | integration | manual: `python -m spr_tool.cli --info` (hardware-gated checkpoint) | hardware-gated | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

---

## Wave 0 Requirements (Plan 01-01)

- [ ] `pip install pyusb>=1.3 libusb-package>=1.0.26 pytest>=8.0` — none present yet
- [ ] `pyproject.toml` with `[tool.pytest.ini_options]` and `testpaths = ["tests"]`
- [ ] `tests/conftest.py` — shared mock fixtures (fake `usb.core.Device`; EP 0x84 response byte fixtures captured verbatim from `spr_prog_capture.json` frames 599/605/613)
- [ ] `tests/test_protocol.py` — stubs for VID/PID consts, OUT frame header, auth frame, inbound XML extraction (incl. multiframe + BOM), serial_num parse (F1, F3)
- [ ] `tests/test_usb_driver.py` — stubs for find/handshake/serial-read (F1, F3)
- [ ] `tests/test_cli.py` — stubs for `--info` serial print + exit codes (F1)
- [ ] After collection succeeds, Plan 01-01 sets `wave_0_complete: true` in this file's frontmatter

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Full connect → claim ifaces 2+3 → CDC handshake → auth/status query → read serial | F1, F3 | Requires real SPR 7800S radio; cannot be mocked end-to-end | Connect radio over USB, run `python -m spr_tool.cli --info`, confirm it prints serial `046932` (or the unit's value) and software version without hanging |
| Linux `cdc_acm` kernel-driver detach succeeds | F1 | OS/hardware-specific behavior | On Linux target with radio attached, run CLI; confirm no `[Errno 16] Resource busy` and interfaces claimed |
| CDC handshake repetition count / timing | F3 | Capture taken with RNDIS driver active; real minimal sequence unknown | Start with minimal handshake; if EP 0x84 silent, expand per RESEARCH.md note; record working sequence |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references
- [ ] No watch-mode flags
- [ ] Feedback latency < 10s
- [ ] `nyquist_compliant: true` set in frontmatter

**Approval:** pending
