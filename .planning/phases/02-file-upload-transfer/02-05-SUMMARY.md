---
phase: 02-file-upload-transfer
plan: 05
subsystem: cli-upload-ui
tags: [cli, upload, questionary, rich, tui, progress, validation]
requirements: [F2, F3]
status: paused-at-checkpoint
checkpoint: task-3-hardware-verify-pending

dependency_graph:
  requires: [02-02, 02-03, 02-04]
  provides: [upload-cli-entrypoint, upload-ui-layer]
  affects: [spr_tool/cli.py, spr_tool/upload_ui.py, tests/test_cli.py]

tech_stack:
  added: [questionary (browser/confirm), rich (progress/console)]
  patterns:
    - questionary.path() for file browser with .hcpa validation
    - questionary.confirm(default=False) for firmware-replacement gate
    - rich.Console(no_color, force_terminal) for NO_COLOR / non-TTY fallback
    - rich.Progress with BarColumn(style="cyan") for TTY animated bar
    - plain incremental lines at ~25% intervals for non-TTY/redirected output
    - ProgressState dataclass to expose sent/total/pct for failure copy

key_files:
  created:
    - spr_tool/upload_ui.py
  modified:
    - spr_tool/cli.py
    - tests/test_cli.py

key_decisions:
  - "upload_ui.ProgressState dataclass (02-05): mutable progress state shared between on_progress callback and CLI error formatter; enables exact byte-offset failure copy without exception message parsing"
  - "run_upload_with_progress returns ProgressState (02-05): state captured before RuntimeError propagates so CLI always has last known sent/total for the failure copy line"
  - "monkeypatch run_upload_with_progress in happy-path test (02-05): avoids rich Console / sys.stdout capsys interaction by bypassing the progress layer entirely in unit tests"

metrics:
  duration_s: ~360
  completed_date: "2026-05-29"
  tasks_completed: 2
  tasks_total: 3
  files_changed: 3
---

# Phase 2 Plan 05: CLI Upload Wiring Summary

One-liner: Upload CLI entry points (browser + --upload flag) wired through validation, confirmation, and rich/non-TTY progress via questionary + rich; offline suite green; hardware checkpoint pending.

---

## What Was Built

### Task 1 — spr_tool/upload_ui.py (commit `663841d`)

The presentation layer for the upload pipeline:

- `make_console()` — rich Console factory honoring `NO_COLOR` env var (`no_color=True`) and TTY state (`force_terminal=False` on non-TTY). Downstream code uses `console.is_terminal` to branch between progress modes.
- `select_hcpa_file()` — questionary file-path browser starting in CWD; `.ask()` returns selected path or `None` on Ctrl-C / abort. Validates `.hcpa` extension interactively.
- `confirm_upload(serial)` — questionary confirm with `default=False`; only `y`/`Y` returns `True`. UI-SPEC copy verbatim: `"Upload to radio {serial} will replace firmware. Continue?"`.
- `run_upload_with_progress(radio, file_path, serial, console)` — wraps `radio.send_file` with progress display. TTY: animated rich `Progress` bar with `BarColumn(style="cyan")` and bold filename/serial labels. Non-TTY: plain `Uploaded N% (sent/total bytes)` lines at ~25% intervals. Returns `ProgressState(sent, total)` — exposes `pct` property — so the CLI can build the byte-offset failure copy on `RuntimeError`.

All strings verbatim from `02-UI-SPEC.md` Copywriting Contract.

### Task 2 — cli.py upload subcommand + tests/test_cli.py green (commit `47f6bb9`)

Extended `cli.py` while preserving the existing `--info` / default path (Phase 1 tests unaffected):

- `build_parser()` adds an `upload` subparser with `--upload PATH` flag.
- `_run_upload(radio, args)` implements the full flow:
  1. Path resolution: `--upload` uses the path directly; bare `upload` requires TTY (else prints `ERROR: Interactive file browser requires a terminal. Re-run with --upload <path>.` and exits 1); on TTY calls `upload_ui.select_hcpa_file()`.
  2. Validation: `validate_hcpa_file(path)` before connecting — maps `not_hcpa` / `not_found` / `unreadable` / `empty` / `too_large` to exact UI-SPEC error copy (stderr, exit 1). Warnings are non-blocking.
  3. Connect: reuses existing USBError errno 13/16 mapping via `_handle_usb_error()`.
  4. Confirm: `upload_ui.confirm_upload(serial)` — `False` prints `Upload cancelled.` and exits 0.
  5. Upload: `upload_ui.run_upload_with_progress(...)` — on `RuntimeError` selects disconnect/timeout/generic failure copy. `radio.close()` always in `finally`.
  6. Success: `Upload complete: {filename} ({total} bytes) → radio {serial}.` (verbatim UI-SPEC).

Tests turned green:
- `test_upload_flag_wrong_ext` — `--upload foo.txt` → `ERROR: Not a .hcpa file:`, exit 1
- `test_upload_flag_not_found` — `--upload /nope/missing.hcpa` → `ERROR: File not found:`, exit 1
- `test_upload_no_tty` — bare `upload` no-TTY → `ERROR: Interactive file browser...`, exit 1

Tests added:
- `test_upload_happy_path` — monkeypatches `confirm_upload` → True and `run_upload_with_progress` → stub returning full ProgressState; asserts `Upload complete:` + `radio 046932` in stdout, exit 0, `radio.close()` called.
- `test_upload_abort_on_no_confirm` — `confirm_upload` → False; asserts `Upload cancelled.` in stdout, exit 0, `send_file` not called.

**Full offline suite: 42/42 tests passing.**

---

## Task 3 Status — PENDING (hardware checkpoint)

Task 3 is a `checkpoint:human-verify` gate requiring a physical SPR 7800S radio. It has NOT been executed.

**This plan is paused at Task 3.** The offline software work is complete. The checkpoint must be performed by a human with access to the radio before this plan can be marked fully complete.

See the checkpoint details section below for exact verification steps.

---

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] capsys capture broken by sys.stdout monkeypatch in happy-path test**
- **Found during:** Task 2 (happy-path test development)
- **Issue:** Monkeypatching `sys.stdout` entirely (as done in `test_upload_no_tty`) caused `print()` in `_run_upload` to write to the FakeStdout object, bypassing pytest's capsys capture. Result: empty `captured.out`.
- **Fix:** Changed happy-path test to monkeypatch `spr_tool.upload_ui.run_upload_with_progress` directly with a stub that returns a completed `ProgressState`. This bypasses the rich Console / sys.stdout interaction entirely in unit tests while still testing the CLI's success-copy rendering path. The abort test was also simplified (no sys.stdout patch needed — `confirm_upload → False` exits before progress, so no TTY check needed).
- **Files modified:** `tests/test_cli.py`
- **Commit:** `47f6bb9`

---

## Known Stubs

None — all code paths are fully wired. The `ProgressState(sent=0, total=0)` initial value in `_run_upload` is a safe default (pct=100 at division-by-zero boundary) used only if `run_upload_with_progress` raises before updating state; it is not a display stub.

---

## Self-Check

### Created files exist:
- `spr_tool/upload_ui.py` — FOUND
- `.planning/phases/02-file-upload-transfer/02-05-SUMMARY.md` — FOUND (this file)

### Commits exist:
- `663841d` — Task 1: feat(02-05): create upload_ui.py
- `47f6bb9` — Task 2: feat(02-05): wire upload subcommand

## Self-Check: PASSED
