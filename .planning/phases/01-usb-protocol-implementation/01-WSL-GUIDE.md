# Developing the SPR Radio Programming Tool in WSL2

Since our target deployment environment is Linux, using **WSL2 (Windows Subsystem for Linux)** is an excellent way to develop and test the tool in a Linux-native environment on your Windows machine.

However, because WSL2 runs inside a lightweight virtual machine, it does **not** have direct access to physical USB devices connected to your Windows host by default. 

To bridge this gap, you can use **`usbipd-win`**, an open-source USB-over-IP tool that forwards USB devices from the Windows host to WSL2. Once forwarded, the radio will appear as a native USB device in your WSL2 Linux environment, allowing `pyusb` and `libusb` to interact with it seamlessly.

---

## 1. Installation

### On your Windows Host:
1. Download and install the latest release of `usbipd-win` from the official repository:
   👉 [usbipd-win Releases](https://github.com/dorssel/usbipd-win/releases)
2. Ensure your WSL is up-to-date. In PowerShell, run:
   ```powershell
   wsl --update
   ```

### On your WSL2 Linux Guest (Ubuntu/Debian):
Open your WSL terminal and install the USBIP client packages along with the required `libusb` library:
```bash
sudo apt update
sudo apt install -y linux-tools-virtual hwdata libusb-1.0-0-dev python3-pip python3-venv
sudo update-alternatives --install /usr/local/bin/usbip usbip /usr/lib/linux-tools/*/usbip 20
```

---

## 2. Forwarding the USB Device (Step-by-Step)

When your SPR 7800S radio is plugged in and powered on:

### Step A: List connected USB devices
Open **PowerShell** on Windows as an **Administrator** and run:
```powershell
usbipd list
```
Identify the row corresponding to your radio. It will have a Vendor ID / Product ID of `19a5:0012` (or may appear as "Generic USB device" / "SPR Application Port"). Note its **Bus ID** (e.g. `2-4`).

### Step B: Bind the device (One-time)
Before a device can be shared, it must be bound by the server. Run this in PowerShell (Admin):
```powershell
usbipd bind --busid <BUSID>
```
*(Replace `<BUSID>` with your specific Bus ID, e.g. `2-4`)*

### Step C: Attach the device to WSL2
Attach the device to your active WSL2 instance:
```powershell
usbipd attach --wsl --busid <BUSID>
```
To make development much easier, you can tell `usbipd` to automatically re-attach the device whenever it is power-cycled or replugged (essential when testing the radio!):
```powershell
usbipd attach --wsl --busid <BUSID> --auto-attach
```

---

## 3. Verifying and Configuring inside WSL2

Once attached, go to your **WSL2 terminal**:

### Step A: Verify connection
Run the standard Linux USB utility:
```bash
lsusb
```
You should see a device with ID `19a5:0012` listed in the output:
```text
Bus 001 Device 003: ID 19a5:0012 Harris Corporation SPR 7800S
```

### Step B: Configure Non-Root Permissions (`udev` rules)
By default, the Linux kernel assigns USB devices to `root:root`, meaning normal users cannot open endpoints. To prevent having to run your Python tool with `sudo`, configure a `udev` rule inside WSL2:

1. Create a rules file:
   ```bash
   sudo nano /etc/udev/rules.d/99-spr.rules
   ```
2. Paste the following line:
   ```udev
   SUBSYSTEM=="usb", ATTR{idVendor}=="19a5", ATTR{idProduct}=="0012", MODE="0666"
   ```
3. Save and close (in Nano: `Ctrl+O`, `Enter`, `Ctrl+X`).
4. Reload the udev service:
   ```bash
   sudo service udev restart
   sudo udevadm control --reload
   sudo udevadm trigger
   ```
5. Detach and re-attach the device in Windows PowerShell (or power-cycle the radio) to apply the permissions.

---

## 4. Setting up Python and running the tool in WSL2

Navigate to the project workspace inside WSL2 (e.g., `/mnt/c/Users/peter/Claude SW/SPR programming tool`):

1. **Create a virtual environment:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```
2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
3. **Run the offline test suite:**
   ```bash
   pytest tests/ -v
   ```
4. **Run the live CLI info command (on the attached radio):**
   ```bash
   python -m spr_tool.cli --info
   ```

---

## 5. Troubleshooting & Detaching

- **To detach the device** when done:
  In Windows PowerShell, run:
  ```powershell
  usbipd detach --busid <BUSID>
  ```
- **Permission Denied error:** If `pyusb` raises `[Errno 13] Permission denied` inside WSL, your `udev` rule has not triggered. Double-check that your active WSL user is in the correct group or that the rule `MODE="0666"` is applied. As a quick test, you can run the command as `sudo python -m spr_tool.cli --info`.
- **WSL IP Bind errors:** Make sure your Windows Firewall is not blocking the host port `3240`, which `usbipd` uses to forward the USB packets over the internal WSL virtual network.
