---
phase: 03-status-verification
verified: 2026-06-09T00:00:00Z
status: passed
score: 8/8 must-haves verified
re_verification: false
---

# Phase 3: Status Verification — Verification Report

**Phase Goal:** Confirm upload succeeded and radio accepted it — via SPRRadio.verify(), --skip-verify escape hatch, named failure modes, and exit codes 0/2/3/4.
**Verified:** 2026-06-09
**Status:** PASSED
**Re-verification:** No — initial verification

---

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | protocol.py defines VERIFY_TIMEOUT_MS=5000 and VERIFY_DRAIN_WINDOW_MS=1000 | VERIFIED | Lines 198–201, protocol.py — both constants present with exact values |
| 2 | protocol.py defines five VERIFY_FAILURE_* string constants with D-04 names | VERIFIED | Lines 206–210, protocol.py — all five strings present and correct |
| 3 | protocol.py defines is_failed_response(raw: bytes) -> bool | VERIFIED | Lines 215–227, protocol.py — full implementation using compiled regex |
| 4 | protocol.py defines VerificationError with mode attribute | VERIFIED | Lines 229–239, protocol.py — subclasses RuntimeError, exposes .mode and .detail |
| 5 | SPRRadio.verify(initial_info) exists and raises correct VerificationError modes | VERIFIED | Lines 623–703, usb_driver.py — full implementation with dev=None guard, all 5 failure paths |
| 6 | --skip-verify flag accepted; exit 4 + WARNING to stderr | VERIFIED | Lines 59–66 (argparse), 260–269 (handler), cli.py |
| 7 | Successful verify produces exit 0 + "✓ Uploaded and verified" copy | VERIFIED | Lines 319–323, cli.py — exact copy with leading zero serial |
| 8 | Verify failure produces exit 3 + named-mode stderr + DO NOT POWER CYCLE language | VERIFIED | Lines 272–317, cli.py — all 5 named modes handled with correct copy |

**Score:** 8/8 truths verified

---

### Required Artifacts

| Artifact | Expected | Level 1: Exists | Level 2: Substantive | Level 3: Wired | Status |
|----------|----------|-----------------|----------------------|----------------|--------|
| `spr_tool/protocol.py` | VERIFY_TIMEOUT_MS, VERIFY_DRAIN_WINDOW_MS, 5x VERIFY_FAILURE_*, is_failed_response, VerificationError | YES | YES (full implementations, not stubs) | YES (imported by usb_driver.py and cli.py) | VERIFIED |
| `spr_tool/usb_driver.py` | SPRRadio.verify(), SPRRadio._drain_post_verify_window() | YES | YES (full implementation, 80+ lines) | YES (called from cli._run_upload) | VERIFIED |
| `spr_tool/cli.py` | --skip-verify flag, exit codes 0/2/3/4, named-mode error copy | YES | YES (full Step 6 verify block) | YES (calls radio.verify(info) post-upload) | VERIFIED |
| `tests/fixtures.py` | FRAME_SUS_155_STATUS_RADIO (249 B), FRAME_SYNTH_FAILED_STATUS | YES | YES (byte-exact, asserts at module load) | YES (imported by test_usb_driver.py) | VERIFIED |
| `tests/test_protocol.py` | F4-a..F4-d tests (is_failed_response, constants, timeouts) | YES | YES (4 test functions with substantive assertions) | YES (run by pytest) | VERIFIED |
| `tests/test_usb_driver.py` | F4-e..F4-m tests (verify() paths, F4-l no-device, F4-m reuse) | YES | YES (9 test functions covering all failure modes) | YES (run by pytest) | VERIFIED |
| `tests/test_cli.py` | F4-n..F4-q tests (skip-verify, exit codes, copy) + F4 RED stub | YES | YES (6 test functions/parametrize sets) | YES (run by pytest) | VERIFIED |

---

### Key Link Verification

