# Wave 3 Summary: Developer CLI & Smoke Test

## CLI Usage
The command-line interface provides developers and field teams with a simple, thin utility to query and test radio hardware connections:

```bash
python -m spr_tool.cli --info
```

### Supported CLI Flags
- `--info`: connects, queries, and outputs device credentials (default behavior).
- `--timeout <int>`: custom per-transaction timeouts in milliseconds (default: 3000).
- `--debug`: enables verbose logging and displays complete Python tracebacks for uncaught exceptions.

### Output Formatting
- On success:
  ```text
  Serial number: 046932
  Control software version: SPR_RELEASE_B_7_06_00
  ```
- On failure (e.g. device not connected):
  ```text
  ERROR: Radio not detected. Check USB cable and power.
  ```

---

## Offline Validation Results
- Verified with `python -m pytest tests/test_cli.py -v`.
- CLI tests mocking the driver output are fully green:
  - `test_cli_info_prints_serial`: verifies the correct connection printing, stdout shape, and clean resource release.
  - `test_cli_serial_is_string_with_leading_zero`: verifies D-10 compliance (serial number preserves leading zero `"046932"` as string).
  - `test_cli_not_found_exit_nonzero`: verifies that errors print clear actionable instructions and return exit code 1.

---

## Live Hardware Smoke Test (PENDING)
Since live hardware is only available to the human operator, the final manual verification is **PENDING** in this summary.

### Integration Steps remaining:
1. Re-plug or boot the SPR 7800S radio.
2. Ensure you have installed WinUSB (on Windows via Zadig) or configured the udev permissions rule (on Linux):
   - Add rule to `/etc/udev/rules.d/99-spr.rules`:
     `SUBSYSTEM=="usb", ATTR{idVendor}=="19a5", ATTR{idProduct}=="0012", MODE="0666"`
     then reload via `sudo udevadm control --reload && sudo udevadm trigger`.
3. Run the live command:
   ```bash
   python -m spr_tool.cli --info
   ```
4. Confirm successful printouts without hangs. If EP 0x84 times out, we will scale up the CDC handshake repetition from 1 to the full captured 4x+2x sequence.
