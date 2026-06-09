# SPR 7800S Radio Programming Tool — User Guide

Complete reference for using the SPR 7800S programming tool. Start with the Quick Start section if you're new.

## Table of Contents
1. [Quick Start (5 minutes)](#quick-start-5-minutes)
2. [Installation & Setup](#installation--setup)
3. [Command Reference](#command-reference)
4. [Common Workflows](#common-workflows)
5. [Field Definitions](#field-definitions)
6. [Troubleshooting](#troubleshooting)

---

## Quick Start (5 minutes)

### Step 1: Connect the Radio
- Plug the SPR 7800S into a USB port on your computer
- Power on the radio and wait for it to boot (LED should stabilize)

### Step 2: Verify Connectivity
```bash
spr-tool --info
```

Expected output:
```
Serial number: 047507
Control software version: SPR_RELEASE_B_7_06_00
Frequency: 356000000
```

✅ **Success!** The radio is accessible and ready to use.

### Step 3: Upload Firmware (Optional)
```bash
spr-tool upload --upload "path/to/firmware.hcpa"
```

You'll see:
1. Confirmation prompt (press `y` to continue)
2. Progress bar (0% → 100%)
3. Success message with file size and serial number

---

## Installation & Setup

### Requirements
- **Python**: 3.10 or later
- **USB**: 2.0 port (standard on most computers)
- **Operating System**: Windows, Linux, or macOS

### Install from Source

```bash
git clone <repository-url>
cd SPR-programming-tool
pip install -e .
```

This installs the `spr-tool` command globally (or in your active virtual environment).

### Verify Installation

```bash
spr-tool --info
# Should display radio info, or "Radio not detected" if not connected
```

### Windows: Install WinUSB Driver

If `spr-tool --info` fails with the error:
```
ERROR: Failed to open radio (device found but not accessible)
```

You need to install the WinUSB driver:

1. Download **Zadig** from https://zadig.akeo.ie/
2. Plug in the SPR 7800S radio
3. Run Zadig
4. In the dropdown, select your SPR device (should show VID 19a5 / PID 0012)
5. In the "Driver" field, select **WinUSB**
6. Click **Install Driver**
7. Restart `spr-tool`

### Linux: Configure udev Rules

If you see "Permission denied" on Linux:

```bash
sudo tee /etc/udev/rules.d/99-spr.rules > /dev/null <<EOF
SUBSYSTEM=="usb", ATTR{idVendor}=="19a5", ATTR{idProduct}=="0012", MODE="0666"
EOF
sudo udevadm control --reload
sudo udevadm trigger
```

Then unplug and replug the radio.

---

## Command Reference

### `spr-tool --info`

**Display radio serial number, firmware version, and frequency.**

```bash
spr-tool --info
```

**Output:**
```
Serial number: 047507
Control software version: SPR_RELEASE_B_7_06_00
Frequency: 356000000
```

**Exit codes:**
- `0` — Success, radio connected and responding
- `1` — USB error (radio not detected or not accessible)

**Use when:**
- Verifying radio is connected
- Checking firmware version before/after upload
- Troubleshooting connectivity

---

### `spr-tool --info --detailed`

**Display all 42 extended fields including battery, GPS, RF status, and loaded files.**

```bash
spr-tool --info --detailed
```

**Output:**
```
Serial number: 047507
Control software version: SPR_RELEASE_B_7_06_00
Frequency: 356000000

Firmware:
  Control Software Version: SPR_RELEASE_B_7_06_00
  IPL Software Version: 04.05

Network:
  Net Name: GF1DEL
  Frequency: 356000000
  Bandwidth: wide500
  Radio Mode: xxxx5x
  Covert Mode: false
  Beacon Mode: false
  Plain Text Mode: false
  Relay Net: true
  Active Relay: false
  Role ID: unavailable
  Echelon ID: unavailable

Battery:
  Battery ID: 320730312D353130
  Voltage: 3800
  Temperature: 2997
  Design Capacity: 7750
  Nominal Available Capacity: 57
  Last Measured Discharge: 8619
  Compensated Available Capacity: 4930
  Li-Ion: ok

GPS:
  GPS Fix: 0
  Horizontal Accuracy: 0
  Space Vehicle Info: unavailable

RF:
  Signal Strength: 0
  TX Status: false
  RX Status: false
  Power: 1

Loaded Files:
  Fill File: unavailable
  Key File: unavailable
  Role File: unavailable
  System Config File: unavailable
  CAM Vector File: unavailable
  Crypto: unavailable
  Modem: unavailable

Audio:
  Headset: unavailable
  USB Audio: unavailable
  Volume: unavailable
  ALC: unavailable
  Microphone: unavailable
  Sidetone: unavailable
```

**Use when:**
- Auditing full radio configuration
- Checking battery health
- Verifying GPS/RF status
- Monitoring loaded files

See [Field Definitions](#field-definitions) for explanations of each field.

---

### `spr-tool --diagnose`

**Troubleshoot USB connectivity. No radio connection required.**

```bash
spr-tool --diagnose
```

**Output:**
```
=== SPR 7800S USB Diagnostics ===

1. Checking libusb backend...
   [OK] libusb backend initialized

2. Scanning all USB devices...
   Found 24 total USB devices

3. Looking for SPR 7800S (VID=0x19a5, PID=0x0012)...
   [OK] Found 1 SPR device(s) via libusb
        - Bus: 1, Device: 3

4. Manual Windows checks:
   - Open Device Manager (devmgmt.msc)
   - Find SPR under 'Ports (COM & LPT)' or 'Universal Serial Bus devices'
   - Right-click and select 'Update Driver'
   - If using CDC/usbser driver, switch to WinUSB via Zadig
   - Then run this tool again to verify
```

**Use when:**
- `spr-tool --info` fails with "Radio not detected"
- Radio appears in Device Manager but not in spr-tool
- Troubleshooting USB driver issues
- Verifying libusb can see the device

**Result interpretation:**
- `[OK]` SPR device found — USB is accessible, check other issues
- `[FAIL]` SPR device not found — Install WinUSB driver via Zadig (see Installation section)

---

### `spr-tool upload --upload <path>`

**Upload a .hcpa firmware file to the connected radio with progress display and verification.**

```bash
spr-tool upload --upload "/path/to/firmware.hcpa"
```

**Example:**
```bash
$ spr-tool upload --upload "Aktiv_skabelon.hcpa"
? Upload to radio 047507 will replace firmware. Continue? Yes
Uploading Aktiv_skabelon.hcpa → radio 047507 ████████████░░░░  45% 0:00:12
[OK] Uploaded and verified: Aktiv_skabelon.hcpa (586733 bytes) -> radio 047507.
```

**Exit codes:**
- `0` — Upload successful and verified
- `1` — Validation failed or upload aborted by user
- `2` — Upload failed mid-transfer
- `3` — Upload succeeded but verification failed
- `4` — Upload completed but verification skipped (--skip-verify flag)

**What happens:**
1. File is validated (.hcpa extension, size check)
2. Radio is connected and serial is read
3. Confirmation prompt shows radio serial (leading zeros preserved)
4. Firmware uploads with live progress bar
5. Post-upload verification confirms radio accepted the new firmware

**Use when:**
- Updating radio firmware
- Changing radio configuration

**Flags:**
- `--yes` — Skip confirmation prompt (for scripts)
- `--skip-verify` — Upload without post-upload verification (advanced)

---

### `spr-tool upload` (Interactive Browser)

**Launch interactive file browser to select .hcpa file.**

```bash
spr-tool upload
```

Prompts you to select a firmware file using an interactive file browser.

**Requirements:**
- Must run on a TTY (interactive terminal)
- Does NOT work with redirected output (e.g., `> logfile`)

**If you get "Interactive file browser requires a terminal":**
- Use `--upload <path>` with explicit file path instead
- Or use `--yes` flag with `--upload` for non-interactive mode

---

## Common Workflows

### Workflow 1: Quick Connectivity Check
```bash
spr-tool --info
```
Verifies radio is connected and responding (takes ~2 seconds).

### Workflow 2: Audit Full Radio State
```bash
spr-tool --info --detailed
```
Inspect all 42 fields before firmware update (takes ~5 seconds).

### Workflow 3: Upload Firmware (Interactive)
```bash
spr-tool upload --upload "firmware.hcpa"
# Press 'y' to confirm
```
Typical upload takes 20-30 seconds for a 586 KB file.

### Workflow 4: Automated Upload (Scripts)
```bash
spr-tool upload --upload "firmware.hcpa" --yes
```
Non-interactive mode (no prompts, suitable for scripts and CI/CD).

### Workflow 5: Troubleshoot USB Issues
```bash
spr-tool --diagnose
```
Check if libusb can see the radio (no connection required).

### Workflow 6: Increase Timeout for Slow Networks
```bash
spr-tool --info --timeout 5000
spr-tool upload --upload "firmware.hcpa" --timeout 5000
```
Use `--timeout MS` to increase timeout (default 3000 ms).

### Workflow 7: Enable Debug Output
```bash
spr-tool --info --debug
```
Shows full logging and exception tracebacks (useful for troubleshooting).

---

## Field Definitions

This section explains what each field in `--info --detailed` means.

### Firmware
- **Control Software Version**: Main firmware version string (e.g., "SPR_RELEASE_B_7_06_00")
- **IPL Software Version**: Initial Program Loader version (e.g., "04.05")

### Network
- **Net Name**: Network identifier (e.g., "GF1DEL")
- **Frequency**: Center frequency in Hz (e.g., 356000000 = 356 MHz)
- **Bandwidth**: Bandwidth mode (e.g., "wide500" = 500 kHz)
- **Radio Mode**: Operating mode code
- **Covert Mode**: Whether covert mode is enabled
- **Beacon Mode**: Whether beacon mode is enabled
- **Plain Text Mode**: Whether plain text (unencrypted) mode is enabled
- **Relay Net**: Whether relay network is enabled
- **Active Relay**: Which relay is active
- **Role ID**: Role ID in the network (may be unavailable if not set)
- **Echelon ID**: Echelon ID in the network (may be unavailable if not set)

### Battery
- **Battery ID**: Unique battery identifier
- **Voltage**: Battery voltage in millivolts (mV)
- **Temperature**: Battery temperature in 0.1°C units
- **Design Capacity**: Total battery capacity in mAh
- **Nominal Available Capacity**: Nominal available capacity percentage
- **Last Measured Discharge**: Last discharge measurement
- **Compensated Available Capacity**: Available capacity after compensation
- **Li-Ion**: Li-Ion battery status (e.g., "ok")

### GPS
- **GPS Fix**: GPS fix status (0 = no fix, 1 = 2D, 3 = 3D)
- **Horizontal Accuracy**: Horizontal accuracy in meters
- **Space Vehicle Info**: Number of satellites in view (unavailable if no GPS fix)

### RF
- **Signal Strength**: Received signal strength indicator (RSSI) in dBm
- **TX Status**: Whether radio is currently transmitting
- **RX Status**: Whether radio is currently receiving
- **Power**: Transmission power level (1 = low, 2 = medium, 3 = high)

### Loaded Files
- **Fill File**: Fill file status (loaded filename or "unavailable")
- **Key File**: Key file status
- **Role File**: Role file status
- **System Config File**: System configuration file status
- **CAM Vector File**: CAM vector file status
- **Crypto**: Cryptographic module status
- **Modem**: Modem file status

### Audio
- **Headset**: Headset connection status
- **USB Audio**: USB audio status
- **Volume**: Volume level (0-100)
- **ALC**: Automatic Level Control setting
- **Microphone**: Microphone status/gain

---

## Troubleshooting

### Radio Not Detected

**Error:**
```
ERROR: Radio not detected. Check USB cable and power.
```

**Causes:**
- USB cable not connected
- Radio is powered off
- Different USB port than expected
- Windows CDC driver is blocking access (Windows only)

**Solutions:**
1. Check USB cable is fully inserted on both ends
2. Power on the radio and wait 5 seconds for boot
3. Try a different USB port on your computer
4. Close SPR utility software if running (only one program can access radio)
5. Run `spr-tool --diagnose` to check libusb visibility
6. On Windows: Install WinUSB driver via Zadig (see Installation section)

### Device Found But Not Accessible

**Error:**
```
ERROR: Failed to open radio (device found but not accessible)
```

**Cause:** Windows CDC driver is blocking libusb access

**Solution:** Install WinUSB driver via Zadig (see Windows section in Installation)

### Upload Stalls Mid-Transfer

**Symptoms:** Upload starts but freezes at a certain percentage

**Causes:**
- USB cable is loose or damaged
- USB hub or port is overloaded
- Radio firmware timeout

**Solutions:**
1. Check USB cable is firmly seated
2. Try a different USB port (not through a hub)
3. Increase timeout: `spr-tool upload --upload firmware.hcpa --timeout 5000`
4. Restart the radio and retry
5. Try with a different USB cable if available

### Verification Failed

**Error:**
```
ERROR: Verification failed (serial_num mismatch)
```

**Cause:** You unplugged and replugged the radio during upload

**Solution:** Do NOT unplug the radio during upload. Reconnect and retry.

### For Help

Run with `--debug` to see full exception traceback:
```bash
spr-tool --info --debug
spr-tool upload --upload firmware.hcpa --debug
```

This provides detailed logging for troubleshooting. Include the full output when contacting support.

---

**Last Updated:** June 2026  
**Version:** 1.0 (MVP Complete)