| From | To | Via | Status | Evidence |
|------|----|-----|--------|----------|
| `cli._run_upload()` | `SPRRadio.verify()` | `radio.verify(info)` after send_file(), before radio.close() | WIRED | cli.py line 272: `radio.verify(info)` inside try block, before `finally: radio.close()` |
| `cli._run_upload()` | `protocol.VerificationError` → exit 3 | `except protocol.VerificationError as ve; ve.mode → copy lookup → return 3` | WIRED | cli.py lines 273–317: full exception handler keyed on ve.mode, returns 3 |
| `cli._run_upload()` | `--skip-verify` → exit 4 | `if args.skip_verify: print WARNING to stderr; return 4` | WIRED | cli.py lines 260–269 |
| `SPRRadio.verify()` | `protocol.build_status_frame()` + `protocol.parse_status()` | `self._ep_write(protocol.build_status_frame(), ...)` | WIRED | usb_driver.py line 649 |
| `SPRRadio._drain_post_verify_window()` | `protocol.is_failed_response()` | anomaly detector in drain loop | WIRED | usb_driver.py line 741: `if protocol.is_failed_response(raw):` |
| `SPRRadio._drain_post_verify_window()` | GPS broadcast skip | `raw[4:8] == protocol.BROADCAST_CHANNEL` direct channel check (NOT _classify_ep84_frame) | WIRED | usb_driver.py line 732 — deviation from plan is correct (avoids classifier fallback bug) |

---

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
|----------|---------------|--------|--------------------|--------|
| `cli._run_upload` | `info` dict (serial_num) | `radio.connect()` → `read_device_info()` → `parse_status()` | YES — reads from EP 0x84, parses XML | FLOWING |
| `SPRRadio.verify()` | `post_info` dict | `protocol.parse_status()` on live EP 0x84 status response | YES — re-polls radio after upload | FLOWING |
| `cli._run_upload` success print | `serial`, `filename`, `total` | `info["serial_num"]`, `os.path.basename(file_path)`, `os.path.getsize(file_path)` | YES — real values from connect + filesystem | FLOWING |

---

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| Full offline test suite | `python -m pytest -q --tb=short` | 75 passed in 0.82s | PASS |
| F4-a (is_failed_response) | `pytest tests/test_protocol.py::test_is_failed_response -q` | Included in 75 passed | PASS |
| F4-d (timeout constants) | `pytest tests/test_protocol.py::test_verify_timeouts_in_protocol_module -q` | Included in 75 passed | PASS |
| F4-e (verify happy path) | `pytest tests/test_usb_driver.py::test_verify_happy_path -q` | Included in 75 passed | PASS |
| F4-n (skip-verify exit 4) | `pytest tests/test_cli.py::test_upload_skip_verify_exit_4 -q` | Included in 75 passed | PASS |
| F4-o (failure mode exit 3) | `pytest tests/test_cli.py::test_upload_verify_failure_modes -q` | Included in 75 passed (4 parametrized) | PASS |
| F4-p (verified success copy) | `pytest tests/test_cli.py::test_upload_verify_success_copy -q` | Included in 75 passed | PASS |
| F4-q (skip-verify warning) | `pytest tests/test_cli.py::test_skip_verify_warns_stderr -q` | Included in 75 passed | PASS |
| D-04 exit-2 tightening | `pytest tests/test_cli.py::test_upload_midstream_runtimeerror_exit_2 -q` | Included in 75 passed | PASS |

---

### Requirements Coverage

| Requirement | Source Plan | Description (from REQUIREMENTS.md) | Status | Evidence |
|-------------|------------|--------------------------------------|--------|----------|
| F4 | 03-01, 03-02, 03-03 | Confirm upload succeeded; detect errors (timeout, mismatch); clear pass/fail status | SATISFIED | SPRRadio.verify() implements active status poll + bounded drain; CLI renders all outcomes with named-mode copy; hardware UAT on radio 047507 exit 0 (F4-r) and exit 4 (F4-s) documented in 03-03-SUMMARY.md |

Note: REQUIREMENTS.md F4 references endpoint "0x82" and "CRC or checksum verification" — these are the original high-level requirements written before the protocol was reverse-engineered. The implemented verification (EP 0x84 status re-poll, serial string-compare, bounded drain) satisfies the ROADMAP Phase 3 acceptance criteria ("Tool reads back data from radio / Successfully validates upload / Clear pass/fail status shown to user"), which are the operative acceptance criteria for this phase. The ROADMAP acceptance criteria are fully met.

---

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| None detected | — | No TODOs, placeholders, empty returns, or hardcoded stubs in Phase 3 code | — | — |

Specific checks performed:

