# SPR 7800S Radio Programming Tool

## Project Vision
A Python TUI application for programming Harris SPR 7800S radios via USB, enabling teams to quickly upload configuration files and verify successful programming.

## Users & Context
- **Users**: Team members who program radios (field technicians, ops teams)
- **Usage Model**: Offline-first; users bring USB keys with `.hcpa` programming files to a Linux machine connected to the radio
- **Environment**: Single radio per session, USB connection

## MVP Scope
1. Select `.hcpa` file from USB key
2. Connect to radio via USB COM port
3. Upload programming file to radio
4. Monitor upload status in real-time
5. Verify completion and capture radio serial number
6. Log upload history (serial number, timestamp, status)

## Success Criteria
- Tool successfully uploads and verifies a programming file
- Serial number is read and logged
- User gets real-time feedback during upload (progress, completion, errors)
- Logs persist for audit trail

## Technical Context

### Protocol Analysis (from PCAP)
The Harris SPR 7800S uses a USB CDC (Communications Device Class) protocol:

**Phase 1: Enumeration**
- Standard USB device enumeration
- Serial number in string descriptor (index 0x06)

**Phase 2: Setup/Command**
- Vendor-specific control transfers (bmRequestType 0x21/0xa1)
- ~50+ unique command codes (0x02-0xec)
- Pattern: OUT control → status read (0x81) → IN request (0xa1) → data read (0x80)
- Typical responses: 16 bytes per command

**Phase 3: Data Transfer**
- BULK OUT on endpoint 0x02: Programming file chunks (variable size)
- ~330 transfers in sample capture

**Phase 4: Readback/Verification**
- BULK IN on endpoint 0x82: Large blocks (16KB each)
- ~93 transfers, ~1.5 MB total data
- Likely firmware verification/readback

### Key Findings
- Connection: USB COM port (pyserial)
- File format: Binary `.hcpa` (already created by users)
- Data flow: Host sends commands → radio responds → host sends file → host reads back for verification
- Endpoints: 0x00 (control), 0x02 (bulk out), 0x80/0x81/0x82 (bulk in)
- Status: Endpoint 0x81 returns 1-byte acknowledgments

## Dependencies & Constraints
- **Python 3.8+** (TUI requirements)
- **pyserial**: USB COM communication
- **textual**: TUI framework (modern, responsive)
- **Linux target**: Initial deployment
- **Offline-first**: No network requirements

## Timeline
- **ASAP**: MVP first, then iterate based on real-world use
- **Phases**: Protocol implementation → File upload → Status monitoring → Logging → Hardening

## Known Unknowns
- Exact error codes/conditions (will discover during implementation)
- Full command set (captured ~50, may discover more)
- Timeout requirements for uploads
- Radio behavior on repeated uploads

## Current State

### ✅ v1.0 — SHIPPED (2026-06-09)

**Milestone 1 Complete:** All phases 1-6 delivered and verified.

**Accomplishments:**
1. **USB Protocol Stack** (Phase 1) — CDC handshake, EP 0x04/0x84 communication, serial/version parsing
2. **Firmware Upload** (Phase 2) — 587 KB file transfers, multi-segment support, per-chunk ACKs, stop-and-wait protocol
3. **Post-Upload Verification** (Phase 3) — Status XML parsing, serial/version validation, 5 failure modes with named errors
4. **Extended Radio Status** (Phase 5) — All 42 radio state fields (firmware, network, battery, GPS, RF, files, audio)
5. **Comprehensive Documentation** (Phase 6) — README.md, USER_GUIDE.md, TROUBLESHOOTING.md (1,077 lines)
6. **Production Testing** (All phases) — 125 tests passing, ≥90% code coverage

**Real Hardware Verification:**
- SPR 047507 (SPR_RELEASE_B_7_06_00)
- 587 KB firmware upload successful with verification
- Multi-request extended status working (5 request types aggregated)
- USB port switching confirmed working
- All CLI commands tested

**Metrics:**
- 6 Phases, 22 Plans, 112 commits
- 62 files changed, 12,162 insertions
- 125 tests passing (100%)

**Archived:** `.planning/milestones/v1.0-ROADMAP.md`, `v1.0-REQUIREMENTS.md`

---

### 🔧 v1.1 — In Progress (Raspberry Pi appliance)

- **Phase 8:** Pi Zero appliance UI foundation (pi_config, pi_buttons, pi_display, deploy.sh). 08-07 Task 3 was paused awaiting real GPIO pin numbers.
- **Phase 9 — COMPLETE (2026-07-31):** Built `scripts/test_pi_hw.py`, a permanent combined button + LCD bring-up probe, and ran it on the physical Pi Zero. Discovered the real BCM pins (A=21, B=20, D-pad Up=5/Down=16/Left=13/Right=6) and confirmed the LCD's DC=22/RST=27 (the 23/24 placeholders were wrong), resolving the GPIO-23 conflict. Wrote the confirmed values into `spr_tool/pi_config.py` with regression guards — **unblocking Phase 8's paused 08-07 Task 3 step 1**. 177 tests passing.
- **Phase 10 — COMPLETE (2026-07-31):** Added a Setup menu letting a technician remap the physical action buttons (A/B/X/Y/Start/Select) to Confirm/Cancel at runtime via press-to-assign learn mode, persisted to `~/.config/spr-tool/button_map.json` (survives reboot and redeploys) with silent fallback to defaults and a duplicate-button guard (D-10). D-pad stays fixed navigation. Added a physical-confirm-gated "Power Off" Home Menu item for clean on-device shutdown, authorized for the non-root service user via a Trixie-era polkit `.rules` file installed by `deploy.sh`. All 17 locked decisions (D-01–D-17) hardware-verified on the physical Pi. 220 tests passing.

### Planned: v1.1+ (Post-MVP)
- Phase 7: Operations & Monitoring (multiple radios, advanced logging)
- Resume Phase 8 08-07 Task 3 steps 2-6: redeploy corrected `pi_config.py` to the Pi and restart the `spr-tool-pi` service with the real pinout.

Last updated: 2026-07-31 (Phase 10 complete)

## Decisions Made
- **CLI/UI stack**: questionary (interactive file browser) + rich (progress bar) — chosen Phase 2 (D-08). NOT textual.
- **Serial communication**: pyusb + libusb-package (USB bulk EP 0x04/0x84)
- **Logging**: Simple JSON/CSV for serial numbers and upload history
- **Testing**: offline pytest suite (byte-exact capture fixtures) + live radio testing for hardware-gated steps
