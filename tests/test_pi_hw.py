"""Hardware-free unit tests for scripts/test_pi_hw.py (09-VALIDATION.md Wave 0).

scripts/ is deliberately not a package (D-04), so the script is loaded by path
under the alias 'spr_hw_probe' -- this also avoids any pytest module-name
collision with this test file's own basename.
"""
import importlib.util
from pathlib import Path

import pytest
from gpiozero.exc import GPIOZeroError

from spr_tool import pi_config, pi_display

_SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "test_pi_hw.py"
_spec = importlib.util.spec_from_file_location("spr_hw_probe", _SCRIPT_PATH)
hw = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hw)


class FakeButton:
    """Stand-in for gpiozero.Button -- no real GPIO (mirrors
    tests/test_pi_buttons.py's FakeButton, STATE.md decision 36)."""

    def __init__(self, pin, bounce_time=None, pull_up=True):
        self.pin = pin
        self.bounce_time = bounce_time
        self.pull_up = pull_up
        self.is_pressed = False
        self.closed = False

    def close(self):
        self.closed = True


class RecordingDraw:
    """Minimal ImageDraw stand-in capturing every text() call, so layout can be
    asserted without a real canvas. Supports exactly the three methods
    pi_display's helpers use: text(), rectangle(), textlength()."""

    def __init__(self):
        self.texts = []

    def text(self, xy, text, font=None, fill=None):
        self.texts.append((xy, text, fill))

    def rectangle(self, *args, **kwargs):
        pass

    def textlength(self, text, font=None):
        return len(text) * 7


def _factory_failing_on(bad_pins):
    def factory(pin, bounce_time=None, pull_up=True):
        if pin in bad_pins:
            raise GPIOZeroError(f"pin {pin} in use")
        return FakeButton(pin, bounce_time=bounce_time, pull_up=pull_up)

    return factory


def test_scan_skips_unavailable_pin():
    buttons, skipped = hw.build_buttons(
        hw.CANDIDATE_PINS, button_factory=_factory_failing_on({23})
    )

    assert 23 not in buttons
    assert len(buttons) == len(hw.CANDIDATE_PINS) - 1
    assert [pin for pin, _reason in skipped] == [23]


class _FakeLgpioError(Exception):
    """Mimics lgpio.error, which is a plain Exception subclass -- NOT a
    GPIOZeroError. On the real Pi's lgpio backend, claiming an already-owned pin
    (e.g. 23, held by the display's DC line) raises this, and the original
    GPIOZeroError-only guard let it crash the whole scan (found on hardware
    2026-07-31)."""


def _factory_raising(exc_type, bad_pins):
    def factory(pin, bounce_time=None, pull_up=True):
        if pin in bad_pins:
            raise exc_type(f"GPIO busy: {pin}")
        return FakeButton(pin, bounce_time=bounce_time, pull_up=pull_up)

    return factory


def test_scan_skips_pin_raising_non_gpiozero_error():
    """Regression (09-02): a raw lgpio-style error on one pin must be skipped and
    the remaining candidates must still construct -- the scan never crashes
    (D-01), regardless of the exception class the pin factory raises."""
    buttons, skipped = hw.build_buttons(
        hw.CANDIDATE_PINS, button_factory=_factory_raising(_FakeLgpioError, {23})
    )

    assert 23 not in buttons
    assert len(buttons) == len(hw.CANDIDATE_PINS) - 1
    assert [pin for pin, _reason in skipped] == [23]
    assert "_FakeLgpioError" in skipped[0][1]


def test_edge_detection_dedupes_held_press():
    btn = FakeButton(5)
    buttons = {5: btn}
    last = set()

    btn.is_pressed = True
    new, last = hw.detect_new_presses(buttons, last)
    assert new == [5]

    new, last = hw.detect_new_presses(buttons, last)
    assert new == []            # still held -- no second edge

    btn.is_pressed = False
    new, last = hw.detect_new_presses(buttons, last)
    assert new == []

    btn.is_pressed = True
    new, last = hw.detect_new_presses(buttons, last)
    assert new == [5]           # re-press -- new edge


def test_readout_uses_pi_display_helpers(monkeypatch):
    calls = {"heading": [], "body": [], "footer": []}
    monkeypatch.setattr(
        pi_display, "_draw_heading_bar",
        lambda draw, text, color=pi_display.COLOR_TEXT: calls["heading"].append(text),
    )
    monkeypatch.setattr(
        pi_display, "_draw_body_lines",
        lambda draw, lines, start_y, color=pi_display.COLOR_TEXT,
        line_height=pi_display.BODY_LINE_HEIGHT: (
            calls["body"].append((lines, color)) or start_y + line_height
        ),
    )
    monkeypatch.setattr(
        pi_display, "_draw_footer_hint",
        lambda draw, segments: calls["footer"].append(segments),
    )

    hw.draw_scan_readout(RecordingDraw(), [(1, 5), (2, 6)], 12, 13, 1)

    assert calls["heading"] == ["GPIO Pin Scan"]
    assert len(calls["body"]) == 2          # one call per history row
    assert len(calls["footer"]) == 1


