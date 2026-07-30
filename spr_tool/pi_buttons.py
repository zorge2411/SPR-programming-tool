"""GPIO button wrapper for the Pi appliance UI (D-05 physical-confirm gate).

Uses gpiozero.Button per 08-RESEARCH.md Standard Stack (NOT RPi.GPIO — see
08-RESEARCH.md Anti-Patterns: RPi.GPIO is not officially supported by the
Raspberry Pi Foundation and has documented Bookworm-kernel breakage). Pin
numbers come from spr_tool.pi_config (TBD placeholders — see that module's
docstring for the hardware-gated checkpoint that must confirm real values).
"""
import time

from gpiozero import Button

from spr_tool import pi_config


class PiButtons:
    """Owns the gpiozero.Button instances used by the appliance UI.

    D-pad Left/Right are intentionally NOT constructed here — 08-UI-SPEC.md's
    Physical Input Contract marks them 'reserved, unused this phase'; no code
    should read or act on those pins until a future phase assigns them a role.
    """

    def __init__(self):
        self.button_a = Button(
            pi_config.BUTTON_A_PIN, bounce_time=pi_config.BUTTON_BOUNCE_TIME_S
        )
        self.button_b = Button(
            pi_config.BUTTON_B_PIN, bounce_time=pi_config.BUTTON_BOUNCE_TIME_S
        )
        self.dpad_up = Button(
            pi_config.DPAD_UP_PIN, bounce_time=pi_config.BUTTON_BOUNCE_TIME_S
        )
        self.dpad_down = Button(
            pi_config.DPAD_DOWN_PIN, bounce_time=pi_config.BUTTON_BOUNCE_TIME_S
        )

    def wait_for_confirm(self, timeout: float | None = None) -> bool:
        """Block until button A (Confirm) or button B (Cancel) is pressed.

        This is the ONLY method in the codebase that may authorize an upload
        confirm (D-05 hard gate). pi_ui.py's S1 Upload Confirm screen MUST call
        this — and must NOT register any touchscreen handler that could produce
        an equivalent True result (08-UI-SPEC.md Physical Input Contract).

        Args:
          timeout: seconds to wait before giving up and returning False
                   (treated as cancel). None blocks indefinitely.

        Returns:
          True if button A (Confirm) was pressed first.
          False if button B (Cancel) was pressed first, or timeout elapsed.
        """
        start = time.monotonic()
        poll_interval_s = 0.02
        while True:
            if self.button_a.is_pressed:
                return True
            if self.button_b.is_pressed:
                return False
            if timeout is not None and (time.monotonic() - start) >= timeout:
                return False
            time.sleep(poll_interval_s)

    def close(self) -> None:
        """Release GPIO resources for all owned buttons."""
        for btn in (self.button_a, self.button_b, self.dpad_up, self.dpad_down):
            btn.close()
