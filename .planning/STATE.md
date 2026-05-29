# Project State: SPR 7800S Radio Programming Tool

## Current Status
- **Phase**: 02-file-upload-transfer
- **Current Plan**: 02-03 complete (next: 02-04)
- **Progress**: Phase 1 complete, Phase 2 plan 3/N complete
- **Created**: 2026-05-29
- **Last Updated**: 2026-05-29

## Key Decisions
1. **Protocol Approach**: Implement based on PCAP reverse-engineering, not from Harris documentation (since assumed unavailable)
2. **TUI Framework**: ~~textual~~ → **`questionary` + `rich`** (superseded by D-08 in Phase 2 UI-SPEC; textual dropped)
3. **Offline-first**: No cloud/network requirements for MVP
4. **Single-radio MVP**: Support one radio connection at a time to minimize scope
5. **questionary+rich stack (D-08)**: Declared in requirements.txt and pyproject.toml; textual absent
6. **CHANNEL_EOF_ACK separate constant (02-02)**: EOF-ACK frame uses `b"\x02\x00\x00\x02"`, distinct from upload channel `b"\x03\x00\x00\x02"` — byte-confirmed frame 1143
7. **is_succeeded_response dual-check (02-02)**: Checks both `b"Succeeded"` and `b'code="0"'` for robustness
8. **ValidationResult caller-owns-error pattern (02-03)**: validate_hcpa_file returns dataclass, never raises; CLI owns ERROR: copy and exit codes per UI-SPEC
9. **DRIFT_LOWER_RATIO/DRIFT_UPPER_RATIO float constants (02-03)**: Integer DRIFT_FACTOR=4 too coarse (146 KB lower bound misses 300 KB drift case); replaced with 0.60/2.00 ratios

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
| 02 | 02 | 210 | 1/1 | 1 |
| 02 | 03 | 90  | 1/1 | 2 |

## Session Info
- **Stopped at**: Completed 02-03-PLAN.md (pre-upload file validation — RED->GREEN)
- **Last session**: 2026-05-29T15:15:44Z

## Next Steps
1. ~~Execute 02-02 (protocol upload builders — Wave 1)~~ DONE
2. ~~Execute 02-03 (pre-upload file validation — Wave 2: F2-d/e/f GREEN)~~ DONE
3. Execute 02-04 (CLI upload path — Wave 3: turn F2-a/b/c GREEN)
