---
gsd_state_version: 1.0
milestone: v1.0
milestone_name: milestone
status: Ready to plan
last_updated: "2026-05-29T19:31:00.992Z"
progress:
  total_phases: 6
  completed_phases: 2
  total_plans: 9
  completed_plans: 9
---

# Project State: SPR 7800S Radio Programming Tool

## Accumulated Context

### Roadmap Evolution
- Phase 5 added (originally added as Phase 7 via /gsd:add-phase, then moved into Milestone 1 / MVP and renumbered): Extended `--info` Radio Details — parse expanded EP 0x84 status XML from `spr_sus_capture.json` (IPL version, frequency, battery, GPS, loaded files, audio, RF status). Depends on Phase 1 only.
- Milestone 2 phases renumbered to make room: Testing & Documentation (Phase 5 → Phase 6); Operations & Monitoring (Phase 6 → Phase 7).
- ROADMAP timeline + Go/No-Go updated: MVP now Phase 1-5 (+3 days), Milestone 2 now Phase 6-7.

## Current Status

- **Phase**: 02-file-upload-transfer
- **Current Plan**: 02-05 tasks 1-2 complete; paused at Task 3 (hardware checkpoint)
- **Progress**: Phase 1 complete, Phase 2 plans 1-4 complete + plan 5 paused at hardware checkpoint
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
10. **is_compound_ack as module-level function (02-04)**: Not an instance method — matches test import pattern, enables direct byte-level testing without SPRRadio instance
11. **_check_eof_response as instance method (02-04)**: Independently testable D-06 gate without running full send_file() sequence
12. **eof_timeout = max(self.timeout_ms, 10000) (02-04)**: Pitfall 5 mitigation — radio takes ~1.45s post-EOF; 10s minimum budget for EOF Succeeded and terminal ack reads
13. **ProgressState dataclass (02-05)**: Mutable progress state shared between on_progress callback and CLI error formatter; enables exact byte-offset failure copy without exception message parsing
14. **run_upload_with_progress returns ProgressState (02-05)**: State captured before RuntimeError propagates so CLI always has last known sent/total for the failure copy line
15. **monkeypatch run_upload_with_progress in happy-path test (02-05)**: Avoids rich Console / sys.stdout capsys interaction by bypassing the progress layer in unit tests; CLI success-copy rendering still exercised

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
| 02 | 04 | 480 | 1/1 | 2 |
| 02 | 05 | 360 | 2/3 | 3 (hardware checkpoint pending) |

## Session Info

- **Stopped at**: 02-05-PLAN.md Task 3 — hardware-gated checkpoint (physical SPR 7800S required)
- **Last session**: 2026-05-29T19:22:14Z

## Next Steps

1. ~~Execute 02-02 (protocol upload builders — Wave 1)~~ DONE
2. ~~Execute 02-03 (pre-upload file validation — Wave 2: F2-d/e/f GREEN)~~ DONE
3. ~~Execute 02-04 (send_file() upload driver — Wave 2: F3 GREEN)~~ DONE
4. ~~Execute 02-05 Tasks 1-2 (CLI upload path — upload_ui.py + cli.py upload wiring)~~ DONE
5. **PENDING**: 02-05 Task 3 — connect physical SPR 7800S and run 587 KB end-to-end upload (F3-m hardware gate)
