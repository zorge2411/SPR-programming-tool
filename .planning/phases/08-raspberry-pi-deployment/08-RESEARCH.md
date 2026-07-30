# Phase 8: Raspberry Pi Zero Deployment - Research

**Researched:** 2026-07-30
**Domain:** Embedded Linux appliance deployment (Raspberry Pi Zero v1.3, SPI touchscreen + GPIO buttons, USB device driver reuse, SSH/SCP deploy tooling)
**Confidence:** MEDIUM-HIGH (stack/architecture choices verified against official docs and package source; exact physical kit chipset/pinout is LOW confidence — flagged as a hardware-gated checkpoint)

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

- **D-01:** Target board is the **original Raspberry Pi Zero / Zero W (v1.3)** — single-core ARMv6, ~1GHz, 512MB RAM. **Not** a Pi Zero 2 W.
- **D-02:** Display/input hardware is a **1.54" resistive touchscreen HAT** (240×240, SPI-based, ST7789-family panel, "GamePi"/RetroPie-style kit family), plus physical D-pad + action buttons bundled with the same HAT. Product reference: https://www.aliexpress.com/item/1005009843199951.html (marketed for Pi Zero 2W but physically compatible with original Zero via 40-pin header). Risk flagged: kit is validated primarily against the faster Zero 2 W; touch-driver responsiveness and SPI display library performance on ARMv6 need early hardware verification.
- **D-03:** **Standalone appliance.** Touchscreen + buttons drive the entire field workflow. No laptop/SSH needed for normal operation. SSH/SCP used only for deployment and firmware updates.
- **D-04:** On-screen menu scope is **Upload + Info/Diagnostics** — not minimal upload-only, not a full multi-file browser. Concretely: Upload action (active firmware file), radio info view (`--info`/`--info --detailed` equivalent), USB diagnostics view (`--diagnose` equivalent). No on-device file picker/browser.
- **D-05:** Upload confirmation is gated by a **physical button press**, not a touchscreen tap (accidental-brush risk on resistive touch). Touchscreen can display the confirmation state; only a physical button can trigger the confirm action.
- **D-06:** No on-device browsing. Firmware files live in a **small fixed folder on the Pi** with a **config file or symlink pointing to the "active" one**. Touchscreen "Upload" always acts on whatever the active pointer references.
- **D-07:** Switching active file / adding new files is done **over SSH only** — never from the touchscreen UI.
- **D-08:** **SSH/SCP over the network is the only supported delivery path** for firmware files this phase. No USB-hub/offline fallback — Pi Zero's single USB-OTG port is dedicated to the radio during normal operation.
- **D-09:** Build a **repeatable deploy script** (rsync/scp + remote `pip install -e .` or equivalent), safe to re-run.
- **D-10:** Touchscreen UI **starts automatically on boot via a systemd service**. SSH remains available for deployment/debugging but is not part of normal field workflow.
- **D-11:** Target connection: IP `192.168.68.117`, SSH/SCP. Key-based auth assumed but needs confirming.

### Claude's Discretion

- Choice of SPI display + touch driver library (Pimoroni `st7789`, `luma.lcd`, raw `spidev`, or vendor demo library).
- GPIO library for physical buttons (`RPi.GPIO` vs `gpiozero`) and exact pin mapping — depends on what the display driver already pulls in.
- Internal structure of the new UI module (e.g. `spr_tool/pi_ui.py` or separate package) and how it wraps `SPRRadio` — must reuse existing driver API without modifying it.
- Exact systemd unit file contents, deploy script language (bash vs Python), venv vs system-wide install on the Pi.
- Config file format for the "active firmware" pointer (JSON, symlink, `.env`-style — simplest wins).
- Whether the config-pointer swap requires a UI/service restart.

### Deferred Ideas (OUT OF SCOPE)

- **USB-hub-based offline firmware delivery** (no network required) — deferred, could become its own phase.
- **On-device multi-file browsing** — deferred, could be added later if the fixed-set + SSH-pointer model proves limiting.
- **Multi-radio / multi-Pi fleet management** — out of scope, future phase.

</user_constraints>

<phase_requirements>
## Phase Requirements

No formal `REQ-ID`s are mapped to this phase in REQUIREMENTS.md. Per the phase brief, CONTEXT.md's Decisions D-01 through D-11 are the binding scope. Mapping research support to each:

| ID | Description | Research Support |
|----|-------------|------------------|
| D-01 | Target original Pi Zero v1.3 (armv6l, 512MB) | Confirmed still supported by Raspberry Pi OS Bookworm 32-bit; architecture implications for every dependency documented below (libusb, numpy/PIL wheels, GPIO libs) |
| D-02 | ST7789 1.54" resistive touch + buttons HAT | Display/touch controller chips identified via closest matching product family (Spotpear/Waveshare GamePi15-style kit); exact AliExpress listing's chipset NOT independently confirmable — flagged hardware-gated checkpoint |
| D-03 | Standalone appliance, no laptop needed | Architecture pattern (systemd + boot-to-UI) documented below |
| D-04 | Upload + Info/Diagnostics menu, reuse SPRRadio/diagnose()/validate_hcpa_file() | Don't Hand-Roll section confirms reuse pattern; no new protocol code needed |
| D-05 | Physical-button confirm gate | GPIO library choice (gpiozero) and button-read pattern documented |
| D-06/D-07 | Fixed folder + active-file pointer, SSH-only switching | Architecture pattern (config pointer file) documented; no new research needed beyond confirming this is a code-only decision |
| D-08 | SSH/SCP only, single USB-OTG port dedicated to radio | Confirmed HIGH confidence: SPI/GPIO (40-pin header) and USB-OTG (micro-USB data port) are physically independent controllers on BCM2835 — no contention |
| D-09 | Repeatable deploy script (rsync/scp + pip install -e) | Environment Availability audit found `rsync` NOT installed on the Windows dev machine — this materially affects the discretion call; documented below with recommendation |
| D-10 | systemd autostart | systemd unit pattern, non-root GPIO/SPI group permissions documented |
| D-11 | SSH/SCP to 192.168.68.117, key auth TBD | Verified live: Pi is reachable (74ms ping) and SSH server is listening, but publickey/password auth to `pi@` user was rejected — key-based auth is NOT yet configured. This is a Wave 0 blocker, not just an assumption to confirm. |

