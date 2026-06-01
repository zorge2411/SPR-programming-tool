---
phase: 3
slug: status-verification
status: draft
nyquist_compliant: false
wave_0_complete: false
created: 2026-06-01
---

# Phase 3 — Validation Strategy

> Per-phase validation contract for feedback sampling during execution.

---

## Test Infrastructure

| Property | Value |
|----------|-------|
| **Framework** | pytest 7.x (installed since Phase 1) |
| **Config file** | `pyproject.toml [tool.pytest.ini_options]` (already configured) |
| **Quick run command** | `pytest tests/ -x -q` |
| **Full suite command** | `pytest tests/ -v` |
| **Estimated runtime** | ~3-5 seconds (54 existing tests + ~8-12 new) |

---

## Sampling Rate

- **After every task commit:** Run `pytest tests/ -x -q`
- **After every plan wave:** Run `pytest tests/ -v`
- **Before `/gsd:verify-work`:** Full suite must be green AND hardware UAT (F4-r, F4-s) executed
- **Max feedback latency:** ~5 seconds (offline suite)

---

## Per-Task Verification Map

| Task ID | Plan | Wave | Requirement | Test Type | Automated Command | File Exists | Status |
|---------|------|------|-------------|-----------|-------------------|-------------|--------|
| 3-XX-XX | TBD | 0 | F4-a | unit | `pytest tests/test_protocol.py::test_is_failed_response -x` | ❌ W0 | ⬜ pending |
| 3-XX-XX | TBD | 0 | F4-b | unit | `pytest tests/test_protocol.py::test_is_failed_response_bare_code_zero -x` | ❌ W0 | ⬜ pending |
| 3-XX-XX | TBD | 0 | F4-c | unit | `pytest tests/test_protocol.py::test_verify_failure_constants -x` | ❌ W0 | ⬜ pending |
| 3-XX-XX | TBD | 0 | F4-d | unit | `pytest tests/test_protocol.py::test_verify_timeouts_in_protocol_module -x` | ❌ W0 | ⬜ pending |
| 3-XX-XX | TBD | 1 | F4-e | unit | `pytest tests/test_usb_driver.py::test_verify_happy_path -x` | ❌ W0 | ⬜ pending |
| 3-XX-XX | TBD | 1 | F4-f | unit | `pytest tests/test_usb_driver.py::test_verify_serial_mismatch -x` | ❌ W0 | ⬜ pending |
| 3-XX-XX | TBD | 1 | F4-g | unit | `pytest tests/test_usb_driver.py::test_verify_leading_zero_mismatch -x` | ❌ W0 | ⬜ pending |
| 3-XX-XX | TBD | 1 | F4-h | unit | `pytest tests/test_usb_driver.py::test_verify_status_timeout -x` | ❌ W0 | ⬜ pending |
| 3-XX-XX | TBD | 1 | F4-i | unit | `pytest tests/test_usb_driver.py::test_verify_malformed_xml -x` | ❌ W0 | ⬜ pending |
| 3-XX-XX | TBD | 1 | F4-j | unit | `pytest tests/test_usb_driver.py::test_verify_anomalous_drain -x` | ❌ W0 | ⬜ pending |
| 3-XX-XX | TBD | 1 | F4-k | unit | `pytest tests/test_usb_driver.py::test_verify_drain_skips_gps_broadcast -x` | ❌ W0 | ⬜ pending |
| 3-XX-XX | TBD | 1 | F4-l | unit | `pytest tests/test_usb_driver.py::test_verify_without_connect_raises -x` | ❌ W0 | ⬜ pending |
| 3-XX-XX | TBD | 1 | F4-m | unit | `pytest tests/test_usb_driver.py::test_verify_reuses_open_device -x` | ❌ W0 | ⬜ pending |
| 3-XX-XX | TBD | 2 | F4-n | unit | `pytest tests/test_cli.py::test_upload_skip_verify_exit_4 -x` | ❌ W0 | ⬜ pending |
| 3-XX-XX | TBD | 2 | F4-o | unit | `pytest tests/test_cli.py::test_upload_verify_failure_modes -x` | ❌ W0 | ⬜ pending |
| 3-XX-XX | TBD | 2 | F4-p | unit | `pytest tests/test_cli.py::test_upload_verify_success_copy -x` | ❌ W0 | ⬜ pending |
| 3-XX-XX | TBD | 2 | F4-q | unit | `pytest tests/test_cli.py::test_skip_verify_warns_stderr -x` | ❌ W0 | ⬜ pending |

*Status: ⬜ pending · ✅ green · ❌ red · ⚠️ flaky*

*Task IDs will be filled in by the planner as plans are created. Plan column links the requirement to its owning plan.*

---

## Wave 0 Requirements

- [ ] `tests/fixtures.py` — add `FRAME_SUS_155_STATUS_RADIO` (249 B byte-exact from `spr_sus_capture.json` f155) and `FRAME_SYNTH_FAILED_STATUS` (synthesized failure XML)
- [ ] `tests/test_protocol.py` — RED test stubs for F4-a, F4-b, F4-c, F4-d (constants + `is_failed_response` helper)
- [ ] `tests/test_usb_driver.py` — RED test stubs for F4-e through F4-m (`SPRRadio.verify()` mock-driven unit tests)
- [ ] `tests/test_cli.py` — RED test stubs for F4-n through F4-q (CLI `--skip-verify` flag + exit codes + copy)
- [ ] No framework install needed (pytest already configured in Phase 1)
- [ ] No new dependencies (everything carried from Phase 2)

---

## Manual-Only Verifications

| Behavior | Requirement | Why Manual | Test Instructions |
|----------|-------------|------------|-------------------|
| Real radio upload + verify happy path | F4-r | Requires live SPR 7800S hardware (radio 046932) | `spr-tool upload --upload <file>` against real radio; expect exit 0 + `✓ Uploaded and verified: ... → radio 046932.` |
| Real radio upload + `--skip-verify` | F4-s | Requires live SPR 7800S hardware | `spr-tool upload --upload <file> --skip-verify`; expect exit 4 + unverified copy + stderr warning |

---

## Validation Sign-Off

- [ ] All tasks have `<automated>` verify or Wave 0 dependencies
- [ ] Sampling continuity: no 3 consecutive tasks without automated verify
- [ ] Wave 0 covers all MISSING references (fixtures, RED test stubs)
- [ ] No watch-mode flags
- [ ] Feedback latency < 5s offline
- [ ] `nyquist_compliant: true` set in frontmatter after Wave 0 lands and all tests turn green

**Approval:** pending
