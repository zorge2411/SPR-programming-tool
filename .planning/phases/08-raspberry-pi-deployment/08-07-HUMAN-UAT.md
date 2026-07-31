---
status: partial
phase: 08-raspberry-pi-deployment
source: [08-07-PLAN.md, 08-07-SUMMARY.md]
started: 2026-07-31
updated: 2026-07-31
---

## Current Test

[awaiting human testing — needs the SPR 7800S radio connected to the Pi Zero's USB-OTG port]

## Tests

### 1. Radio USB smoke test on the Pi (D-01/D-08)
expected: With the SPR 7800S connected to the Pi Zero's USB-OTG port, navigating Home Menu → "Radio Info" shows the radio's real serial number; "Diagnostics" shows the same VID/PID scan output as the laptop CLI's `--diagnose`. This proves the 08-01 libusb Linux backend fix works on real armv6l hardware, not just unit mocks.
result: [pending]

### 2. Upload confirm gate on hardware (D-05)
expected: Point `~/spr-firmware/active.hcpa` (via SSH) at a real `.hcpa`, select "Upload Firmware", confirm the S1 screen shows the "Will REPLACE firmware" warning + "A=Confirm  B=Cancel" hint. Tapping the touchscreen does NOT start the upload — only the physical A button does. Press B to cancel (do not actually reprogram unless intended).
result: [pending]

### 3. Boot-to-UI reboot test (D-10)
expected: `sudo reboot` the Pi. After it comes back, the Home Menu appears on the physical screen with NO SSH login and no manual command — the standalone-appliance requirement. (Service is already `enabled`; this is the end-to-end confirmation.)
result: [pending]

## Summary

total: 3
passed: 0
issues: 0
pending: 3
skipped: 0
blocked: 0

## Gaps
