# Troubleshooting Guide

Complete troubleshooting reference for the SPR 7800S Programming Tool. Start with the Decision Tree if you're unsure what's wrong.

## Quick Decision Tree

```
Problem with spr-tool?
│
├─ spr-tool --info fails?
│  ├─ "Radio not detected" → See Section 1
│  ├─ "Device found but not accessible" → See Section 2 (Windows CDC issue)
│  └─ "Timeout" → See Section 3
│
├─ Upload fails?
│  ├─ Fails at validation → See Section 4
│  ├─ Stalls mid-transfer → See Section 5
│  └─ Verification fails → See Section 6
│
└─ Other issue?
   └─ See Section 7 (Advanced)
```

---

## Section 1: Radio Not Detected

**Error Message:**
```
ERROR: Radio not detected. Check USB cable and power.
```

### Root Causes

1. **USB cable not connected** — Most common
2. **Radio is powered off** — Power button not enabled
3. **Different USB port** — Windows re-enumerates device on different port
4. **SPR utility software running** — Locks USB device, only one program can use it
5. **CDC driver blocking libusb** — Windows-specific issue (see Section 2)

### Step-by-Step Solutions

**Step 1: Check USB Cable**
- Unplug the USB cable from both the radio and computer
- Wait 2 seconds
- Plug back in, ensuring full insertion on both ends
- Wait 3 seconds for Windows/Linux to re-enumerate
- Try: `spr-tool --info`

**Step 2: Power Cycle Radio**
- Power off the radio (turn off the power switch)
- Wait 5 seconds
- Power on the radio
- Wait for LED to stabilize (usually 10 seconds)
- Try: `spr-tool --info`

**Step 3: Try Different USB Port**
- Unplug radio
- Plug into a different USB port (not a hub, if possible)
- Wait 3 seconds
- Try: `spr-tool --info`

**Step 4: Close SPR Utility Software**
- Check Task Manager / Activity Monitor for "SPR" applications
- Close any SPR programming software (only one program can access the radio)
- Try: `spr-tool --info`

**Step 5: Check USB Visibility**
```bash
spr-tool --diagnose
```

**If output shows `[OK] Found 1 SPR device`:**
- libusb CAN see the radio
- Issue is NOT a driver problem
- Try Step 1-4 again
- If still failing, go to Section 3 (Timeout issues)

**If output shows `[FAIL] NO SPR devices found`:**
- Windows CDC driver is blocking libusb access
- Go to Section 2 (Windows Driver Issue)

---

## Section 2: Device Found But Not Accessible (Windows Only)

**Error Message:**
```
ERROR: Failed to open radio (device found but not accessible)
```

### Root Cause

Windows CDC (Communication Device Class) driver is claiming the SPR device, preventing libusb from opening it.

### Solution: Install WinUSB Driver via Zadig

1. **Download Zadig**
   - Visit https://zadig.akeo.ie/
   - Download the latest zadig.exe (or zadig_x64.exe for 64-bit)

2. **Prepare Radio**
   - Plug SPR radio into USB port
   - Power on radio
   - Wait for Windows to enumerate it

3. **Run Zadig**
   - Run the downloaded zadig.exe
   - Accept any UAC (User Access Control) prompts

4. **Select Device**
   - In the dropdown at the top, find your SPR radio
   - Look for: `SPR 7800S` or device with VID `19a5` PID `0012`
   - Select it

5. **Choose Driver**
   - In the "Driver" field (right side), select **WinUSB**
   - Do NOT select CDC, FTDI, or other drivers

6. **Install Driver**
   - Click **Install Driver**
   - Wait for completion message

7. **Verify**
   - Close Zadig
   - Run: `spr-tool --info`
   - Should now work without "not accessible" error

---

## Section 3: Timeout Errors

**Error Messages:**
```
ERROR: Radio did not respond on EP 0x84 within timeout.
ERROR: Radio stopped responding (timeout).
```

### Root Causes

1. **USB connection is slow or unreliable** — Try different port or cable
2. **Radio is busy** — Processing, LED blinking, updating config
3. **Timeout too short** — Increase with `--timeout` flag

### Step-by-Step Solutions

**Step 1: Try Again (Radio Busy)**
```bash
wait 5 seconds
spr-tool --info
```

**Step 2: Increase Timeout**
```bash
spr-tool --info --timeout 5000
```

Default timeout is 3000 ms. Increase to 5000 ms (5 seconds).

**Step 3: Power-Cycle Radio**
```bash
Turn off radio
Wait 10 seconds
Turn on radio
spr-tool --info
```

**Step 4: Check USB Cable & Port**
- Try a different USB cable
- Try a different USB port
- Try a different computer

---

## Section 4: Upload Validation Fails

**Error Messages:**
```
ERROR: Not a .hcpa file: <path>
ERROR: File not found: <path>
```

### Solutions

**"Not a .hcpa file"**
- Filename must end with `.hcpa`
- Check: `dir filename.hcpa`

**"File not found"**
- Check path is correct
- Use absolute path, not relative
- Check file exists

---

## Section 5: Upload Stalls Mid-Transfer

**Symptoms:**
- Upload starts but freezes at a certain percentage
- Timeout error appears after 30+ seconds of no progress

### Root Causes

1. **USB connection issue** — Cable loose, port overloaded
2. **Normal segment boundary** — Large file split across segments (chunks 65, 129, etc.)
3. **Radio firmware timeout** — Rare

### Solutions

**Check for Segment Boundaries** — This is normal:
```
INFO: chunk 65: end-of-segment marker received
INFO: chunk 65: segment boundary — sending CTRL_RESPONSE to reopen data gate
```

**This is expected.** Wait for upload to complete. It adds 5-10 seconds.

**Increase Timeout:**
```bash
spr-tool upload --upload firmware.hcpa --timeout 5000
```

**Check USB Cable:**
- Ensure fully inserted
- Try different port or cable

---

## Section 6: Verification Failed

**Error Messages:**
```
ERROR: Verification failed (serial_num mismatch)
ERROR: Verification failed: radio did not respond
```

### Solutions

**"Serial mismatch"**
- Do NOT unplug radio during upload
- Reconnect and retry

**"Radio did not respond"**
- Reconnect radio (unplug/replug USB)
- Increase timeout: `--timeout 10000`
- Retry upload

---

## Section 7: Advanced

### Enable Debug Mode

```bash
spr-tool --info --debug
spr-tool upload --upload firmware.hcpa --debug
```

Shows full USB protocol details and exception tracebacks.

### USB Port Switching

**Q: "Why doesn't the tool work on different USB ports?"**

A: Each USB port gets a different bus/device address. The tool finds the radio by VID/PID, not port. It should work on any port.

**If it doesn't:**
1. Unplug radio
2. Plug into different port
3. Wait 3 seconds
4. Run: `spr-tool --diagnose` to see new address
5. Try: `spr-tool --info`

### Upload History

```bash
tail -20 ~/.config/spr-tool/upload_history.jsonl | python -m json.tool
```

Each record includes timestamp, serial, filename, status, exit code, and error (if any).

---

## Getting Help

If the above doesn't solve your issue:

1. **Run with debug:**
   ```bash
   spr-tool --info --debug 2>&1 > debug_output.txt
   type debug_output.txt
   ```

2. **Gather diagnostic info:**
   ```bash
   spr-tool --diagnose
   ```

3. **When contacting support, include:**
   - Error message (exact text)
   - Exit code
   - Output from `spr-tool --diagnose`
   - Radio serial number (from `spr-tool --info`)
   - Debug output from step 1

---

**Last Updated:** June 2026 | **Version:** 1.0
