# Phase 8: Raspberry Pi Zero Deployment - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-07-30
**Phase:** 08-raspberry-pi-deployment
**Areas discussed:** Hardware specifics, Operating model, Firmware file delivery, Deployment & autostart

---

## Hardware specifics

### Q1: Which Raspberry Pi Zero model is this?

| Option | Description | Selected |
|--------|-------------|----------|
| Pi Zero / Zero W (v1.3) | Single-core ARMv6, 1GHz, 512MB RAM. Cheapest/most common "Zero". Tight on headroom. | ✓ |
| Pi Zero 2 W | Quad-core ARMv7 (Cortex-A53), ~4x CPU. Same form factor, more headroom. | |
| Not sure / need to check | Would check board and get back, or Claude includes detection in deploy script. | |

**User's choice:** Pi Zero / Zero W (v1.3)

### Q2: What LCD/display hardware is attached (or planned)?

| Option | Description | Selected |
|--------|-------------|----------|
| Character LCD (I2C, e.g. 16x2/20x4) | HD44780-style text display, simple text menus only. | |
| Small graphical/SPI display (e.g. ST7789, Waveshare) | Small color TFT, richer UI, needs graphics library. | |
| Something else / not decided yet | Would describe hardware, or note as open question. | (see below) |

**User's response:** Pasted an AliExpress product link:
https://www.aliexpress.com/item/1005009843199951.html

**Claude's follow-up:** Fetched the page via browser tool. Identified: "Raspberry Pi
Zero 2W Mini Game Console with 1.54 Inch LCD Resistive Touch Screen Supports
Retropie" — a 1.54" resistive touchscreen (240×240, SPI/ST7789-family), 40-pin GPIO
HAT form factor, RetroPie game-console kit family (GamePi/Game HAT style), typically
bundled with physical D-pad + action buttons.

### Q3 (follow-up): Pi model vs. kit's marketed target conflict

The linked kit is titled for "Pi Zero 2W" but the user's Q1 answer was the original
Pi Zero/Zero W (v1.3). Asked for clarification.

| Option | Description | Selected |
|--------|-------------|----------|
| Confirmed: original Pi Zero/Zero W (v1.3) | HAT fits fine; low CPU cost for our UI (not RetroPie gaming). | ✓ |
| Actually Pi Zero 2 W | Matches kit's target hardware exactly. | |

**User's choice:** Confirmed: original Pi Zero/Zero W (v1.3)
**Notes:** Physical fit (40-pin header) is identical across Zero/Zero W/Zero 2 W;
performance risk noted for research (kit is validated against the faster board, but
our workload is far lighter than RetroPie emulation).

### Q4 (follow-up): Does the kit include physical buttons?

| Option | Description | Selected |
|--------|-------------|----------|
| Both touch + physical buttons | D-pad + A/B/Start/Select-style buttons alongside touchscreen. | ✓ |
| Touch-only, no physical buttons | Just the resistive touchscreen. | |
| Not sure yet | Haven't received/opened it, or unclear from listing. | |

**User's choice:** Both touch + physical buttons

**Check-in:** "More questions about Hardware, or move to next?" → **Next area**

---

## Operating model

### Q1: How should the Pi be used in the field?

| Option | Description | Selected |
|--------|-------------|----------|
| Standalone appliance | Touchscreen/buttons drive upload workflow, no laptop/SSH needed day-to-day. | ✓ |
| Remote-driven, local display only | SSH-driven CLI, LCD is passive status display. | |
| Hybrid | Buttons trigger small preset menu, complex actions still via SSH. | |

**User's choice:** Standalone appliance

### Q2: What should the on-screen menu let the technician do?

| Option | Description | Selected |
|--------|-------------|----------|
| Upload only (minimal) | Status + single "Upload" action (default/most-recent file), progress, result. | |
| Upload + browse multiple files | Full on-screen file picker before confirming upload. | |
| Upload + info/diagnostics | Minimal upload flow, plus --info/--detailed and --diagnose views. | ✓ |

**User's choice:** Upload + info/diagnostics

### Q3: How should the technician confirm an upload?

| Option | Description | Selected |
|--------|-------------|----------|
| Physical button press | Tap-proof: dedicated D-pad/action button confirms, avoids accidental touch. | ✓ |
| Touchscreen confirm dialog | On-screen Confirm/Cancel, same interaction model as rest of UI. | |

**User's choice:** Physical button press

**Check-in:** "More questions about Operating model, or move to next?" → **Next area**

---

## Firmware file delivery

### Q1: Since there's no on-device file browsing, how should "which file to upload" work?

| Option | Description | Selected |
|--------|-------------|----------|
| Single fixed file, overwritten via SCP | One firmware file at a known path, overwritten to update. | |
| Small numbered set + config pointer | A few files in a folder + config/symlink marking the "active" one. | ✓ |

**User's choice:** Small numbered set + config pointer

### Q2: How should new firmware files get onto the Pi day-to-day?

| Option | Description | Selected |
|--------|-------------|----------|
| SSH/SCP over the network only | Locks in the originally-stated ssh/scp path as the only delivery mechanism. | ✓ |
| SCP normally, USB hub as fallback | Adds offline USB-hub delivery path for no-network field use. | |

**User's choice:** SSH/SCP over the network only

**Check-in:** "More questions about Firmware file delivery, or move to next?" → **Next area**

---

## Deployment & autostart

### Q1: One-off manual copy or repeatable deploy script?

| Option | Description | Selected |
|--------|-------------|----------|
| Repeatable deploy script | rsync/scp + remote pip install -e ., safe to re-run on updates. | ✓ |
| One-off manual copy for now | Simple scp once, formalize later if needed. | |

**User's choice:** Repeatable deploy script

### Q2: Should the appliance start automatically on Pi boot?

| Option | Description | Selected |
|--------|-------------|----------|
| Yes — systemd service on boot | Power on → UI ready, no SSH login needed for normal field use. | ✓ |
| No — launch manually over SSH | SSH in and start by hand each time. | |

**User's choice:** Yes — systemd service on boot

**Check-in:** "More questions about Deployment & autostart, or ready to move on?" → **Next area**

---

## Wrap-up

**Final check:** "Here's what we've captured... anything still unclear, or ready to
write it up?" → **I'm ready for context**

## Claude's Discretion

- Display/touch driver library choice (Pimoroni `st7789`, `luma.lcd`, raw `spidev`,
  or vendor demo code for this exact kit)
- GPIO library for buttons (`RPi.GPIO` vs `gpiozero`) and pin mapping
- New UI module structure/naming and how it wraps `SPRRadio`
- systemd unit file contents, deploy script language, venv vs system-wide install
- Config file format for the "active firmware" pointer
- Whether swapping the active-firmware pointer requires a service/UI restart

## Deferred Ideas

- USB-hub-based offline firmware delivery (no network required)
- On-device multi-file browsing UI
- Multi-radio / multi-Pi fleet management
