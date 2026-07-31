#!/usr/bin/env python3
"""Hardware bring-up / diagnostic probe for the Pi Zero button HAT + 1.54" LCD.

Phase 9 (09-CONTEXT.md D-01..D-09). Discovers the REAL BCM pin numbers behind
each physical button by constructing a gpiozero.Button across a candidate pin
list and reporting, live on the LCD, which pin just fired.

KEEP THIS FILE (D-09): it is a permanent field diagnostic tool -- do not delete
once the pins are confirmed. It is deliberately NOT part of the installed
spr_tool package (D-04): no console-script entry in pyproject.toml, no pip
install step in deploy/deploy.sh. It rides along on deploy.sh's existing tar
code-sync (09-RESEARCH.md Pattern 4 -- no deploy.sh change needed).

Run on the Pi -- MUST use the deploy venv's python, not a bare python3
(09-RESEARCH.md Pitfall 3):

    cd /home/peter/spr-tool && ~/spr-tool-venv/bin/python3 scripts/test_pi_hw.py

Ctrl+C exits and prints the final press-order summary table.
"""
from __future__ import annotations

import argparse
import sys
import time

from gpiozero import Button
from gpiozero.exc import GPIOZeroError

from spr_tool import pi_config, pi_display

# Candidate BCM pins, recovered verbatim from Spotpear's vendor demo script
# key_test_gpiozero.py (KEY1..KEY13, in the vendor's declared order) -- see
# 09-RESEARCH.md Standard Stack / Code Examples. SPI0 pins 7/8/9/10/11 are
# deliberately ABSENT (09-RESEARCH.md Pattern 3): they belong to the display
# bus. Pin 23 is knowingly included even though pi_config.DISPLAY_GPIO_DC is
# currently 23 -- resolving that conflict is the whole point of the scan
# (09-RESEARCH.md Pitfall 1 / Open Question 1); if the display really owns 23
# it will surface as a skipped candidate, in red, on screen.
CANDIDATE_PINS = [3, 5, 6, 16, 13, 26, 19, 21, 20, 15, 12, 14, 23]

MAX_HISTORY_ROWS = 5        # 09-UI-SPEC.md row budget: 106px // 18px == 5
POLL_INTERVAL_S = 0.05      # ~20 Hz input polling
DISPLAY_CHECK_SECONDS = 2.0 # Screen A dwell before the scan starts


def build_buttons(pins, *, button_factory=Button, bounce_time=None, pull_up=True):
    """Construct one Button per candidate pin, skipping any pin gpiozero
    rejects. One bad pin must never abort the whole scan (D-01,
    09-RESEARCH.md Pattern 1 / Anti-Patterns).

    Returns (buttons, skipped):
      buttons -- {bcm_pin: Button} for every pin that constructed OK
      skipped -- [(bcm_pin, reason_str)] for every pin that raised
    """
    if bounce_time is None:
        bounce_time = pi_config.BUTTON_BOUNCE_TIME_S
    buttons = {}
    skipped = []
    for pin in pins:
        try:
            buttons[pin] = button_factory(pin, bounce_time=bounce_time, pull_up=pull_up)
        except GPIOZeroError as exc:
            skipped.append((pin, str(exc)))
            print(f"WARN: skipping candidate pin {pin}: {exc}", file=sys.stderr)
    return buttons, skipped


def detect_new_presses(buttons, pressed_last_tick):
    """One poll tick of press-edge detection.

    Returns (new_pins, now_pressed):
      new_pins    -- sorted pins pressed NOW but not on the previous tick, so a
                     held button fires exactly ONCE, not once per tick
      now_pressed -- set to feed back in as pressed_last_tick next tick
    """
    now_pressed = {pin for pin, btn in buttons.items() if btn.is_pressed}
    new_pins = sorted(now_pressed - pressed_last_tick)
    return new_pins, now_pressed


def draw_display_check(draw):
    """Screen A (09-UI-SPEC.md) -- shown BEFORE any candidate Button is
    constructed, so a DC/RST-vs-button pin collision is observable
    (09-RESEARCH.md Pitfall 1 sequential mitigation)."""
    pi_display._draw_heading_bar(draw, "Display Check")
    pi_display._draw_body_lines(
        draw, ["If you can read this,", "DC/RST pins OK."], pi_display.CONTENT_TOP
    )
    pi_display._draw_footer_hint(
        draw, [("Starting pin scan...", pi_display.COLOR_TEXT_MUTED)]
    )


def draw_scan_readout(draw, confirmed, ok_count, total_count, skipped_count):
    """Screen B (09-UI-SPEC.md Layout) -- live pin-scan readout.

    confirmed: [(seq, pin)] in press order, oldest first.
    Layout y-coordinates (all derived from pi_display constants, none new):
      y=40  CONTENT_TOP        last-press readout, Display 28px Bold
      y=76  +28+SPACE_SM       status line, Body 14px, two segments
      y=102 +BODY_LINE_HEIGHT+SPACE_SM   history rows, 5 max, 18px each
      y=216 DISPLAY_HEIGHT-FOOTER_HEIGHT footer strip
    """
    pi_display._draw_heading_bar(draw, "GPIO Pin Scan")

    # 1. Last-press readout -- accent once a press exists, muted placeholder before
    if confirmed:
        text, color = f"PIN {confirmed[-1][1]}", pi_display.COLOR_ACCENT
    else:
        text, color = "-- waiting --", pi_display.COLOR_TEXT_MUTED
    y = pi_display.CONTENT_TOP
    draw.text(
        (pi_display.SAFE_MARGIN, y),
        text,
        font=pi_display._font(pi_display.SIZE_DISPLAY, bold=True),
        fill=color,
    )
    y += pi_display.SIZE_DISPLAY + pi_display.SPACE_SM

    # 2. Status line -- (text, color) segments left-to-right, same style as
    #    _draw_footer_hint but at body size and body position.
    status_font = pi_display._font(pi_display.SIZE_BODY)
    segments = [
        (f"Candidates: {ok_count}/{total_count}", pi_display.COLOR_TEXT_MUTED),
        (
            f"Skipped: {skipped_count}",
            pi_display.COLOR_ERROR if skipped_count > 0 else pi_display.COLOR_TEXT_MUTED,
        ),
    ]
    x = pi_display.SAFE_MARGIN
    for seg_text, seg_color in segments:
        draw.text((x, y), seg_text, font=status_font, fill=seg_color)
        x += pi_display._text_width(draw, seg_text, status_font) + pi_display.SPACE_SM
    y += pi_display.BODY_LINE_HEIGHT + pi_display.SPACE_SM

    # 3. Confirmed-mapping history -- newest FIRST in accent, older in COLOR_TEXT,
    #    hard-capped at MAX_HISTORY_ROWS so nothing clips into the footer.
    rows = list(reversed(confirmed[-MAX_HISTORY_ROWS:]))
    for i, (seq, pin) in enumerate(rows):
        row_color = pi_display.COLOR_ACCENT if i == 0 else pi_display.COLOR_TEXT
        y = pi_display._draw_body_lines(draw, [f"#{seq} pin {pin}"], y, color=row_color)

    # 4. Footer strip
    pi_display._draw_footer_hint(
        draw,
        [
            (f"Presses: {len(confirmed)}", pi_display.COLOR_TEXT_MUTED),
            ("Ctrl+C to exit", pi_display.COLOR_TEXT_MUTED),
        ],
    )
