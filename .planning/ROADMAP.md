# SPR 7800S Programming Tool - Roadmap

## Milestone 1: v1.0 (Phase 1-6) — ✅ SHIPPED
**[Archived: .planning/milestones/v1.0-ROADMAP.md]**

Delivered: USB protocol, firmware upload (587 KB tested), verification, extended status (42 fields), documentation, testing (125 tests, ≥90% coverage). Real hardware verified. Production ready.

---

## Milestone 2: v1.1+ — In Progress

### Phase 7: Upload Success Details
**Goal**: Enhance upload success message to display frequency alongside file size and serial number.

**Requirements Covered**: Enhancement (UX improvement)

**Deliverables**:
- Update success message to include frequency in MHz format
- Frequency read from extended status info dict
- Graceful handling if frequency unavailable
- Updated tests to verify frequency appears in output

**Plans:** 1/1 plan complete
- [x] 07-01-PLAN.md — Update success message with frequency display

**Acceptance**:
- Success message shows: filename, file size, serial number, frequency
- Frequency displays as "XXX.X MHz" format
- Tests verify all fields present

---

### Phase 8: Raspberry Pi Zero Deployment
**Goal**: Deploy spr-tool to a standalone Raspberry Pi Zero unit with an LCD + physical buttons, reachable over the network for deployment via SSH/SCP.

**Requirements Covered**: Deployment (not yet detailed — needs discuss-phase/research)

**Target Hardware**: Raspberry Pi Zero, IP `192.168.68.117`, LCD display with physical buttons attached (model/pinout TBD), deployment via SSH/SCP.

**Deliverables** (draft — refine via `/gsd:discuss-phase 8` and `/gsd:plan-phase 8`):
- SSH/SCP-based deployment mechanism to push spr_tool onto the Pi
- Physical LCD + button UI layer (or a minimal wrapper around the existing CLI) suited to the Pi Zero's constraints (ARMv6, limited RAM)
- Headless/on-boot operation story (systemd service or equivalent) — TBD
- Verification that USB radio communication (libusb) works on Raspberry Pi OS / Pi Zero's USB-OTG port

**Dependencies**: Phases 1-7 complete (spr-tool core functionality)

**Open Questions** (surface in discuss-phase):
- LCD model/driver (I2C/SPI character LCD vs. framebuffer display?) and button GPIO pin mapping
- Whether the Pi Zero replaces the laptop-driven CLI entirely, or acts as a fixed-station companion device
- Pi Zero's single USB-OTG port — radio connection vs. LCD/buttons vs. network, and how they coexist
- Raspberry Pi OS variant (Lite vs. full) and Python version available on-device
- Authentication for SSH/SCP deployment (key-based assumed but unconfirmed)

**Plans:** Not yet planned — run `/gsd:discuss-phase 8` then `/gsd:plan-phase 8`

---

Future enhancements:
- Phase 9+: Additional features (TBD based on user feedback)

---

## v1.0 Completion Summary

✅ **6 Phases Complete** (Phases 1-6)
- 22 plans executed
- 112 commits
- 125 tests passing (≥90% coverage)
- 1,077 lines of documentation
- Real hardware verified (SPR 047507)

**Key Achievements:**
1. USB protocol stack (CDC handshake, EP 0x04/0x84 communication)
2. Firmware upload with multi-segment support (587 KB tested)
3. Post-upload verification
4. Extended status display (all 42 radio fields)
5. USB diagnostics and troubleshooting tools
6. Production documentation (README, USER_GUIDE, TROUBLESHOOTING)

**Archived:** `.planning/milestones/v1.0-ROADMAP.md` and `v1.0-REQUIREMENTS.md`
