"""Screen rendering for the Pi appliance UI (08-UI-SPEC.md Design Contract).

Drawing is done via `luma.lcd`'s st7789 device driver pushing a Pillow canvas
over SPI (08-RESEARCH.md Standard Stack). Every render_* function below is a
PURE function of (draw, ...data) -> None — no hardware access, no SPI, no
gpiozero — so it is fully unit-testable on any machine with Pillow installed.
Only create_device() and render_frame() touch real hardware, and only when
actually called (lazy import, never at module import time).
"""
from PIL import Image, ImageDraw, ImageFont

from spr_tool import pi_config

# --- Color palette (08-UI-SPEC.md Color section) ----------------------------
COLOR_BG = "#0D0D0D"          # Dominant (60%) — screen background, every screen
COLOR_ROW_BG = "#1E1E1E"      # Secondary (30%) — row cards, progress-bar track
COLOR_ACCENT = "#29B6F6"      # Accent (10%) — selected row, progress fill, A=hint
COLOR_ERROR = "#E53935"       # Destructive/Error — warnings, all failure screens
COLOR_SUCCESS = "#43A047"     # Success — Upload Complete heading/readout
COLOR_TEXT = "#FFFFFF"        # Text (primary)
COLOR_TEXT_MUTED = "#9E9E9E"  # Text (muted) — unselected rows, secondary captions

# --- Spacing scale (08-UI-SPEC.md Spacing Scale, px) -------------------------
SPACE_XS = 4
SPACE_SM = 8     # safe margin from bezel
SPACE_MD = 16
SPACE_LG = 24    # menu row height / footer bar height
SPACE_XL = 32

SAFE_MARGIN = SPACE_SM
MENU_ROW_HEIGHT = SPACE_LG
FOOTER_HEIGHT = SPACE_LG
TITLE_BAR_HEIGHT = SPACE_XL
CONTENT_TOP = TITLE_BAR_HEIGHT + SPACE_SM

# --- Typography (08-UI-SPEC.md Typography, px) -------------------------------
FONT_DIR = "/usr/share/fonts/truetype/dejavu"
SIZE_DISPLAY = 28   # Bold — large glanceable readouts (%, OK/FAIL)
SIZE_HEADING = 20   # Bold — screen title bar
SIZE_BODY = 14      # Regular — list rows, message text
SIZE_LABEL = 11     # Regular — footer hints, secondary captions

BODY_LINE_HEIGHT = int(SIZE_BODY * 1.3)   # 08-UI-SPEC.md Typography deviation note
LABEL_LINE_HEIGHT = int(SIZE_LABEL * 1.2)

HOME_MENU_ITEMS = ["Upload Firmware", "Radio Info", "Diagnostics", "Setup", "Power Off"]


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    """Load DejaVu Sans (Regular/Bold) at the given size; falls back to Pillow's
    built-in bitmap font if the apt-installed fonts-dejavu-core package is not
    present (e.g. running tests on a dev machine without that apt package)."""
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    try:
        return ImageFont.truetype(f"{FONT_DIR}/{name}", size)
    except OSError:
        return ImageFont.load_default()


def _truncate_filename(name: str, max_chars: int = 20) -> str:
    """Mid-string-ellipsis truncation for long filenames (08-UI-SPEC.md)."""
    if len(name) <= max_chars:
        return name
    keep = max_chars - 3  # reserve 3 chars for "..."
    if keep <= 0:
        return "..."[:max_chars]
    head = keep // 2 + keep % 2
    tail = keep // 2
    return f"{name[:head]}...{name[-tail:]}" if tail > 0 else f"{name[:head]}..."


def _text_width(draw, text: str, font: ImageFont.FreeTypeFont) -> float:
    """textlength() is the modern Pillow API; fall back to a rough estimate on
    very old Pillow builds that only expose textsize()/getsize()."""
    if hasattr(draw, "textlength"):
        return draw.textlength(text, font=font)
    if hasattr(font, "getlength"):
        return font.getlength(text)
    return len(text) * font.size * 0.6  # last-resort estimate


