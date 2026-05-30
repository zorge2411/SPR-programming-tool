---
status: testing
phase: 01-usb-protocol-implementation
source: [01-01-SUMMARY.md, 01-02-SUMMARY.md, 01-03-SUMMARY.md, 01-04-SUMMARY.md]
started: 2026-05-29T13:48:50Z
updated: 2026-05-29T13:48:50Z
---

## Current Test
<!-- OVERWRITE each test - shows where we are -->

number: 1
name: Offline Test Suite Passes
expected: |
  Running `python -m pytest tests/ -v` from the project root passes every
  test green — protocol packing/parsing, USB driver mock behavior, and CLI
  output shape — with 0 failures and 0 errors.
awaiting: user response

## Tests

### 1. Offline Test Suite Passes
expected: Running `python -m pytest tests/ -v` from the project root passes every test green (protocol, usb_driver, cli) with 0 failures and 0 errors.
result: [pending]

### 2. CLI Reports Missing Device Cleanly
expected: With no radio plugged in, `python -m spr_tool.cli --info` prints "ERROR: Radio not detected. Check USB cable and power." and exits with a non-zero status code. No raw Python traceback is shown.
result: [pending]

### 3. CLI Debug Flag Shows Verbose Diagnostics
expected: Running `python -m spr_tool.cli --info --debug` (with no device) shows verbose logging and the full Python traceback for the uncaught error — more detail than the plain run in Test 2.
result: [pending]

### 4. Live Hardware: Read Device Info
expected: With the SPR 7800S radio plugged in and WinUSB installed via Zadig on interfaces 2 & 3 (or udev rule on Linux), `python -m spr_tool.cli --info` prints "Serial number: 046932" and "Control software version: SPR_RELEASE_B_7_06_00" without hanging.
result: [pending]

## Summary

total: 4
passed: 0
issues: 0
pending: 4
skipped: 0
blocked: 0

## Gaps

[none yet]
