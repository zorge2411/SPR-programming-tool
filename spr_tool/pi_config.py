"""
Shared hardware/config constants for the Raspberry Pi Zero appliance UI (Phase 8).

GPIO pin numbers below are CONFIRMED against the physical unit: they were
discovered on 2026-07-31 by running scripts/test_pi_hw.py on the real Pi Zero
+ button HAT and pressing each button in turn (Phase 9, 09-CONTEXT.md D-07/D-08;
evidence recorded in .planning/phases/09-rpi-button-and-lcd-test-script/
09-02-SUMMARY.md). They are no longer guesses. Every constant below is consumed
by pi_buttons.py and pi_display.py, so this remains the single place to change
if the HAT is ever replaced or re-wired -- re-run scripts/test_pi_hw.py to
re-discover.
"""
from pathlib import Path

# --- GPIO button pins (BCM numbering) --------------------------------------
# Confirmed on hardware 2026-07-31 via scripts/test_pi_hw.py (Phase 9).
BUTTON_A_PIN = 21      # Confirm/Select
BUTTON_B_PIN = 20      # Back/Cancel
BUTTON_X_PIN = 15      # spare action key (assignable to Confirm/Cancel, D-02)
BUTTON_Y_PIN = 12      # spare action key (assignable to Confirm/Cancel, D-02)
BUTTON_START_PIN = 19  # spare action key (assignable to Confirm/Cancel, D-02)
BUTTON_SELECT_PIN = 26 # spare action key (assignable to Confirm/Cancel, D-02)

# BCM pin -> printed HAT label, for on-screen mapping display (10-UI-SPEC.md).
BUTTON_PIN_LABELS = {
    BUTTON_A_PIN: "A",
    BUTTON_B_PIN: "B",
    BUTTON_X_PIN: "X",
    BUTTON_Y_PIN: "Y",
    BUTTON_START_PIN: "Start",
    BUTTON_SELECT_PIN: "Select",
}

DPAD_UP_PIN = 5
DPAD_DOWN_PIN = 16
DPAD_LEFT_PIN = 13     # reserved/unused by the appliance (08-UI-SPEC.md)
DPAD_RIGHT_PIN = 6     # reserved/unused by the appliance (08-UI-SPEC.md)

BUTTON_BOUNCE_TIME_S = 0.05   # gpiozero debounce, per 08-RESEARCH.md Pattern 2

# --- SPI display pins (BCM numbering) ---------------------------------------
# Confirmed on hardware 2026-07-31: the Display Check screen of
# scripts/test_pi_hw.py rendered legibly with these DC/RST values.
DISPLAY_SPI_PORT = 0
DISPLAY_SPI_DEVICE = 0
DISPLAY_GPIO_DC = 22
DISPLAY_GPIO_RST = 27
DISPLAY_WIDTH = 240
DISPLAY_HEIGHT = 240
DISPLAY_ROTATE = 0       # 0 unless the HAT is mounted rotated

# --- Active-firmware pointer (D-06/D-07) ------------------------------------
# A small fixed folder of .hcpa files, with this single pointer marking which one
# is "active". Switching the target is an SSH-only operation (e.g.
# `ln -sfn ~/spr-firmware/new_version.hcpa ~/spr-firmware/active.hcpa`) — no code
# in this project writes this pointer.
FIRMWARE_DIR = Path.home() / "spr-firmware"
ACTIVE_FIRMWARE_POINTER = FIRMWARE_DIR / "active.hcpa"