def _draw_heading_bar(draw, text: str, color: str = COLOR_TEXT) -> None:
    """Common title-bar strip shared by every non-menu screen: COLOR_ROW_BG
    background band, heading text left-aligned with the safe margin."""
    draw.rectangle((0, 0, pi_config.DISPLAY_WIDTH, TITLE_BAR_HEIGHT), fill=COLOR_ROW_BG)
    font = _font(SIZE_HEADING, bold=True)
    ty = (TITLE_BAR_HEIGHT - SIZE_HEADING) // 2
    draw.text((SAFE_MARGIN, ty), text, font=font, fill=color)


def _draw_footer_hint(draw, segments: list[tuple[str, str]]) -> None:
    """Bottom footer strip (24px, COLOR_ROW_BG) with one or more
    (text, color) segments rendered left-to-right, e.g. the
    'A=Confirm  B=Cancel' button hint."""
    y0 = pi_config.DISPLAY_HEIGHT - FOOTER_HEIGHT
    draw.rectangle((0, y0, pi_config.DISPLAY_WIDTH, pi_config.DISPLAY_HEIGHT), fill=COLOR_ROW_BG)
    font = _font(SIZE_LABEL)
    x = SAFE_MARGIN
    ty = y0 + (FOOTER_HEIGHT - SIZE_LABEL) // 2
    for text, color in segments:
        draw.text((x, ty), text, font=font, fill=color)
        x += _text_width(draw, text, font) + SPACE_SM


def _draw_body_lines(
    draw,
    lines: list[str],
    start_y: int,
    color: str = COLOR_TEXT,
    line_height: int = BODY_LINE_HEIGHT,
) -> int:
    """Draws each line of body copy starting at start_y; returns the y
    coordinate just below the last drawn line (for further layout)."""
    font = _font(SIZE_BODY)
    y = start_y
    for line in lines:
        draw.text((SAFE_MARGIN, y), line, font=font, fill=color)
        y += line_height
    return y


def create_device():
    """Construct the real luma.lcd st7789 SPI device. HARDWARE ONLY — lazy
    import so this module is importable without luma.lcd/SPI present.
    DC/RST pins and rotation come from pi_config, confirmed against the
    physical panel in Phase 9 via scripts/test_pi_hw.py."""
    from luma.core.interface.serial import spi
    from luma.lcd.device import st7789

    serial = spi(
        port=pi_config.DISPLAY_SPI_PORT,
        device=pi_config.DISPLAY_SPI_DEVICE,
        gpio_DC=pi_config.DISPLAY_GPIO_DC,
        gpio_RST=pi_config.DISPLAY_GPIO_RST,
    )
    return st7789(
        serial,
        width=pi_config.DISPLAY_WIDTH,
        height=pi_config.DISPLAY_HEIGHT,
        rotate=pi_config.DISPLAY_ROTATE,
    )


def render_home_menu(draw, radio_connected: bool, selected_index: int) -> None:
    """S0 — Home Menu. Title bar 'SPR Tool' + status dot + 5 menu rows."""
    draw.rectangle((0, 0, pi_config.DISPLAY_WIDTH, TITLE_BAR_HEIGHT), fill=COLOR_ROW_BG)
    heading_font = _font(SIZE_HEADING, bold=True)
    ty = (TITLE_BAR_HEIGHT - SIZE_HEADING) // 2
    draw.text((SAFE_MARGIN, ty), "SPR Tool", font=heading_font, fill=COLOR_TEXT)

    dot_color = COLOR_SUCCESS if radio_connected else COLOR_TEXT_MUTED
    dot_radius = 5
    dot_cx = pi_config.DISPLAY_WIDTH - SAFE_MARGIN - dot_radius
    dot_cy = TITLE_BAR_HEIGHT // 2
    draw.ellipse(
        (dot_cx - dot_radius, dot_cy - dot_radius, dot_cx + dot_radius, dot_cy + dot_radius),
        fill=dot_color,
    )

    body_font = _font(SIZE_BODY)
    row_gap = SPACE_XS
    y = CONTENT_TOP
    for i, label in enumerate(HOME_MENU_ITEMS):
        row_top = y
        row_bottom = row_top + MENU_ROW_HEIGHT - row_gap
        is_selected = i == selected_index
        draw.rectangle(
            (SAFE_MARGIN, row_top, pi_config.DISPLAY_WIDTH - SAFE_MARGIN, row_bottom),
            fill=COLOR_ROW_BG,
            outline=COLOR_ACCENT if is_selected else None,
            width=2 if is_selected else 1,
        )
        text_color = COLOR_ACCENT if is_selected else COLOR_TEXT
        text_y = row_top + (MENU_ROW_HEIGHT - row_gap - SIZE_BODY) // 2
        draw.text((SAFE_MARGIN + SPACE_SM, text_y), label, font=body_font, fill=text_color)
        y += MENU_ROW_HEIGHT


