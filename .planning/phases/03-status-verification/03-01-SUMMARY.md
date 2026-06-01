---
phase: 03-status-verification
plan: "01"
subsystem: protocol-verification-foundation
tags: [tdd, protocol, fixtures, phase3-wave0]
dependency_graph:
  requires: [02-05]
  provides: [FRAME_SUS_155_STATUS_RADIO, FRAME_SYNTH_FAILED_STATUS, VERIFY_TIMEOUT_MS, VERIFY_DRAIN_WINDOW_MS, VERIFY_FAILURE_*, is_failed_response, VerificationError]
  affects: [spr_tool/protocol.py, tests/fixtures.py, tests/test_protocol.py, tests/test_usb_driver.py, tests/test_cli.py]
tech_stack:
  added: []
  patterns: [tdd-wave0-red-green, byte-exact-fixture, named-failure-mode-constants]
key_files:
  created: []
  modified:
    - tests/fixtures.py
    - spr_tool/protocol.py
    - tests/test_protocol.py
    - tests/test_usb_driver.py
    - tests/test_cli.py
decisions:
  - "Use import re as _re at bottom of protocol.py to avoid touching existing module-level imports"
  - "FRAME_SYNTH_FAILED_STATUS uses outer header 0000000000021100 + inner 0100<paylen>00021100 matching EP 0x84 frame shape"
  - "VerificationError exposes .mode attribute (not .failure_mode per Pattern 1 pseudocode) to match the plan interface spec"
metrics:
  duration_s: 395
  completed_date: "2026-06-01"
  tasks_completed: 3
  tasks_total: 3
  files_changed: 5
requirements: [F4]
---

# Phase 03 Plan 01: Wave 0 Foundation — Fixtures, Protocol Primitives, RED Test Stubs

Wave 0 of Phase 3 establishes byte-exact test fixtures from `spr_sus_capture.json`, adds named failure-mode constants and the `is_failed_response` helper to `protocol.py`, and scaffolds RED test stubs for every offline F4 acceptance criterion (F4-a..F4-q).

## New Constants Added to `protocol.py`

| Name | Value | Source |
|------|-------|--------|
| `VERIFY_TIMEOUT_MS` | `5000` | D-08 — active status round-trip budget (~165x observed 30 ms RTT) |
| `VERIFY_DRAIN_WINDOW_MS` | `1000` | D-08 — bounded passive-read window; covers 1 Hz GPS broadcast cadence |
| `VERIFY_FAILURE_SERIAL_MISMATCH` | `"serial_mismatch"` | D-04 |
| `VERIFY_FAILURE_STATUS_TIMEOUT` | `"status_timeout"` | D-04 |
| `VERIFY_FAILURE_POST_EOF_TIMEOUT` | `"post_eof_timeout"` | D-04 |
| `VERIFY_FAILURE_ANOMALOUS_RESPONSE` | `"anomalous_response"` | D-04 |
| `VERIFY_FAILURE_MALFORMED_XML` | `"malformed_xml"` | D-04 |

## `is_failed_response` Signature and Fact 6 Rationale

```python
def is_failed_response(raw: bytes) -> bool
```

Detects a non-zero `code` attribute in EP 0x84 responses using a compiled regex `_CODE_PATTERN = _re.compile(rb'code="(\d+)"')`. Returns `True` only if the matched digit group is not `b"0"`.

**Fact 6 rationale:** The radio can emit `<result code="0" />` without a `string="Succeeded"` attribute (`spr_sus_capture.json` f463). Detecting failure via _absence of "Succeeded"_ would be a false positive on this legitimate success variant. Instead, `is_failed_response` detects presence of a non-zero `code=` value — a symmetrically correct but independent check from `is_succeeded_response()`.

