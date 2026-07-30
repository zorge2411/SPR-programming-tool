# Phase 8: Raspberry Pi Zero Deployment - Context

**Gathered:** 2026-07-30
**Status:** Ready for planning

<domain>
## Phase Boundary

Turn the existing `spr_tool` (USB protocol driver, upload pipeline, extended status,
verification — Phases 1-7) into a **standalone field appliance** running on a Raspberry
Pi Zero: a physical touchscreen + button UI that a technician can use to upload firmware
to an SPR 7800S with no laptop involved, plus the deployment tooling (SSH/SCP-based) to
get code onto the Pi and keep it updated.

This phase delivers:
- A new touchscreen/button UI layer that drives the existing `SPRRadio` API (upload,
  verify, extended status, diagnostics) — replacing `questionary`/`rich` CLI interaction
  with on-device touch + physical-button interaction for this deployment target only.
- A repeatable deploy script (SSH/SCP based) to push code to the Pi at `192.168.68.117`
  and install/update it there.
- A systemd service so the touchscreen UI starts automatically on Pi boot.
- A small fixed-location firmware file store on the Pi (a few `.hcpa` files + a config
  pointer to the "active" one), updated via the same SSH/SCP deploy path.

**Out of scope (do not build in this phase):**
- On-device file *browsing* (the touchscreen menu never lists/scrolls multiple `.hcpa`
  files — see Decisions). Switching the active file is done via SSH, not the touchscreen.
- USB-hub-based offline firmware delivery (network-free field updates). Only SSH/SCP
  over the network is a supported delivery path for this phase.
- Any change to the core protocol/driver/CLI (`spr_tool/protocol.py`, `usb_driver.py`,
  existing `cli.py` commands) beyond what's needed to be called from the new UI layer.

</domain>

<decisions>
## Implementation Decisions

### Target Hardware
- **D-01:** Target board is the **original Raspberry Pi Zero / Zero W (v1.3)** —
  single-core ARMv6, ~1GHz, 512MB RAM. **Not** a Pi Zero 2 W, despite the display kit
  being marketed for the 2 W (see D-02) — user confirmed original Zero.
- **D-02:** Display/input hardware is a **1.54" resistive touchscreen HAT** (240×240,
  SPI-based, ST7789-family panel — typical of the "GamePi"/RetroPie game-console kit
  family) that plugs onto the 40-pin GPIO header, **plus physical D-pad + action
  buttons** bundled with the same HAT (confirmed: "both touch + physical buttons").
  Product reference: https://www.aliexpress.com/item/1005009843199951.html (titled for
  Pi Zero 2W, but physically compatible with original Zero via the same 40-pin header;
  our UI load is far lighter than the RetroPie emulation the kit is marketed for).
- **Risk flagged for research:** the kit is marketed/validated primarily against the
  faster Pi Zero 2 W. Running on the original single-core Zero should be fine for a
  simple menu + progress bar, but touch-driver responsiveness and SPI display library
  performance on ARMv6 need to be verified early (hardware-gated checkpoint).

### Operating Model
- **D-03:** **Standalone appliance.** The touchscreen + buttons drive the entire
  workflow in the field — connect radio, pick up the active firmware file, confirm,
  upload, watch progress, see result. No laptop or SSH session needed for normal
  operation. SSH/SCP is used only for deployment and firmware updates (see Deployment).
- **D-04:** On-screen menu scope is **Upload + Info/Diagnostics** — NOT a minimal
  upload-only screen, and NOT a full multi-file browser. Concretely:
  - An "Upload" action that uploads the currently-active firmware file (see D-06/D-07)
  - A way to view radio info (equivalent of `--info` / `--info --detailed`)
  - A way to run USB diagnostics (equivalent of `--diagnose`)
  - No on-device file picker/browser — see D-06.
