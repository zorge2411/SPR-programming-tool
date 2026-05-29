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
- **Phase 1 (USB Protocol)**: complete — SPRRadio driver connects, handshakes, reads serial 046932 via EP 0x04/0x84.
- **Phase 2 (File Upload & Transfer)**: complete (offline) — `spr-tool upload`/`--upload <path>` validates a .hcpa file, confirms against the connected radio, and uploads via the byte-confirmed 10-step stop-and-wait sequence with rich/non-TTY progress. 42/42 offline tests pass. One blocking item remains: the real 587 KB end-to-end upload must be verified on a physical SPR 7800S (tracked in 02-HUMAN-UAT.md; may surface the 0x0011/0x0015 multi-segment question).
- **Next**: Phase 3 (Status & Verification).

## Decisions Made
- **CLI/UI stack**: questionary (interactive file browser) + rich (progress bar) — chosen Phase 2 (D-08). NOT textual.
- **Serial communication**: pyusb + libusb-package (USB bulk EP 0x04/0x84)
- **Logging**: Simple JSON/CSV for serial numbers and upload history
- **Testing**: offline pytest suite (byte-exact capture fixtures) + live radio testing for hardware-gated steps