def render_upload_confirm(
    draw,
    filename: str,
    size_bytes: int,
    serial: str,
    confirm_label: str = "A",
    cancel_label: str = "B",
) -> None:
    """S1 — Upload Confirm. Heading 'Confirm Upload', destructive-red warning
    line 'Will REPLACE firmware.', footer hint dynamic per active mapping (D-12).
    confirm_label / cancel_label are resolved by the caller from pi_config.BUTTON_PIN_LABELS."""
    _draw_heading_bar(draw, "Confirm Upload")
    display_name = _truncate_filename(filename)
    lines = [display_name, f"{size_bytes} bytes -> {serial}", ""]
    y = _draw_body_lines(draw, lines, CONTENT_TOP)
    draw.text((SAFE_MARGIN, y), "Will REPLACE firmware.", font=_font(SIZE_BODY), fill=COLOR_ERROR)
    _draw_footer_hint(
        draw,
        [(f"{confirm_label}=Confirm", COLOR_ACCENT), (f"{cancel_label}=Cancel", COLOR_ERROR)],
    )


def render_no_firmware(draw) -> None:
    """S1-empty — No Firmware Set. Heading 'No Firmware Set', body
    'No active firmware\nconfigured. Set one\nvia SSH.'"""
    _draw_heading_bar(draw, "No Firmware Set")
    lines = ["No active firmware", "configured. Set one", "via SSH."]
    _draw_body_lines(draw, lines, CONTENT_TOP)


def render_progress(draw, pct: int, sent: int, total: int, serial: str) -> None:
    """S2 — Upload Progress. Heading 'Uploading...', Display-size '{pct}%'
    readout, progress bar (accent fill on COLOR_ROW_BG track), Label-size
    '{sent}/{total} bytes' + serial line."""
    _draw_heading_bar(draw, "Uploading...")

    display_font = _font(SIZE_DISPLAY, bold=True)
    y = CONTENT_TOP + SPACE_SM
    draw.text((SAFE_MARGIN, y), f"{pct}%", font=display_font, fill=COLOR_TEXT)
    y += SIZE_DISPLAY + SPACE_MD

    bar_height = SPACE_MD
    bar_x0 = SAFE_MARGIN
    bar_x1 = pi_config.DISPLAY_WIDTH - SAFE_MARGIN
    draw.rectangle((bar_x0, y, bar_x1, y + bar_height), fill=COLOR_ROW_BG)
    clamped_pct = max(0, min(pct, 100))
    fill_width = int((bar_x1 - bar_x0) * clamped_pct / 100)
    if fill_width > 0:
        draw.rectangle((bar_x0, y, bar_x0 + fill_width, y + bar_height), fill=COLOR_ACCENT)
    y += bar_height + SPACE_SM

    label_font = _font(SIZE_LABEL)
    draw.text((SAFE_MARGIN, y), f"{sent}/{total} bytes", font=label_font, fill=COLOR_TEXT_MUTED)
    y += LABEL_LINE_HEIGHT
    draw.text((SAFE_MARGIN, y), f"-> radio {serial}", font=label_font, fill=COLOR_TEXT_MUTED)


