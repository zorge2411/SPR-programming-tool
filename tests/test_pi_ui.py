import unittest.mock

import pytest

from spr_tool.pi_ui import PiApp, _classify_error


class FakeButton:
    def __init__(self):
        self.is_pressed = False


class FakeButtons:
    """Fake PiButtons that mirrors the real PiButtons API (D-12 mapping-aware).

    Default mapping: Confirm=A (pin 21), Cancel=B (pin 20) — same as pi_config
    defaults. Use set_mapping() to remap for mapping-aware tests.
    """

    def __init__(self):
        self.button_a = FakeButton()
        self.button_b = FakeButton()
        self.button_x = FakeButton()
        self.button_y = FakeButton()
        self.button_start = FakeButton()
        self.button_select = FakeButton()
        self.dpad_up = FakeButton()
        self.dpad_down = FakeButton()
        self._confirm_pin = 21  # default: A
        self._cancel_pin = 20   # default: B
        self._action_buttons = {
            21: self.button_a,
            20: self.button_b,
            15: self.button_x,
            12: self.button_y,
            19: self.button_start,
            26: self.button_select,
        }

    def confirm_pressed(self) -> bool:
        return self._action_buttons[self._confirm_pin].is_pressed

    def cancel_pressed(self) -> bool:
        return self._action_buttons[self._cancel_pin].is_pressed

    def confirm_pin(self) -> int:
        return self._confirm_pin

    def cancel_pin(self) -> int:
        return self._cancel_pin

    def wait_for_confirm(self, timeout=None) -> bool:
        """Non-blocking default; override with MagicMock in tests that use it."""
        return False

    def set_mapping(self, role: str, pin: int) -> None:
        if role == "confirm":
            self._confirm_pin = pin
        elif role == "cancel":
            self._cancel_pin = pin

    def reset_to_defaults(self) -> None:
        self._confirm_pin = 21
        self._cancel_pin = 20

    def action_button_pins(self) -> list:
        return list(self._action_buttons)


@pytest.fixture
def app():
    radio = unittest.mock.MagicMock()
    buttons = FakeButtons()
    device = unittest.mock.MagicMock()
    return PiApp(radio, buttons, device)


def test_home_menu_select_uses_mapped_confirm(app, monkeypatch):
    """D-12: confirm_pressed() resolves the active mapping, not hardcoded button_a."""
    monkeypatch.setattr("spr_tool.pi_ui.diagnose", lambda: print("=== test ==="))
    app.buttons.set_mapping("confirm", 19)  # remap confirm to Start (pin 19)
    app.menu_index = 2  # Diagnostics (no connect() call needed)
    app.buttons.button_start.is_pressed = True

    app._handle_home_input()

    assert app.state == PiApp.STATE_DIAGNOSTICS


def test_home_row3_enters_setup(app):
    """S0 row 3 (Setup) transitions to STATE_SETUP (10-UI-SPEC.md S6)."""
    app.menu_index = 3
    app.buttons.button_a.is_pressed = True  # default confirm

    app._handle_home_input()

    assert app.state == PiApp.STATE_SETUP


def test_home_row4_enters_power_off_confirm(app):
    """S0 row 4 (Power Off) transitions to STATE_POWER_OFF_CONFIRM (10-UI-SPEC.md S7)."""
    app.menu_index = 4
    app.buttons.button_a.is_pressed = True  # default confirm

    app._handle_home_input()

    assert app.state == PiApp.STATE_POWER_OFF_CONFIRM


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


# --- Task 3: Power Off flow (S7 / S7a) --------------------------------------

def test_power_off_confirm_yes_transitions_to_shutting_down(app):
    """S7 Confirm → S7a (Shutting Down). Reuses wait_for_confirm gate."""
    app.buttons.wait_for_confirm = unittest.mock.MagicMock(return_value=True)
    app.state = PiApp.STATE_POWER_OFF_CONFIRM

    app._handle_power_off_confirm_input()

    app.buttons.wait_for_confirm.assert_called_once_with(timeout=None)
    assert app.state == PiApp.STATE_SHUTTING_DOWN


def test_power_off_confirm_cancel_returns_home(app):
    """S7 Cancel → S0 (Home). Single-gate discipline preserved (decision 43)."""
    app.buttons.wait_for_confirm = unittest.mock.MagicMock(return_value=False)
    app.state = PiApp.STATE_POWER_OFF_CONFIRM

    app._handle_power_off_confirm_input()

    assert app.state == PiApp.STATE_HOME


def test_shutting_down_calls_poweroff(app, monkeypatch):
    """S7a: _handle_shutting_down() calls pi_power.poweroff() — dev host never halts."""
    poweroff_mock = unittest.mock.MagicMock()
    monkeypatch.setattr(pi_ui_module.pi_power, "poweroff", poweroff_mock)

    app._handle_shutting_down()

    poweroff_mock.assert_called_once()


# --- Task 1 (10-06): Setup Menu (S6) ----------------------------------------

