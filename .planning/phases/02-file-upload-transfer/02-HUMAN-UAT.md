---
status: partial
phase: 02-file-upload-transfer
source: [02-VERIFICATION.md]
started: 2026-05-29
updated: 2026-05-30
---

## Current Test

[two secondary items remaining: non-TTY redirection + NO_COLOR — both trivial to verify locally]

## Tests

### 1. Full 587 KB end-to-end hardware upload (F3-m — BLOCKING)
expected: Connect the physical SPR 7800S; run `spr-tool upload --upload "Aktiv skabelon i HVS SPR HVS 4 DEL 01012021 SA.hcpa"` (~586,733 bytes). Confirmation prompt names serial 046932 with default No; pressing `y` starts a rich progress bar 0→100%; completion prints `Upload complete: Aktiv skabelon ... (586733 bytes) → radio 046932.`
result: PASSED 2026-05-30 — full 587 KB upload completed end-to-end against the physical SPR 7800S; radio 046932 accepted the firmware. The multi-segment open question (RESEARCH Open Question 1 / Pitfall 7) was answered live: segments are 64 chunks; end-of-segment uses a 0x0003 + Succeeded XML compound on the upload channel; host responds with CTRL_RESPONSE and resends the boundary chunk as seq=1 of the next segment. Compound ACKs (plain ACK + appended Succeeded) must be parsed by msg_type prefix, not by length. Six iterative fixes landed: e1d30db (libusb backend), 3f86d5a (interleaved auth/status), 2ee574c (broadcast filter), fbbd1ae (implicit ACK), 85022b5 (segment-restart), b9249f3 (compound-ACK classifier). See `.planning/debug/resolved/chunk-65-ack-mismatch.md` for the full investigation trail.

### 2. Non-TTY redirected output
expected: `spr-tool upload --upload <file> > upload.log` then inspect upload.log — plain lines `Uploaded N% (sent/total bytes)` at ~25% milestones; no ANSI escape codes in the file.
result: [pending]

### 3. NO_COLOR honored
expected: `NO_COLOR=1 spr-tool upload --upload <file>` produces no ANSI color codes; progress bar is text-only.
result: [pending]

## Summary

total: 3
passed: 1
issues: 0
pending: 2
skipped: 0
blocked: 0

## Gaps