def render_result(draw, heading: str, body_lines: list[str], variant: str) -> None:
    """S3 — Upload Result (success / verify-fail / upload-fail variants).
    variant='success' -> COLOR_SUCCESS heading; variant='error' -> COLOR_ERROR
    heading. Footer hint 'Press any button to continue' always rendered."""
    color = COLOR_SUCCESS if variant == "success" else COLOR_ERROR
    _draw_heading_bar(draw, heading, color=color)
    _draw_body_lines(draw, body_lines, CONTENT_TOP, color=COLOR_TEXT)
    _draw_footer_hint(draw, [("Press any button to continue", COLOR_TEXT_MUTED)])


def render_field_list(
    draw, heading: str, fields: list[tuple[str, str]], scroll_offset: int = 0
) -> None:
    """S4 Radio Info / S5 Diagnostics — shared scrollable field-list renderer.
    ~9 visible rows at Body size (14px), label in COLOR_TEXT_MUTED, value in
    COLOR_TEXT, starting at fields[scroll_offset]."""
    _draw_heading_bar(draw, heading)
    body_font = _font(SIZE_BODY)
    row_height = BODY_LINE_HEIGHT
    max_rows = max(1, (pi_config.DISPLAY_HEIGHT - CONTENT_TOP - SAFE_MARGIN) // row_height)
    visible = fields[scroll_offset:scroll_offset + max_rows]

    y = CONTENT_TOP
    for label, value in visible:
        label_text = f"{label}:"
        draw.text((SAFE_MARGIN, y), label_text, font=body_font, fill=COLOR_TEXT_MUTED)
        label_w = _text_width(draw, label_text + " ", body_font)
        draw.text((SAFE_MARGIN + label_w, y), value, font=body_font, fill=COLOR_TEXT)
        y += row_height


def render_error(draw, heading: str, body_lines: list[str]) -> None:
    """S-ERR — Error Overlay (Radio Not Found / Access Error / Busy variants).
    Heading always COLOR_ERROR; body always COLOR_TEXT."""
    _draw_heading_bar(draw, heading, color=COLOR_ERROR)
    _draw_body_lines(draw, body_lines, CONTENT_TOP, color=COLOR_TEXT)


def render_setup_menu(draw, confirm_label: str, cancel_label: str, selected_index: int) -> None:
    """S6 — Setup Menu. Heading 'Setup', 2-line current-mapping recap, 3 action rows
    in the same bordered-card style as Home Menu. No footer strip (menu-screen convention).
    confirm_label / cancel_label are resolved from pi_config.BUTTON_PIN_LABELS by the caller."""
    _draw_heading_bar(draw, "Setup")
    body_font = _font(SIZE_BODY)

    # 2-line mapping recap (muted label + white value on same line)
    y = CONTENT_TOP
    for label_text, value_text in [("Confirm:", confirm_label), ("Cancel:", cancel_label)]:
        draw.text((SAFE_MARGIN, y), label_text, font=body_font, fill=COLOR_TEXT_MUTED)
        label_w = _text_width(draw, label_text + " ", body_font)
        draw.text((SAFE_MARGIN + label_w, y), value_text, font=body_font, fill=COLOR_TEXT)
        y += BODY_LINE_HEIGHT

    y += SPACE_SM  # gap between recap and action rows (10-UI-SPEC.md Row-budget check)

    # 3 selectable action rows — same bordered-card pattern as render_home_menu
    row_labels = ["Remap Confirm", "Remap Cancel", "Reset to Defaults"]
    row_gap = SPACE_XS
    for i, label in enumerate(row_labels):
        row_top = y
        row_bottom = row_top + MENU_ROW_HEIGHT - row_gap
        is_selected = i == selected_index
        draw.rectangle(
            (SAFE_MARGIN, row_top, pi_config.DISPLAY_WIDTH - SAFE_MARGIN, row_bottom),
            fill=COLOR_ROW_BG,
            outline=COLOR_ACCENT if is_selected else None,
            width=2 if is_selected else 1,
        )
        text_color = COLOR_ACCENT if is_selected else COLOR_TEXT
        text_y = row_top + (MENU_ROW_HEIGHT - row_gap - SIZE_BODY) // 2
        draw.text((SAFE_MARGIN + SPACE_SM, text_y), label, font=body_font, fill=text_color)
        y += MENU_ROW_HEIGHT


def render_learn_capture(
    draw, role: str, conflict_label: str = None, other_role: str = None
) -> None:
    """S6a — Learn Capture. role is 'CONFIRM' or 'CANCEL'.
    Normal prompt when conflict_label is None; conflict re-prompt (COLOR_ERROR) when
    conflict_label / other_role are provided (D-10 invariant re-prompt after invalid capture)."""
    heading = "Remap Confirm" if role == "CONFIRM" else "Remap Cancel"
    _draw_heading_bar(draw, heading)

    if conflict_label is None:
        # Normal state: plain prompt
        lines = ["Press the button", f"you want for {role}."]
        _draw_body_lines(draw, lines, CONTENT_TOP, color=COLOR_TEXT)
    else:
        # Conflict state: re-prompt in COLOR_ERROR
        lines = [f"{conflict_label} is already", f"{other_role}.", "Press another button."]
        _draw_body_lines(draw, lines, CONTENT_TOP, color=COLOR_ERROR)

    _draw_footer_hint(draw, [("Press any action button", COLOR_TEXT_MUTED)])


def render_reset_feedback(draw) -> None:
    """S6b — Setup Reset Feedback. Heading and first body line in COLOR_SUCCESS;
    second body line (default mapping reminder) in COLOR_TEXT. No footer.
    Auto-transitions after 1.2s (handled by caller in pi_ui, not here)."""
    _draw_heading_bar(draw, "Setup", color=COLOR_SUCCESS)
    body_font = _font(SIZE_BODY)
    y = CONTENT_TOP
    draw.text((SAFE_MARGIN, y), "Reset to defaults.", font=body_font, fill=COLOR_SUCCESS)
    y += BODY_LINE_HEIGHT
    draw.text((SAFE_MARGIN, y), "Confirm: A  Cancel: B", font=body_font, fill=COLOR_TEXT)


def render_power_off_confirm(draw, confirm_label: str, cancel_label: str) -> None:
    """S7 — Power Off Confirm. Mirrors S1's destructive-warning + dynamic footer shape.
    confirm_label / cancel_label resolved from pi_config.BUTTON_PIN_LABELS by the caller."""
    _draw_heading_bar(draw, "Power Off")
    y = _draw_body_lines(draw, [""], CONTENT_TOP)  # blank line above warning
    _draw_body_lines(draw, ["This will shut down", "the Pi."], y, color=COLOR_ERROR)
    _draw_footer_hint(
        draw,
        [(f"{confirm_label}=Confirm", COLOR_ACCENT), (f"{cancel_label}=Cancel", COLOR_ERROR)],
    )


def render_shutting_down(draw) -> None:
    """S7a — Shutting Down. Final frozen frame before halt (D-17).
    No footer — nothing to press; the frame stays frozen on the physical LCD
    once the process halts, until power is pulled."""
    _draw_heading_bar(draw, "Shutting Down")
    _draw_body_lines(draw, ["Wait ~10s, then", "unplug the Pi."], CONTENT_TOP)


def render_frame(device, draw_callback) -> None:
    """Build a fresh COLOR_BG-filled canvas, run draw_callback(draw) on it, push
    to the real hardware device. HARDWARE ONLY when `device` is real; tests pass
    a fake device object exposing display(image)."""
    image = Image.new(
        "RGB", (pi_config.DISPLAY_WIDTH, pi_config.DISPLAY_HEIGHT), COLOR_BG
    )
    draw = ImageDraw.Draw(image)
    draw_callback(draw)
    device.display(image)