def test_setup_menu_dpad_down_moves_index(app):
    """D-pad Down increments setup_index by 1; wraps around at 3 rows."""
    app.state = PiApp.STATE_SETUP
    app.setup_index = 2
    app.buttons.dpad_down.is_pressed = True

    app._handle_setup_input()

    assert app.setup_index == 0  # wrapped from 2 → 0 (3 rows total)


def test_setup_row0_enters_learn_confirm(app):
    """S6 row 0 (Remap Confirm) + confirm press → STATE_LEARN_CAPTURE, learn_role='confirm'."""
    app.state = PiApp.STATE_SETUP
    app.setup_index = 0
    app.buttons.button_a.is_pressed = True  # default confirm (pin 21)

    app._handle_setup_input()

    assert app.state == PiApp.STATE_LEARN_CAPTURE
    assert app.learn_role == "confirm"


def test_setup_row2_reset_calls_reset_and_shows_feedback(app):
    """S6 row 2 (Reset to Defaults) + confirm press → reset_to_defaults called + STATE_RESET_FEEDBACK."""
    app.state = PiApp.STATE_SETUP
    app.setup_index = 2
    app.buttons.reset_to_defaults = unittest.mock.MagicMock()
    app.buttons.button_a.is_pressed = True  # default confirm (pin 21)

    app._handle_setup_input()

    app.buttons.reset_to_defaults.assert_called_once()
    assert app.state == PiApp.STATE_RESET_FEEDBACK


def test_setup_cancel_returns_home(app):
    """Cancel-mapped press in S6 Setup Menu → STATE_HOME."""
    app.state = PiApp.STATE_SETUP
    app.buttons.button_b.is_pressed = True  # default cancel (pin 20)

    app._handle_setup_input()

    assert app.state == PiApp.STATE_HOME


# --- Task 2 (10-06): Learn Capture (S6a) ------------------------------------

def test_learn_capture_ignores_dpad(app):
    """D-pad presses during S6a Learn Capture are ignored (D-05/10-UI-SPEC.md)."""
    app.state = PiApp.STATE_LEARN_CAPTURE
    app.learn_role = "confirm"
    app.buttons.set_mapping = unittest.mock.MagicMock()
    app.buttons.dpad_up.is_pressed = True   # should be ignored
    app.buttons.dpad_down.is_pressed = False

    app._handle_learn_capture()

    # D-pad is not in action_button_pins(), so no capture fires
    app.buttons.set_mapping.assert_not_called()
    assert app.state == PiApp.STATE_LEARN_CAPTURE


def test_learn_capture_captures_spare_key(app):
    """Pressing button_start (pin 19) while capturing 'confirm' applies + persists (D-04/D-06)."""
    app.state = PiApp.STATE_LEARN_CAPTURE
    app.learn_role = "confirm"
    # Default: confirm=21, cancel=20. Press Start (pin 19) — distinct from cancel (20).
    app.buttons.button_start.is_pressed = True
    app.buttons.set_mapping = unittest.mock.MagicMock()

    app._handle_learn_capture()

    app.buttons.set_mapping.assert_called_once_with("confirm", 19)
    assert app.state == PiApp.STATE_SETUP


# --- Task 3 (10-06): D-10 conflict re-prompt + Reset Feedback (S6b) ----------

def test_learn_capture_conflict_reprompts(app):
    """Pressing the confirm pin while capturing 'cancel' triggers D-10 conflict re-prompt."""
    app.state = PiApp.STATE_LEARN_CAPTURE
    app.learn_role = "cancel"
    # Default mapping: confirm=21 (A), cancel=20 (B). Press button_a (pin 21 = confirm).
    app.buttons.button_a.is_pressed = True
    app.buttons.set_mapping = unittest.mock.MagicMock()

    app._handle_learn_capture()

    # D-10: set_mapping must NOT be called
    app.buttons.set_mapping.assert_not_called()
    # Must stay in S6a
    assert app.state == PiApp.STATE_LEARN_CAPTURE
    # Conflict label: pin 21 → "A", other_role_name → "CONFIRM"
    assert app.learn_conflict == ("A", "CONFIRM")


def test_learn_capture_valid_after_conflict_clears_flag(app):
    """After a conflict, pressing a distinct key clears learn_conflict and applies capture."""
    app.state = PiApp.STATE_LEARN_CAPTURE
    app.learn_role = "cancel"
    app.learn_conflict = ("A", "CONFIRM")  # simulate previous conflict
    # Default: confirm=21 (A), cancel=20 (B). Press X (pin 15) — distinct from confirm (21).
    app.buttons.button_x.is_pressed = True
    app.buttons.set_mapping = unittest.mock.MagicMock()

    app._handle_learn_capture()

    app.buttons.set_mapping.assert_called_once_with("cancel", 15)
    assert app.learn_conflict is None
    assert app.state == PiApp.STATE_SETUP


def test_reset_feedback_auto_returns_to_setup(app, monkeypatch):
    """S6b auto-transition: _handle_reset_feedback sleeps 1.2s then sets state to S6."""
    monkeypatch.setattr("spr_tool.pi_ui.time.sleep", lambda s: None)
    app.state = PiApp.STATE_RESET_FEEDBACK

    app._handle_reset_feedback()

    assert app.state == PiApp.STATE_SETUP
