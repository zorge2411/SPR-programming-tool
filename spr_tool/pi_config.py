"""
Shared hardware/config constants for the Raspberry Pi Zero appliance UI (Phase 8).

GPIO pin numbers below are PLACEHOLDERS — the exact BCM pin numbers for the
purchased 1.54" touchscreen + button HAT (08-CONTEXT.md D-02) are unresolved per
08-RESEARCH.md Open Question 1 (LOW confidence — product-family match only, not
the exact purchased SKU). They MUST be confirmed against the physical unit
(vendor wiki/silkscreen, or a "press each button, print pin" probe script per
08-RESEARCH.md Pitfall 6) during the hardware-gated checkpoint in 08-07-PLAN.md,
and this file updated with the real values before the systemd service is deployed
for real field use. Every constant below is consumed by pi_buttons.py and
pi_display.py so there is exactly one place to fix once hardware is in hand.
"""
from pathlib import Path

# --- GPIO button pins (BCM numbering) --------------------------------------
# TBD: confirm against physical hardware (08-07-PLAN.md hardware checkpoint).
BUTTON_A_PIN = 5        # Confirm/Select — placeholder, hardware-gated (Open Q1)
BUTTON_B_PIN = 6        # Back/Cancel — placeholder, hardware-gated (Open Q1)
DPAD_UP_PIN = 13        # placeholder, hardware-gated (Open Q1)
DPAD_DOWN_PIN = 19      # placeholder, hardware-gated (Open Q1)
DPAD_LEFT_PIN = 12      # reserved/unused this phase (08-UI-SPEC.md) — placeholder only
DPAD_RIGHT_PIN = 16     # reserved/unused this phase (08-UI-SPEC.md) — placeholder only

BUTTON_BOUNCE_TIME_S = 0.05   # gpiozero debounce, per 08-RESEARCH.md Pattern 2

# --- SPI display pins (BCM numbering) ---------------------------------------
# TBD: confirm against physical hardware (08-07-PLAN.md hardware checkpoint).
DISPLAY_SPI_PORT = 0
DISPLAY_SPI_DEVICE = 0
DISPLAY_GPIO_DC = 23     # placeholder, hardware-gated (Open Q1)
DISPLAY_GPIO_RST = 24    # placeholder, hardware-gated (Open Q1)
DISPLAY_WIDTH = 240
DISPLAY_HEIGHT = 240
DISPLAY_ROTATE = 0       # 0 unless the hardware checkpoint finds the HAT mounted rotated

# --- Active-firmware pointer (D-06/D-07) ------------------------------------
# A small fixed folder of .hcpa files, with this single pointer marking which one
# is "active". Switching the target is an SSH-only operation (e.g.
# `ln -sfn ~/spr-firmware/new_version.hcpa ~/spr-firmware/active.hcpa`) — no code
# in this project writes this pointer.
FIRMWARE_DIR = Path.home() / "spr-firmware"
ACTIVE_FIRMWARE_POINTER = FIRMWARE_DIR / "active.hcpa"