</phase_requirements>

## Summary

The technical shape of this phase is well-established: swap the existing `questionary`/`rich` CLI for a small SPI-framebuffer + GPIO-button UI on a Raspberry Pi Zero, calling the same `SPRRadio`/`validate_hcpa_file`/`diagnose` functions the CLI already uses. Two risks dominate the research, both concrete and both verifiable now rather than only in the field:

1. **The existing `libusb` PyPI dependency will not work on the Pi Zero as currently wired.** Direct inspection of the `libusb` package's source (github.com/karpierz/libusb) shows it *does* bundle a working prebuilt `armhf` binary — but its architecture-detection logic (`utlx.platform.linux._arch.get_python_arch()`) classifies `platform.machine() == "armv6l"` (what the Pi Zero reports) as "soft-float" and resolves to an `armle` binary slot that is **empty** (contains only a `.keep` placeholder, no `.so`). This will raise `ImportError: Unsupported platform: Linux, machine: armv6l` at import time — even though Raspberry Pi OS is actually a hard-float (armhf) userspace on the Pi Zero. The fix is not "wait and see" — it is a definite required code change: stop relying on the `libusb` package's bundled binary on Linux, and let `pyusb` auto-discover the **system** `libusb-1.0-0` (installed via `apt`) instead, which is the standard/default pyusb behavior on Linux and requires no explicit backend configuration.

2. **The GPIO library and pin-permission model on Bookworm require exact commands, not just a library name.** `gpiozero` (ships pre-installed on Raspberry Pi OS) is the correct choice over `RPi.GPIO` for a project starting fresh today — `RPi.GPIO` is explicitly not-officially-supported by the Raspberry Pi Foundation and has known breakage on Bookworm's newer kernel GPIO character-device model on some boards. Non-root SPI/GPIO access requires the deploy user to be in the `spi` and `gpio` groups (both exist by default via udev rules in `/etc/udev/rules.d/99-com.rules`). Package installation on Bookworm is also gated by PEP 668 ("externally managed environment") — `pip install -e .` will fail outside a venv unless the deploy script creates one with `--system-site-packages` (needed so the venv can see apt-installed `gpiozero`/`python3-numpy`/`python3-pil`).

The exact touchscreen kit's chipset (display: **ST7789V**, touch: **XPT2046** resistive controller) was identified with MEDIUM confidence via a closely-matching product family (Spotpear/Waveshare "1.54 inch Game LCD" kits, same form factor, same market segment as the linked AliExpress listing) — the AliExpress page itself could not be scraped (JS-rendered, no static content). The exact button GPIO pin numbers for *this specific* kit could not be confirmed; this should be scheduled as an early hardware-gated verification task (read the physical board silkscreen / vendor wiki page once the unit is in hand, or run the vendor's own pin-test script if bundled).

**Primary recommendation:** Use `luma.lcd` (with its `st7789` device driver) or `spidev`+`gpiozero` directly for the display — not Pimoroni's `st7789-python` (depends on `numpy`, which has a documented historical breakage on `armv6l` via piwheels) and not Adafruit CircuitPython/Blinka (heavier stack, more known armv6l pain, no clear advantage here for a simple menu+progress-bar UI). Use `gpiozero` for buttons. Fix the `libusb` backend selection to use the system library on Linux. Target **Raspberry Pi OS Bookworm, Lite (32-bit/armhf)**, which is confirmed to still support the original Pi Zero v1.3.

## Standard Stack

### Core

