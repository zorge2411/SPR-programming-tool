---
phase: 08-raspberry-pi-deployment
plan: 07
type: execute
status: complete
autonomous: false
completed: 2026-07-31
requirements: [D-01, D-02, D-08, D-09, D-10, D-11]
key-files:
  created:
    - deploy/deploy.sh
    - deploy/spr-tool-pi.service
  modified:
    - spr_tool/pi_config.py
one_liner: "Built and live-ran the repeatable Pi Zero deploy tooling (deploy.sh + systemd unit), established SSH key auth, and completed hardware bring-up steps 1-3 (confirmed pins, live deploy to active/running, display + D-pad UI verified); radio-USB, upload-gate and reboot checks (steps 4-6) are deferred to 08-07-HUMAN-UAT.md."
---

# 08-07 SUMMARY — Deploy tooling + hardware bring-up

Recorded retroactively on 2026-07-31. This plan was paused since 2026-07-30 waiting
for the real GPIO pin numbers that Phase 9 produced. Its automatable work and the
first three hardware bring-up steps were completed and verified this session; the
remaining three hardware steps are honestly recorded as deferred (see Deferred
section) rather than claimed.

## Task 1 — deploy.sh + systemd unit ✓

- **[deploy/deploy.sh](deploy/deploy.sh)** exists, executable, uses `scp`+`tar` (no
  rsync), installs apt prerequisites, creates a `--system-site-packages` venv,
  installs `spr_tool[pi]` editable, and installs/enables/restarts the service. Ends
  with `systemctl status`.
- **[deploy/spr-tool-pi.service](deploy/spr-tool-pi.service)** exists with
  `ExecStart=/home/peter/spr-tool-venv/bin/spr-tool-pi`, `SupplementaryGroups=spi gpio`,
  `Restart=on-failure`.
- **Deviations from the plan's literal text (both already reflected in the repo):**
  - Remote user is **`peter`**, not `pi` (STATE decision 47). deploy.sh and the unit
    use `peter@192.168.68.117` and `/home/peter/...` throughout.
  - A **`WorkingDirectory=/home/peter/spr-tool`** line was added to the unit
    (commit `5edb2f3`) — required because `lgpio` creates a `.lgd-nfy*` FIFO in the
    process CWD at import; a systemd service defaults to CWD `/` (not writable by
    peter), so lgpio failed to import, gpiozero fell back to the native/sysfs pin
    factory, and that is broken on the Pi's Trixie kernel (`OSError: [Errno 22]`).
    Pinning the CWD fixes a crash-loop and makes the appliance run.

## Task 2 — SSH key-based auth ✓

Non-interactive SSH/SCP to `peter@192.168.68.117` works with no password prompt
(`ssh -o BatchMode=yes ... 'echo ok'` → `ok`). Passwordless `sudo` is also configured
on the Pi (`sudo -n true` → success), which is what lets deploy.sh's apt/systemctl
steps run non-interactively.

## Task 3 — Hardware bring-up

### Verified this session ✓

1. **Real GPIO pins confirmed and written to `pi_config.py`** (D-02) — via Phase 9's
   `scripts/test_pi_hw.py` on the physical Pi. Confirmed: BUTTON_A_PIN=21,
   BUTTON_B_PIN=20, DPAD_UP_PIN=5, DPAD_DOWN_PIN=16, DPAD_LEFT_PIN=13,
   DPAD_RIGHT_PIN=6, DISPLAY_GPIO_DC=22, DISPLAY_GPIO_RST=27. Every placeholder was
   wrong; all "placeholder, hardware-gated"/"TBD" language removed. Evidence:
   `.planning/phases/09-rpi-button-and-lcd-test-script/09-02-SUMMARY.md`.
2. **Live deploy to `active (running)`** (D-09) — `./deploy/deploy.sh` was run
   successfully more than once this session (initial deploy, and again after a Pi
   network drop + the WorkingDirectory fix). Final `systemctl status` reports
   `Active: active (running)`, `NRestarts=0`, no traceback in the journal since the
   fixed start. Idempotency demonstrated across repeated runs.
3. **Display + D-pad UI** (D-03/D-10 display half) — user confirmed: "the LCD shows
   the UI and buttons work." The appliance renders its UI on the 1.54" LCD and the
   physical buttons navigate.

### Deferred — NOT verified this session ✗ (tracked in 08-07-HUMAN-UAT.md)

4. **Radio USB smoke test (D-01/D-08)** — the SPR 7800S radio was not connected to
   the Pi's USB-OTG port, so "Radio Info shows the real serial number" (which would
   prove the 08-01 libusb fix works on real armv6l hardware) is unproven on-device.
   It remains verified only via unit mocks + the laptop CLI.
5. **Upload confirm gate on hardware (D-05)** — the physical-button-only upload
   confirm gate ("A confirms, touch cannot trigger") was not exercised on the device.
6. **Boot-to-UI reboot test (D-10)** — the service is `enabled` for boot, but a clean
   `sudo reboot` → Home-Menu-with-no-SSH was not explicitly performed and observed
   this session.

## State left on the Pi

`spr-tool-pi` service: installed, **enabled**, **active (running)** with the corrected
pinout via the LGPIOFactory. Deployed code carries the confirmed `pi_config.py`.

## Follow-ups

- `08-07-HUMAN-UAT.md` holds the three deferred hardware checks (steps 4-6). Run
  `/gsd:verify-work 8` with the radio in hand to close them.