def test_build_buttons_defaults_to_config_bounce_time():
    buttons, skipped = hw.build_buttons([5, 6], button_factory=FakeButton)

    assert skipped == []
    assert all(b.bounce_time == pi_config.BUTTON_BOUNCE_TIME_S for b in buttons.values())
    assert all(b.pull_up is True for b in buttons.values())


def test_readout_history_capped_at_five_rows():
    confirmed = [(i, i + 2) for i in range(1, 9)]   # 8 presses
    draw = RecordingDraw()

    hw.draw_scan_readout(draw, confirmed, 13, 13, 0)

    history = [t for _xy, t, _fill in draw.texts if t.startswith("#")]
    assert len(history) == hw.MAX_HISTORY_ROWS == 5
    assert history[0] == "#8 pin 10"                # newest drawn first
    assert history[-1] == "#4 pin 6"


def test_readout_shows_waiting_placeholder_before_first_press():
    draw = RecordingDraw()

    hw.draw_scan_readout(draw, [], 13, 13, 0)

    rendered = [t for _xy, t, _fill in draw.texts]
    assert "-- waiting --" in rendered
    assert not [t for t in rendered if t.startswith("#")]


def test_format_summary_lists_presses_in_press_order():
    out = hw.format_summary([(1, 5), (2, 6)])

    assert "seq  BCM pin" in out
    assert out.index("  1  5") < out.index("  2  6")


def test_format_summary_handles_no_presses():
    assert "(no presses detected)" in hw.format_summary([])


def test_parse_args_defaults_to_candidate_pins():
    args = hw.parse_args([])

    assert args.pin_list == hw.CANDIDATE_PINS
    assert args.pull_down is False
    assert args.dc is None
    assert args.rst is None
    assert args.no_display is False


def test_parse_args_pins_override_and_pull_down():
    args = hw.parse_args(["--pins", "5,6, 13", "--pull-down", "--dc", "25"])

    assert args.pin_list == [5, 6, 13]
    assert args.pull_down is True
    assert args.dc == 25


def test_pi_config_has_no_placeholder_language():
    """D-08: the hardware checkpoint removed every guess from pi_config.py."""
    source = Path(pi_config.__file__).read_text(encoding="utf-8")

    assert "placeholder, hardware-gated" not in source
    assert "TBD" not in source
    assert "CONFIRMED against the physical unit" in source


def test_pi_config_gpio_pins_are_unique():
    """The GPIO-23 class of bug (09-RESEARCH.md Pitfall 1): no two constants may
    claim the same BCM pin -- a display DC line cannot also be a button input."""
    pins = [
        pi_config.BUTTON_A_PIN,
        pi_config.BUTTON_B_PIN,
        pi_config.BUTTON_X_PIN,
        pi_config.BUTTON_Y_PIN,
        pi_config.BUTTON_START_PIN,
        pi_config.BUTTON_SELECT_PIN,
        pi_config.DPAD_UP_PIN,
        pi_config.DPAD_DOWN_PIN,
        pi_config.DPAD_LEFT_PIN,
        pi_config.DPAD_RIGHT_PIN,
        pi_config.DISPLAY_GPIO_DC,
        pi_config.DISPLAY_GPIO_RST,
    ]
    assigned = [p for p in pins if p is not None]

    assert len(set(assigned)) == len(assigned), f"duplicate BCM pin in {assigned}"


def test_button_pins_never_collide_with_spi_bus():
    """09-RESEARCH.md Pattern 3: BCM 7/8/9/10/11 are SPI0 (CE1/CE0/MISO/MOSI/
    SCLK) and belong to the display bus -- never to a button."""
    spi_pins = {7, 8, 9, 10, 11}
    button_pins = {
        pi_config.BUTTON_A_PIN,
        pi_config.BUTTON_B_PIN,
        pi_config.BUTTON_X_PIN,
        pi_config.BUTTON_Y_PIN,
        pi_config.BUTTON_START_PIN,
        pi_config.BUTTON_SELECT_PIN,
        pi_config.DPAD_UP_PIN,
        pi_config.DPAD_DOWN_PIN,
        pi_config.DPAD_LEFT_PIN,
        pi_config.DPAD_RIGHT_PIN,
    }

    assert not (button_pins & spi_pins)


def test_button_pin_labels_cover_all_six_action_pins():
    """10-UI-SPEC.md: BUTTON_PIN_LABELS must map every action-button BCM pin to
    its printed HAT label so screens show 'Confirm: A' not 'Confirm: 21'."""
    assert set(pi_config.BUTTON_PIN_LABELS) == {21, 20, 15, 12, 19, 26}
