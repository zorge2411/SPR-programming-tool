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

**Requirements Covered**: No formal REQ-IDs — scope is governed by 08-CONTEXT.md's locked decisions D-01 through D-11 (target hardware, standalone-appliance operating model, physical-button upload confirm, fixed-firmware-file + SSH-pointer model, repeatable deploy script, systemd autostart).

**Target Hardware**: Original Raspberry Pi Zero / Zero W (v1.3, single-core ARMv6, 512MB RAM) at IP `192.168.68.117`, with a 1.54" resistive touchscreen (240x240, ST7789-family SPI panel) + physical D-pad/action-button HAT, deployment via SSH/SCP.

**Deliverables**:
- Platform-conditional libusb backend fix so pyusb works on the Pi Zero's armv6l architecture (system libusb-1.0-0 via apt, not the `libusb` PyPI wheel — see 08-RESEARCH.md Pitfall 1)
- Standalone touchscreen + physical-button appliance UI (`spr_tool/pi_ui.py` + `pi_display.py`/`pi_buttons.py`/`pi_config.py`/`pi_firmware_pointer.py`) covering Upload + Radio Info + Diagnostics, reusing the existing `SPRRadio`/`validate_hcpa_file`/`diagnose`/`audit_trail` modules unmodified
- Physical-button-only upload confirmation gate (D-05) — touch alone can never trigger a firmware overwrite
- Fixed-folder + active-file-pointer firmware model (D-06/D-07), switchable only over SSH
- Repeatable SSH/SCP deploy script (`deploy/deploy.sh`) + systemd unit (`deploy/spr-tool-pi.service`) for boot-to-UI autostart (D-09/D-10)
- Hardware-gated verification: real GPIO pin confirmation, live deploy dry run, boot test, and real-radio USB smoke test

**Dependencies**: Phases 1-7 complete (spr-tool core functionality)

**Resolved during discuss-phase/research** (see 08-CONTEXT.md and 08-RESEARCH.md):
- Display/touch: ST7789V + XPT2046-family resistive touch (product-family match, LOW confidence on exact SKU — hardware-gated checkpoint in 08-07-PLAN.md confirms real pin numbers)
- Operating model: standalone appliance (touchscreen/buttons drive the full field workflow; SSH used only for deployment/firmware updates)
- USB-OTG contention: none — SPI/GPIO (40-pin header) and USB-OTG (micro-USB data port) are physically independent controllers on the BCM2835, confirmed HIGH confidence
- Raspberry Pi OS variant: Bookworm Lite (32-bit/armhf), confirmed to still support the original Pi Zero v1.3
- SSH auth: key-based: NOT yet configured as of research date (2026-07-30) — established as an explicit checkpoint in 08-07-PLAN.md, not assumed

**Plans:** 6/7 plans executed
- [x] 08-01-PLAN.md — Platform-conditional libusb backend fix (Linux/armhf vs Windows) + pyproject.toml `pi` extra
- [x] 08-02-PLAN.md — Shared pi_config.py constants + active-firmware pointer resolution (D-06/D-07)
- [x] 08-03-PLAN.md — PiButtons GPIO wrapper + physical-button-only confirm gate (D-05)
- [x] 08-04-PLAN.md — pi_display.py screen rendering per 08-UI-SPEC.md (all 8 screens)
- [x] 08-05-PLAN.md — PiApp state machine core: Home Menu, Radio Info, Diagnostics, Error Overlay + spr-tool-pi entry point
- [x] 08-06-PLAN.md — Upload flow: Confirm/No-Firmware/Progress/Result screens (D-05 gate wired end-to-end)
- [x] 08-07-PLAN.md — Deploy script + systemd unit + SSH auth + hardware bring-up checkpoint

---

Future enhancements:
- Phase 9+: Additional features (TBD based on user feedback)

### Phase 9: RPI button and LCD test script

**Goal:** Discover the button HAT's real BCM pin numbers and prove the 1.54" LCD driver works on the physical Pi Zero, via one permanent combined bring-up script — then write the confirmed pins into `spr_tool/pi_config.py`, unblocking Phase 8's paused 08-07 Task 3 checkpoint.

**Requirements**: No formal REQ-IDs (v1.1 add-on phase). Scope is governed by 09-CONTEXT.md's locked decisions D-01 through D-09 (discovery-mode pin scan, one combined script at `scripts/test_pi_hw.py`, live LCD readout reusing `pi_display.py`, hardware-gated run on the real Pi, `pi_config.py` update, script kept permanently).

**Depends on:** Phase 8 (08-02 `pi_config.py`, 08-03 `pi_buttons.py`, 08-04 `pi_display.py`, 08-07 `deploy/deploy.sh` + confirmed SSH access)

**Plans:** 3 plans in 3 waves

Plans:
- [x] 09-01-PLAN.md — `scripts/test_pi_hw.py` candidate-pin scan + live LCD readout + Wave 0 unit tests (wave 1, autonomous)
- [x] 09-02-PLAN.md — Sync the probe to the Pi and run it on real hardware to capture true pin numbers (wave 2, hardware checkpoint)
- [x] 09-03-PLAN.md — Write confirmed pins into `spr_tool/pi_config.py` + pin-collision guard tests (wave 3, autonomous)

### Phase 10: Setup menu — remappable button keys

**Goal:** Add a Setup menu to the Pi appliance UI that lets a technician remap the physical action buttons (A, B, and the spare X/Y/Start/Select keys) to their logical roles at runtime and persist the mapping — while the D-pad keys (Up/Down/Left/Right) remain fixed for navigation. Also add a physical-confirm-gated "Power Off" Home Menu item for clean on-device SD-card shutdown (folded in during discuss-phase 2026-07-31).
**Requirements**: No formal REQ-IDs (v1.1 add-on phase). Scope governed by 10-CONTEXT.md's locked decisions D-01 through D-17.
**Depends on:** Phase 8 (`pi_ui.py` appliance UI, `pi_config.py`), Phase 9 (confirmed button BCM pins)
**Plans:** 3/7 plans executed

Plans:
- [x] 10-01-PLAN.md — Foundation: pi_config spare pins + BUTTON_PIN_LABELS + pi_button_map module + pi_power seam (wave 1, autonomous)
- [x] 10-02-PLAN.md — Deploy polkit power-off privilege install + sudoers fallback doc (wave 1, autonomous)
- [x] 10-03-PLAN.md — PiButtons six-button construction + mapping-aware confirm/cancel + set_mapping/reset (wave 2, autonomous)
- [x] 10-04-PLAN.md — pi_display 5 new render screens + 5-item Home Menu + dynamic S1 footer (wave 2, autonomous)
- [ ] 10-05-PLAN.md — pi_ui mapping-aware dispatch + Home routing + Power Off flow (wave 3, autonomous)
- [ ] 10-06-PLAN.md — pi_ui Setup menu + learn-mode capture (D-10 conflict) + reset feedback (wave 4, autonomous)
- [ ] 10-07-PLAN.md — Hardware bring-up checkpoint: deploy, polkit power-off auth, real spare-key remap (wave 5, hardware checkpoint)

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
