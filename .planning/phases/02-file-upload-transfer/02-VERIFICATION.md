---
phase: 02-file-upload-transfer
verified: 2026-05-29T00:00:00Z
status: human_needed
score: 7/7 code-verifiable must-haves verified
human_verification:
  - test: "Run `spr-tool upload --upload \"Aktiv skabelon i HVS SPR HVS 4 DEL 01012021 SA.hcpa\"` against the physical SPR 7800S"
    expected: "Confirmation prompt names serial 046932 with default No; pressing y starts a rich progress bar 0->100%; completion prints 'Upload complete: Aktiv skabelon ... (586733 bytes) -> radio 046932.'"
    why_human: "The byte-confirmed 10-step protocol and the multi-segment open question (0x0011/0x0015 split for 587 KB files) can only be verified on hardware. RESEARCH.md Open Question 1 / Pitfall 7 notes the 587 KB file MAY stall mid-stream if a segment split is required — only a physical radio will reveal this."
  - test: "Verify non-TTY output: `spr-tool upload --upload <file> > upload.log` then inspect upload.log"
    expected: "Plain lines 'Uploaded N% (sent/total bytes)' at ~25% milestones; no ANSI escape codes in the file"
    why_human: "Cannot redirect stdout in a test without a real shell TTY context; the isatty() branch was unit-tested via mock but real pipe behavior needs a live run"
  - test: "Verify NO_COLOR: `NO_COLOR=1 spr-tool upload --upload <file>`"
    expected: "No ANSI color codes in output; progress bar text-only"
    why_human: "NO_COLOR env-var behavior is checked in make_console() but requires a live terminal session to confirm visually"
---

# Phase 02: File Upload Transfer — Verification Report

**Phase Goal:** Send .hcpa file through USB protocol — user can select a .hcpa file (questionary browser or --upload flag), it uploads over USB bulk EP 0x04 with per-chunk stop-and-wait ACKs and the 10-step sequence, progress is shown (rich bar on TTY / plain lines non-TTY), and the radio sends a terminal acknowledgment. Fail-fast error handling, no retry/resume.
**Verified:** 2026-05-29
**Status:** human_needed — all 42/42 offline tests pass; the only outstanding item is the blocking hardware checkpoint (Plan 02-05 Task 3, F3-m hardware).
**Re-verification:** No — initial verification.

---

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|---------|
| 1 | questionary and rich are declared dependencies in requirements.txt and pyproject.toml | VERIFIED | requirements.txt lines 4-5; pyproject.toml dependencies list; both import at runtime (questionary 2.1.1 / rich 14.3.3) |
| 2 | A .hcpa path given via --upload is validated before any radio connection | VERIFIED | cli.py `_run_upload`: `validate_hcpa_file` called at step 2, before `radio.connect()` at step 3; tests test_upload_flag_wrong_ext and test_upload_flag_not_found pass |
| 3 | Bare `upload` without a TTY prints the exact UI-SPEC no-TTY error and exits 1 | VERIFIED | cli.py line: `"ERROR: Interactive file browser requires a terminal. Re-run with --upload <path>."` present verbatim; test_upload_no_tty passes |
| 4 | Upload command, ctrl-pre, ctrl-response, data-chunk, EOF and EOF-ACK frames serialize to the exact bytes seen in the capture | VERIFIED | All six protocol builders verified byte-exact: build_eof_ack_frame() == 0x2600000002000002 (channel 02), build_eof_frame() == 0x2700000003000002 (channel 03), data chunk 4096 bytes for 4086-byte payload; all 8 protocol tests pass |
| 5 | send_file() executes the 10-step sequence with per-chunk stop-and-wait ACKs | VERIFIED | usb_driver.py: _ep_write then _ep_read within the same for-loop iteration; no find_radio/set_configuration calls (D-09 compliant); test_send_file_happy_path and error-case tests all pass |
| 6 | Fail-fast error handling: ACK mismatch, timeout, missing post-EOF Succeeded raise RuntimeError with byte-offset/percentage | VERIFIED | RuntimeError messages include `at {pct}% ({sent}/{total})`; _check_eof_response raises on non-Succeeded; tests test_ack_mismatch_raises, test_chunk_timeout_raises, test_missing_eof_succeeded_raises all pass |
| 7 | CLI pipeline: validate -> confirm -> upload -> success/failure copy is wired end-to-end | VERIFIED | cli.py wiring chain confirmed: validate_hcpa_file -> confirm_upload -> run_upload_with_progress -> radio.send_file -> protocol builders; all UI-SPEC verbatim strings present in cli.py; radio.close() in finally block; test_upload_happy_path and test_upload_abort_on_no_confirm pass |

