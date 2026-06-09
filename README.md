# SPR 7800S Radio Programming Tool

Python CLI tool for programming Harris SPR 7800S radios via USB. Enables field technicians and ops teams to quickly upload configuration files and verify successful programming.

## Installation

```bash
pip install -e .
```

Requires Python 3.10+ and libusb-1.0. On Linux, you may need to configure udev rules (see Troubleshooting).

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

## Development

Install with dev dependencies:

```bash
pip install -e ".[dev]"
```

Run tests:

```bash
pytest tests/
```

## Support

For issues or questions, refer to TROUBLESHOOTING.md. If you encounter an error not documented, run with `--debug` for full traceback and include the error message, exit code, and radio serial number (from `spr-tool --info`) when contacting support.
