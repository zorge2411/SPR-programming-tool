import sys

import pytest
from PIL import Image, ImageDraw

from spr_tool import pi_display


class FakeDevice:
    def __init__(self):
        self.displayed_images = []

    def display(self, image):
        self.displayed_images.append(image)


def _canvas():
    image = Image.new("RGB", (240, 240), pi_display.COLOR_BG)
    return image, ImageDraw.Draw(image)


def test_truncate_filename_short_unchanged():
    assert pi_display._truncate_filename("short.hcpa") == "short.hcpa"


def test_truncate_filename_long_is_truncated_to_max_chars():
    long_name = "a_very_long_firmware_filename_that_exceeds_limit.hcpa"
    result = pi_display._truncate_filename(long_name, max_chars=20)

    assert len(result) <= 20
    assert "..." in result


def test_truncate_filename_marker_is_mid_string():
    long_name = "a_very_long_firmware_filename_that_exceeds_limit.hcpa"
    result = pi_display._truncate_filename(long_name, max_chars=20)

    assert not result.startswith("...")
    assert not result.endswith("...")


@pytest.mark.parametrize(
    "render_call",
    [
        lambda draw: pi_display.render_home_menu(draw, True, 0),
        lambda draw: pi_display.render_home_menu(draw, False, 4),
        lambda draw: pi_display.render_upload_confirm(draw, "f.hcpa", 586733, "046932", "Start", "Select"),
        lambda draw: pi_display.render_no_firmware(draw),
        lambda draw: pi_display.render_progress(draw, 42, 246000, 586733, "046932"),
        lambda draw: pi_display.render_result(draw, "Upload Complete", ["ok"], "success"),
        lambda draw: pi_display.render_result(draw, "Upload Failed", ["bad"], "error"),
        lambda draw: pi_display.render_field_list(draw, "Radio Info", [("Serial", "046932")], 0),
        lambda draw: pi_display.render_error(draw, "Radio Not Found", ["Check cable"]),
        # S6 Setup Menu
        lambda draw: pi_display.render_setup_menu(draw, "A", "B", 0),
        lambda draw: pi_display.render_setup_menu(draw, "Start", "Select", 2),
        # S6a Learn Capture — normal and conflict variants
        lambda draw: pi_display.render_learn_capture(draw, "CONFIRM"),
        lambda draw: pi_display.render_learn_capture(draw, "CANCEL", conflict_label="Select", other_role="CONFIRM"),
        # S6b Setup Reset Feedback
        lambda draw: pi_display.render_reset_feedback(draw),
        # S7 Power Off Confirm
        lambda draw: pi_display.render_power_off_confirm(draw, "A", "B"),
        # S7a Shutting Down
        lambda draw: pi_display.render_shutting_down(draw),
    ],
)
def test_render_functions_do_not_raise(render_call):
    _, draw = _canvas()
    render_call(draw)  # must not raise


def test_render_result_success_and_error_use_different_heading_colors(monkeypatch):
    fills = []
    original_text = ImageDraw.ImageDraw.text

    def spy_text(self, xy, text, fill=None, **kwargs):
        fills.append((text, fill))
        return original_text(self, xy, text, fill=fill, **kwargs)

    monkeypatch.setattr(ImageDraw.ImageDraw, "text", spy_text)

    _, draw = _canvas()
    pi_display.render_result(draw, "Upload Complete", ["ok"], "success")
    success_heading_fill = next(fill for text, fill in fills if text == "Upload Complete")

    fills.clear()
    _, draw = _canvas()
    pi_display.render_result(draw, "Upload Failed", ["bad"], "error")
    error_heading_fill = next(fill for text, fill in fills if text == "Upload Failed")

    assert success_heading_fill == pi_display.COLOR_SUCCESS
    assert error_heading_fill == pi_display.COLOR_ERROR
    assert success_heading_fill != error_heading_fill


def test_render_frame_calls_device_display_once():
    device = FakeDevice()

    pi_display.render_frame(device, lambda draw: pi_display.render_no_firmware(draw))

    assert len(device.displayed_images) == 1
    assert device.displayed_images[0].size == (240, 240)


def test_module_does_not_import_luma_at_module_level():
    assert "luma" not in sys.modules or not any(
        m.startswith("luma") and m in sys.modules for m in ["luma.core", "luma.lcd"]
    )


# ---------------------------------------------------------------------------
# Phase 10-04 new tests
# ---------------------------------------------------------------------------

def test_home_menu_has_five_items_setup_and_power_off_last():
    """D-13/D-14: Home Menu must have exactly 5 ordered items — Setup 4th, Power Off last."""
    assert pi_display.HOME_MENU_ITEMS == [
        "Upload Firmware",
        "Radio Info",
        "Diagnostics",
        "Setup",
        "Power Off",
    ]


def test_learn_capture_conflict_uses_error_color(monkeypatch):
    """D-10: Learn Capture conflict re-prompt must use COLOR_ERROR for the body text."""
    fills = []
    original_text = ImageDraw.ImageDraw.text

    def spy_text(self, xy, text, fill=None, **kwargs):
        fills.append((text, fill))
        return original_text(self, xy, text, fill=fill, **kwargs)

    monkeypatch.setattr(ImageDraw.ImageDraw, "text", spy_text)

    _, draw = _canvas()
    pi_display.render_learn_capture(draw, "CANCEL", conflict_label="Select", other_role="CONFIRM")

    assert pi_display.COLOR_ERROR in [fill for _, fill in fills], (
        "Conflict re-prompt must render text in COLOR_ERROR"
    )


def test_power_off_confirm_warning_is_error_color(monkeypatch):
    """S7: Power Off Confirm destructive warning lines must use COLOR_ERROR."""
    fills = []
    original_text = ImageDraw.ImageDraw.text

    def spy_text(self, xy, text, fill=None, **kwargs):
        fills.append((text, fill))
        return original_text(self, xy, text, fill=fill, **kwargs)

    monkeypatch.setattr(ImageDraw.ImageDraw, "text", spy_text)

    _, draw = _canvas()
    pi_display.render_power_off_confirm(draw, "A", "B")

    warning_fills = [fill for text, fill in fills if "shut down" in text]
    assert warning_fills, "Expected 'This will shut down' body text to be rendered"
    assert warning_fills[0] == pi_display.COLOR_ERROR, (
        f"Warning line fill must be COLOR_ERROR, got {warning_fills[0]!r}"
    )