**Score:** 7/7 code-verifiable truths verified.

---

### Required Artifacts

| Artifact | Provides | Status | Details |
|----------|----------|--------|---------|
| `spr_tool/protocol.py` | Upload message constants + 6 frame builders + is_succeeded_response | VERIFIED | All constants (MSG_UPLOAD_CMD=0x0016, CHANNEL_UPLOAD, CHANNEL_EOF_ACK, CHUNK_DATA_SIZE=4086), all builders present and byte-exact; 173 lines, substantive |
| `spr_tool/validation.py` | validate_hcpa_file with tunable size bounds | VERIFIED | KNOWN_GOOD_BYTES=586733, MAX_HCPA_BYTES=8MB, DRIFT_LOWER_RATIO=0.60, DRIFT_UPPER_RATIO=2.00; no magic literals; returns ValidationResult dataclass; 71 lines |
| `spr_tool/usb_driver.py` | SPRRadio.send_file() 10-step upload + is_compound_ack helper | VERIFIED | send_file present, 10 steps implemented, stop-and-wait confirmed in source, _ep_write/_ep_read helpers, _check_eof_response testable independently; 348 lines |
| `spr_tool/cli.py` | upload subcommand + --upload flag wired to validation/confirm/send_file | VERIFIED | Subparser "upload" + --upload flag; all UI-SPEC verbatim error/success strings; radio.close() in finally; 268 lines |
| `spr_tool/upload_ui.py` | questionary browser, rich/non-TTY progress, confirmation, ProgressState | VERIFIED | select_hcpa_file, confirm_upload, run_upload_with_progress, make_console, ProgressState all present; verbatim UI-SPEC copy strings confirmed; 156 lines |
| `tests/fixtures.py` | Byte-exact upload-frame fixtures from spr_prog_capture.json | VERIFIED | FRAME_1085_HEADER, FRAME_1089, FRAME_1091_HEADER, FRAME_1093_HEADER, FRAME_1095_PLAIN_ACK, FRAME_COMPOUND_ACK, FRAME_1131_EOF, FRAME_1143_EOF_ACK=0x2600000002000002 (channel 02), FRAME_1145_FINAL, FRAME_1136_SUCCEEDED, SUCCEEDED_XML, UPLOAD_CMD_XML all present |
| `tests/test_protocol.py` | F3-a through F3-g, F3-k protocol builder tests | VERIFIED | 8 upload tests + 7 Phase 1 tests; all pass |
| `tests/test_validation.py` | F2-d through F2-f validation tests + additional coverage | VERIFIED | test_zero_byte_file, test_oversized_file, test_size_drift_warns, test_nominal_size_no_warning, test_size_field_populated, test_wrong_extension, test_wrong_extension_case_insensitive, test_file_not_found; all 8 pass |
| `tests/test_usb_driver.py` | F3-h through F3-l + happy-path driver tests | VERIFIED | test_ack_mismatch_raises, test_chunk_timeout_raises, test_compound_ack_detection, test_missing_eof_succeeded_raises, test_send_file_happy_path all pass |
| `tests/test_cli.py` | F2-a through F2-c + happy-path + abort CLI tests | VERIFIED | test_upload_flag_wrong_ext, test_upload_flag_not_found, test_upload_no_tty, test_upload_happy_path, test_upload_abort_on_no_confirm all pass; Phase 1 tests preserved |

