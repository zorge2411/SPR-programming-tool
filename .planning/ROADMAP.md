# SPR 7800S Programming Tool - Roadmap

## Milestone 1: MVP (Phase 1-5)

### Phase 1: USB Protocol Implementation
**Goal**: Connect to the SPR 7800S over USB (pyusb/libusb), complete the CDC + SPR handshake, and read/display the unit serial number and control software version. Foundation for all later phases.

**Requirements Covered**: F1, F3 (partial)

**Deliverables**:
- USB device discovery by VID 0x19a5 / PID 0x0012 (pyusb), zero/one/many handling
- Detach cdc_acm (Linux) and claim interfaces 2 and 3; open bulk EP 0x04 (OUT) / 0x84 (IN)
- CDC line-control handshake (SET_LINE_CODING 115200-8N1 + SET_CONTROL_LINE_STATE) on interface 2
- SPR framed-XML auth + status queries; parse serial_num (e.g. "046932", leading zero preserved) and control_software_version from the EP 0x84 response
- Standalone USB driver module + thin CLI harness (no TUI); fail-fast diagnostics, no retry logic

**Risks**:
- CDC handshake repetition count may differ from the capture (RNDIS driver was active) → start minimal, expand on hardware
- USB timing/delays → timeouts may need tuning with the real radio
- Linux cdc_acm detach / Windows WinUSB (Zadig) driver setup required before enumeration

**Acceptance**:
- Tool connects to radio, reads the serial number, displays it (plus software version)
- Auth/status commands sent and EP 0x84 read without hanging
- Bulk endpoints (0x04/0x84) accessible and retained for Phase 2

**Plans:** 4 plans
Plans:
- [x] 01-01-PLAN.md — Project scaffold, deps (pyusb/libusb-package/pytest), pytest config, PCAP-derived test fixtures (Wave 0)
- [x] 01-02-PLAN.md — Pure protocol layer: constants, frame packing, inbound XML extraction, serial/version parse (Wave 1, TDD)
- [x] 01-03-PLAN.md — SPRRadio driver: find/detach+claim ifaces 2/3/CDC handshake/auth+status/read serial (Wave 2)
- [x] 01-04-PLAN.md — Thin CLI harness (--info) + hardware-gated manual smoke test (Wave 3)

---

### Phase 2: File Upload & Transfer
**Goal**: Send .hcpa file through USB protocol

**Requirements Covered**: F2, F3 (full)