| Library | Version (verified 2026-07-30) | Purpose | Why Standard |
|---------|---------|---------|--------------|
| `gpiozero` | 2.0.1.post3 (PyPI, released 2026-07-27) | Read D-pad/action buttons | Ships pre-installed on Raspberry Pi OS; Foundation's officially recommended GPIO library; auto-selects a working pin factory (lgpio/rpigpio/native) per board |
| `luma.lcd` | 2.13.0 (PyPI, released 2026-02-01) | Drive the ST7789 240x240 SPI display | Explicitly tested by upstream on Pi Zero/Zero W (original, armv6) per official docs; Pillow-based drawing canvas suits a simple menu+progress-bar UI; lighter dependency footprint than CircuitPython/Blinka |
| `spidev` | (pulled in by luma.lcd/pimoroni st7789 as a dependency) | Low-level SPI bus access | Standard Raspberry Pi Python SPI binding, apt-installable (`python3-spidev`) |
| `pyusb` | 1.3.1 (already in pyproject.toml, `>=1.3`) | USB device access (existing `usb_driver.py`) | Already the project's standard — reused unchanged on the Pi target |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `Pillow` (PIL) | apt `python3-pil` recommended over pip | Draw menu text/progress bar to an in-memory image before pushing to SPI | Needed by `luma.lcd`; installing via apt avoids any piwheels/armv6l wheel-build risk |
| `python3-numpy` (apt, only if a chosen library needs it) | apt package, not pip | Only required if the eventual display library depends on it | Prefer apt over pip on armv6l — historical piwheels breakage on this exact package/arch combo (see Pitfalls) |
| `libusb-1.0-0` (apt) | Debian/Raspberry Pi OS package (armhf) | System libusb runtime that pyusb should bind to on the Pi | Replaces the broken `libusb` PyPI wheel path on this architecture (see Pitfall 1) |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| `luma.lcd` | Pimoroni `st7789-python` | Nearly identical SPI/GPIO dependency footprint (`RPi.GPIO`, `spidev`, `numpy`, `Pillow`); the `numpy` dependency is the specific piece with a known-but-old armv6l/piwheels breakage report — avoidable by installing numpy via apt instead of pip either way. Not disqualifying, but `luma.lcd`'s track record of official Pi Zero (original) testing tips the choice. |
| `luma.lcd` | Adafruit CircuitPython (Blinka) + `displayio`/RGB display libs | Heavier stack (`Adafruit-Blinka`, `Adafruit-PlatformDetect`, etc.), documented compatibility friction on armv6l (missing `libgpiod.so.2` reports, Bookworm-era issues), and CircuitPython's advantage (hardware abstraction across many boards) is irrelevant for a single fixed target board. Not recommended here. |
| `gpiozero` | `RPi.GPIO` directly | Not officially supported by the Raspberry Pi Foundation; documented breakage on Bookworm's kernel 6.6 GPIO model on some boards; `gpiozero` wraps a working backend automatically and is the documented forward path |
| `gpiozero`'s auto pin factory | `rpi-lgpio` (drop-in `RPi.GPIO`-API shim over lgpio) | Only relevant if some third-party demo code for the exact kit is hardcoded to the `RPi.GPIO` import name; not needed if writing new code against `gpiozero` directly |
| Custom `libusb` backend wiring (current code) | Let pyusb auto-discover system `libusb-1.0-0` on Linux (no explicit `find_library` override) | The current Windows-motivated code path (`libusb.dll._name`) is actively wrong for Linux/armv6l — see Pitfall 1. Must branch by platform or drop the override on Linux. |

**Installation (on the Pi, inside a venv with `--system-site-packages`):**
```bash
sudo apt update
sudo apt install -y python3-venv python3-pip python3-spidev python3-numpy python3-pil \
                     python3-gpiozero libusb-1.0-0 libusb-1.0-0-dev

python3 -m venv --system-site-packages ~/spr-tool-venv
source ~/spr-tool-venv/bin/activate
pip install -e /path/to/deployed/spr_tool[pi]
```

**Version verification:** Versions above were confirmed live against the PyPI JSON API on 2026-07-30 (`https://pypi.org/pypi/<pkg>/json`). `RPi.GPIO` (0.7.1, last released 2022-02-06) and `rpi-lgpio` (0.6, last released 2024-05-11) are both comparatively stale, consistent with the finding that `gpiozero` is the actively-maintained path (2.0.1.post3 released 2026-07-27, four days before this research).

## Architecture Patterns

### Recommended Project Structure
```
spr_tool/
├── usb_driver.py        # UNCHANGED — SPRRadio class, reused as-is
├── protocol.py           # UNCHANGED
├── usb_diagnostics.py     # UNCHANGED — diagnose() reused for on-screen diagnostics
├── validation.py          # UNCHANGED — validate_hcpa_file() reused
├── audit_trail.py         # UNCHANGED — same audit logging on the Pi
├── cli.py                 # UNCHANGED — laptop/CLI entry point untouched
├── pi_ui.py                # NEW — sibling to cli.py; console-script entry point `spr-tool-pi`
├── pi_display.py            # NEW (optional split) — luma.lcd device setup, menu rendering
├── pi_buttons.py             # NEW (optional split) — gpiozero Button wiring, confirm-gate logic
└── pi_firmware_pointer.py     # NEW — reads the "active firmware" config/symlink

deploy/
├── deploy.sh                # NEW — repeatable rsync-or-scp + remote pip install -e .
└── spr-tool-pi.service       # NEW — systemd unit, installed to /etc/systemd/system/
```

### Pattern 1: Cross-platform libusb backend selection
**What:** Only construct the Windows-specific bundled-`libusb`-wheel backend on Windows; let pyusb use its default Linux discovery (system `libusb-1.0-0` via apt) everywhere else.
**When to use:** `usb_driver.py` module import time — this is the fix for Pitfall 1 below.
**Example:**
```python
# Source: pattern derived from pyusb tutorial (github.com/pyusb/pyusb/blob/master/docs/tutorial.rst)
# and confirmed via karpierz/libusb source inspection (armv6l resolves to an empty
# "armle" binary slot — see Pitfall 1).
import platform
import usb.backend.libusb1

if platform.system() == "Windows":
    import libusb
    _LIBUSB1_BACKEND = usb.backend.libusb1.get_backend(
        find_library=lambda _candidate: libusb.dll._name
    )
else:
    # Linux (including Raspberry Pi OS armhf): let pyusb's default
    # ctypes.util.find_library("usb-1.0") locate the apt-installed
    # libusb-1.0-0 system library. No explicit find_library needed.
    _LIBUSB1_BACKEND = usb.backend.libusb1.get_backend()
```