---

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `spr_tool/cli.py` | `spr_tool.validation.validate_hcpa_file` | pre-confirmation validation gate (F2) | WIRED | `validate_hcpa_file` called before `radio.connect()` in `_run_upload` |
| `spr_tool/cli.py` | `spr_tool.upload_ui.run_upload_with_progress` | upload pipeline after confirmation (F3) | WIRED | `run_upload_with_progress(radio, file_path, serial, console)` at step 5 of `_run_upload` |
| `spr_tool/cli.py` | `spr_tool.upload_ui.confirm_upload` | user confirmation before upload | WIRED | `upload_ui.confirm_upload(serial)` at step 4 of `_run_upload` |
| `spr_tool/upload_ui.py` | `radio.send_file` | both TTY and non-TTY branches call send_file | WIRED | `radio.send_file(file_path, on_progress=on_progress)` in both `if console.is_terminal` branches |
| `spr_tool/upload_ui.py` | `rich.console.Console / rich.progress.Progress` | TTY progress bar | WIRED | `Console(no_color=..., force_terminal=...)` and `Progress(... BarColumn(style="cyan") ...)` in upload_ui.py |
| `spr_tool/usb_driver.py send_file` | `spr_tool.protocol` upload builders | build_upload_cmd_frame / build_data_chunk_frame / build_eof_frame / build_eof_ack_frame | WIRED | All four protocol builder calls confirmed in send_file source |
| `spr_tool/usb_driver.py send_file` | `self.dev` EP 0x04/0x84 | reuses already-open device (D-09) | WIRED | No find_radio/set_configuration calls; only _ep_write and _ep_read using self.dev |
| `spr_tool/protocol.py build_eof_ack_frame` | `CHANNEL_EOF_ACK` | distinct channel constant 02 00 00 02 | WIRED | `pack_out_frame(MSG_EOF_ACK, b"", CHANNEL_EOF_ACK)` where CHANNEL_EOF_ACK = b"\x02\x00\x00\x02" |
| `spr_tool/protocol.py build_data_chunk_frame` | `pack_out_frame(MSG_DATA_CHUNK, ...)` | reuse of existing 8-byte LE header packer | WIRED | `pack_out_frame(msg_type, payload, CHANNEL_UPLOAD)` |

---

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
|----------|---------------|--------|--------------------|--------|
| `spr_tool/upload_ui.py run_upload_with_progress` | `state.sent / state.total` | `os.path.getsize(file_path)` + `on_progress(sent, t)` callback from `radio.send_file` | Yes — total from actual file size; sent accumulated per acknowledged chunk | FLOWING |
| `spr_tool/cli.py _run_upload` | `state.pct / state.sent` for failure copy | `ProgressState` returned by `run_upload_with_progress` | Yes — ProgressState.sent updated by on_progress during send_file; pct computed as `int(sent/total*100)` | FLOWING |
| `spr_tool/usb_driver.py send_file` | `chunk` (file data) | `f.read(protocol.CHUNK_DATA_SIZE)` from real disk file | Yes — reads from actual file path passed to send_file | FLOWING |

---

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| protocol.build_eof_ack_frame() == channel 02 00 00 02 | python -c "assert protocol.build_eof_ack_frame()==bytes.fromhex('2600000002000002')" | Pass | PASS |
| build_data_chunk_frame(1, 4086 bytes) is 4096 bytes | python -c "assert len(protocol.build_data_chunk_frame(1, b'x'*4086))==4096" | Pass | PASS |
| validate_hcpa_file rejects non-.hcpa and missing files | python -c "assert not v('x.txt').ok; assert not v('/nope/missing.hcpa').ok" | Pass | PASS |
| questionary>=2.1 and rich>=14.0 installed | importlib.metadata.version checks | questionary 2.1.1 / rich 14.3.3 | PASS |
| pytest tests/ -q: all 42 tests pass | python -m pytest tests/ -q | 42 passed in 0.66s | PASS |
| upload_ui exports select_hcpa_file, confirm_upload, run_upload_with_progress, make_console, ProgressState | attribute checks | All present | PASS |
| End-to-end upload against physical SPR 7800S | spr-tool upload --upload <587KB .hcpa> | Not run — hardware required | SKIP (human) |

---

### Requirements Coverage

