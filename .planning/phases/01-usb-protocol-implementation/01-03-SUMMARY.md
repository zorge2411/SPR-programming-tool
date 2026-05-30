# Wave 2 Summary: USB Communication Driver

## Public API of `SPRRadio` inside `spr_tool/usb_driver.py`

### Class Signature
`SPRRadio(timeout_ms: int = 3000)`

### Method Signatures & Descriptions
- `find_radio(self) -> usb.core.Device`
  - Scans for physical devices matching `VENDOR_ID` (0x19a5) and `PRODUCT_ID` (0x0012).
  - Returns the first device.
  - Warns via `warnings.warn` if > 1 matching devices are present.
  - Raises `RuntimeError` if 0 devices are present.
- `setup_device(self, dev: usb.core.Device) -> None`
  - Sets target USB configuration.
  - Detaches any active kernel drivers on interface 2 and interface 3. Handles `NotImplementedError` gracefully (essential for Windows).
  - Claims both interface 2 (CDC Comm) and interface 3 (CDC Data).
  - Raises `RuntimeError` with a clear interface busy/resource diagnostic on `usb.core.USBError`.
- `cdc_handshake(self, dev: usb.core.Device) -> None`
  - Performs standard class-control transfers to set line coding to `115200 8N1` (`SET_LINE_CODING` request `0x20` with payload `00 c2 01 00 00 00 08`) and enable RTS (`SET_CONTROL_LINE_STATE` request `0x22` with state `0x0002`) on interface 2.
  - No retries; fails fast on error.
- `read_device_info(self, dev: usb.core.Device, timeout_ms: int = 5000) -> dict`
  - Writes the Auth login query to EP 0x04.
  - Writes the Status request query to EP 0x04.
  - Reads responses iteratively from EP 0x84, decoding and parsing status XML docs.
  - Returns the parsed device information dictionary:
    ```python
    {
        "serial_num": "046932", # Preserved leading zero string representation
        "control_software_version": "SPR_RELEASE_B_7_06_00"
    }
    ```
  - Bounded read loop (max 8 reads) to prevent hanging.
  - Raises a descriptive `RuntimeError` on read timeout or if a valid serial is not found after the read budget is exhausted.
- `connect(self) -> dict`
  - Orchestrates the full live USB startup sequence (`find_radio` -> `setup_device` -> `cdc_handshake` -> `read_device_info`).
  - Retains the claimed endpoints and devices on the active object for subsequent Phase 2 operations.
  - Safely closes resources on any transaction error.
- `close(self) -> None`
  - Disposes of USB resources via `usb.util.dispose_resources(self.dev)` and resets device reference to `None`.

## Handshake & Integration Tuning Notes
- **Handshake Count:** The current handshake executes 1 pass of the control transfers, which is minimal and avoids OS driver interference. If a live device remains quiet on EP 0x84, we will scale this up towards the RNDIS-bound 4x+2x sequence as detailed in the `01-04-PLAN.md` smoke test.
- **Windows Zadig:** The WinUSB driver must be installed on interfaces 2 & 3 via Zadig for these methods to work on Windows dev boxes.

## Offline Validation Results
- Executed `python -m pytest tests/test_usb_driver.py -v`.
- All 5 test cases (not found error, multi device warnings, CDC control handshake packet check, exact auth/status write signatures, and missing serial failure) are fully green.
