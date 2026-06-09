"""USB diagnostics tool to help debug device discovery issues."""

import usb.core
import usb.backend.libusb1
import libusb
import logging

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger("spr_tool.usb_diagnostics")

def diagnose():
    """Run diagnostics on USB device discovery."""
    print("=== SPR 7800S USB Diagnostics ===\n")
    
    # Step 1: Check libusb backend
    print("1. Checking libusb backend...")
    backend = usb.backend.libusb1.get_backend(find_library=lambda _: libusb.dll._name)
    if backend:
        print("   [OK] libusb backend initialized")
    else:
        print("   [FAIL] libusb backend failed to initialize")
        return
    
    # Step 2: List ALL USB devices
    print("\n2. Scanning all USB devices...")
    try:
        all_devices = usb.core.find(find_all=True, backend=backend)
        all_list = list(all_devices)
        print(f"   Found {len(all_list)} total USB devices\n")
        
        # Show first 15 devices
        for i, dev in enumerate(all_list[:15]):
            try:
                mfg = usb.util.get_string(dev, dev.iManufacturer) if dev.iManufacturer else "N/A"
                prod = usb.util.get_string(dev, dev.iProduct) if dev.iProduct else "N/A"
                print(f"   {i}: VID=0x{dev.idVendor:04x} PID=0x{dev.idProduct:04x} | {mfg} | {prod}")
            except:
                print(f"   {i}: VID=0x{dev.idVendor:04x} PID=0x{dev.idProduct:04x} | [unable to read strings]")
    except Exception as e:
        print(f"   [FAIL] Error scanning devices: {e}")
        return
    
    # Step 3: Look for SPR specifically
    print("\n3. Looking for SPR 7800S (VID=0x19a5, PID=0x0012)...")
    try:
        spr_devices = list(usb.core.find(idVendor=0x19a5, idProduct=0x0012, find_all=True, backend=backend))
        if spr_devices:
            print(f"   [OK] Found {len(spr_devices)} SPR device(s) via libusb")
            for dev in spr_devices:
                print(f"        - Bus: {dev.bus}, Device: {dev.address}")
        else:
            print("   [FAIL] NO SPR devices found via libusb")
            print("\n   ROOT CAUSE: The SPR is not accessible to libusb.")
            print("   This happens when Windows CDC driver is using the device.")
            print("\n   SOLUTION: Install WinUSB driver using Zadig tool:")
            print("   1. Download Zadig from zadig.akeo.ie")
            print("   2. Plug in SPR to a USB port")
            print("   3. Run Zadig")
            print("   4. Select the SPR device from the dropdown")
            print("   5. Choose 'WinUSB' from the driver list")
            print("   6. Click 'Install Driver'")
            print("   7. Restart the CLI tool")
    except Exception as e:
        print(f"   [ERROR] {e}")
        import traceback
        traceback.print_exc()
    
    print("\n4. Manual Windows checks:")
    print("   - Open Device Manager (devmgmt.msc)")
    print("   - Find SPR under 'Ports (COM & LPT)' or 'Universal Serial Bus devices'")
    print("   - Right-click and select 'Update Driver'")
    print("   - If using CDC/usbser driver, switch to WinUSB via Zadig")
    print("   - Then run this tool again to verify")

if __name__ == "__main__":
    diagnose()