| Requirement | Source Plans | Description | Status | Evidence |
|-------------|-------------|-------------|--------|---------|
| F2 | 02-01, 02-03, 02-05 | File Selection: browse .hcpa files, validate extension/existence/size, support --upload flag | SATISFIED | validate_hcpa_file covers extension/existence/empty/oversized/drift; CLI upload subcommand + --upload flag; questionary browser (TTY) with no-TTY fallback error; all F2-a..f tests pass |
| F3 | 02-01, 02-02, 02-04, 02-05 | Upload Programming File: 10-step USB protocol on EP 0x04/0x84, per-chunk stop-and-wait ACKs, rich progress bar, terminal acknowledgment, fail-fast errors | SATISFIED (offline) / PENDING (hardware) | send_file implements all 10 steps byte-confirmed; protocol builders match capture frames; progress display in upload_ui.py; all F3-a..l offline tests pass; F3-m hardware checkpoint is a human_verification item |

No orphaned requirements: REQUIREMENTS.md F2 and F3 are the only IDs declared in this phase's plans, and both are covered.

---

### Anti-Patterns Found

None. Scanned spr_tool/protocol.py, spr_tool/validation.py, spr_tool/usb_driver.py, spr_tool/cli.py, spr_tool/upload_ui.py for TODO/FIXME/placeholder/bare stubs. No matches.

---

### Human Verification Required

#### 1. Full 587 KB End-to-End Hardware Upload (F3-m — BLOCKING)

**Test:** Connect the physical SPR 7800S; run `spr-tool upload --upload "Aktiv skabelon i HVS SPR HVS 4 DEL 01012021 SA.hcpa"` (the ~586,733-byte known-good sample). Press `y` at the confirmation prompt.

**Expected:**
- Confirmation prompt: `Upload to radio 046932 will replace firmware. Continue? [y/N]` — press `y`
- A rich progress bar fills 0% to 100% labelled with filename and serial
- Completion: `Upload complete: Aktiv skabelon i HVS SPR HVS 4 DEL 01012021 SA.hcpa (586733 bytes) → radio 046932.`

**Why human:** The byte-confirmed 10-step protocol can only be exercised against the real radio. RESEARCH.md Open Question 1 / Pitfall 7: the 587 KB file MAY require a 0x0011/0x0015 multi-segment split that cannot be confirmed offline. If the upload stalls partway (not on the last chunk), capture the failing percentage/byte offset — this is the data needed to resolve the multi-segment question.

**Resume signal:** Type "approved" if the upload completed and the radio acknowledged. Otherwise paste the failure percentage/offset and observed behavior.

#### 2. Non-TTY Plain-Text Progress (informational)

**Test:** `spr-tool upload --upload <file> > upload.log`, then inspect upload.log.

**Expected:** Plain lines `Uploaded N% (sent/total bytes)` at ~25% milestones; no ANSI escape codes.

**Why human:** The `isatty()` branch in `run_upload_with_progress` is covered by mock in tests, but real pipe redirection behavior requires a live shell.

#### 3. NO_COLOR Environment Variable (informational)

**Test:** `NO_COLOR=1 spr-tool upload --upload <file>`

**Expected:** No ANSI color/styling in output; `make_console()` sets `no_color=True` when `NO_COLOR` is in the environment.

**Why human:** `os.environ` check in `make_console()` is implemented but visual verification requires a terminal session.

---

### Gaps Summary

No code gaps. All 7 code-verifiable must-haves are satisfied:

1. Dependencies declared and installed (questionary 2.1.1, rich 14.3.3)
2. Protocol layer: 6 frame builders + is_succeeded_response are byte-exact to the capture
3. Validation module: validates extension, existence, readability, empty, oversized, drift-warning; tunable constants; no magic literals
4. USB driver: send_file implements all 10 steps with stop-and-wait ACKs, fail-fast RuntimeErrors with byte-offset/percentage, D-09 compliance (no device re-open)
5. CLI: upload subcommand + --upload flag; all UI-SPEC verbatim strings present; validation before connect(); radio.close() in finally
6. upload_ui: questionary browser, rich/non-TTY progress (ProgressState tracks sent/total for failure copy), confirmation prompt, NO_COLOR-aware console factory
7. Test suite: 42/42 tests pass covering F2-a..f and F3-a..l offline behaviors

The single outstanding item is F3-m: the blocking hardware-gated end-to-end upload against the physical SPR 7800S. This is classified as human_verification per the project brief and cannot be resolved without the radio.

---

_Verified: 2026-05-29_
_Verifier: Claude (gsd-verifier)_
