"""Standalone touchscreen + button appliance UI for the Raspberry Pi Zero
deployment (Phase 8). Console-script entry point: spr-tool-pi (see
pyproject.toml). Systemd invokes main() directly on boot (D-10).

State machine per 08-UI-SPEC.md Screen Inventory:
  S0 Home Menu | S1 Upload Confirm | S1_EMPTY No Firmware | S2 Upload Progress
  | S3 Upload Result | S4 Radio Info | S5 Diagnostics | S_ERR Error Overlay
"""
import contextlib
import io
import os
import sys
import time

from spr_tool import audit_trail, pi_config, pi_display, pi_power, protocol
from spr_tool.cli import _DETAIL_CATEGORIES, _field_label
from spr_tool.pi_buttons import PiButtons
from spr_tool.pi_firmware_pointer import NoActiveFirmwareError, get_active_firmware_path
from spr_tool.usb_diagnostics import diagnose
from spr_tool.usb_driver import SPRRadio
from spr_tool.validation import validate_hcpa_file

NAV_POLL_INTERVAL_S = 0.05


def _build_info_fields(info: dict) -> list[tuple[str, str]]:
    """Flatten the 42-field extended status dict into (label, value) rows,
    grouped by the same 7 categories as CLI `--info --detailed`
    (spr_tool.cli._DETAIL_CATEGORIES) — same data, same grouping, no
    reimplementation (D-04)."""
    rows: list[tuple[str, str]] = []
    for category, field_names in _DETAIL_CATEGORIES.items():
        rows.append((f"-- {category} --", ""))
        for field_name in field_names:
            value = info.get(field_name)
            display_value = value if value is not None else "unavailable"
            rows.append((_field_label(field_name), str(display_value)))
    return rows


