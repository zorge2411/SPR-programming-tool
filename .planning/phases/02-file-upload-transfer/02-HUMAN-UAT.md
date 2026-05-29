---
status: partial
phase: 02-file-upload-transfer
source: [02-VERIFICATION.md]
started: 2026-05-29
updated: 2026-05-29
---

## Current Test

[awaiting human testing — requires a physical SPR 7800S radio]

## Tests

### 1. Full 587 KB end-to-end hardware upload (F3-m — BLOCKING)
expected: Connect the physical SPR 7800S; run `spr-tool upload --upload "Aktiv skabelon i HVS SPR HVS 4 DEL 01012021 SA.hcpa"` (~586,733 bytes). Confirmation prompt names serial 046932 with default No; pressing `y` starts a rich progress bar 0→100%; completion prints `Upload complete: Aktiv skabelon ... (586733 bytes) → radio 046932.` WATCH: if it stalls before the last chunk or the radio returns non-Succeeded mid-stream, the 587 KB file likely needs the 0x0011/0x0015 multi-segment split (RESEARCH.md Open Question 1 / Pitfall 7) — capture the failing byte offset/percentage.
result: [pending]

### 2. Non-TTY redirected output
expected: `spr-tool upload --upload <file> > upload.log` then inspect upload.log — plain lines `Uploaded N% (sent/total bytes)` at ~25% milestones; no ANSI escape codes in the file.
result: [pending]

### 3. NO_COLOR honored
expected: `NO_COLOR=1 spr-tool upload --upload <file>` produces no ANSI color codes; progress bar is text-only.
result: [pending]

## Summary

total: 3
passed: 0
issues: 0
pending: 3
skipped: 0
blocked: 0

## Gaps
