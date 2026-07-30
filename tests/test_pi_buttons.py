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
    """Patch gpiozero.Button inside pi_buttons with FakeButton before import."""
    monkeypatch.setattr("spr_tool.pi_buttons.Button", FakeButton)
    from spr_tool.pi_buttons import PiButtons

    return PiButtons()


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


def test_close_releases_all_four_buttons(fake_buttons):
    fake_buttons.close()

    assert fake_buttons.button_a.closed is True
    assert fake_buttons.button_b.closed is True
    assert fake_buttons.dpad_up.closed is True
    assert fake_buttons.dpad_down.closed is True


def test_dpad_left_right_not_constructed(fake_buttons):
    assert not hasattr(fake_buttons, "dpad_left")
    assert not hasattr(fake_buttons, "dpad_right")
