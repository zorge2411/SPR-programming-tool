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
    from spr_tool.pi_display import HOME_MENU_ITEMS
    app.menu_index = len(HOME_MENU_ITEMS) - 1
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


import spr_tool.pi_ui as pi_ui_module
from spr_tool import protocol
from spr_tool.pi_firmware_pointer import NoActiveFirmwareError


@pytest.fixture
def app_with_pending_upload(app, tmp_path, monkeypatch):
    fw_file = tmp_path / "active.hcpa"
    fw_file.write_bytes(b"x" * 586733)
    monkeypatch.setattr(pi_ui_module, "get_active_firmware_path", lambda: fw_file)
    app.radio.connect.return_value = {"serial_num": "046932", "frequency": 367400000}
    app._enter_upload()
    return app


def test_upload_requires_button_confirm(app_with_pending_upload):
    app = app_with_pending_upload
    app.buttons.wait_for_confirm = unittest.mock.MagicMock(return_value=False)

    app._handle_upload_confirm_input()

    app.radio.send_file.assert_not_called()
    assert app.state == PiApp.STATE_HOME

    app.state = PiApp.STATE_UPLOAD_CONFIRM
    app.buttons.wait_for_confirm = unittest.mock.MagicMock(return_value=True)
    app.radio.send_file.return_value = None
    app.radio.verify.return_value = None

    app._handle_upload_confirm_input()

    app.radio.send_file.assert_called_once()


def test_upload_no_active_firmware_shows_empty_screen(app, monkeypatch):
    monkeypatch.setattr(
        pi_ui_module, "get_active_firmware_path",
        unittest.mock.MagicMock(side_effect=NoActiveFirmwareError("none")),
    )

    app._enter_upload()

    assert app.state == PiApp.STATE_NO_FIRMWARE
    app.radio.connect.assert_not_called()


def test_upload_success_records_audit_trail(app_with_pending_upload, monkeypatch):
    app = app_with_pending_upload
    record_mock = unittest.mock.MagicMock()
    monkeypatch.setattr(pi_ui_module.audit_trail, "record_upload_attempt", record_mock)
    app.radio.send_file.return_value = None
    app.radio.verify.return_value = None

    app._run_upload()

    assert app.state == PiApp.STATE_UPLOAD_RESULT
    assert app.result_variant == "success"
    record_mock.assert_called_once()
    assert record_mock.call_args.kwargs["status"] == "success"
    assert record_mock.call_args.kwargs["exit_code"] == 0


def test_upload_mid_stream_failure_records_audit_trail(app_with_pending_upload, monkeypatch):
    app = app_with_pending_upload
    record_mock = unittest.mock.MagicMock()
    monkeypatch.setattr(pi_ui_module.audit_trail, "record_upload_attempt", record_mock)
    app.radio.send_file.side_effect = RuntimeError(
        "Radio disconnected during upload (errno 19). Reconnect the USB cable and re-run."
    )

    app._run_upload()

    assert app.state == PiApp.STATE_UPLOAD_RESULT
    assert app.result_variant == "error"
    assert app.result_heading == "Radio Disconnected"
    app.radio.verify.assert_not_called()
    record_mock.assert_called_once()
    assert record_mock.call_args.kwargs["status"] == "failed"
    assert record_mock.call_args.kwargs["exit_code"] == 2


def test_upload_verify_failure_records_audit_trail(app_with_pending_upload, monkeypatch):
    app = app_with_pending_upload
    record_mock = unittest.mock.MagicMock()
    monkeypatch.setattr(pi_ui_module.audit_trail, "record_upload_attempt", record_mock)
    app.radio.send_file.return_value = None
    app.radio.verify.side_effect = protocol.VerificationError(
        protocol.VERIFY_FAILURE_SERIAL_MISMATCH, "serial changed"
    )

    app._run_upload()

    assert app.state == PiApp.STATE_UPLOAD_RESULT
    assert app.result_variant == "error"
    record_mock.assert_called_once()
    assert record_mock.call_args.kwargs["status"] == "failed"
    assert record_mock.call_args.kwargs["exit_code"] == 3