- `protocol.py` lines 190–239: Phase 3 additions — no TODOs, no return stubs, regex compiled at module load
- `usb_driver.py` lines 620–755: `verify()` and `_drain_post_verify_window()` — full implementations, no `return {}`, no `raise NotImplementedError`
- `cli.py` lines 259–325: Step 6 verify block — all 5 named modes have real copy strings, no placeholder copy
- `tests/test_usb_driver.py` lines 785–910: 9 verify tests — all substantive with real assertions, none are pass-stubs
- `tests/test_cli.py` lines 264–363: 6 verify/skip-verify tests — all have assertions; `FakeRadioForVerify` has configurable verify behavior

One notable implementation decision (documented in 03-02-SUMMARY.md, not a defect): `_drain_post_verify_window()` uses `raw[4:8] == protocol.BROADCAST_CHANNEL` direct byte check instead of `_classify_ep84_frame()` result. This is strictly MORE correct than the plan — the Phase 2 classifier's final fallback returns "broadcast" for ANY unknown-channel frame, which would incorrectly skip Failed XML on the status channel (00021100). The fix avoids that bug.

---

### Human Verification Required

**F4-r and F4-s hardware UAT** — already completed and documented in 03-03-SUMMARY.md:

- F4-r: `python -m spr_tool.cli upload --upload "Aktiv skabelon i HVS SPR HVS 4 DEL 01012021 SA.hcpa"` against radio 047507 → exit 0, `✓ Uploaded and verified: ... → radio 047507.`, empty stderr, wall-clock ~22s (verify sub-second)
- F4-s: same command with `--skip-verify` → exit 4, `WARNING: --skip-verify set; the upload was NOT verified against the radio.` on stderr, `Upload complete (unverified): ... → radio 047507.` on stdout

These tests were run against a real SPR 7800S (serial 047507, not 046932 as planned — same model, no impact on correctness). Both leading zeros preserved. Verify wall-clock well within the 2s budget.

The hardware UAT gate (Task 2, plan 03-03) is marked complete. No further human verification is required.

---

### Gaps Summary

No gaps. All 8 observable truths are verified. All artifacts exist, are substantive, and are correctly wired. The full offline test suite (75 tests covering F4-a through F4-q plus Phase 1/2 regressions) passes in 0.82s. Hardware UAT F4-r and F4-s are documented as passed in the SUMMARY.

---

## Key Findings

### Confirmed Present and Correct

1. **protocol.py Phase 3 additions** (lines 190–239): All 9 exports confirmed — VERIFY_TIMEOUT_MS=5000, VERIFY_DRAIN_WINDOW_MS=1000, five VERIFY_FAILURE_* strings with exact D-04 values, is_failed_response() using compiled regex, VerificationError with .mode/.detail attributes.

2. **SPRRadio.verify()** (usb_driver.py lines 623–703): Full implementation — dev=None guard, status write/read with RuntimeError→status_timeout mapping, XML parse with malformed_xml fallback, string-compare serial (no int()), control_software_version optional comparison, drain delegation to _drain_post_verify_window().

3. **SPRRadio._drain_post_verify_window()** (usb_driver.py lines 705–755): Correct implementation — 200ms slices, direct BROADCAST_CHANNEL byte check (not classifier fallback), is_failed_response() on non-broadcast frames, anomalous_response raise on code!=0.

4. **cli.py --skip-verify wiring** (lines 59–66, 260–269): Flag declared with correct action="store_true"; handler prints WARNING to stderr and "Upload complete (unverified):" to stdout; returns exit 4.

5. **cli.py verify integration** (lines 271–323): radio.verify(info) called with connect-time info; VerificationError caught and dispatched to named-mode copy; all 5 modes produce "ERROR: ... do not power-cycle" to stderr; exit 3 returned; success path prints "✓ Uploaded and verified:" and returns 0.

6. **D-04 exit-code tightening**: Mid-upload RuntimeError returns exit 2 (was exit 1 in Phase 2). test_upload_midstream_runtimeerror_exit_2 confirms this GREEN.

7. **Phase 2 test compatibility**: FakeRadio in test_cli.py has a no-op verify() method; test_upload_happy_path asserts "✓ Uploaded and verified:" (updated from "Upload complete:"). All 75 tests pass with no regressions.

---

_Verified: 2026-06-09_
_Verifier: Claude (gsd-verifier)_