### Pattern 2: Physical-button-gated confirmation (D-05)
**What:** Touchscreen renders the confirmation prompt; only a `gpiozero.Button.when_pressed` callback (or blocking `button.wait_for_press()`) actually triggers the upload.
**When to use:** Upload flow, after file/radio validation, before calling `radio.send_file(...)`.
**Example:**
```python
# Source: gpiozero official API docs (gpiozero.readthedocs.io/en/stable/api_input.html)
from gpiozero import Button

# Exact BCM pin TBD — hardware-gated checkpoint (see Open Questions).
confirm_button = Button(PIN_TBD, bounce_time=0.05)

def wait_for_confirm(render_prompt_fn, timeout=None):
    render_prompt_fn("Upload will replace firmware. Press A to confirm.")
    return confirm_button.wait_for_press(timeout=timeout)
```

### Pattern 3: systemd unit for a headless SPI/GPIO Python service
**What:** Non-root user in `spi`+`gpio` groups, started after the system is otherwise up, auto-restart on crash.
**When to use:** D-10's autostart requirement.
**Example:**
```ini
# Source: pattern derived from common Raspberry Pi Foundation systemd guidance +
# gpio/spi udev group requirements (forums.raspberrypi.com, roboticsbackend.com)
[Unit]
Description=SPR Tool Pi Appliance UI
After=multi-user.target

[Service]
Type=simple
User=pi
Group=pi
SupplementaryGroups=spi gpio
ExecStart=/home/pi/spr-tool-venv/bin/spr-tool-pi
Restart=on-failure
RestartSec=2

[Install]
WantedBy=multi-user.target
```
Note: `pi` user must additionally be added to `spi`/`gpio` groups via `sudo usermod -aG spi,gpio pi` (idempotent, safe to include in the deploy script) — group membership changes require a fresh login/session, which a systemd-started service picks up naturally on next boot/restart, but is worth remembering if testing interactively over SSH first.

### Pattern 4: Active-firmware-pointer config (D-06/D-07)
**What:** A tiny plain-text or symlink pointer, swapped only via SSH.
**When to use:** Firmware file resolution at Upload-action time.
**Example (symlink approach — simplest, atomic on POSIX):**
```bash
# One-time layout on the Pi:
mkdir -p ~/spr-firmware
# Deploy/swap a new active file over SCP, then atomically repoint:
ln -sfn ~/spr-firmware/new_version.hcpa ~/spr-firmware/active.hcpa
```
```python
# pi_firmware_pointer.py
from pathlib import Path
ACTIVE_POINTER = Path.home() / "spr-firmware" / "active.hcpa"

def get_active_firmware_path() -> Path:
    if not ACTIVE_POINTER.exists():
        raise FileNotFoundError(f"No active firmware pointer at {ACTIVE_POINTER}")
    return ACTIVE_POINTER.resolve()
```
A symlink avoids needing any config-file parsing code at all — `ln -sfn` is atomic, and `validate_hcpa_file()` (existing, reused) can run against `.resolve()`'d path unchanged. If the planner prefers an explicit tiny text/JSON pointer file instead (e.g. to store metadata like "uploaded by / date"), that's equally valid — this is Claude's Discretion per CONTEXT.md, not a hard requirement.

### Anti-Patterns to Avoid
- **Do not use `RPi.GPIO` directly for new code.** Not officially supported by the Foundation; documented Bookworm-kernel breakage reports on multiple boards. Use `gpiozero`.
- **Do not `pip install -e .` outside a venv on Bookworm.** PEP 668 will block it (`externally-managed-environment` error) unless `--break-system-packages` is used, which is explicitly discouraged upstream. Use `python3 -m venv --system-site-packages`.
- **Do not assume the `libusb` PyPI package "just works" cross-platform.** It does not, specifically on `armv6l` — see Pitfall 1. This is not a hypothetical risk; it is a certain `ImportError` traced to source.
- **Do not build a database or versioned catalog for the firmware pointer.** D-06/D-07 explicitly want the simplest possible pointer-swap model; a symlink or single-line text file is sufficient.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| USB protocol / upload / verify / device info | A new Pi-specific USB driver | `spr_tool.usb_driver.SPRRadio` (unchanged) | Transport-and-UI-agnostic already; the Pi UI is a new consumer, not a fork (per CONTEXT.md canonical_refs) |
| USB diagnostics | Custom `lsusb`/manual scanning code for the diagnostics screen | `spr_tool.usb_diagnostics.diagnose()` (unchanged) | Already implements the exact scanning/error-classification the CLI's `--diagnose` uses |
| File validation | New `.hcpa` header/size checks for the Pi | `spr_tool.validation.validate_hcpa_file()` (unchanged) | Same validation logic must apply regardless of transport target |
| GPIO pin factory selection | Manual `/sys/class/gpio` or raw `/dev/gpiochip*` handling | `gpiozero` | Handles pin factory fallback (lgpio/rpigpio/native) across kernel versions automatically |
| SPI display low-level protocol (ST7789 init sequence, DC/RST toggling, frame push) | A raw `spidev` byte-banging driver from scratch | `luma.lcd`'s `st7789` device class | Handles the full init/rotate/frame-push sequence and gives a Pillow-compatible canvas; writing this from scratch is a well-known "looks easy, many footguns" driver problem (timing, rotation, color order/BGR-vs-RGB, partial-refresh windows) |
| SSH deploy retry/rsync diffing | A custom Python file-sync/diff implementation | `rsync` (if available) or `scp` + `tar` | Well-trodden, idempotent, well-tested tools; do not reinvent incremental file sync |

**Key insight:** Every "hard" piece of this phase (USB protocol, file validation, diagnostics, low-level SPI panel driving) already has either an existing project module or an actively-maintained upstream library. The genuinely new code is thin: menu state machine, button-to-action wiring, and the firmware-pointer file — everything else is composition, not invention.

## Common Pitfalls