**Deliverables**:
- File selection: questionary browser (`spr-tool upload`) + `--upload <path>` flag (.hcpa filter)
- Chunked file upload via bulk endpoint 0x04 (NOTE: ROADMAP's earlier "0x02" was RNDIS — corrected to 0x04 per Phase 1 D-11)
- Progress tracking (bytes/percentage): rich bar on TTY, plain incremental lines on non-TTY
- 10-step upload sequence: re-auth/status, upload-cmd, ctrl gate, stop-and-wait chunk stream, EOF + EOF-ACK handshake
- Fail-fast timeout and error handling during transfer (no retry/resume — D-01)

**Dependencies**: Phase 1 complete

**Risks**:
- Multi-segment protocol (0x0011/0x0015) for the 587 KB file unconfirmed → hardware-tested integration step
- Per-chunk ACK timing-sensitive → timeout tuning on real radio
- Large file handling → streamed from disk in 4086-byte chunks (no full-file buffering)

**Acceptance**:
- User can select .hcpa file (browser or flag)
- File uploads on EP 0x04 with per-chunk ACK; radio sends terminal acknowledgment
- Progress bar updates smoothly (or plain lines when redirected)
- Success = all bytes sent AND radio EOF/accept ack received (D-05)

**Plans:** 4/5 plans executed (plan 5 paused at hardware checkpoint)
Plans:
- [x] 02-01-PLAN.md — Test scaffold: deps (questionary/rich), capture-byte fixtures, RED stubs (Wave 0)
- [x] 02-02-PLAN.md — Pure protocol: upload constants + frame builders + Succeeded detector (Wave 1, TDD)
- [x] 02-03-PLAN.md — Pre-upload file validation (D-02 minimal + D-03 size sanity) (Wave 1, TDD)
- [x] 02-04-PLAN.md — SPRRadio.send_file(): 10-step upload, stop-and-wait chunking, fail-fast (Wave 2, TDD)
- [~] 02-05-PLAN.md — CLI upload subcommand + --upload flag, questionary browser, rich progress, hardware checkpoint (Wave 3) — Tasks 1-2 complete; Task 3 PENDING hardware verification

---

### Phase 3: Status & Verification
**Goal**: Confirm upload succeeded and radio accepted it

**Requirements Covered**: F4

**Deliverables**:
- Readback from endpoint 0x82 (large data blocks)
- Parse/validate readback data
- CRC or checksum verification
- Status reporting (success/failure)
- Error detection (timeout, corruption, mismatch)

**Dependencies**: Phase 1, Phase 2

**Risks**:
- Readback data format unknown → may need reverse-engineering
- Verification algorithm → depends on file format
- Timeout tuning → hardware-dependent

**Acceptance**:
- Tool reads back data from radio
- Successfully validates upload
- Clear pass/fail status shown to user

**Plans:** 3/3 plans complete
Plans:
- [x] 03-01-PLAN.md — Phase 3 fixtures, protocol constants/helpers (is_failed_response, VerificationError, VERIFY_FAILURE_*), RED test scaffolding for F4-a..F4-q (Wave 0, TDD)
- [x] 03-02-PLAN.md — SPRRadio.verify() + _drain_post_verify_window() turning F4-e..F4-m GREEN (Wave 1, TDD)
- [x] 03-03-PLAN.md — CLI wiring (--skip-verify, exit codes 0/2/3/4, named-mode error copy, ✓ Uploaded and verified success copy) + hardware UAT F4-r/F4-s PASS on radio 047507 (Wave 2)

---

### Phase 4: Logging & Polish
**Goal**: Audit trail + production readiness

**Requirements Covered**: F5, NF1, NF2

**Deliverables**:
- Upload history logging (JSON/CSV)
- Graceful error messages in TUI
- Recovery from disconnection
- Confirmation dialogs for critical actions
- Code cleanup and documentation

**Dependencies**: Phases 1-3

**Risks**:
- None major

**Acceptance**:
- Serial number logged with every upload
- History viewable in tool
- User can close/reopen tool without data loss
- Errors are clear and actionable

**Plans:** 3 plans in 3 waves (COMPLETE)
Plans:
- [x] 04-01-PLAN.md — Foundation: logging_config.py, audit_trail.py module with record/read/format functions, JSON escaping tests (Wave 1, TDD)
- [x] 04-02-PLAN.md — Integration: USB disconnection detection (errno 19), CLI audit trail recording (7 outcome paths), confirmation dialog + reconnect workflow (Wave 2, TDD)
- [x] 04-03-PLAN.md — Polish: Public API exports (__init__.py), README.md error recovery, TROUBLESHOOTING.md FAQ, finalize pyproject.toml (Wave 3)

---

### Phase 5: Extended `--info` Radio Details

**Goal:** Extend the existing `spr-tool --info` output (currently only `serial_num` and
`control_software_version`) to surface the full radio state exposed by the EP 0x84
status XML, as captured in `spr_sus_capture.json`.

**Requirements Covered**: F1 (extended)

**Deliverables**:
- Expanded `protocol.parse_status()` (or a new sibling parser) that extracts the
  additional XML elements observed in `spr_sus_capture.json`, including (at minimum):
  - **Firmware**: `ipl_software_version` (alongside the existing `control_software_version`)
  - **Identity / config**: `net_name`, `frequency`, `bandwidth`, `radio_mode`,
    `covert_mode`, `beacon_mode`, `plain_text_mode`, `relay_net`, `active_relay`,
    `role_id`, `echelon_id`
  - **Battery**: `battery_id`, `voltage`, `temperature`, `design_capacity`,
    `nominal_available_capacity`, `last_measured_discharge`,
    `compensated_available_capacity`, `li_ion`
  - **GPS**: `gps_fix`, `horizontal_accuracy`, `space_vehicle_info` count
  - **RF**: `signal_strength`, `tx_status`, `rx_status`, `power`
  - **Loaded files**: `fill_file_details`, `key_file_details`, `role_file_details`,
    `system_config_file_details`, `cam_vector_file_details`, `crypto`, `modem`
  - **Audio**: `headset`, `usbaudio`, `vol`, `alc`, `mic`, `sidetone`
- Updated `SPRRadio.read_device_info()` (or a new method) returning a structured dict
  carrying all of the above (preserve string types for IDs / serials; leading zeros
  must survive — Phase 1 D-10).
- CLI changes to render the expanded info nicely in the `--info` output (grouped by
  category, `rich` table or sectioned text; respect NO_COLOR / non-TTY — Phase 2
  UI-SPEC patterns).
- Test fixtures mined byte-exact from `spr_sus_capture.json` (mirror Phase 1/2 pattern).

**Dependencies**: Phase 1 (USB protocol + EP 0x04/0x84 status query are the foundation
this extends). No dependency on Phases 2-4.

**Risks**:
- Some fields may only appear in specific radio configurations (GPS fix only if locked,
  battery details only on battery-powered units) — parser must handle missing elements
  gracefully (`None` / `"unavailable"` rather than KeyError).
- Field semantics for the more obscure elements (e.g. `multimac`, `nbi`, `cam_vector_tag`)
  may need researcher interpretation.

**Acceptance**:
- `spr-tool --info` against the real radio shows IPL version + frequency + battery +
  GPS + loaded files in addition to the current serial + control software version.
- Output is readable on a TTY (grouped, optionally colorized) and plain on non-TTY.
- Fields that the radio doesn't return are shown as "unavailable" or omitted, not as
  crashes or empty rows.
- All new parsing covered by byte-exact tests against `spr_sus_capture.json` fixtures.

**Plans:** 5 plans (3 executed + 2 gap-closure from 05-VERIFICATION.md)

Plans:
- [x] 05-01-PLAN.md — Wave 1: Research & Setup — Extract extended status XML from spr_sus_capture.json, create extended_status_frame fixture with all D-03 categories (tests/conftest.py, tests/fixtures.py)
- [x] 05-02-PLAN.md — Wave 1: Core Parser Implementation — Implement parse_extended_status() in protocol.py, extract all 30+ curated fields, handle optional fields gracefully, unit tests (tests/test_protocol.py)
- [x] 05-03-PLAN.md — Wave 2: Driver & CLI Integration — Extend SPRRadio.read_device_info() to use new parser, add --detailed flag in cli.py, implement print_detailed_info() formatter with NO_COLOR support, integration tests (tests/test_cli.py)
- [ ] 05-04-PLAN.md — Wave 1 (gap closure): Fix battery field extraction from nested <li_ion> wrapper in parse_extended_status() + regression tests (protocol.py, test_protocol.py)
- [ ] 05-05-PLAN.md — Wave 1 (gap closure): Fix GPS gps_fix/horizontal_accuracy extraction from value attribute in parse_extended_status() + regression tests (protocol.py, test_protocol.py)

---

## Milestone 2: Hardening & Ops (Phase 6-7)
*Future - after MVP validation*

### Phase 6: Testing & Documentation
- Unit tests for protocol handling
- Integration tests with hardware
- User documentation
- Troubleshooting guide

### Phase 7: Operations & Monitoring
- Multiple radio support
- Better logging/alerting
- Performance optimization
- Windows support

---

## Success Metrics
- MVP shipped in <4 weeks
- First successful radio programming via tool
- Zero data loss or corruption in 10+ test runs
- Team can self-serve programming without support

---

## Timeline Estimate

| Phase | Duration | Start | End |
|-------|----------|-------|-----|
| Phase 1 (USB) | 1 week | ASAP | ASAP+7d |
| Phase 2 (Upload) | 1 week | +7d | +14d |
| Phase 3 (Verify) | 1 week | +14d | +21d |
| Phase 4 (Polish) | 1 week | +21d | +28d |
| Phase 5 (Extended --info) | ~3 days | +28d | +31d |
| **MVP Complete** | - | - | ASAP+31d |
| Phase 6-7 | TBD | After MVP | - |

---

## Go/No-Go Criteria
**Go to Phase 2**: Phase 1 deliverables met + real radio successfully connects
**Go to MVP Ship**: Phases 4 & 5 complete + 5+ successful test uploads with verification