The existing `is_succeeded_response()` (Phase 2, STATE.md Key Decision #7) is unchanged. It continues to require both `b"Succeeded"` and `b'code="0"'` for robustness.

## `VerificationError` Signature

```python
class VerificationError(RuntimeError):
    mode: str
    detail: str | None
    def __init__(self, mode: str, detail: str | None = None) -> None
```

The `.mode` attribute is one of the `VERIFY_FAILURE_*` constants. The CLI (Wave 2, plan 03-03) keys on `.mode` to select the named-mode error copy (D-04). The exception message is `"verify failed: {mode}"` or `"verify failed: {mode} — {detail}"`.

## New Fixtures in `tests/fixtures.py`

### `FRAME_SUS_155_STATUS_RADIO` (249 bytes)
Byte-exact from `spr_sus_capture.json` frame 155. Contains:
- Outer 8-byte header: `00 00 00 00 00 02 11 00`
- Inner 8-byte header: `23 00 e9 00 00 02 11 00` (msg=0x0023, paylen=0xe9=233, channel=00021100)
- 233 bytes of status XML with `<serial_num>046932</serial_num>`, `<control_software_version>SPR_RELEASE_B_7_06_00</control_software_version>`, `<ipl_software_version>04.05</ipl_software_version>`

Assertion: `assert len(FRAME_SUS_155_STATUS_RADIO) == 249`

### `FRAME_SYNTH_FAILED_STATUS` (109 bytes)
Synthesized failure fixture — no Failed XML exists in either capture (RESEARCH Fact 5). Constructed from outer header `00 00 00 00 00 02 11 00` + inner frame header with msg=0x0001 and paylen of the XML payload + the Failed XML `<?xml version="1.0" encoding="UTF-8"?><response><result code="2" string="Failed"/></response>`.

Assertions: `b'code="2"' in FRAME_SYNTH_FAILED_STATUS` and `b'Failed' in FRAME_SYNTH_FAILED_STATUS`.

## Test Status After This Plan

| Tests | Status | Location |
|-------|--------|----------|
| F4-a: `test_is_failed_response` | GREEN | `tests/test_protocol.py` |
| F4-b: `test_is_failed_response_bare_code_zero` | GREEN | `tests/test_protocol.py` |
| F4-c: `test_verify_failure_constants` | GREEN | `tests/test_protocol.py` |
| F4-d: `test_verify_timeouts_in_protocol_module` | GREEN | `tests/test_protocol.py` |
| F4-e: `test_verify_happy_path` | RED | `tests/test_usb_driver.py` |
| F4-f: `test_verify_serial_mismatch` | RED | `tests/test_usb_driver.py` |
| F4-g: `test_verify_leading_zero_mismatch` | RED | `tests/test_usb_driver.py` |
| F4-h: `test_verify_status_timeout` | RED | `tests/test_usb_driver.py` |
| F4-i: `test_verify_malformed_xml` | RED | `tests/test_usb_driver.py` |
| F4-j: `test_verify_anomalous_drain` | RED | `tests/test_usb_driver.py` |
| F4-k: `test_verify_drain_skips_gps_broadcast` | RED | `tests/test_usb_driver.py` |
| F4-l: `test_verify_without_connect_raises` | RED | `tests/test_usb_driver.py` |
| F4-m: `test_verify_reuses_open_device` | RED | `tests/test_usb_driver.py` |
| F4-n: `test_upload_skip_verify_exit_4` | RED | `tests/test_cli.py` |
| F4-o: `test_upload_verify_failure_modes` (×4) | RED | `tests/test_cli.py` |
| F4-p: `test_upload_verify_success_copy` | RED | `tests/test_cli.py` |
| F4-q: `test_skip_verify_warns_stderr` | RED | `tests/test_cli.py` |
| D-04 stub: `test_upload_midstream_runtimeerror_exit_2` | RED | `tests/test_cli.py` |

RED tests fail with `AttributeError: 'SPRRadio' object has no attribute 'verify'` (F4-e..F4-m) and `SystemExit: 2` from argparse (F4-n, F4-q, unrecognized `--skip-verify` argument) — confirming the contracts Wave 1 and Wave 2 must satisfy. Total test collection: 75 tests, no import errors.

## Commits

| Hash | Description |
|------|-------------|
| `011efbd` | feat(03-01): add Phase 3 fixtures and protocol constants/helpers |
| `dcec98d` | test(03-01): add F4-a..F4-d GREEN tests for protocol-layer primitives |
| `3c215f0` | test(03-01): add RED test stubs F4-e..F4-q for verify() and CLI wiring |

## Deviations from Plan

None — plan executed exactly as written. The `VerificationError` class uses `.mode` (not `.failure_mode` as in Pattern 1 pseudocode in RESEARCH.md) because the plan's `<interfaces>` block explicitly specifies the `.mode` attribute name, which takes precedence over the pseudocode pattern.

## Known Stubs

None. All Phase 3 Wave 0 artifacts are complete and correct. The RED tests (F4-e..F4-q) are intentionally incomplete — they are contracts for Wave 1 (plan 03-02) and Wave 2 (plan 03-03), not stubs that prevent this plan's goal from being achieved.

## Self-Check: PASSED