def _build_diagnostics_fields() -> list[tuple[str, str]]:
    """Capture diagnose()'s stdout (unmodified) and present each line as a
    scrollable row — reuses the CLI's exact diagnostic output instead of
    reimplementing USB scanning (D-04)."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        diagnose()
    lines = buf.getvalue().splitlines()
    return [("", line) for line in lines if line.strip()]


def _classify_error(exc: Exception) -> tuple[str, list[str]]:
    """Map an exception to an S-ERR (heading, body_lines) pair, reusing the
    same string-matching taxonomy as spr_tool.cli._handle_usb_error rather than
    inventing new error categories (08-UI-SPEC.md Screen-by-Screen Copy)."""
    msg = str(exc).lower()
    if "not found" in msg or "not detected" in msg:
        return "Radio Not Found", ["Check USB cable and", "power, then retry."]
    if "permission" in msg or "errno 13" in msg:
        return "Radio Access Error", ["USB permission or", "driver issue. See", "deploy docs."]
    if "busy" in msg or "errno 16" in msg:
        return "Radio Busy", ["Another process may", "be using the radio", "USB port."]
    return "Radio Error", [str(exc)[:24], str(exc)[24:48]]


class PiApp:
    STATE_HOME = "S0"
    STATE_UPLOAD_CONFIRM = "S1"
    STATE_NO_FIRMWARE = "S1_EMPTY"
    STATE_UPLOAD_PROGRESS = "S2"
    STATE_UPLOAD_RESULT = "S3"
    STATE_RADIO_INFO = "S4"
    STATE_DIAGNOSTICS = "S5"
    STATE_ERROR = "S_ERR"
    # Phase 10 states — shared contract (10-05/10-06 boundary)
    STATE_SETUP = "S6"
    STATE_LEARN_CAPTURE = "S6a"
    STATE_RESET_FEEDBACK = "S6b"
    STATE_POWER_OFF_CONFIRM = "S7"
    STATE_SHUTTING_DOWN = "S7a"

    def __init__(self, radio: SPRRadio, buttons: PiButtons, device):
        self.radio = radio
        self.buttons = buttons
        self.device = device
        self.state = self.STATE_HOME
        self.menu_index = 0
        self.setup_index = 0  # highlight cursor for S6 Setup Menu (10-06)
        self.info_heading = "Radio Info"
        self.info_fields: list[tuple[str, str]] = []
        self.info_scroll = 0
        self.error_heading = ""
        self.error_body: list[str] = []
        self.error_return_state = self.STATE_HOME
        # Upload-flow state, wired by 08-06-PLAN.md:
        self.pending_firmware_path = None
        self.pending_serial = None
        self.pending_info = None
        self.result_heading = ""
        self.result_body: list[str] = []
        self.result_variant = "success"
        self._progress_sent = 0
        self._progress_total = 0
        self.learn_role = None  # "confirm" or "cancel" (set by _enter_learn_capture)
        self.learn_conflict = None  # (conflict_label, other_role) tuple or None (D-10)

    def run(self) -> None:
        """Main appliance loop (systemd ExecStart target, D-10). Renders the
        current screen, waits for the next input event, dispatches to the
        matching handler, loops until the process is killed."""
        while True:
            self._render()
            self._step()

    def _radio_connected(self) -> bool:
        try:
            self.radio.find_radio()
            return True
        except RuntimeError:
            return False

    def _render(self) -> None:
        if self.state == self.STATE_HOME:
            pi_display.render_frame(
                self.device,
                lambda d: pi_display.render_home_menu(
                    d, self._radio_connected(), self.menu_index
                ),
            )
        elif self.state in (self.STATE_RADIO_INFO, self.STATE_DIAGNOSTICS):
            pi_display.render_frame(
                self.device,
                lambda d: pi_display.render_field_list(
                    d, self.info_heading, self.info_fields, self.info_scroll
                ),
            )
        elif self.state == self.STATE_ERROR:
            pi_display.render_frame(
                self.device,
                lambda d: pi_display.render_error(
                    d, self.error_heading, self.error_body
                ),
            )
        elif self.state == self.STATE_UPLOAD_CONFIRM:
            confirm_label = pi_config.BUTTON_PIN_LABELS[self.buttons.confirm_pin()]
            cancel_label = pi_config.BUTTON_PIN_LABELS[self.buttons.cancel_pin()]
            pi_display.render_frame(
                self.device,
                lambda d: pi_display.render_upload_confirm(
                    d,
                    self.pending_firmware_path.name,
                    self.pending_firmware_path.stat().st_size,
                    self.pending_serial,
                    confirm_label,
                    cancel_label,
                ),
            )
        elif self.state == self.STATE_NO_FIRMWARE:
            pi_display.render_frame(
                self.device, lambda d: pi_display.render_no_firmware(d)
            )
        elif self.state == self.STATE_UPLOAD_PROGRESS:
            pct = (
                int(self._progress_sent / self._progress_total * 100)
                if getattr(self, "_progress_total", 0)
                else 0
            )
            pi_display.render_frame(
                self.device,
                lambda d: pi_display.render_progress(
                    d, pct, self._progress_sent, self._progress_total, self.pending_serial
                ),
            )
        elif self.state == self.STATE_UPLOAD_RESULT:
            pi_display.render_frame(
                self.device,
                lambda d: pi_display.render_result(
                    d, self.result_heading, self.result_body, self.result_variant
                ),
            )
        elif self.state == self.STATE_SETUP:
            confirm_label = pi_config.BUTTON_PIN_LABELS[self.buttons.confirm_pin()]
            cancel_label = pi_config.BUTTON_PIN_LABELS[self.buttons.cancel_pin()]
            pi_display.render_frame(
                self.device,
                lambda d: pi_display.render_setup_menu(d, confirm_label, cancel_label, self.setup_index),
            )
        elif self.state == self.STATE_LEARN_CAPTURE:
            role_upper = self.learn_role.upper()
            if self.learn_conflict is not None:
                conflict_label, other_role = self.learn_conflict
                pi_display.render_frame(
                    self.device,
                    lambda d: pi_display.render_learn_capture(
                        d, role_upper, conflict_label=conflict_label, other_role=other_role
                    ),
                )
            else:
                pi_display.render_frame(
                    self.device,
                    lambda d: pi_display.render_learn_capture(d, role_upper),
                )
        elif self.state == self.STATE_RESET_FEEDBACK:
            pi_display.render_frame(
                self.device,
                lambda d: pi_display.render_reset_feedback(d),
            )
        elif self.state == self.STATE_POWER_OFF_CONFIRM:
            confirm_label = pi_config.BUTTON_PIN_LABELS[self.buttons.confirm_pin()]
            cancel_label = pi_config.BUTTON_PIN_LABELS[self.buttons.cancel_pin()]
            pi_display.render_frame(
                self.device,
                lambda d: pi_display.render_power_off_confirm(d, confirm_label, cancel_label),
            )
        elif self.state == self.STATE_SHUTTING_DOWN:
            pi_display.render_frame(
                self.device,
                lambda d: pi_display.render_shutting_down(d),
            )
        else:
            raise NotImplementedError(f"_render: unhandled state {self.state!r}")

    def _step(self) -> None:
        if self.state == self.STATE_HOME:
            self._handle_home_input()
        elif self.state in (self.STATE_RADIO_INFO, self.STATE_DIAGNOSTICS):
            self._handle_scrollable_input()
        elif self.state == self.STATE_ERROR:
            self._handle_error_input()
        elif self.state == self.STATE_UPLOAD_CONFIRM:
            self._handle_upload_confirm_input()
        elif self.state == self.STATE_NO_FIRMWARE:
            self._handle_no_firmware_input()
        elif self.state == self.STATE_UPLOAD_PROGRESS:
            pass
        elif self.state == self.STATE_UPLOAD_RESULT:
            self._handle_upload_result_input()
        elif self.state == self.STATE_SETUP:
            self._handle_setup_input()
        elif self.state == self.STATE_LEARN_CAPTURE:
            self._handle_learn_capture()
        elif self.state == self.STATE_RESET_FEEDBACK:
            self._handle_reset_feedback()
        elif self.state == self.STATE_POWER_OFF_CONFIRM:
            self._handle_power_off_confirm_input()
        elif self.state == self.STATE_SHUTTING_DOWN:
            self._handle_shutting_down()
        else:
            raise NotImplementedError(f"_step: unhandled state {self.state!r}")

    def _handle_home_input(self) -> None:
        pressed = self._poll_nav_input()
        if pressed == "down":
            self.menu_index = (self.menu_index + 1) % len(pi_display.HOME_MENU_ITEMS)
        elif pressed == "up":
            self.menu_index = (self.menu_index - 1) % len(pi_display.HOME_MENU_ITEMS)
        elif pressed == "a":
            if self.menu_index == 0:
                self._enter_upload()
            elif self.menu_index == 1:
                self._enter_radio_info()
            elif self.menu_index == 2:
                self._enter_diagnostics()
            elif self.menu_index == 3:
                self.state = self.STATE_SETUP
                self.setup_index = 0  # reset highlight to first Setup row
            elif self.menu_index == 4:
                self.state = self.STATE_POWER_OFF_CONFIRM

    def _handle_setup_input(self) -> None:
        """S6 Setup Menu input handler. Mirrors _handle_home_input's nav style
        over 3 rows; Cancel returns to Home (10-UI-SPEC.md S6)."""
        pressed = self._poll_nav_input()  # 'up'/'down'/'a'/None (mapping-aware)
        if pressed == "down":
            self.setup_index = (self.setup_index + 1) % 3
        elif pressed == "up":
            self.setup_index = (self.setup_index - 1) % 3
        elif pressed == "a":
            if self.setup_index == 0:
                self._enter_learn_capture("confirm")
            elif self.setup_index == 1:
                self._enter_learn_capture("cancel")
            elif self.setup_index == 2:
                self.buttons.reset_to_defaults()
                self.state = self.STATE_RESET_FEEDBACK
        elif self.buttons.cancel_pressed():
            self.state = self.STATE_HOME

    def _enter_learn_capture(self, role: str) -> None:
        """Transition to S6a Learn Capture for the given role ('confirm'/'cancel')."""
        self.learn_role = role
        self.learn_conflict = None
        self.state = self.STATE_LEARN_CAPTURE

    def _handle_learn_capture(self) -> None:
        """S6a — single-shot poll over ONLY the six action buttons (D-pad ignored,
        per 10-UI-SPEC.md Physical Input Contract and D-05). First pressed pin is
        passed to _apply_capture for validation and persistence."""
        for pin in self.buttons.action_button_pins():
            if self.buttons._action_buttons[pin].is_pressed:
                time.sleep(NAV_POLL_INTERVAL_S)
                self._apply_capture(pin)
                return

    def _apply_capture(self, pin: int) -> None:
        """Validate a captured pin and apply + persist if distinct from the other
        role's current pin (D-10). Conflict → set learn_conflict and stay in S6a.
        Valid → call set_mapping, clear learn_conflict, return to S6."""
        if self.learn_role == "confirm":
            other_pin = self.buttons.cancel_pin()
            other_role_name = "CANCEL"
        else:
            other_pin = self.buttons.confirm_pin()
            other_role_name = "CONFIRM"

        if pin != other_pin:
            # Valid capture: apply + persist immediately (D-06)
            self.buttons.set_mapping(self.learn_role, pin)
            self.learn_conflict = None
            self.state = self.STATE_SETUP
        else:
            # D-10 conflict: re-prompt without changing state or persisting
            self.learn_conflict = (pi_config.BUTTON_PIN_LABELS[pin], other_role_name)
            # state stays STATE_LEARN_CAPTURE

    def _handle_reset_feedback(self) -> None:
        """S6b — auto-transition: render has already shown the feedback frame;
        sleep 1.2s then return to S6 Setup Menu (10-UI-SPEC.md Device Canvas
        auto-transition table)."""
        time.sleep(1.2)
        self.state = self.STATE_SETUP

    def _poll_nav_input(self) -> str | None:
        """Single-shot poll (checked once per _step() call, not blocking) for
        D-pad Up/Down or the mapped Confirm button (D-12). Returns one of 'up',
        'down', 'a', or None."""
        if self.buttons.dpad_up.is_pressed:
            time.sleep(NAV_POLL_INTERVAL_S)
            return "up"
        if self.buttons.dpad_down.is_pressed:
            time.sleep(NAV_POLL_INTERVAL_S)
            return "down"
        if self.buttons.confirm_pressed():
            time.sleep(NAV_POLL_INTERVAL_S)
            return "a"
        return None

    def _enter_error(self, exc: Exception, return_state: str) -> None:
        heading, body = _classify_error(exc)
        self.error_heading = heading
        self.error_body = body
        self.error_return_state = return_state
        self.state = self.STATE_ERROR

    def _handle_error_input(self) -> None:
        if self.buttons.confirm_pressed() or self.buttons.cancel_pressed():
            self.state = self.error_return_state

    def _enter_upload(self) -> None:
        try:
            path = get_active_firmware_path()
        except NoActiveFirmwareError:
            self.state = self.STATE_NO_FIRMWARE
            return

        result = validate_hcpa_file(str(path))
        if not result.ok:
            self.error_heading = "Firmware Invalid"
            self.error_body = [f"Active file failed", f"validation: {result.reason}"]
            self.error_return_state = self.STATE_HOME
            self.state = self.STATE_ERROR
            return

        try:
            info = self.radio.connect()
        except Exception as e:
            self._enter_error(e, return_state=self.STATE_HOME)
            return

        self.pending_firmware_path = path
        self.pending_info = info
        self.pending_serial = info["serial_num"]
        self.state = self.STATE_UPLOAD_CONFIRM

    def _handle_upload_confirm_input(self) -> None:
        # D-05 hard gate: this is the ONLY call site for the PiButtons physical
        # confirm-blocking method below. No touch handler exists anywhere in
        # this class, so a True result can only ever come from button A.
        confirmed = self.buttons.wait_for_confirm(timeout=None)
        if confirmed:
            self.state = self.STATE_UPLOAD_PROGRESS
            self._run_upload()
        else:
            self.radio.close()
            self.state = self.STATE_HOME

    def _handle_no_firmware_input(self) -> None:
        if self.buttons.confirm_pressed() or self.buttons.cancel_pressed():
            self.state = self.STATE_HOME

    def _on_upload_progress(self, sent: int, total: int) -> None:
        self._progress_sent = sent
        self._progress_total = total

    def _run_upload(self) -> None:
        path = self.pending_firmware_path
        filename = path.name
        total = os.path.getsize(path)
        self._progress_sent = 0
        self._progress_total = total

        try:
            self.radio.send_file(str(path), on_progress=self._on_upload_progress)
        except RuntimeError as e:
            msg = str(e).lower()
            if "disconnect" in msg:
                heading, body = "Radio Disconnected", ["USB cable unplugged", "during upload.", "Reconnect, retry."]
            elif "timeout" in msg or "stopped responding" in msg:
                heading, body = "Radio Not Responding", ["Radio timed out", "during upload.", "Check cable, retry."]
            else:
                pct = int(self._progress_sent / total * 100) if total else 0
                heading, body = "Upload Failed", [f"Failed at {pct}%", f"({self._progress_sent}/{total} bytes)", "Do NOT power-cycle.", "Reconnect, retry."]
            self.result_heading = heading
            self.result_body = body
            self.result_variant = "error"
            audit_trail.record_upload_attempt(
                serial_num=self.pending_serial, filename=filename,
                filesize_bytes=total, status="failed", exit_code=2,
                error_message=str(e),
            )
            self.radio.close()
            self.state = self.STATE_UPLOAD_RESULT
            return

        try:
            self.radio.verify(self.pending_info)
        except protocol.VerificationError as ve:
            mode_copy = {
                protocol.VERIFY_FAILURE_SERIAL_MISMATCH: ("Verify Failed", ["Radio serial changed.", "Do NOT power-cycle.", "Reconnect, retry."]),
                protocol.VERIFY_FAILURE_STATUS_TIMEOUT: ("Verify Failed", ["No response after", "upload. Do NOT", "power-cycle. Retry."]),
                protocol.VERIFY_FAILURE_POST_EOF_TIMEOUT: ("Verify Failed", ["No response after", "upload. Do NOT", "power-cycle. Retry."]),
                protocol.VERIFY_FAILURE_ANOMALOUS_RESPONSE: ("Verify Failed", ["Radio reported", "failure. Do NOT", "power-cycle. Retry."]),
                protocol.VERIFY_FAILURE_MALFORMED_XML: ("Verify Failed", ["Could not read radio", "status. Do NOT", "power-cycle. Retry."]),
            }
            self.result_heading, self.result_body = mode_copy.get(
                ve.mode, ("Verify Failed", [str(ve)[:24]])
            )
            self.result_variant = "error"
            audit_trail.record_upload_attempt(
                serial_num=self.pending_serial, filename=filename,
                filesize_bytes=total, status="failed", exit_code=3,
                error_message=f"Verification failed: {ve.mode}",
            )
            self.radio.close()
            self.state = self.STATE_UPLOAD_RESULT
            return

        frequency = self.pending_info.get("frequency")
        freq_str = f"{frequency / 1_000_000:.1f} MHz" if frequency else "unavailable"
        self.result_heading = "Upload Complete"
        self.result_body = [filename, f"{total} bytes -> {self.pending_serial}", f"@ {freq_str}"]
        self.result_variant = "success"
        audit_trail.record_upload_attempt(
            serial_num=self.pending_serial, filename=filename,
            filesize_bytes=total, status="success", exit_code=0,
            error_message=None,
        )
        self.radio.close()
        self.state = self.STATE_UPLOAD_RESULT

    def _handle_upload_result_input(self) -> None:
        if self.buttons.confirm_pressed() or self.buttons.cancel_pressed():
            self.state = self.STATE_HOME

    def _handle_power_off_confirm_input(self) -> None:
        """S7 Power Off Confirm — reuses the single D-05 gate (single-gate discipline,
        decision 43). Confirm → S7a; Cancel → HOME. No bespoke poll loop."""
        confirmed = self.buttons.wait_for_confirm(timeout=None)
        if confirmed:
            self.state = self.STATE_SHUTTING_DOWN
        else:
            self.state = self.STATE_HOME

    def _handle_shutting_down(self) -> None:
        """S7a — S7a frame already rendered by _render; now halt (D-16/D-17).
        pi_power is monkeypatched in tests so the dev host never actually halts."""
        pi_power.poweroff()

    def _enter_radio_info(self) -> None:
        try:
            info = self.radio.connect()
        except Exception as e:
            self._enter_error(e, return_state=self.STATE_HOME)
            return
        finally:
            self.radio.close()
        self.info_heading = "Radio Info"
        self.info_fields = _build_info_fields(info)
        self.info_scroll = 0
        self.state = self.STATE_RADIO_INFO

    def _enter_diagnostics(self) -> None:
        self.info_heading = "Diagnostics"
        self.info_fields = _build_diagnostics_fields()
        self.info_scroll = 0
        self.state = self.STATE_DIAGNOSTICS

    def _handle_scrollable_input(self) -> None:
        pressed = self._poll_nav_input_with_b()
        if pressed == "down":
            self.info_scroll = min(
                self.info_scroll + 1, max(0, len(self.info_fields) - 1)
            )
        elif pressed == "up":
            self.info_scroll = max(self.info_scroll - 1, 0)
        elif pressed == "b":
            self.state = self.STATE_HOME

    def _poll_nav_input_with_b(self) -> str | None:
        if self.buttons.dpad_up.is_pressed:
            time.sleep(NAV_POLL_INTERVAL_S)
            return "up"
        if self.buttons.dpad_down.is_pressed:
            time.sleep(NAV_POLL_INTERVAL_S)
            return "down"
        if self.buttons.cancel_pressed():
            time.sleep(NAV_POLL_INTERVAL_S)
            return "b"
        return None


def main() -> int:
    """Console-script entry point (spr-tool-pi). Constructs dependencies,
    runs the appliance loop, and always releases GPIO/USB resources on exit."""
    radio = SPRRadio()
    buttons = PiButtons()
    device = pi_display.create_device()
    app = PiApp(radio, buttons, device)
    try:
        app.run()
    finally:
        buttons.close()
        radio.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