### Pitfall 1: `libusb` PyPI package silently fails to load on the Pi Zero's architecture
**What goes wrong:** `import libusb` (or accessing `libusb.dll`) raises `ImportError: Unsupported platform: Linux, machine: armv6l` at runtime on the Pi Zero.
**Why it happens:** Traced directly in the package source (`github.com/karpierz/libusb`, dependency `py-utlx`'s `utlx/platform/linux/_arch.py::get_python_arch()`): `platform.machine() == "armv6l"` is bucketed into `ARM_32_SOFT` and resolved to an `arm` + `"le"` = `"armle"` binary directory. That directory (`src/libusb/_platform/linux/armle/`) contains only a `.keep` placeholder — **no actual `.so` file** — confirmed by directly listing the GitHub tree. The package *does* ship a working `armhf` binary (`src/libusb/_platform/linux/armhf/libusb-1.0.so`, 132KB) — but the arch-detection logic never selects it for `armv6l`, because it doesn't account for Raspberry Pi OS's custom hard-float-on-ARMv6 userspace (the Raspberry Pi Foundation targets `armhf` even on the original ARMv6 Pi/Pi Zero, unlike mainline Debian which requires ARMv7+ for `armhf`).
**How to avoid:** Do not rely on the `libusb` PyPI package's bundled binary on Linux at all. Install `libusb-1.0-0` via `apt`, and let pyusb's default backend discovery (`usb.backend.libusb1.get_backend()` with no `find_library` override) find it via `ctypes.util.find_library("usb-1.0")` — this is pyusb's documented standard behavior on Linux. See Architecture Pattern 1 above for the exact code change.
**Warning signs:** `ImportError` mentioning "Unsupported platform" at the top of `spr_tool/usb_driver.py`'s import chain the moment the Pi UI entry point runs; would otherwise look like a mysterious total failure to start.
**Confidence:** HIGH — verified by direct inspection of the package's GitHub source tree (both the arch-detection logic and the actual (empty vs populated) binary directories), not by inference from search results alone.

### Pitfall 2: `pip install -e .` fails outside a venv on Bookworm
**What goes wrong:** `pip install` on the Pi's system Python raises `error: externally-managed-environment`.
**Why it happens:** Raspberry Pi OS Bookworm enforces PEP 668 to prevent pip from clobbering apt-managed system packages.
**How to avoid:** Deploy script creates (idempotently, `venv` creation is a no-op if the dir already exists and isn't force-recreated) a venv with `--system-site-packages` so it can still see apt-installed `gpiozero`/`python3-numpy`/`python3-pil`, then `pip install -e .[pi]` inside that venv. The systemd unit's `ExecStart` points at the venv's `bin/spr-tool-pi`, not the system Python.
**Warning signs:** Deploy script failing partway through on a fresh Pi image with an unfamiliar pip error; would look like a packaging bug rather than an OS policy.

### Pitfall 3: `numpy`/piwheels historical breakage on `armv6l`
**What goes wrong:** `import numpy` raising `ModuleNotFoundError: No module named 'numpy.core._multiarray_umath'` after a `pip install numpy` on Pi Zero W (armv6l).
**Why it happens:** A documented (piwheels/packages#201) mismatch between piwheels' armv6l-tagged wheels (which are actually built once and relabeled for all ARM Pi variants per piwheels' own FAQ) and what NumPy's compiled extension actually needs at runtime on the original ARMv6 core. This report is from the Buster/NumPy 1.20 era — current NumPy/piwheels builds may have resolved it, but it was not possible to confirm a fix has landed given available sources.
**How to avoid:** If the chosen display stack needs `numpy` at all, install it via `apt install python3-numpy` (Debian-built, known-good) rather than `pip install numpy`, and create the venv with `--system-site-packages` so it's visible. This sidesteps the risk entirely regardless of whether the original bug still reproduces.
**Warning signs:** Import errors specifically mentioning `multiarray_umath` after a fresh `pip install` on the Pi (not on a dev machine, where wheels differ).
**Confidence:** MEDIUM — the specific bug report is several years old; flagging as a known historical risk with a cheap, no-downside mitigation (prefer apt) rather than a certain current-day blocker.

### Pitfall 4: GPIO/SPI permission denied when the systemd service starts as a non-root user
**What goes wrong:** Service fails at startup with `PermissionError` on `/dev/spidev0.0` or `/dev/gpiochip0`, even though the same commands work fine when run manually over SSH as the `pi` user.
**Why it happens:** The `pi` user must be a member of the `spi` and `gpio` Linux groups (both provisioned by default udev rules in `/etc/udev/rules.d/99-com.rules` on Raspberry Pi OS) — but group membership changes only take effect on a **new login session**. A systemd unit inherits the user's *current* group membership at the time systemd resolves the user, which is normally fine on boot but can bite during interactive testing right after running `usermod -aG`.
**How to avoid:** Include `sudo usermod -aG spi,gpio pi` in the deploy script (idempotent), and prefer testing the service via `sudo systemctl restart spr-tool-pi` (fresh process, re-reads group membership) rather than running the entry point directly in an SSH shell that predates the group change.
**Warning signs:** Works when run manually right after `usermod`, fails when run via `systemctl start` (or vice versa, depending on session order) — a classic "works on my terminal" trap.

### Pitfall 5: SSH key-based auth is not yet configured on the target Pi (confirmed live, not hypothetical)
**What goes wrong:** D-09's "repeatable rsync/scp deploy script" assumes non-interactive SSH access; that access does not currently exist.
**Why it happens:** Verified directly during this research session: `192.168.68.117` responds to ping (74ms RTT) and has an SSH server listening (ED25519 host key offered), but a batch-mode SSH attempt to `pi@192.168.68.117` was rejected with `Permission denied (publickey,password)` — meaning no local public key is currently authorized on the Pi (or the `pi` username/image doesn't match what's expected).
**How to avoid:** Treat "establish SSH key auth to the Pi" as an explicit Wave 0 setup task, not an assumption baked into the deploy script. Likely needs either (a) an initial password-authenticated `ssh-copy-id` pass (if password auth is enabled and the password is known), or (b) if the Pi needs re-imaging, using Raspberry Pi Imager's advanced-settings "Set authorized_keys" field to preconfigure key auth at flash time (this is now the only supported headless-SSH-setup path on Bookworm — the old `/boot/ssh` file-drop method is deprecated and unreliable).
**Warning signs:** Deploy script silently hangs waiting for a password prompt in a non-interactive context (e.g., inside a script or CI-like invocation) instead of failing fast.

### Pitfall 6: Some GamePi-style kits ship with kernel-module (not GPIO-library) button drivers
**What goes wrong:** Vendor demo code for visually similar kits (e.g. Waveshare's GamePi15) uses `mk_arcade_joystick_rpi`, a kernel module that maps GPIO buttons to a Linux joystick device (`/dev/input/js0`), rather than direct `gpiozero`/`RPi.GPIO` polling.
**Why it happens:** These kits are marketed primarily for RetroPie/emulator use, where mapping buttons to a joystick device is convenient for existing emulator input handling; that convenience is irrelevant (and adds an unnecessary kernel-module dependency) for this project's simple menu-driven UI.
**How to avoid:** Confirm during the hardware-gated checkpoint whether the exact purchased kit's demo/driver package documents GPIO pin numbers directly (preferred — usable with `gpiozero.Button` immediately) or only ships an `mk_arcade_joystick_rpi` config (still usable — the pin list in that config doubles as the GPIO pin reference even if the actual code doesn't use the kernel module).
**Warning signs:** Vendor "Quick Start" instructions mention `evtest` or `/dev/input/js0` rather than a plain Python GPIO script.

## Code Examples

Verified patterns from official/upstream sources:

### luma.lcd ST7789 device setup
```python
# Source: luma.lcd official docs (luma-lcd.readthedocs.io) — confirmed via WebSearch,
# cross-referenced against the library's documented device/interface API shape.
from luma.core.interface.serial import spi
from luma.lcd.device import st7789

serial = spi(port=0, device=0, gpio_DC=23, gpio_RST=24)  # DC/RST pins TBD for exact kit
device = st7789(serial, width=240, height=240, rotate=0)
```
Note: `gpio_DC`/`gpio_RST` pin numbers shown are illustrative from the doc example, not confirmed for the specific purchased HAT — part of the hardware-gated checkpoint.

### pyusb backend selection (Linux system libusb, no explicit find_library)
```python
# Source: pyusb official tutorial (github.com/pyusb/pyusb/blob/master/docs/tutorial.rst)
import usb.core
import usb.backend.libusb1

backend = usb.backend.libusb1.get_backend()  # auto-discovers system libusb-1.0-0 via apt
dev = usb.core.find(idVendor=0x19a5, idProduct=0x0012, backend=backend)
```

### gpiozero button with debounce
```python
# Source: gpiozero official API docs (gpiozero.readthedocs.io/en/stable/api_input.html)
from gpiozero import Button

btn = Button(17, bounce_time=0.05)  # BCM pin illustrative, not confirmed for this kit
btn.wait_for_press()
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|---------------|--------|
| `RPi.GPIO` as the default Python GPIO library | `gpiozero` (Foundation-recommended, auto pin-factory) | Ongoing since ~2016, accelerated by Bookworm/kernel 6.6 GPIO model changes (2023-2025) | New code should target `gpiozero` from the start rather than `RPi.GPIO` |
| Editing `/boot/ssh` or `wpa_supplicant.conf` for headless SSH/Wi-Fi setup | Raspberry Pi Imager's "Advanced Options" (SSH key, hostname, Wi-Fi) baked into the image at flash time | Deprecated on Bookworm; imager-based config is now the only reliably-documented path | Relevant if the Pi ever needs re-imaging as part of establishing key auth (Pitfall 5) |
| System-wide `pip install` on Raspberry Pi OS | PEP 668 "externally managed" — venvs required (`--system-site-packages` for hardware-library access) | Bookworm release, mid-2023 onward | Deploy script must create/use a venv, not `pip install -e .` directly on system Python |

**Deprecated/outdated:**
- `RPi.GPIO`: not deprecated in the sense of "removed," but no longer the Foundation's recommended path and has open breakage reports on current kernels; avoid for new code.
- Manual `/boot/ssh` file-drop for headless SSH enablement: unreliable/deprecated on Bookworm.

## Open Questions

1. **Exact display controller / touch controller chip and button GPIO pinout for the specific AliExpress-linked kit**
   - What we know: The AliExpress product page could not be scraped (returns only site-navigation boilerplate to WebFetch — likely JS-rendered product content). A closely-matching product family (Spotpear/Waveshare "1.54 inch Game LCD"/GamePi15-style kits, same 240x240 SPI touchscreen + D-pad/buttons form factor, same market segment) uses an **ST7789V** display controller and **XPT2046** resistive touch controller, with a vendor-provided `key.py`/`key_test_gpiozero.py` driver file for buttons — but exact BCM pin numbers for buttons were not resolved from available sources.
   - What's unclear: Whether the purchased kit is literally the same PCB/OEM design (very likely, given how commoditized these RetroPie-style HATs are, but not certain), and its exact button pin assignments.
   - Recommendation: Schedule an early hardware-gated checkpoint task — once the physical unit is in hand, either (a) read the vendor's own wiki/wiring page or bundled demo code for the specific SKU, or (b) probe pins directly with a continuity check against the schematic silkscreen, or (c) run `gpiozero`'s `pinout` CLI tool combined with a simple "press each button, print BCM pin" test script to reverse-engineer the mapping if no documentation is found. Do not guess pin numbers in the plan itself — treat them as a placeholder constant to be filled in during this checkpoint.

2. **Whether the vendor's demo/driver package (if bundled on an SD card or downloadable) already contains working ST7789+XPT2046+button code for this exact kit**
   - What we know: Similar vendor kits (Spotpear) ship both a display driver and a `key_test_gpiozero.py` example.
   - What's unclear: Whether the exact purchased kit includes similar bundled software, and whether it's licensed/structured in a way that's reusable (vs. just a reference for pin numbers).
   - Recommendation: Check the physical kit's included media/download link during the hardware checkpoint; even if the code isn't reused directly, it's a fast way to confirm pin numbers and confirm touch works on the original Zero (not just the 2W).

3. **Does the specific kit's resistive touch actually work usefully on a single-core ARMv6 Pi Zero, or is it laggy enough to not matter given D-05 already routes the critical action (confirm) through a physical button anyway?**
   - What we know: CONTEXT.md already treats touch responsiveness on ARMv6 as an open risk and mitigates the *critical* interaction (upload confirm) by requiring a physical button regardless.
   - What's unclear: Whether touch will be responsive enough for lower-stakes interactions (menu navigation) or whether the plan should treat the touchscreen as effectively **display-only** with all navigation done via D-pad buttons, simplifying the UI code and removing the XPT2046 touch driver as a hard dependency.
   - Recommendation: Treat "touch may not be used for navigation" as an acceptable fallback the planner should explicitly allow — i.e., design the menu so it's fully operable via D-pad + buttons alone, with touch as a nice-to-have. This reduces dependency risk (one less driver library needed) without violating any locked decision.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| `ssh` (dev machine) | D-09 deploy script, D-11 | ✓ | OpenSSH_9.7p1 (Git Bash bundled) | — |
| `scp` (dev machine) | D-09 deploy script | ✓ | bundled with the above OpenSSH | — |
| `rsync` (dev machine) | D-09 "rsync/scp" deploy script | ✗ | — | Use `scp` + `tar` instead (both available), or install rsync separately (e.g. via WSL, MSYS2/cwRsync, or Chocolatey) if incremental sync is worth the extra setup |
| Network reachability to `192.168.68.117` | D-11 | ✓ | Live-pinged during this research session, 74ms RTT | — |
| SSH key-based auth to `pi@192.168.68.117` | D-09, D-11 | ✗ | — | No fallback — must be established as a Wave 0 task (see Pitfall 5). Password auth may work as an interim bridge if the Pi's password is known, but that's an assumption, not verified here. |
| Python (dev machine, for any local tooling/tests) | N/A (dev-side only) | ✓ | 3.14.0 (Windows) | — |

**Missing dependencies with no fallback:**
- SSH key-based auth to the target Pi — must be actively established (via `ssh-copy-id` over password auth, or via re-flashing with Raspberry Pi Imager's preconfigured key) before the deploy script can be "safe to re-run" non-interactively per D-09.

**Missing dependencies with fallback:**
- `rsync` on the Windows dev machine — not installed; `scp`+`tar` (both confirmed available) is a workable substitute for the deploy script's file-transfer step, avoiding a new local tool install. If the planner still prefers rsync's incremental-diff behavior, note it requires an extra install step on this specific Windows dev environment (not just "assume it's there").

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 8.x (per `requirements.txt`: `pytest>=8.0`; `pyproject.toml` dev extra: `pytest>=7.0`) |
| Config file | `pyproject.toml` `[tool.pytest.ini_options]` — `testpaths = ["tests"]` |
| Quick run command | `python -m pytest tests/ -k "pi_ui or pi_buttons or pi_firmware" -x` (once new test files exist) |
| Full suite command | `python -m pytest` (125 tests currently pass; run from repo root) |

### Phase Requirements → Test Map
No formal REQ-IDs exist for this phase; using CONTEXT.md's D-IDs as the requirement axis. Most of this phase is **hardware-dependent and cannot be meaningfully unit-tested without a physical Pi + display + buttons** — the plan should treat display/touch/GPIO verification as manual/hardware-gated checkpoints, while keeping the *logic* around them (menu state machine, active-file resolution, button-confirm gating, backend platform-selection) unit-testable with mocks, following the existing `mock_radio` fixture pattern in `tests/conftest.py`.

| D-ID | Behavior | Test Type | Automated Command | File Exists? |
|------|----------|-----------|-------------------|-------------|
| D-01/Pitfall-1 | pyusb backend selects system libusb on Linux, bundled wheel path on Windows | unit (mock `platform.system()`) | `pytest tests/test_usb_driver.py::test_backend_selection_linux -x` | ❌ Wave 0 — new test needed once Pattern 1 is implemented |
| D-05 | Upload action only proceeds after physical-button confirm, never on touch alone | unit (mock `gpiozero.Button`) | `pytest tests/test_pi_ui.py::test_upload_requires_button_confirm -x` | ❌ Wave 0 |
| D-06/D-07 | Upload action reads whatever `active.hcpa` currently points to; pointer swap is SSH-only (no code path from the UI writes it) | unit | `pytest tests/test_pi_firmware_pointer.py -x` | ❌ Wave 0 |
| D-04 | Info/Diagnostics screens call existing `read_device_info()`/`diagnose()` unmodified | unit (reuse existing `mock_radio` fixture) | `pytest tests/test_pi_ui.py::test_info_screen_calls_read_device_info -x` | ❌ Wave 0 |
| D-02 (display/touch chip, button pinout) | Correct SPI/GPIO wiring, touch responsiveness on ARMv6 | manual-only, hardware-gated | — (physical verification once unit is in hand) | N/A |
| D-10 (systemd autostart) | Service starts on boot, restarts on crash, runs as non-root with spi/gpio group access | manual-only, hardware-gated (`systemctl status`, reboot test) | — | N/A |
| D-09 (deploy script idempotency) | Re-running deploy script twice in a row succeeds both times | manual/integration, hardware-gated | — (run against the real Pi once SSH auth is established) | N/A |

### Sampling Rate
- **Per task commit:** `python -m pytest tests/ -k "pi_"` (fast subset covering new Pi-side logic modules)
- **Per wave merge:** `python -m pytest` (full 125+ existing tests, ensures no regression to CLI/driver code)
- **Phase gate:** Full suite green, plus the manual hardware-gated checkpoints (display bring-up, button pinout confirmation, systemd boot test, live deploy-script dry run against `192.168.68.117`) explicitly signed off before `/gsd:verify-work`.

### Wave 0 Gaps
- [ ] `tests/test_pi_ui.py` — covers D-04, D-05 (menu/confirm-gate logic, mocked SPRRadio via existing `mock_radio` fixture pattern)
- [ ] `tests/test_pi_firmware_pointer.py` — covers D-06/D-07 (active-file resolution logic)
- [ ] `tests/test_usb_driver.py::test_backend_selection_linux` (or similar) — covers the Pitfall 1 fix (platform-conditional backend selection); can run on any dev machine, doesn't need real hardware since it only tests the branch logic
- [ ] SSH key-based auth to the Pi — not a test file, but a literal environment prerequisite blocking any hardware-gated verification step (see Pitfall 5); should be an explicit Wave 0 task, not assumed

## Sources

### Primary (HIGH confidence)
- `github.com/karpierz/libusb` — source tree inspection (`src/libusb/_platform/linux/{armhf,armle}/`) confirming `armhf` has a bundled `.so` while `armle` is empty
- `github.com/karpierz/py-utlx` — source tree inspection (`src/utlx/platform/linux/_arch.py`) confirming `armv6l` is classified as `ARM_32_SOFT` → `"armle"`, never checking `has_fpu()` for that machine string
- `pypi.org/pypi/<package>/json` API — live version/date lookups for `gpiozero`, `luma.lcd`, `pyusb`, `libusb`, `rpi-lgpio`, `RPi.GPIO`, `st7789` (checked 2026-07-30)
- Live network probe from the dev machine: `ping 192.168.68.117` (74ms RTT, reachable) and `ssh -o BatchMode=yes pi@192.168.68.117` (SSH server present, ED25519 host key, publickey/password auth both currently rejected)
- Local tool audit on the dev machine (`command -v ssh/scp/rsync`) — `ssh`/`scp` present, `rsync` absent

### Secondary (MEDIUM confidence, WebSearch/WebFetch verified against official docs)
- `luma-lcd.readthedocs.io` — official docs confirming Pi Zero/Zero W (original) testing and SPI/`st7789` device API shape
- `pyusb/pyusb` official tutorial (github.com) — confirms default Linux backend auto-discovery via `ctypes.util.find_library`
- `gpiozero.readthedocs.io` — official API docs for `Button`
- `spotpear.com/wiki/...ST7789...` — closest-matching product family's controller chips (ST7789V + XPT2046) and driver file naming (`key.py`, `key_test_gpiozero.py`)
- `raspberry.tips` GPIO guide (2026) — gpiozero-vs-RPi.GPIO-vs-lgpio current guidance, group-permission fix
- `pimoroni.github.io/venv-python` — exact PEP 668 workaround commands (`--system-site-packages`)
- Raspberry Pi Forums threads on RPi.GPIO/Bookworm breakage and gpiozero pin-factory fallback — multiple independent threads corroborating the same finding

### Tertiary (LOW confidence, single-source or unresolved)
- Exact AliExpress-listed kit's chipset/pinout — could not scrape the listing directly; relying on a matching product family, not the exact SKU (flagged explicitly as a hardware-gated checkpoint, not stated as fact)
- `numpy`/piwheels `armv6l` `multiarray_umath` breakage report — historical (Buster-era), unconfirmed whether it still reproduces on current NumPy/piwheels builds; mitigation (prefer apt) is low-cost regardless

## Metadata

**Confidence breakdown:**
- Standard stack (gpiozero, luma.lcd, pyusb): HIGH — versions verified live via PyPI API, library choices cross-checked against multiple independent sources and official docs
- libusb/pyusb backend fix: HIGH — root-caused via direct source inspection, not inference
- Architecture (systemd, venv/PEP668, symlink pointer): HIGH — standard, well-documented Raspberry Pi OS Bookworm patterns
- Exact display/touch chipset and button pinout for the purchased kit: LOW — product-family match, not exact-SKU confirmation; explicitly flagged for a hardware-gated checkpoint
- SSH key auth status: HIGH — verified live against the actual target IP during this research session, not assumed

**Research date:** 2026-07-30
**Valid until:** ~30 days for architecture/library choices (stable ecosystem); the SSH-auth-status and network-reachability findings are only valid as of the moment they were probed — worth re-verifying at execution time since the Pi's state could change.
