# SPR 7800S Radio Programming Tool

A professional-grade Python CLI for managing firmware uploads and extended status monitoring on Harris SPR 7800S tactical radios via USB.

**Status:** ✅ Phase 1-5 Complete (MVP with real hardware verification) · ✅ Phase 8-10 Complete (Raspberry Pi field appliance)

## Features

- **Multi-request extended status** — Retrieve all 42 radio state fields (firmware, network, battery, GPS, RF, loaded files, audio)
- **Reliable firmware upload** — 587 KB firmware transfers with per-chunk verification and automatic segment handling
- **Post-upload verification** — Confirm successful programming before declaring completion
- **USB diagnostics** — Troubleshoot Windows CDC/libusb driver conflicts without radio connection
- **Cross-platform** — Linux (cdc_acm) and Windows (WinUSB) support
- **No external tools** — Pure Python, all USB communication via libusb backend
- **Standalone field appliance** — Optional Raspberry Pi Zero + touchscreen/button build for uploading firmware with no laptop (see [Raspberry Pi Appliance](#raspberry-pi-appliance))

## Installation

Requires Python 3.10+ and libusb-1.0.

```bash
pip install -e .
```

### Windows Driver Setup
If `spr-tool --info` fails with "device found but not accessible":
1. Download [Zadig](https://zadig.akeo.ie/)
2. Plug in the SPR radio
3. Run Zadig → Select SPR device → Choose "WinUSB" → Install
4. Restart `spr-tool`

### Linux udev Rules
If you see "Permission denied" on Linux:
```bash
sudo tee /etc/udev/rules.d/99-spr.rules > /dev/null <<EOF
SUBSYSTEM=="usb", ATTR{idVendor}=="19a5", ATTR{idProduct}=="0012", MODE="0666"
EOF
sudo udevadm control --reload && sudo udevadm trigger
```

## Quick Start

### Basic Upload

```bash
# Interactive file browser
spr-tool upload

# Or with explicit file path
spr-tool upload --upload firmware.hcpa
```

The tool will:
1. Detect the radio on USB
2. Prompt you to confirm the serial number
3. Upload the firmware file
4. Verify the upload succeeded and radio accepted it
5. Show a success message with serial number

### Show Device Info

```bash
spr-tool --info
```

Displays the connected radio's serial number and control software version.

### View All 42 Extended Fields

```bash
spr-tool --info --detailed
```

Displays firmware version, network configuration, battery status, GPS info, RF status, loaded files, and audio settings.

### Diagnose USB Issues

```bash
spr-tool --diagnose
```

Troubleshoot USB connectivity without connecting to the radio. Shows if libusb can see the SPR device and provides driver guidance.

## Commands Reference

| Command | Purpose |
|---------|---------|
| `spr-tool --info` | Display radio serial, firmware version, frequency |
| `spr-tool --info --detailed` | Show all 42 extended fields |
| `spr-tool --diagnose` | Troubleshoot USB connectivity |
| `spr-tool upload --upload <path>` | Upload firmware with confirmation |
| `spr-tool upload` | Interactive file browser (TTY only) |

### Global Flags

| Flag | Purpose |
|------|---------|
| `--timeout MS` | USB operation timeout in milliseconds (default: 3000) |
| `--debug` | Enable debug logging and full exception tracebacks |
| `--yes` | Skip confirmation prompt (for scripts) |
| `--skip-verify` | Upload without post-upload verification (advanced) |
| `--diagnose` | Run USB diagnostics (no radio connection needed) |

## Advanced Options

### Skip Verification (Advanced Users)

```bash
spr-tool upload --upload firmware.hcpa --skip-verify
```

This uploads the firmware but skips the verification step. The tool will return **exit code 4** to indicate successful upload with verification intentionally skipped.

Use this only if:
- Verification is timing out on your hardware
- You have verified manually that the upload succeeded

## Exit Codes

The tool uses standardized exit codes for scripting and monitoring:

| Code | Meaning | When to Retry |
|------|---------|---------------|
| 0 | Success (upload and verified) | N/A |
| 1 | Validation failed (file not found, wrong format, permission denied) | Fix the issue and retry |
| 2 | Upload failed (USB error during transfer) | Reconnect radio, retry |
| 3 | Verification failed (serial mismatch, timeout, bad response) | Reconnect and retry |
| 4 | Upload complete but verification skipped (--skip-verify) | Check manually or retry without flag |

## Error Recovery

This section documents common errors and how to recover from them. For more detailed troubleshooting, see **TROUBLESHOOTING.md**.

### Radio Disconnected During Upload

**Error Message:**
```
ERROR: Radio disconnected during upload. Reconnect the USB cable and re-run.
```

**Recovery Steps:**
1. Reconnect the USB cable (check both ends)
2. Verify the radio is powered on
3. Verify the radio is responsive: `spr-tool --info`
4. Re-run the upload: `spr-tool upload --upload firmware.hcpa`

**Note:** The tool does NOT resume partial uploads. It will restart from the beginning.

### Radio Stopped Responding (Timeout)

**Error Message:**
```
ERROR: Radio stopped responding (timeout). Check the connection and re-run.
```

**Recovery Steps:**
1. Check the USB cable connection
2. Power-cycle the radio:
   - Turn off the radio
   - Wait 10 seconds
   - Turn it back on
3. Verify responsiveness: `spr-tool --info` (should print serial number)
4. Re-run the upload: `spr-tool upload --upload firmware.hcpa`

### Permission Denied

**Error Message:**
```
ERROR: Permission denied opening USB device.
```

**Recovery Steps (Linux):**

1. Create the udev rule file:
   ```bash
   sudo tee /etc/udev/rules.d/99-spr.rules > /dev/null << 'EOF'
   SUBSYSTEM=="usb", ATTR{idVendor}=="19a5", ATTR{idProduct}=="0012", MODE="0666"
   EOF
   ```

2. Reload udev rules:
   ```bash
   sudo udevadm control --reload
   sudo udevadm trigger
   ```

3. Unplug and reconnect the radio

4. Try again: `spr-tool --info`

**Recovery Steps (Windows):**

1. Download and install [Zadig](https://zadig.akeo.ie/)
2. Plug in the SPR 7800S radio
3. In Zadig, find and select the SPR 7800S device
4. Install the `libusb-win32` driver
5. Try again: `spr-tool --info`

## Upload History

Every upload attempt is recorded to `~/.config/spr-tool/upload_history.jsonl` for audit and compliance purposes. Each record includes:

- **Timestamp**: ISO 8601 format (e.g., 2026-06-09T15:30:45.123Z)
- **Serial number**: Radio's unique identifier
- **Filename**: Name of the uploaded file
- **File size**: Size in bytes
- **Status**: success, failed, or skipped
- **Exit code**: 0/1/2/3/4 (see Exit Codes section)
- **Error message**: Reason if status is "failed"

View recent uploads:

```bash
tail -20 ~/.config/spr-tool/upload_history.jsonl | python -m json.tool
```

## Troubleshooting

For detailed troubleshooting of specific errors, see **TROUBLESHOOTING.md**.

Common issues:
- **Radio not detected** → Check USB cable and power
- **Upload hangs** → Radio timeout (restart radio, re-run)
- **Verification failed** → Serial number changed (reconnect, re-run)

## Architecture

The tool is organized in 5 layers:

1. **Protocol Layer** (`spr_tool/protocol.py`) — Frame building, XML parsing, field aggregation for EP 0x84 status
2. **USB Driver** (`spr_tool/usb_driver.py`) — Device discovery, CDC handshake, endpoint communication (EP 0x04/0x84)
3. **Validation** (`spr_tool/validation.py`) — File extension and size checks
4. **UI/Progress** (`spr_tool/upload_ui.py`) — Questionary browser, rich progress bar, confirmation dialogs
5. **CLI Harness** (`spr_tool/cli.py`) — Argument parsing, error mapping, user-facing commands

Each layer is independently testable and can be reused programmatically via the public API.

### Multi-Request Extended Status

The radio splits extended information across 5 request types:
- `radio` — serial_num, control_software_version, ipl_software_version
- `net_change` — network fields (frequency, bandwidth, radio_mode, etc.)
- `battery` — battery fields (voltage, temperature, capacity metrics)
- `info` — RF fields (signal_strength, tx_status, rx_status)
- `gps` — GPS fields (gps_fix, horizontal_accuracy, space_vehicle_info)

The tool automatically sends all 5 requests and aggregates the responses into one 42-field dictionary.

## Raspberry Pi Appliance

For field use without a laptop, `spr_tool` can run as a **standalone appliance** on a
Raspberry Pi Zero with a small SPI touchscreen + button HAT. The Pi boots straight into
a menu-driven UI (`spr-tool-pi`) that drives the same upload/verify/diagnostics code as
the CLI — no SSH session needed for day-to-day use.

### Hardware

| Component | Spec |
|-----------|------|
| Board | Original Raspberry Pi Zero / Zero W (v1.3) — single-core ARMv6, 512 MB RAM |
| Display | 1.54" SPI touchscreen HAT, 240×240, ST7789-family panel, resistive touch |
| Input | D-pad (Up/Down/Left/Right) + 6 action buttons (A, B, X, Y, Start, Select) on the same HAT |
| OS | Raspberry Pi OS Lite (Debian Trixie), 32-bit/armhf |

The HAT is a gamepad-style kit (RetroPie/"GamePi" family) marketed for the Pi Zero 2 W
but physically compatible with the original Zero via the same 40-pin header — this
project's UI load is far lighter than the emulation workloads the kit is normally sold for.

**Confirmed GPIO pinout** (BCM numbering, discovered via `scripts/test_pi_hw.py` — see
`spr_tool/pi_config.py`):

| Pin | Role |
|-----|------|
| 21 | Button A |
| 20 | Button B |
| 15 | Button X (spare) |
| 12 | Button Y (spare) |
| 19 | Button Start (spare) |
| 26 | Button Select (spare) |
| 5 / 16 | D-pad Up / Down |
| 13 / 6 | D-pad Left / Right (reserved, unused) |
| SPI0.0, DC=22, RST=27 | Display |

If the HAT is ever replaced or re-wired, re-run `scripts/test_pi_hw.py` on the device —
it live-scans candidate pins and shows a readout on the LCD to re-discover the mapping.

### What the appliance UI does

Boots to a 5-item Home Menu, navigated entirely with the D-pad + a physical Confirm
button (touch can display state but can never confirm a destructive action — firmware
upload and power-off both require a physical button press):

1. **Upload Firmware** — reads the currently "active" `.hcpa` file (see below), shows
   size/serial, physical-button-confirmed upload with a live progress bar, then verifies
2. **Radio Info** — the same 42-field extended status as `spr-tool --info --detailed`
3. **Diagnostics** — on-screen USB diagnostics, no radio connection required
4. **Setup** — remap which physical button performs Confirm/Cancel (see below)
5. **Power Off** — physical-button-confirmed, clean OS shutdown safe for SD-card power loss

**Remappable buttons:** any of the 6 action buttons (A/B/X/Y/Start/Select) can be
assigned to the Confirm or Cancel role via **Setup → Remap Confirm/Cancel**, using
press-to-assign "learn mode" (press the button you want — no need to know its printed
label). The D-pad always stays fixed to navigation and is never remappable. The mapping
is saved to `~/.config/spr-tool/button_map.json`, survives reboots and redeploys, and
silently falls back to the default (A=Confirm, B=Cancel) if the file is missing or
corrupt. **Setup → Reset to Defaults** restores A/B without needing SSH.

**Firmware selection** is fixed-folder + pointer, not on-device browsing: firmware files
live in `~/spr-firmware/` on the Pi, and `~/spr-firmware/active.hcpa` is a symlink to
whichever one is live. Switching firmware is an SSH-only operation:

```bash
ln -sfn ~/spr-firmware/new_version.hcpa ~/spr-firmware/active.hcpa
```

### Deploying to the Pi

```bash
# Default target: peter@192.168.68.117
./deploy/deploy.sh

# Or override the target
SPR_PI_HOST=peter@192.168.68.117 ./deploy/deploy.sh
```

The script is idempotent and safe to re-run any time `spr_tool` or the Pi UI code
changes. It:
1. Packs and copies the repo to the Pi over SCP
2. Installs apt prerequisites (`python3-venv`, `python3-spidev`, `python3-gpiozero`,
   `libusb-1.0-0`, `polkitd`, etc.)
3. Adds the service user to the `spi`/`gpio` groups
4. Creates/updates a venv and installs `spr_tool[pi]` editable
5. Installs the polkit rule that authorizes the non-root service user to shut the
   Pi down cleanly (`org.freedesktop.login1.power-off`) — no `sudo`, no root service
6. Installs the `spr-tool-pi.service` systemd unit and restarts it — the appliance
   UI then starts automatically on every boot

Install just the Pi extras locally (e.g. for testing on the Pi itself):

```bash
pip install -e ".[pi]"
```

### Development / testing off the Pi

All of `pi_display.py`'s screen rendering and the button/state-machine logic in
`pi_ui.py`/`pi_buttons.py` are pure-function / dependency-injected and fully unit
tested on a regular dev machine (no GPIO, no SPI hardware required) — see
`tests/test_pi_display.py`, `tests/test_pi_buttons.py`, `tests/test_pi_ui.py`,
`tests/test_pi_button_map.py`. Only real GPIO capture and the actual OS shutdown are
hardware-gated and verified on the physical unit.

## Development

Install with dev dependencies:

```bash
pip install -e ".[dev]"
```

Run tests:

```bash
pytest tests/ --cov=spr_tool --cov-report=html
```

Expected: ≥90% code coverage, 125+ tests passing. See `tests/README.md` for test documentation.

## Support

- **Documentation**: See [USER_GUIDE.md](USER_GUIDE.md) for complete CLI reference
- **Troubleshooting**: See [TROUBLESHOOTING.md](TROUBLESHOOTING.md) for common errors and solutions
- **Debug**: Run with `--debug` flag for full traceback
- **API**: Run `python -c "import spr_tool; help(spr_tool)"`

---

**Last Updated:** July 2026 | **Test Status:** 220/222 passing (2 skipped, elevated-privilege only) | **Coverage:** ≥90%
