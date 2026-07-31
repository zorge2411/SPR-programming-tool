"""GPIO button wrapper for the Pi appliance UI (D-05 physical-confirm gate).

Uses gpiozero.Button per 08-RESEARCH.md Standard Stack (NOT RPi.GPIO — see
08-RESEARCH.md Anti-Patterns: RPi.GPIO is not officially supported by the
Raspberry Pi Foundation and has documented Bookworm-kernel breakage). Pin
numbers come from spr_tool.pi_config, confirmed against the physical HAT in
Phase 9 via scripts/test_pi_hw.py.
"""
import time

from gpiozero import Button

from spr_tool import pi_button_map, pi_config


class PiButtons:
    """Owns the gpiozero.Button instances used by the appliance UI.

    D-pad Left/Right are intentionally NOT constructed here — 08-UI-SPEC.md's
    Physical Input Contract marks them 'reserved, unused this phase'; no code
    should read or act on those pins until a future phase assigns them a role.

    Confirm/Cancel roles are loaded once from the active mapping at construction
    (D-06 write-through). Use set_mapping() / reset_to_defaults() to change
    roles; each call persists the new assignment atomically to disk.
    """

    def __init__(self):
        self.button_a = Button(
            pi_config.BUTTON_A_PIN, bounce_time=pi_config.BUTTON_BOUNCE_TIME_S
        )
        self.button_b = Button(
            pi_config.BUTTON_B_PIN, bounce_time=pi_config.BUTTON_BOUNCE_TIME_S
        )
        self.button_x = Button(
            pi_config.BUTTON_X_PIN, bounce_time=pi_config.BUTTON_BOUNCE_TIME_S
        )
        self.button_y = Button(
            pi_config.BUTTON_Y_PIN, bounce_time=pi_config.BUTTON_BOUNCE_TIME_S
        )
        self.button_start = Button(
            pi_config.BUTTON_START_PIN, bounce_time=pi_config.BUTTON_BOUNCE_TIME_S
        )
        self.button_select = Button(
            pi_config.BUTTON_SELECT_PIN, bounce_time=pi_config.BUTTON_BOUNCE_TIME_S
        )
        self.dpad_up = Button(
            pi_config.DPAD_UP_PIN, bounce_time=pi_config.BUTTON_BOUNCE_TIME_S
        )
        self.dpad_down = Button(
            pi_config.DPAD_DOWN_PIN, bounce_time=pi_config.BUTTON_BOUNCE_TIME_S
        )
        self._action_buttons = {
            pi_config.BUTTON_A_PIN: self.button_a,
            pi_config.BUTTON_B_PIN: self.button_b,
            pi_config.BUTTON_X_PIN: self.button_x,
            pi_config.BUTTON_Y_PIN: self.button_y,
            pi_config.BUTTON_START_PIN: self.button_start,
            pi_config.BUTTON_SELECT_PIN: self.button_select,
        }
        mapping = pi_button_map.load_mapping()
        self._confirm_pin = mapping["confirm"]
        self._cancel_pin = mapping["cancel"]

    def confirm_pressed(self) -> bool:
        """Return True if the currently-mapped Confirm button is pressed."""
        return self._action_buttons[self._confirm_pin].is_pressed

    def cancel_pressed(self) -> bool:
        """Return True if the currently-mapped Cancel button is pressed."""
        return self._action_buttons[self._cancel_pin].is_pressed

    def action_button_pins(self) -> list:
        """The six assignable pins, for learn-mode capture (D-02)."""
        return list(self._action_buttons)

    def set_mapping(self, role: str, pin: int) -> None:
        """Apply + persist a role assignment immediately (D-06).

        Args:
            role: ``'confirm'`` or ``'cancel'``.
            pin:  BCM pin number from the six-button pool.

        Raises:
            ValueError: if *role* is not ``'confirm'`` or ``'cancel'``.
        """
        if role == "confirm":
            self._confirm_pin = pin
        elif role == "cancel":
            self._cancel_pin = pin
        else:
            raise ValueError(f"unknown role {role!r}")
        pi_button_map.save_mapping(self._confirm_pin, self._cancel_pin)

    def reset_to_defaults(self) -> None:
        """D-11 on-device escape hatch: restore A=Confirm / B=Cancel and persist."""
        self._confirm_pin = pi_config.BUTTON_A_PIN
        self._cancel_pin = pi_config.BUTTON_B_PIN
        pi_button_map.save_mapping(self._confirm_pin, self._cancel_pin)

    def confirm_pin(self) -> int:
        """BCM pin currently assigned to the Confirm role."""
        return self._confirm_pin

    def cancel_pin(self) -> int:
        """BCM pin currently assigned to the Cancel role."""
        return self._cancel_pin

    def wait_for_confirm(self, timeout: float | None = None) -> bool:
        """Block until the mapped Confirm or Cancel button is pressed.

        This is the ONLY method in the codebase that may authorize an upload
        confirm (D-05 hard gate). pi_ui.py's S1 Upload Confirm screen MUST call
        this — and must NOT register any touchscreen handler that could produce
        an equivalent True result (08-UI-SPEC.md Physical Input Contract).

        Args:
          timeout: seconds to wait before giving up and returning False
                   (treated as cancel). None blocks indefinitely.

        Returns:
          True if the mapped Confirm button was pressed first.
          False if the mapped Cancel button was pressed first, or timeout elapsed.
        """
        start = time.monotonic()
        poll_interval_s = 0.02
        while True:
            if self.confirm_pressed():
                return True
            if self.cancel_pressed():
                return False
            if timeout is not None and (time.monotonic() - start) >= timeout:
                return False
            time.sleep(poll_interval_s)

    def close(self) -> None:
        """Release GPIO resources for all owned buttons."""
        for btn in (
            self.button_a,
            self.button_b,
            self.button_x,
            self.button_y,
            self.button_start,
            self.button_select,
            self.dpad_up,
            self.dpad_down,
        ):
            btn.close()
