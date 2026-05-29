# Project State: SPR 7800S Radio Programming Tool

## Current Status
- **Phase**: 02-file-upload-transfer
- **Current Plan**: 02-01 complete (next: 02-02)
- **Progress**: Phase 1 complete, Phase 2 plan 1/N complete
- **Created**: 2026-05-29
- **Last Updated**: 2026-05-29

## Key Decisions
1. **Protocol Approach**: Implement based on PCAP reverse-engineering, not from Harris documentation (since assumed unavailable)
2. **TUI Framework**: ~~textual~~ → **`questionary` + `rich`** (superseded by D-08 in Phase 2 UI-SPEC; textual dropped)
3. **Offline-first**: No cloud/network requirements for MVP
4. **Single-radio MVP**: Support one radio connection at a time to minimize scope
5. **questionary+rich stack (D-08)**: Declared in requirements.txt and pyproject.toml; textual absent

## Critical Path
1. Phase 1 (USB Protocol) - **COMPLETE**
2. Phase 2 (File Upload) - **IN PROGRESS** (plan 02-01 scaffold done)
3. Phase 3 (Verification) - depends on Phase 1 & 2
4. Phase 4 (Polish) - final hardening

## Risks & Mitigations

| Risk | Impact | Probability | Mitigation |
|------|--------|-------------|-----------|
| Device not responding as PCAP shows | Blocks all development | Medium | Early hardware testing, iterate protocol |
| String descriptor parsing fails | Can't read serial # | Low | USB descriptor standard, straightforward |
| Command codes incomplete in PCAP | Upload doesn't work | Medium | Trial-and-error with hardware |
| Readback verification complex | Verification phase delayed | Medium | Simple sample-based validation first |
| Multi-segment protocol for 587 KB .hcpa file | Upload stalls mid-file | Medium | Wave 0 task: analyze .hcpa binary; test Option A first |

## Assumptions
1. .hcpa files are already created by users (tool doesn't create them)
2. USB cable/connection is pre-established when tool starts
3. Radio is in a mode that accepts programming (user responsibility)
4. No authentication/pairing required with radio
5. Linux pyserial/libusb access sufficient (no custom kernel drivers needed)

## Technical Debt Tracked
- *None yet* (MVP focused on MVP scope)

## Test Artifacts
- `spr_prog_capture.json` - Packet capture from real programming session (1732 packets, ~1.5 MB programmed)
- `tests/fixtures.py` - Byte-exact upload frame constants from frames 1085-1145
- Protocol analysis documented in PROJECT.md

## Performance Metrics

| Phase | Plan | Duration (s) | Tasks | Files Changed |
|-------|------|-------------|-------|---------------|
| 02 | 01 | 226 | 3/3 | 7 |

## Session Info
- **Stopped at**: Completed 02-01-PLAN.md (Phase 2 test scaffold)
- **Last session**: 2026-05-29T15:08:09Z

## Next Steps
1. Execute 02-02 (protocol upload builders — Wave 1: turn F3-a/b/c/d/e/f/g/k GREEN)
2. Execute 02-03 (usb_driver upload + validation — Wave 2: turn F2-d/e/f and F3-h/i/j/l GREEN)
3. Execute 02-04 (CLI upload path — Wave 3: turn F2-a/b/c GREEN)
