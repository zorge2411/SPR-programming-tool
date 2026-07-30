import unittest.mock

import pytest

from spr_tool.pi_ui import PiApp, _classify_error


class FakeButton:
    def __init__(self):
        self.is_pressed = False


class FakeButtons:
    def __init__(self):
        self.button_a = FakeButton()
        self.button_b = FakeButton()
        self.dpad_up = FakeButton()
        self.dpad_down = FakeButton()


@pytest.fixture
def app():
    radio = unittest.mock.MagicMock()
    buttons = FakeButtons()
    device = unittest.mock.MagicMock()
    return PiApp(radio, buttons, device)


def test_home_menu_dpad_down_increments_index(app):
    app.buttons.dpad_down.is_pressed = True

    app._handle_home_input()

    assert app.menu_index == 1


def test_home_menu_index_wraps_at_top(app):
    app.menu_index = 2
    app.buttons.dpad_down.is_pressed = True

    app._handle_home_input()

    assert app.menu_index == 0


def test_select_radio_info_calls_connect_and_builds_fields(app):
    # Note: serial_num is NOT one of the 42 curated _DETAIL_CATEGORIES fields
    # (it's the CLI's separate identity field) — _build_info_fields only
    # surfaces the same 42-field/7-category data as `--info --detailed`, so
    # this test asserts against an actual curated field instead.
    app.menu_index = 1
    app.radio.connect.return_value = {"control_software_version": "SPR_RELEASE_B_7_06_00"}
    app.buttons.button_a.is_pressed = True

    app._handle_home_input()

    app.radio.connect.assert_called_once()
    assert app.state == PiApp.STATE_RADIO_INFO
    assert any("SPR_RELEASE_B_7_06_00" in value for _, value in app.info_fields)


def test_info_screen_calls_read_device_info(app):
    app.radio.connect.return_value = {"serial_num": "046932"}

    app._enter_radio_info()

    app.radio.connect.assert_called_once()
    app.radio.close.assert_called_once()


def test_radio_info_connect_failure_shows_error(app):
    app.radio.connect.side_effect = RuntimeError("Radio not found (VID=...)")

    app._enter_radio_info()

    assert app.state == PiApp.STATE_ERROR
    assert app.error_heading == "Radio Not Found"


def test_diagnostics_does_not_call_connect(app, monkeypatch):
    monkeypatch.setattr("spr_tool.pi_ui.diagnose", lambda: print("=== SPR 7800S USB Diagnostics ==="))

    app._enter_diagnostics()

    app.radio.connect.assert_not_called()
    assert app.state == PiApp.STATE_DIAGNOSTICS
    assert len(app.info_fields) > 0


@pytest.mark.parametrize(
    "message,expected_heading",
    [
        ("Radio not found (VID=0x19a5 PID=0x0012)", "Radio Not Found"),
        ("Permission denied opening USB device (errno 13)", "Radio Access Error"),
        ("Interface busy (errno 16)", "Radio Busy"),
    ],
)
def test_classify_error(message, expected_heading):
    heading, _ = _classify_error(RuntimeError(message))

    assert heading == expected_heading
