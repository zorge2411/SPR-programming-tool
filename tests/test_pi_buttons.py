import unittest.mock

import pytest


class FakeButton:
    """Lightweight stand-in for gpiozero.Button — no real GPIO access."""

    def __init__(self, pin, bounce_time=None):
        self.pin = pin
        self.bounce_time = bounce_time
        self.is_pressed = False
        self.closed = False

    def close(self):
        self.closed = True


@pytest.fixture
def fake_buttons(monkeypatch):
    """Patch gpiozero.Button inside pi_buttons with FakeButton before import.

    Also patches pi_button_map.load_mapping so PiButtons construction is
    hermetic and deterministic (does not read ~/.config on the dev host).
    """
    monkeypatch.setattr("spr_tool.pi_buttons.Button", FakeButton)
    monkeypatch.setattr(
        "spr_tool.pi_buttons.pi_button_map.load_mapping",
        lambda: {"confirm": 21, "cancel": 20},
    )
    from spr_tool.pi_buttons import PiButtons

    return PiButtons()


# ---------------------------------------------------------------------------
# Construction tests
# ---------------------------------------------------------------------------

def test_all_six_action_buttons_constructed(fake_buttons):
    """All six assignable action buttons exist with the correct BCM pins."""
    assert fake_buttons.button_a.pin == 21
    assert fake_buttons.button_b.pin == 20
    assert fake_buttons.button_x.pin == 15
    assert fake_buttons.button_y.pin == 12
    assert fake_buttons.button_start.pin == 19
    assert fake_buttons.button_select.pin == 26


def test_dpad_left_right_not_constructed(fake_buttons):
    assert not hasattr(fake_buttons, "dpad_left")
    assert not hasattr(fake_buttons, "dpad_right")


def test_close_releases_all_six_action_buttons_and_dpad(fake_buttons):
    fake_buttons.close()

    assert fake_buttons.button_a.closed is True
    assert fake_buttons.button_b.closed is True
    assert fake_buttons.button_x.closed is True
    assert fake_buttons.button_y.closed is True
    assert fake_buttons.button_start.closed is True
    assert fake_buttons.button_select.closed is True
    assert fake_buttons.dpad_up.closed is True
    assert fake_buttons.dpad_down.closed is True


# ---------------------------------------------------------------------------
# wait_for_confirm — default mapping (A=Confirm, B=Cancel)
# ---------------------------------------------------------------------------

def test_wait_for_confirm_button_a_pressed_returns_true(fake_buttons):
    fake_buttons.button_a.is_pressed = True

    assert fake_buttons.wait_for_confirm(timeout=1.0) is True


def test_wait_for_confirm_button_b_pressed_returns_false(fake_buttons):
    fake_buttons.button_b.is_pressed = True

    assert fake_buttons.wait_for_confirm(timeout=1.0) is False


def test_wait_for_confirm_times_out_fails_safe_to_false(fake_buttons):
    # Neither button ever pressed — must not hang, must return False (cancel).
    result = fake_buttons.wait_for_confirm(timeout=0.05)

    assert result is False


# ---------------------------------------------------------------------------
# Mapping-aware confirm/cancel resolution
# ---------------------------------------------------------------------------

def test_wait_for_confirm_follows_remapped_confirm(fake_buttons):
    """Remapping Confirm to Start(19) means button_start authorises; A does not."""
    # Directly set internal state — avoids calling save_mapping in this test.
    fake_buttons._confirm_pin = 19

    # button_start pressed → should confirm
    fake_buttons.button_start.is_pressed = True
    assert fake_buttons.wait_for_confirm(timeout=1.0) is True

    # button_a pressed (no longer Confirm) → should time out (False)
    fake_buttons.button_start.is_pressed = False
    fake_buttons.button_a.is_pressed = True
    assert fake_buttons.wait_for_confirm(timeout=0.05) is False


def test_cancel_pressed_follows_remapped_cancel(fake_buttons):
    """Remapping Cancel to Select(26) means button_select registers as cancel."""
    fake_buttons._cancel_pin = 26

    assert fake_buttons.cancel_pressed() is False
    fake_buttons.button_select.is_pressed = True
    assert fake_buttons.cancel_pressed() is True


# ---------------------------------------------------------------------------
# set_mapping / reset_to_defaults — persistence
# ---------------------------------------------------------------------------

def test_set_mapping_persists_via_save_mapping(fake_buttons, monkeypatch):
    """set_mapping('confirm', pin) immediately calls save_mapping with new state."""
    save = unittest.mock.MagicMock()
    monkeypatch.setattr("spr_tool.pi_buttons.pi_button_map.save_mapping", save)

    fake_buttons.set_mapping("confirm", 15)

    # _confirm_pin updated; _cancel_pin remains the fixture default (20)
    save.assert_called_once_with(15, 20)


def test_reset_to_defaults_restores_a_b(fake_buttons, monkeypatch):
    """reset_to_defaults() restores A/B and persists."""
    save = unittest.mock.MagicMock()
    monkeypatch.setattr("spr_tool.pi_buttons.pi_button_map.save_mapping", save)

    # Put something non-default in place
    fake_buttons._confirm_pin = 15
    fake_buttons._cancel_pin = 12

    fake_buttons.reset_to_defaults()

    assert fake_buttons.confirm_pin() == 21  # BUTTON_A_PIN
    assert fake_buttons.cancel_pin() == 20   # BUTTON_B_PIN
    save.assert_called_once_with(21, 20)


def test_set_mapping_unknown_role_raises(fake_buttons):
    """set_mapping with an unrecognised role raises ValueError."""
    with pytest.raises(ValueError, match="unknown role"):
        fake_buttons.set_mapping("jump", 15)
