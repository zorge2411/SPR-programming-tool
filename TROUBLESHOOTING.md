# Troubleshooting Guide

## Radio Not Detected

**Error**: "ERROR: Radio not detected. Check USB cable and power."

**Causes**:
- USB cable disconnected or loose
- Radio is not powered on
- Radio is in wrong mode (e.g., normal operation instead of programming mode)

**Recovery**:
1. Check that the USB cable is fully connected to the radio and the computer
2. Power-cycle the radio: turn it off, wait 5 seconds, turn it back on
3. Verify with: `spr-tool --info` (should print serial number and version)
4. If still not detected, try a different USB port or cable

## Permission Denied

**Error**: "ERROR: Permission denied opening USB device."

**Cause**: On Linux, your user account doesn't have permission to access the USB device.

**Recovery** (Linux):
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

**Recovery** (Windows):
1. Install [Zadig](https://zadig.akeo.ie/)
2. Plug in the radio
3. In Zadig, select the SPR 7800S device and install the libusb-win32 driver
4. Try again: `spr-tool --info`

## Radio Disconnected During Upload

**Error**: "ERROR: Radio disconnected during upload. Reconnect the USB cable and re-run."

**Causes**:
- USB cable was unplugged or became loose
- Radio lost power
- Radio crashed or hung

**Recovery**:
1. Reconnect the USB cable (or restart the radio if powered off)
2. Wait for the radio to respond: `spr-tool --info` (should work)
3. Re-run the upload: `spr-tool upload --upload firmware.hcpa`
4. The tool does NOT resume partial uploads; it restarts from the beginning
5. Do NOT power-cycle the radio mid-upload if you see this error; reconnect and re-run instead

## Radio Stopped Responding (Timeout)

**Error**: "ERROR: Radio stopped responding (timeout). Check the connection and re-run."

**Causes**:
- Radio is not responding to USB commands (typical timeout: 3000 ms)
- Radio may have crashed or entered a bad state
- USB cable may be partially disconnected

**Recovery**:
1. Check the USB cable connection
2. Power-cycle the radio:
   - Turn off the radio
   - Wait 10 seconds
   - Turn it back on
3. Verify the radio is responsive: `spr-tool --info`
4. Re-run the upload: `spr-tool upload --upload firmware.hcpa`

## Upload Failed at X%

**Error**: "ERROR: Upload failed at 50%. Radio firmware may be incomplete..."

**Causes**:
- USB transfer error mid-stream
- Radio became unresponsive partway through
- File was truncated or corrupted on disk

**Recovery**:
1. DO NOT power-cycle the radio immediately; the firmware is in an incomplete state
2. Reconnect the USB cable or restart the radio via software
3. Re-run the upload: `spr-tool upload --upload firmware.hcpa`
4. The tool will restart the upload from the beginning
5. If the upload fails at the same percentage repeatedly, the radio may be in a bad state:
   - Try a different USB cable or port
   - If available, try a different radio to rule out hardware failure
   - Contact support with the error message and serial number

## Verification Failed

**Error**: "ERROR: Verification failed (serial_mismatch). The radio's serial number changed..."

**Cause**: The radio's serial number changed between upload start and verification. This may indicate:
- The radio was physically swapped mid-upload
- The radio rebooted and reset its serial
- The verification query was sent to a different radio

**Recovery**:
1. Verify you're still connected to the correct radio: `spr-tool --info`
2. If the serial number is unexpected, stop and verify you have the right radio
3. Re-run the upload: `spr-tool upload --upload firmware.hcpa`
4. If this error persists, power-cycle the radio and try again

## Anomalous Response

**Error**: "ERROR: Verification failed (anomalous_response). The radio reported a non-success status..."

**Cause**: The radio responded to the upload but reported a non-zero status code (indicating an error on the radio side).

**Recovery**:
1. DO NOT power-cycle the radio
2. Re-run the upload: `spr-tool upload --upload firmware.hcpa`
3. The tool will retry the upload sequence
4. If the error persists, the radio may be in a bad state; try power-cycling and re-running

## Malformed XML

**Error**: "ERROR: Verification failed (malformed_xml). The radio's post-upload status response could not be parsed..."

**Cause**: The verification status response from the radio was corrupted or in an unexpected format.

**Recovery**:
1. Re-run the upload: `spr-tool upload --upload firmware.hcpa`
2. If this error persists, try:
   - Restarting the radio
   - Using a different USB cable
   - Reconnecting to a different USB port

## File Not Found or Invalid

**Error**: "ERROR: File not found" or "ERROR: Not a .hcpa file"

**Cause**: The file path is incorrect or the file is not a .hcpa firmware file.

**Recovery**:
1. Double-check the file path: `ls -la /path/to/firmware.hcpa` (or `dir C:\path\to\firmware.hcpa` on Windows)
2. Ensure the file has the `.hcpa` extension
3. Use the interactive browser to select the file: `spr-tool upload` (no --upload flag)

## Upload History

The tool records each upload attempt to `~/.config/spr-tool/upload_history.jsonl` (JSON Lines format, one record per line). Each record includes:
- Timestamp (ISO 8601)
- Serial number
- Filename
- File size
- Status (success, failed, skipped)
- Exit code (0/1/2/3/4)
- Error message (if failed)

Example:
```json
{"timestamp": "2026-06-09T15:30:45.123Z", "serial_num": "046932", "filename": "spr_f4_v2_1.hcpa", "filesize_bytes": 586733, "status": "success", "exit_code": 0, "error_code": 0, "details": null}
```

To view recent uploads:
```bash
tail -10 ~/.config/spr-tool/upload_history.jsonl | python -m json.tool
```

## Getting Help

If you encounter an error not listed here:
1. Re-run with `--debug` flag for full traceback: `spr-tool --debug upload --upload firmware.hcpa`
2. Check the upload history: `tail -20 ~/.config/spr-tool/upload_history.jsonl`
3. Include the error message, exit code, and debug output when contacting support
4. Provide the serial number of the radio (from `spr-tool --info`)