- **D-05:** Upload confirmation ("this will replace firmware") is gated by a
  **physical button press**, not a touchscreen tap. Rationale (user-stated): a
  resistive touchscreen can register accidental brushes/taps; a dedicated action
  button (e.g. the kit's "A" button) avoids an accidental firmware overwrite in the
  field. The touchscreen can still *display* the confirmation prompt/state; only the
  actual confirm action must come from a physical button.

### Firmware File Management
- **D-06:** No on-device browsing. Firmware files live in a **small fixed folder on
  the Pi** (a handful of `.hcpa` files, not the whole library) with a **config file or
  symlink pointing to the "active" one**. The touchscreen "Upload" action always acts
  on whatever the active pointer currently references.
- **D-07:** Switching which file is "active", or adding new firmware files, is done
  **over SSH** (edit the pointer / scp a new file in) — never from the touchscreen UI.
  This keeps the on-device UI simple and matches D-04's scope.
- **D-08:** **SSH/SCP over the network is the only supported delivery path** for
  firmware files in this phase. No USB-hub/offline fallback — the Pi Zero's single
  USB-OTG port is dedicated to the radio during normal (appliance) operation.

### Deployment & Autostart
- **D-09:** Build a **repeatable deploy script** (not a one-off manual `scp`) — e.g.
  `rsync`/`scp` the repo to the Pi plus a remote `pip install -e .` (or equivalent),
  safe to re-run whenever `spr_tool` or the new touchscreen UI code changes.
- **D-10:** The touchscreen UI **starts automatically on boot via a systemd service**.
  Power-on → UI is ready with no SSH login required, matching the standalone-appliance
  model (D-03). SSH remains available for deployment/debugging but is not part of the
  normal field workflow.
- **D-11:** Target connection details (from `/gsd:add-phase` invocation, treat as
  fixed): **IP `192.168.68.117`**, connection via **SSH/SCP**. Exact SSH auth
  mechanism (key-based assumed) still needs confirming during research/setup — see
  Deferred/open items in ROADMAP.md Phase 8 section.

### Claude's Discretion
- Choice of SPI display + touch driver library (e.g. Pimoroni `st7789`, `luma.lcd`,
  raw `spidev`, or a vendor-supplied demo library for this exact kit) — research-phase
  decision, not a user vision call.
- GPIO library for the physical buttons (`RPi.GPIO` vs `gpiozero`) and exact pin
  mapping — depends on which library the display driver already pulls in.
- Internal structure of the new UI module (e.g. `spr_tool/pi_ui.py` or a separate
  package) and how it wraps/calls into `SPRRadio` — planner's call, should reuse the
  existing driver API (`connect()`, `send_file()`, `verify()`, `read_device_info()`)
  without modifying it.
- Exact systemd unit file contents, deploy script language (bash vs Python), and
  whether `pip install -e .` runs in a venv on the Pi or system-wide.
- Config file format for the "active firmware" pointer (JSON, plain symlink, tiny
  `.env`-style file — whatever's simplest).
- Whether the config-pointer swap requires a UI/service restart — a research/planning
  detail, not a vision decision.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Existing spr_tool architecture (reuse, don't modify)
- `spr_tool/usb_driver.py` — `SPRRadio` class: `connect()`, `send_file()`, `verify()`,
  `read_device_info()` (Phase 5 multi-request extended status), `close()`. The Pi UI
  calls into this unchanged.
- `spr_tool/protocol.py` — frame builders, XML parsing, `VENDOR_ID`/`PRODUCT_ID`
  constants, `STATUS_REQUEST_TYPES`, `aggregate_extended_status()`.
- `spr_tool/usb_diagnostics.py` — `diagnose()` function; the on-screen "diagnostics"
  view (D-04) should reuse this rather than reimplementing USB scanning.
- `spr_tool/validation.py` — `validate_hcpa_file()` / `ValidationResult` — reuse for
  the active firmware file, even though there's no on-device browsing.
- `.planning/phases/01-usb-protocol-implementation/01-CONTEXT.md` — D-01/D-02 there:
  **libusb backend via pyusb**, VID `0x19a5` / PID `0x0012`, claim interfaces 2 & 3,
  EP 0x04 (OUT) / 0x84 (IN). Critical for research: the `libusb` PyPI package
  (`spr_tool/usb_driver.py` lines ~11-25) bundles a **prebuilt native libusb1.0
  library per platform** — needs verification that it ships a build for the Pi
  Zero's architecture (armv6l/armhf on 32-bit Raspberry Pi OS). If not, the deploy
  script/setup docs must install `libusb-1.0-0` via `apt` instead and point pyusb at
  the system library.
- `pyproject.toml` — current dependency set (`pyusb`, `libusb`, `questionary`, `rich`,
  `python-json-logger`). New Pi-only dependencies (display/touch/GPIO libraries)
  should be scoped as an optional extra (e.g. `pi` extra) rather than added to the
  core install, since they're irrelevant on the laptop/CLI deployment target.

### Requirements
- `.planning/REQUIREMENTS.md` §NF4 (Compatibility) — originally scoped "Linux
  (Ubuntu 20.04+, Debian, etc.)"; Raspberry Pi OS is Debian-based, consistent with
  this, but was written before Windows support existed in practice (Phases 1-7 added
  Zadig/WinUSB support) — treat NF4 as historical context, not a hard constraint.

### Roadmap
- `.planning/ROADMAP.md` Phase 8 section — draft goal, target hardware/IP, and the
  original open-questions list (LCD driver, GPIO pinout, USB-OTG contention, headless
  service story, SSH auth) that this discussion resolved or narrowed.

### Hardware reference (user-provided)
- https://www.aliexpress.com/item/1005009843199951.html — the exact display/button
  kit (1.54" resistive touchscreen + D-pad/action buttons, RetroPie game-console
  style, physically compatible with Pi Zero v1.3 via 40-pin header). Use this to
  identify the underlying chipset (display controller + touch controller) during
  research so the correct driver library can be selected.

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `SPRRadio` (usb_driver.py) — full driver API (connect/upload/verify/extended
  status/close) is transport-and-UI-agnostic already; the Pi UI is a new consumer,
  not a fork.
- `validate_hcpa_file()` (validation.py) — reuse for the active firmware file check.
- `diagnose()` (usb_diagnostics.py) — reuse for the on-screen diagnostics view.
- `audit_trail.record_upload_attempt()` (audit_trail.py, Phase 4) — the Pi appliance
  should keep logging upload attempts the same way the CLI does.

### Established Patterns
- Progress reporting via an `on_progress(sent, total)` callback into `send_file()`
  (see `upload_ui.run_upload_with_progress` for the CLI's usage) — the touchscreen
  progress bar should hook the same callback signature, just render it differently.
- Errno-based USB error classification in `usb_driver.py` (`_ep_write`/`_ep_read`,
  disconnection/timeout detection) — the Pi UI's error screens should map onto the
  same RuntimeError/USBError taxonomy `cli.py`'s `_handle_usb_error` already handles,
  rather than inventing new error categories.

### Integration Points
- New Pi UI module is a **sibling to `cli.py`**, not a modification of it — it imports
  from `spr_tool.usb_driver`/`protocol`/`validation`/`audit_trail` directly, the same
  way `cli.py` does, and can be installed as a separate console-script entry point
  (e.g. `spr-tool-pi`) alongside the existing `spr-tool` CLI.
- systemd service (D-10) invokes whatever that new entry point is.

</code_context>

<specifics>
## Specific Ideas

- Physical button family strongly implied by the linked kit: D-pad (up/down/left/right)
  + action buttons (commonly labeled A/B/X/Y or A/B/Start/Select on these RetroPie-style
  HATs). Exact labels/count to be confirmed once research inspects the actual product
  page/manual — the discussion locked *that* physical-button-confirm is required
  (D-05), not which specific button.
- The "small numbered set + config pointer" firmware model (D-06) is deliberately
  simple — think "drop a file in a folder, update one pointer" — not a database or
  versioned catalog.

</specifics>

<deferred>
## Deferred Ideas

- **USB-hub-based offline firmware delivery** (no network required) — explicitly
  deferred (D-08 chose SSH/SCP-only). Could become its own phase if field sites
  without network access turn out to be common.
- **On-device multi-file browsing** — explicitly deferred (D-06/D-07). Could be added
  later as a phase if the "small fixed set + SSH pointer swap" model proves too
  limiting in practice.
- **Multi-radio / multi-Pi fleet management** — not discussed, out of scope; would be
  its own future phase (ties to the pre-existing "Phase 9+: Additional features (TBD)"
  placeholder in ROADMAP.md).

### Reviewed Todos (not folded)
- None — `todo match-phase 8` returned zero matches.

</deferred>

---

*Phase: 08-raspberry-pi-deployment*
*Context gathered: 2026-07-30*
