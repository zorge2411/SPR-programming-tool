# Phase 9: RPI button and LCD test script - Research

**Researched:** 2026-07-31
**Domain:** Raspberry Pi GPIO bring-up/reverse-engineering (gpiozero), luma.lcd live-redraw display loop, reuse of Phase 8's `spr_tool` display/button code
**Confidence:** MEDIUM (script structure, gpiozero patterns, exception safety: HIGH; exact real-world button pin numbers for the purchased kit: MEDIUM — one strong vendor-script lead found, but not confirmed against the exact purchased SKU; DC/RST display pins: LOW — no source discloses them, must be verified visually on hardware)

<user_constraints>
## User Constraints (from CONTEXT.md)

### Implementation Decisions

#### Pin Discovery
- **D-01:** **Discovery mode, not confirmation-only.** The script scans a list of
  candidate BCM pins (no assumption that `pi_config.py`'s current placeholder
  values are correct) and reports which candidate pin changes state when each
  physical button/D-pad direction is pressed. True reverse-engineering of the
  pinout, per 08-RESEARCH.md Open Question 1's recommended approach.
- **D-02:** The candidate pin list itself is a research-phase detail (see Claude's
  Discretion) — seed it from 08-RESEARCH.md's leads on visually-similar
  Spotpear/Waveshare "GamePi15-style" kits (ST7789V + XPT2046, vendor
  `key_test_gpiozero.py` demo scripts) if a closer pin reference isn't found first.

#### Script Structure & Location
- **D-03:** **One combined script**, not separate button/LCD test scripts. Buttons
  and LCD are tested together — the LCD shows live feedback as pins are
  discovered, so the whole bring-up is a single on-screen readout.
- **D-04:** Lives at **`scripts/test_pi_hw.py`** (or equivalent `scripts/` path) —
  a standalone, dev-only script. **Not** part of the installed `spr_tool` package:
  no new console-script entry in `pyproject.toml`, no `pip install` step in
  `deploy/deploy.sh`. Run directly on the Pi via
  `python3 /path/to/test_pi_hw.py` after an ad-hoc `scp`/deploy of just this file
  (or via the existing `deploy/deploy.sh` code sync, without installing it as a
  package entry point).

#### LCD Test Content
- **D-05:** The LCD shows a **live pin-scan readout**: as each button/D-pad
  direction is pressed, the screen updates with which BCM pin just fired, plus a
  running list of confirmed button→pin mappings — not a static color/gradient
  test pattern. No need to tail a separate SSH terminal for results (though
  printing to stdout too is reasonable belt-and-suspenders, at Claude's
  discretion).
- **D-06:** **Reuse `spr_tool/pi_display.py`'s existing drawing code** —
  `create_device()`, the `_font()` helper, and the established color constants
  (`COLOR_BG`, `COLOR_TEXT`, `COLOR_ACCENT`, etc.) — rather than writing
  independent/duplicate luma.lcd + Pillow setup code.

#### Relation to Phase 8 Task 3 / Long-Term Fate
- **D-07:** This phase includes **actually running** the script against the
  physical Pi (deploy via SSH, execute, observe pin-scan results) — not just
  building it. The plan must include a hardware-gated checkpoint task (same
  pattern as `08-07-PLAN.md`'s `checkpoint:human-verify`) to capture the real pin
  values from the user.
- **D-08:** Once real pins are confirmed, **update `spr_tool/pi_config.py`
  directly** in this phase — replace the placeholder values for `BUTTON_A_PIN`,
  `BUTTON_B_PIN`, `DPAD_UP_PIN`, `DPAD_DOWN_PIN`, `DISPLAY_GPIO_DC`,
  `DISPLAY_GPIO_RST` with the confirmed values and remove the
  "placeholder, hardware-gated" comments/docstring language.
- **D-09:** **Keep the script permanently** in the repo after use (do not delete
  once pins are confirmed) — it's a useful field diagnostic if a technician later
  suspects a faulty button or screen, or if the HAT is ever replaced/re-wired.

### Claude's Discretion
- Exact candidate BCM pin list to scan (seed from 08-RESEARCH.md leads; expand to
  a broader safe candidate set if those don't pan out on the real hardware).
- Whether results are also printed to stdout/SSH terminal in addition to the LCD
  readout (D-05 leaves this open — belt-and-suspenders logging is fine).
- Exact script internals: polling loop structure, how "which pin fired" detection
  is implemented (e.g. `gpiozero.Button` per-candidate vs raw GPIO edge
  detection), and how the on-screen readout is laid out (font size, line count,
  scrolling behavior if the candidate list is long).
- Whether DPAD_LEFT_PIN/DPAD_RIGHT_PIN get scanned/reported by this script even
  though they're functionally unused by the appliance.

### Deferred Ideas (OUT OF SCOPE)
- **Deleting/retiring the test script after hardware bring-up** — explicitly
  rejected (D-09): the script stays in the repo permanently as a field
  diagnostic tool.
- **Wiring DPAD_LEFT_PIN/DPAD_RIGHT_PIN into the appliance** — still out of
  scope per Phase 8's UI-SPEC (reserved/unused); this script may report their
  pin numbers if discovered, but no appliance behavior changes.
- **Finishing 08-07-PLAN.md Task 3 steps 2-6** (deploy idempotency re-run, full
  Home Menu bring-up, radio USB smoke test, D-05 gate check, reboot test) —
  remain Phase 8's responsibility once this phase's checkpoint confirms pins;
  not rebuilt or duplicated here.

</user_constraints>

<phase_requirements>
## Phase Requirements

No formal `REQ-ID`s from `.planning/REQUIREMENTS.md` are mapped to this phase — it
is a v1.1 add-on phase, not part of the MVP requirements set. CONTEXT.md's D-01
through D-09 are the binding scope; mapping research support to each:

| ID | Description | Research Support |
|----|-------------|------------------|
| D-01/D-02 | Discovery-mode pin scan, candidate list seeded from vendor lead | Concrete 13-pin candidate list recovered from Spotpear's `key_test_gpiozero.py` (see Standard Stack / Code Examples) |
| D-03 | One combined button+LCD script | Architecture Pattern 1 below (single polling loop + shared render function) |
| D-04 | Lives at `scripts/test_pi_hw.py`, not installed, rides `deploy.sh`'s existing tar sync | Confirmed: `deploy/deploy.sh`'s tar command has no exclude pattern that would drop a new `scripts/` directory — no deploy.sh change needed (see Architecture Patterns) |
| D-05/D-06 | Live LCD readout reusing `pi_display.create_device()`/`_font()`/colors | Architecture Pattern 2 (redraw-loop pattern) and Code Examples section below |
| D-07 | Hardware-gated checkpoint to run the script for real | Mirrors `08-07-PLAN.md`'s `checkpoint:human-verify` structure (Environment Availability + Pitfall sections below) |
| D-08 | Update `pi_config.py` placeholders with confirmed values | Existing file inspected directly (see Code Context); exact constants to edit identified |
| D-09 | Script kept permanently | No research implication beyond not adding delete/cleanup logic |

</phase_requirements>

## Summary

This phase is a small, self-contained diagnostic script, not new architecture —
Phase 8 already built and unit-tested every piece of code this script reuses
(`pi_display.create_device()`/`_font()`/color constants, the `gpiozero.Button`
usage style in `pi_buttons.py`). The two genuinely new pieces of logic are (1) a
loop that constructs `gpiozero.Button` instances across a *candidate* pin list
instead of fixed known pins, catching per-pin construction failures so one bad
candidate doesn't crash the whole scan, and (2) a live-redraw loop that repeatedly
calls `pi_display.render_frame()` with an updated readout as button state changes
are detected.

A concrete, ranked candidate pin list was recovered directly from the vendor
script `key_test_gpiozero.py` (Spotpear's official demo file for their "1.54inch
Game LCD" kit, the same product family 08-RESEARCH.md matched against): 13 BCM
pins — **3, 5, 6, 12, 13, 14, 15, 16, 19, 20, 21, 23, 26** — mapped to KEY1
through KEY13. This is a strong, corroborating lead (not a certainty, since the
purchased AliExpress SKU is not provably the identical PCB) — notably, six of
`pi_config.py`'s existing placeholder button pins (5, 6, 12, 13, 16, 19) are
*already drawn from this exact set*, which is strong circumstantial evidence the
Phase 8 researcher used the same vendor script as their placeholder source. This
phase's script should scan the full 13-pin set (not just the 6 placeholders),
since the kit likely has more physical buttons (shoulder/select/start-style
extras) than the appliance currently uses.

**Critical conflict found:** `pi_config.py`'s current `DISPLAY_GPIO_DC = 23`
placeholder collides with the vendor list's `KEY13 = GPIO 23`. Pin 23 cannot
simultaneously be a display DC line and a scannable button input — one of these
placeholder assumptions is wrong. The script must not hardcode assuming DC/RST
pins are safe to also scan as buttons; this is the single highest-value thing
this phase's hardware checkpoint needs to resolve (see Pitfall 1 and Open
Questions).

The display pins (DC, RST for the ST7789V, and the CS/IRQ pins for the XPT2046
touch controller) could **not** be found in any of the sources checked — the
vendor's official install path uses a precompiled device-tree overlay blob
(`lcd154.dtbo` / `spotpear_240x240_st7789_lcd1inch54.dtbo`) that bakes pin
assignments into the binary rather than documenting them in text, so DC/RST pin
numbers remain LOW confidence and must be determined empirically on hardware
(visual trial, not a scannable digital input like the buttons).

**Primary recommendation:** Build `scripts/test_pi_hw.py` as a single script that
(a) builds a `gpiozero.Button` per pin in a hardcoded candidate list, skipping
pins that raise `GPIOPinInUse`/`GPIODeviceError` (loud stderr warning, not a
crash), (b) polls `is_pressed` (or wires `when_pressed` callbacks) in a loop, (c)
on each detected press-edge, appends to a "confirmed mapping" list and redraws
the LCD via `pi_display.render_frame(device, draw_callback)` with the running
readout, (d) also prints each detection to stdout. Treat DC/RST pin confirmation
as a separate, visual (not scan-based) step within the same checkpoint.

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| `gpiozero` | 2.0.1.post3 (confirmed live via PyPI 2026-07-30, one day before this research — unchanged) | Construct `Button` objects per candidate BCM pin | Already the project's established GPIO library (08-RESEARCH.md, `pi_buttons.py`); reused unchanged, no new dependency |
| `luma.lcd` | 2.13.0 (confirmed live via PyPI 2026-07-30) | Drive the ST7789 display for the live readout | Already installed via the `pi` extra; `pi_display.create_device()` already wraps it — this script never imports `luma` directly |
| `Pillow` (PIL) | apt `python3-pil` (already installed per `deploy/deploy.sh` step 3) | Canvas drawing, via `pi_display`'s existing `ImageDraw` usage | No new dependency — `pi_display.render_frame()` already owns all Pillow calls |

No new packages are required for this phase — it is 100% composition of
already-installed Phase 8 dependencies. `pyproject.toml`'s `pi` extra
(`gpiozero>=2.0`, `luma.lcd>=2.13`) needs **no changes** since D-04 explicitly
forbids adding a console-script entry or install step for this script.

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| `gpiozero.Button` per candidate pin | Raw `/dev/gpiochip0` character-device polling (via `python3-libgpiod` or `lgpio` directly) | Lower-level, avoids gpiozero's per-pin factory overhead entirely, but throws away gpiozero's bounce-time/pull-up handling and its clean exception types (`GPIOPinInUse`) — not worth it for a bring-up script whose whole point is stylistic consistency with `pi_buttons.py` (per CONTEXT.md's "Specific Ideas" reuse preference) |
| Polling `is_pressed` in a `time.sleep()` loop | `when_pressed` callbacks + `signal.pause()` (as the vendor's `key_test_gpiozero.py` does) | Callback style is simpler for pure stdout logging (matches the vendor script exactly) but doesn't fit naturally with also redrawing the LCD in the same loop tick — a polling loop that also drives the display refresh is the more natural fit for D-03's "one combined script." Callbacks could still be used to set a shared "last pressed pin" variable that the polling/redraw loop reads each tick — a reasonable middle-ground worth considering at Claude's discretion. |

**Installation:** None — no new packages. Script imports only `gpiozero`,
`time`, `sys`, and `spr_tool.pi_display`/`spr_tool.pi_config`.

## Architecture Patterns

### Recommended Project Structure
```
scripts/
└── test_pi_hw.py     # NEW — standalone, not installed, not in pyproject.toml
```
No other files move. `spr_tool/pi_config.py` gets edited in-place (D-08) once
real pins are confirmed; `spr_tool/pi_display.py` and `spr_tool/pi_buttons.py`
are read, not modified (per CONTEXT.md's "reuse, don't modify" canonical_refs).

### Pattern 1: Safe multi-pin candidate scanning with gpiozero
**What:** Construct one `Button` per candidate BCM pin, but never let one bad
pin (already claimed by SPI/display, reserved, or nonexistent on this board
revision) abort the whole scan.
**When to use:** Script startup, before entering the display/poll loop.
**Example:**
```python
# Source: gpiozero official exception docs (gpiozero.readthedocs.io/en/stable/api_exc.html)
# — GPIOPinInUse raised when a pin is already claimed by another device (e.g. the
# display's DC/RST GPIOs, already constructed by pi_display.create_device());
# GPIOZeroError is the base class covering PinInvalidPin/GPIODeviceError for a
# pin number gpiozero's pin factory rejects outright.
from gpiozero import Button
from gpiozero.exc import GPIOZeroError

# Recovered from Spotpear's key_test_gpiozero.py (vendor demo for the matching
# "1.54inch Game LCD" kit family) — KEY1..KEY13, in this exact order.
CANDIDATE_PINS = [3, 5, 6, 16, 13, 26, 19, 21, 20, 15, 12, 14, 23]

buttons: dict[int, Button] = {}
for pin in CANDIDATE_PINS:
    try:
        buttons[pin] = Button(pin, bounce_time=0.05, pull_up=True)
    except GPIOZeroError as exc:
        print(f"WARN: skipping candidate pin {pin}: {exc}", file=sys.stderr)
```
**Note on pull_up:** `pull_up=True` (gpiozero default) assumes buttons wired to
ground with the pin normally pulled high — matches `pi_buttons.py`'s existing
`Button(pin, bounce_time=...)` calls, which also rely on the `pull_up=True`
default. If any candidate pin never registers a press on real hardware despite
a physical press, this is the first thing to double check (kit could wire some
lines active-high instead) — flagged as a pitfall below, not assumed away.

### Pattern 2: Live LCD redraw loop reusing `pi_display.render_frame()`
**What:** A polling loop that (a) checks all constructed `Button`s' `is_pressed`
state each tick, (b) on a new press-edge, records `(pin, press_count)` into a
running list, and (c) redraws the whole screen every tick (or only on change) via
the *existing* `render_frame(device, draw_callback)` helper — never touching
`luma`/SPI directly.
**When to use:** Main loop of `scripts/test_pi_hw.py`, after device setup.
**Example:**
```python
# Source: composition of spr_tool/pi_display.py's existing public functions
# (create_device, render_frame, _font, COLOR_* constants) — no new drawing
# primitives invented, per D-06.
import time
from spr_tool import pi_display

device = pi_display.create_device()  # HARDWARE ONLY — real luma.lcd st7789 device
confirmed: list[tuple[int, int]] = []   # (pin, sequence_number) as presses land
pressed_last_tick: set[int] = set()

def draw_readout(draw):
    pi_display._draw_heading_bar(draw, "GPIO Pin Scan")
    lines = [f"Candidates: {len(buttons)}"]
    lines += [f"pin {p} -> press #{n}" for p, n in confirmed[-8:]]  # last 8, avoid overflow
    pi_display._draw_body_lines(draw, lines, pi_display.CONTENT_TOP)

while True:
    now_pressed = {pin for pin, btn in buttons.items() if btn.is_pressed}
    for pin in now_pressed - pressed_last_tick:
        confirmed.append((pin, len(confirmed) + 1))
        print(f"PIN {pin} PRESSED (edge #{len(confirmed)})")
    pressed_last_tick = now_pressed
    pi_display.render_frame(device, draw_readout)
    time.sleep(0.05)
```
**Refresh-rate note:** `luma.lcd`'s `device.display(image)` pushes a full
240x240 frame over SPI each call; on a single-core ARMv6 Pi Zero this is not
free. 08-RESEARCH.md flagged ARMv6 SPI display performance as an open risk
(Open Question 3) but did not measure actual frame time. This script's loop
should redraw **only when the `confirmed` list changed** (not unconditionally
every 50ms) to minimize needless full-frame SPI pushes — a cheap, low-risk
mitigation that costs nothing and directly addresses the unresolved
performance question rather than assuming it away. A tick rate around 10-20 Hz
(50-100ms `sleep`) for the *input-polling* half of the loop is independent of
how often the *display* half actually redraws.

### Pattern 3: Excluding SPI-reserved pins from the candidate list
**What:** BCM GPIO 7, 8, 9, 10, 11 (SPI0's CE1, CE0, MISO, MOSI, SCLK) are
claimed by the display's SPI bus the moment `create_device()` runs (and are
reserved by the kernel's SPI driver even before that, once `dtparam=spi=on` is
set). None of these appear in the Standard Stack candidate list above — this is
confirmed, not accidental (the vendor's own KEY1-13 list never touches 7-11
either, since the same physical kit needs those pins free for its own display).
**When to use:** Building `CANDIDATE_PINS` — do not add 7/8/9/10/11 even if
expanding the candidate set later (Claude's Discretion per CONTEXT.md).
**Confirms:** 08-RESEARCH.md's existing `DISPLAY_SPI_PORT = 0` /
`DISPLAY_SPI_DEVICE = 0` constants in `pi_config.py` are consistent with this —
SPI bus 0, device 0 (CE0/GPIO8) for the display; the Spotpear config.txt overlay
found during this research (`dtoverlay=ads7846,cs=1,...`) additionally shows the
touch controller (XPT2046, out of scope for this phase but useful corroboration)
sits on the *same* SPI bus's CE1 (GPIO7) — meaning GPIO 7 AND 8 are both
display-bus-reserved on this kit family, not just one of them.

### Pattern 4: `deploy.sh` requires zero changes to sync this script
**What:** `deploy/deploy.sh`'s existing `tar --exclude=...` command (Task 1 of
`08-07-PLAN.md`) excludes only `.git`, `.planning`, `__pycache__`, capture files,
and `.pytest_cache` — it does **not** exclude a hypothetical `scripts/`
directory. A new `scripts/test_pi_hw.py` file will be included in the very next
`./deploy/deploy.sh` run with no script changes required.
**When to use:** Confirms D-04's "may ride along on the existing code-sync step
of deploy.sh" is achievable with zero deploy.sh edits — verified by reading the
actual current `deploy/deploy.sh` (post-08-07, remote user `peter`), not assumed.
**Caveat:** The file lands at `<REMOTE_DIR>/scripts/test_pi_hw.py` on the Pi
(currently `/home/peter/spr-tool/scripts/test_pi_hw.py`), run via
`python3 scripts/test_pi_hw.py` from that directory (or with the venv's
`python3` if `spr_tool` needs to resolve as an installed/importable package —
see Pitfall 3 below on import path).

### Anti-Patterns to Avoid
- **Do not construct a `Button` for a candidate pin without try/except.** One
  reserved/in-use pin (e.g. an SPI pin, or whatever the display's real DC/RST
  turns out to be) would otherwise crash the entire scan via an uncaught
  `GPIOPinInUse`/`GPIOZeroError`, defeating the "discover, don't assume" premise
  of D-01.
- **Do not duplicate `pi_display.py`'s drawing primitives** (font loading, color
  constants, heading-bar layout). Import and call the existing
  `_font()`/`_draw_heading_bar()`/`_draw_body_lines()`/`render_frame()` functions
  directly — per D-06 and the project's explicit reuse-not-reimplement
  preference.
- **Do not treat DC/RST pins as scannable the same way button pins are.** They
  are outputs the display driver actively toggles, not inputs a human presses —
  confirming them requires visual trial (does the display initialize/show
  anything with a given DC/RST guess), not press-detection. Conflating the two
  in one "scan everything" loop risks constructing a `Button` on a pin the
  display is actively driving as DC/RST, which will either raise
  `GPIOPinInUse` (if `create_device()` ran first) or silently corrupt the
  display signal (if the button scan runs first and holds the pin as an input).

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| SPI/ST7789 device setup, font loading, color palette | New luma.lcd + Pillow boilerplate | `spr_tool.pi_display.create_device()` / `_font()` / `render_frame()` / `COLOR_*` constants | Already built, unit-tested (with a fake device), and proven to match the real appliance's rendering pipeline (D-06) |
| GPIO button construction style | A new pattern independent of `pi_buttons.py` | Mirror `pi_buttons.py`'s `Button(pin, bounce_time=pi_config.BUTTON_BOUNCE_TIME_S)` call shape, just across a candidate-pin loop instead of fixed attributes | Keeps the codebase's two GPIO-touching modules stylistically consistent (per CONTEXT.md's explicit ask) |
| Pin-conflict detection | Manual `/sys/class/gpio` inspection to check "is this pin free" before constructing | Just try/except `gpiozero`'s own `GPIOPinInUse`/`GPIOZeroError` on construction | gpiozero already does the check correctly against whatever pin factory (lgpio/rpigpio) is active; a hand-rolled pre-check would just race the same underlying check gpiozero performs anyway |

**Key insight:** There is no new domain-specific problem to solve here beyond
"loop over more pins than usual, and don't crash if one is bad." Everything
about display drawing and GPIO button construction is already solved code in
this repository from Phase 8.

## Common Pitfalls

### Pitfall 1: DC/RST placeholder pin (23) collides with a discovered button candidate pin
**What goes wrong:** `pi_config.py`'s current `DISPLAY_GPIO_DC = 23` and the
vendor `key_test_gpiozero.py`'s `KEY13 = GPIO 23` cannot both be correct for the
same physical kit — GPIO 23 is either the display's DC line or a button input,
not both. If the checkpoint blindly trusts the current placeholder and also
scans GPIO 23 as a button candidate, `create_device()` (which claims GPIO 23 as
an output for DC) and the button scan (which wants GPIO 23 as an input) will
either throw `GPIOPinInUse` (if the display is initialized first) or silently
misbehave (if button scanning claims it first and the display never
initializes correctly).
**Why it happens:** The Phase 8 researcher's placeholder for `DISPLAY_GPIO_DC`
appears to have been drawn from the same 08-RESEARCH.md-cited vendor lead this
phase re-confirmed, but the DC/RST pin numbers were never separately
disambiguated from the button pin numbers in that lead (the two facts came from
different, non-overlapping sources: DC/RST are illustrative-only in
08-RESEARCH.md's luma.lcd code example, not vendor-confirmed at all).
**How to avoid:** Run the button scan and display bring-up as *sequential*, not
simultaneous, checkpoint steps: first initialize the display with the current
placeholder DC/RST values and visually confirm it renders something coherent
(even garbled colors count as "the pin is probably right, driver settings might
not be"); only then run the button candidate scan, excluding whatever pin
number the display step just proved is claimed. If the display fails to
initialize at all with the placeholder DC=23/RST=24 values, try common
alternates for this display family (22, 24, 25, 27 are frequently used
DC/RST/CS/backlight pins on similar HATs) before concluding the button pin (23)
theory is correct.
**Warning signs:** `GPIOPinInUse` raised the moment both `create_device()` and
the button scan run in the same process; a display that shows nothing/garbage
even though `create_device()` didn't raise; a "button 23" that never seems to
register a press event (because it's actually wired as an always-idle DC
control line, not a button).
**Confidence:** HIGH that the conflict exists as stated (both pin lists were
read directly from the current `pi_config.py` file and the vendor script's
literal contents); MEDIUM on which value is actually wrong — only the
hardware checkpoint can resolve this.

### Pitfall 2: Buttons wired active-low vs active-high (pull_up polarity mismatch)
**What goes wrong:** A candidate pin never registers `is_pressed=True` even
though the corresponding physical button is being pressed, or registers
`is_pressed=True` constantly (inverted logic) even when not pressed.
**Why it happens:** `gpiozero.Button`'s default `pull_up=True` assumes the
button pulls the pin to ground when pressed (idle-high). Some HAT designs wire
buttons the opposite way (idle-low, pressed pulls to 3V3), which needs
`pull_up=False` instead. The Spotpear vendor script constructs `Button(KEYn)`
with no explicit `pull_up=` argument shown in the recovered excerpt, implying
it likely relies on the same `pull_up=True` default — but this was not
independently confirmable for the exact purchased kit.
**How to avoid:** If a candidate pin shows suspicious behavior (always
"pressed", or never triggers), try re-constructing that one `Button` with
`pull_up=False` as a fallback during the hardware checkpoint, rather than
assuming the pin itself is wrong and discarding it from the candidate list.
**Warning signs:** A pin listed as "pressed" from the moment the script starts,
with no user interaction.
**Confidence:** MEDIUM — this is a known general gpiozero/HAT-wiring gotcha
(HIGH confidence it's a real class of problem), but whether *this specific kit*
actually needs it is unconfirmed (LOW).

### Pitfall 3: Script import path — `from spr_tool import pi_display` requires spr_tool to be importable
**What goes wrong:** Running `python3 scripts/test_pi_hw.py` directly on the Pi
raises `ModuleNotFoundError: No module named 'spr_tool'` if invoked with a bare
system `python3` rather than the deploy venv's Python (which has `spr_tool`
installed editable via `pip install -e '$REMOTE_DIR[pi]'`, per `deploy.sh` step
5).
**Why it happens:** D-04 deliberately keeps this script *outside* the installed
package (no console-script entry) — but it still needs to `import` from the
package to satisfy D-06's reuse requirement, which means it needs
`spr_tool`'s parent directory on `sys.path` (already true if run via the venv
Python, since `pip install -e` puts the source directory itself, not just
`site-packages`, on the resolvable path) or run from the repo root so Python's
default script-directory-relative import resolution finds the sibling
`spr_tool/` package.
**How to avoid:** Document the exact run command in the script's own docstring
and the checkpoint task text: `cd /home/peter/spr-tool && ~/spr-tool-venv/bin/python3 scripts/test_pi_hw.py` (activates the venv's Python explicitly, and running from the repo root ensures `spr_tool/` resolves as a sibling package even without `-e` install magic).
**Warning signs:** `ModuleNotFoundError` at the very first import line when a
technician tries running the script with a bare `python3` instead of the venv's
interpreter.
**Confidence:** HIGH — straightforward Python import-path mechanics, not
hardware-dependent.

### Pitfall 4: Kernel-module joystick driver instead of direct GPIO (inherited from 08-RESEARCH.md Pitfall 6)
**What goes wrong:** If the real purchased kit turns out to use
`mk_arcade_joystick_rpi` (a kernel module presenting buttons as
`/dev/input/js0`, common on RetroPie-marketed "GamePi"-style kits) instead of
direct GPIO, `gpiozero.Button` on the "correct" physical pin may never see a
state change at all — the kernel module could be claiming the pins exclusively,
or the buttons may not be wired to raw GPIO in the way this script assumes.
**Why it happens:** These kits are often dual-marketed for RetroPie (joystick
driver convenience for existing emulator input handling) and general Pi hobby
use (raw GPIO). Which one the purchased kit actually uses was never confirmed
in Phase 8's research or this phase's research — it remains unconfirmed until
the physical unit is probed.
**How to avoid:** If the button scan shows zero candidate pins ever changing
state despite physical presses, check `cat /proc/bus/input/devices` or
`ls /dev/input/` for a joystick device *before* concluding the candidate pin
list is wrong — a claimed kernel module would explain total silence across
every candidate far more parsimoniously than "all 13 candidate pins guessed
wrong."
**Warning signs:** Every single candidate pin reports `is_pressed=False`
permanently, across all buttons, with no exceptions raised during
construction (rules out a simple "pin doesn't exist" explanation).
**Confidence:** MEDIUM — inherited concern from 08-RESEARCH.md, not
newly verified, but worth explicitly re-surfacing since this phase is exactly
the moment it would be discovered.

## Code Examples

### Vendor-recovered candidate pin list (Spotpear `key_test_gpiozero.py`)
```python
# Source: https://cdn.static.spotpear.com/uploads/download/diver/gm154/key_test_gpiozero.py
# (Spotpear's official demo script for their "1.54inch Game LCD" kit — the same
# product family 08-RESEARCH.md matched the purchased AliExpress kit against.
# NOT independently confirmed to be the exact purchased SKU/PCB — treat as a
# strong lead, not a certainty, per D-01's discovery-mode framing.)
#
# KEY1..KEY13 -> BCM pin, in the vendor script's declared order:
CANDIDATE_PINS = [3, 5, 6, 16, 13, 26, 19, 21, 20, 15, 12, 14, 23]
#                 K1 K2 K3 K4  K5 K6  K7 K8  K9 K10 K11 K12 K13
```

### gpiozero exception-safe candidate construction (see Pattern 1 for full context)
```python
# Source: gpiozero.readthedocs.io/en/stable/api_exc.html
from gpiozero import Button
from gpiozero.exc import GPIOZeroError

buttons = {}
for pin in CANDIDATE_PINS:
    try:
        buttons[pin] = Button(pin, bounce_time=0.05)
    except GPIOZeroError as exc:
        print(f"WARN: pin {pin} unavailable ({exc})", file=sys.stderr)
```

### Reusing `pi_display`'s render pipeline (see Pattern 2 for the full loop)
```python
# Source: spr_tool/pi_display.py (existing, unmodified) — create_device(),
# render_frame(), _draw_heading_bar(), _draw_body_lines() are all already-public
# module-level functions in this file.
from spr_tool import pi_display

device = pi_display.create_device()
pi_display.render_frame(device, lambda draw: pi_display._draw_heading_bar(draw, "GPIO Scan"))
```

## State of the Art

No new stack-level state-of-the-art shifts apply here beyond what 08-RESEARCH.md
already established one day prior (2026-07-30) — `gpiozero` and `luma.lcd`
versions are unchanged (re-confirmed live during this session).

## Open Questions

1. **Is GPIO 23 the display's DC pin, a button (vendor script's KEY13), or
   neither on the actual purchased kit?**
   - What we know: `pi_config.py`'s current placeholder assumes 23 = DC; the
     recovered vendor script assumes 23 = KEY13 (a button). Both cannot be true
     simultaneously for the same physical kit.
   - What's unclear: Which (if either) is correct for the exact purchased
     AliExpress SKU, which was never confirmed to be pixel-identical to the
     Spotpear reference kit.
   - Recommendation: Resolve via the hardware checkpoint's sequential
     display-then-buttons approach (Pitfall 1) — get the display rendering
     something first (proving/disproving DC=23), then scan buttons and see if
     23 also fires as a button (which would prove they're actually different
     physical pins on the real kit, i.e., neither vendor lead nor placeholder
     was fully right, and the real wiring differs from both guesses).

2. **What are the ST7789V's actual DC/RST BCM pins, and the XPT2046 touch
   controller's CS/IRQ pins, for the real purchased kit?**
   - What we know: The vendor's official Bookworm install path uses a
     precompiled device-tree overlay (`lcd154.dtbo` /
     `spotpear_240x240_st7789_lcd1inch54.dtbo`) whose pin assignments are baked
     into the binary blob, not documented in any text source found. A related
     `ads7846` touch overlay example shows `cs=1, penirq=17` for the *touch*
     controller specifically (SPI CE1 for touch, implying the *display* itself
     is on CE0 = GPIO 8, consistent with `pi_config.py`'s existing
     `DISPLAY_SPI_DEVICE = 0`).
   - What's unclear: DC and RST pin numbers remain completely undocumented in
     any source checked (WebSearch/WebFetch across Spotpear's wiki, a
     third-party touchpi.bruu.eu mirror, and the vendor's key-test script,
     which only covers buttons).
   - Recommendation: This is not resolvable further via desk research — the
     vendor's own driver path (kernel overlay) fundamentally differs from this
     project's chosen approach (userspace `luma.lcd` + explicit `spi(gpio_DC=,
     gpio_RST=)`), so even a fully-documented overlay wouldn't transfer
     cleanly. Treat DC/RST confirmation as a visual trial-and-error step in the
     checkpoint: try the current placeholders (23, 24) first; if the display
     shows nothing or garbage, try common alternates for ST7789 HATs in this
     price/market segment (22, 25, 27 are frequently seen) one at a time,
     confirming success by whether `create_device()` + a test `render_frame()`
     call produces a coherent image.

3. **Does `is_pressed` polling at ~50ms need debounce tuning beyond
   `bounce_time=0.05` (matching `pi_buttons.py`'s existing value)?**
   - What we know: `pi_buttons.py` uses `BUTTON_BOUNCE_TIME_S = 0.05` for the
     two known-working buttons (A/B) in the shipped appliance code.
   - What's unclear: Whether the D-pad or other KEY pins in the broader
     13-candidate set have different mechanical bounce characteristics
     (unlikely for buttons from the same physical HAT, but not verified).
   - Recommendation: Reuse `pi_config.BUTTON_BOUNCE_TIME_S` for all candidates
     by default (consistency, no evidence of a need to differ); only revisit if
     the checkpoint observes obviously double-firing presses on a specific
     candidate.

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| `gpiozero` (on the Pi) | D-01 button scanning | Presumed ✓ (installed via `deploy.sh` step 3/5, apt `python3-gpiozero` + venv `--system-site-packages`) | 2.0.1.post3 (per 08-RESEARCH.md, unchanged) | — |
| `luma.lcd` (on the Pi) | D-05/D-06 display readout | Presumed ✓ (installed via `deploy.sh` step 5, `pip install -e '$REMOTE_DIR[pi]'`) | 2.13.0 | — |
| Physical Pi Zero + HAT + SSH access | D-07 running the script for real | ✓ per STATE.md — `peter@192.168.68.117` SSH key auth already confirmed working (08-07 Task 2, 2026-07-30) | — | — |
| `deploy/deploy.sh` code-sync path | D-04's "ride along on deploy.sh" | ✓ verified by reading the actual current file — no exclude pattern drops `scripts/` | — | Ad-hoc `scp scripts/test_pi_hw.py peter@192.168.68.117:...` also works if a full deploy isn't wanted for a quick iteration |

**Missing dependencies with no fallback:** None — this phase adds no new
dependencies; everything needed is already installed on the Pi per Phase 8's
completed 08-01/08-07 Task 1 work.

**Missing dependencies with fallback:** None identified.

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 8.x (per `requirements.txt`/`pyproject.toml` dev extra) |
| Config file | `pyproject.toml` `[tool.pytest.ini_options]` — `testpaths = ["tests"]` |
| Quick run command | `python -m pytest tests/ -k "test_pi_hw" -x` (once a test file exists — see Wave 0 Gaps) |
| Full suite command | `python -m pytest` (163 tests currently pass, 2 skipped per STATE.md) |

### Phase Requirements → Test Map
This phase is dominated by hardware-dependent behavior (GPIO press detection,
SPI display rendering) that cannot be meaningfully unit-tested without the
physical Pi — matching 08-RESEARCH.md's precedent for Phase 8. However, the
candidate-scanning *logic* itself (exception handling per pin, press-edge
detection bookkeeping, readout list formatting) is pure Python and can and
should be unit-tested with a fake `Button`-like object, following the existing
`FakeButton`-monkeypatch pattern already used in `tests/test_pi_buttons.py`
(per STATE.md decision 36).

| D-ID | Behavior | Test Type | Automated Command | File Exists? |
|------|----------|-----------|-------------------|-------------|
| D-01 | Candidate pin construction skips a pin that raises `GPIOZeroError` without crashing the scan | unit (monkeypatch `Button` to raise for specific pins) | `pytest tests/test_pi_hw.py::test_scan_skips_unavailable_pin -x` | ❌ Wave 0 |
| D-01 | Press-edge detection only fires once per press (not once per poll tick while held) | unit (fake Button with a scripted `is_pressed` sequence) | `pytest tests/test_pi_hw.py::test_edge_detection_dedupes_held_press -x` | ❌ Wave 0 |
| D-05/D-06 | Readout draw callback calls `pi_display._draw_heading_bar`/`_draw_body_lines` (reuse, not reimplementation) | unit (fake `ImageDraw`-like object, assert helper calls or output shape) | `pytest tests/test_pi_hw.py::test_readout_uses_pi_display_helpers -x` | ❌ Wave 0 |
| D-02 (candidate pin values, DC/RST pins) | Correct real-world BCM pin numbers | manual-only, hardware-gated | — | N/A |
| D-07 (script runs successfully on real hardware) | End-to-end pin discovery + visible LCD readout | manual-only, hardware-gated (`checkpoint:human-verify`) | — | N/A |
| D-08 (pi_config.py updated with real values) | `pi_config.py` no longer contains "placeholder, hardware-gated" comments for the confirmed constants | manual verification (grep) after the checkpoint | `grep -c "placeholder, hardware-gated" spr_tool/pi_config.py` (expect fewer matches than before, ideally 0 for the confirmed 6 constants) | N/A |

### Sampling Rate
- **Per task commit:** `python -m pytest tests/ -k "test_pi_hw"` (fast subset for
  the new script's logic-only tests)
- **Per wave merge:** `python -m pytest` (full suite, ensures no regression to
  the rest of `spr_tool`)
- **Phase gate:** Full suite green, plus the hardware checkpoint (script run
  against the real Pi, pins confirmed, `pi_config.py` updated) signed off
  before `/gsd:verify-work`.

### Wave 0 Gaps
- [ ] `tests/test_pi_hw.py` — covers D-01 (safe candidate construction,
  press-edge dedup logic, readout composition), using a `FakeButton` pattern
  mirroring `tests/test_pi_buttons.py`'s existing monkeypatch approach so the
  suite runs on this Windows dev machine with no real GPIO hardware.
- [ ] No new fixtures needed — `pi_display`'s existing pure-function design
  (Pillow-only, no hardware at import time) means a real `ImageDraw.Draw()`
  object can be used directly in tests without a fake device, matching how
  `pi_display.py`'s own docstring describes its testability.

## Sources

### Primary (HIGH confidence)
- `spr_tool/pi_config.py`, `spr_tool/pi_display.py`, `spr_tool/pi_buttons.py`,
  `deploy/deploy.sh`, `pyproject.toml` — read directly from the repository at
  research time (2026-07-31), not from training-data assumptions.
- `gpiozero.readthedocs.io/en/stable/api_exc.html` — exception class names
  (`GPIOPinInUse`, `GPIOPinMissing`, `PinInvalidPin`, `BadPinFactory`,
  `GPIOZeroError`) and when each is raised.
- `gpiozero.readthedocs.io/en/stable/api_input.html` — `Button` constructor
  parameters (`pin`, `pull_up`, `active_state`, `bounce_time`, `hold_time`),
  `when_pressed`/`is_pressed` usage.
- `.planning/phases/08-raspberry-pi-deployment/08-RESEARCH.md` — Standard
  Stack (gpiozero 2.0.1.post3, luma.lcd 2.13.0, versions re-confirmed still
  current one day later), Open Question 1, Pitfall 6.
- `.planning/STATE.md` — confirmed SSH key auth to `peter@192.168.68.117`
  already working (decision 47, 08-07 Task 2 complete).

### Secondary (MEDIUM confidence, WebSearch/WebFetch verified against vendor sources)
- `cdn.static.spotpear.com/.../key_test_gpiozero.py` — vendor demo script,
  fetched and its literal `KEYn -> GPIO pin` mapping recovered
  (3, 5, 6, 16, 13, 26, 19, 21, 20, 15, 12, 14, 23). This is the single
  strongest concrete lead found for the candidate pin list — cross-checked
  against `pi_config.py`'s existing placeholders (6 of 13 pins overlap
  exactly), which is corroborating but not independently-sourced confirmation.
- `spotpear.com/wiki/Raspberry-Pi-1.54inch-LCD-Display-Touchscreen-configuration-tutorial-From-Bookworm-Lite.html`
  and `touchpi.bruu.eu/displays/1.54inch_Game_LCD/` — config.txt overlay names
  and the `ads7846` touch overlay's `cs=1, penirq=17` parameters (touch
  controller's SPI chip-select, corroborating that the display itself likely
  sits on SPI CE0/GPIO8, matching `pi_config.py`'s existing
  `DISPLAY_SPI_DEVICE = 0`).

### Tertiary (LOW confidence, unresolved)
- Exact ST7789V DC/RST BCM pin numbers for the purchased kit — not found in
  any source; the vendor's real driver path bakes these into an undocumented
  compiled device-tree blob. Flagged explicitly as an unresolved Open Question,
  not guessed.
- Whether the purchased AliExpress SKU is PCB-identical to the Spotpear
  reference kit the `key_test_gpiozero.py` script was recovered from — assumed
  likely (same commoditized HAT market segment, as 08-RESEARCH.md already
  argued) but not provable without the physical unit in hand.

## Metadata

**Confidence breakdown:**
- Script architecture (candidate-scan loop + render reuse): HIGH — pure
  composition of already-built, already-tested Phase 8 code plus documented
  gpiozero exception-handling APIs.
- Candidate button pin list: MEDIUM — a concrete, sourced 13-pin list exists
  and partially corroborates existing placeholders, but is not a certainty for
  the exact purchased SKU.
- DC/RST display pins: LOW — genuinely undocumented anywhere found; must be
  resolved empirically on hardware, not by further research.
- Pitfalls (pin conflict, active-low wiring, import path, kernel-joystick-driver
  risk): MEDIUM-HIGH — the import-path and SPI-exclusion pitfalls are HIGH
  confidence (verified directly against repo files); the wiring-polarity and
  kernel-driver pitfalls are inherited/general concerns (MEDIUM), correctly
  flagged as risks rather than certainties.

**Research date:** 2026-07-31
**Valid until:** ~30 days for the script-architecture/library guidance (stable,
matches Phase 8's still-current stack one day later); the candidate pin list
and DC/RST guesses are only as good as the hardware checkpoint that actually
tests them — no amount of desk research shelf-life applies to those specific
numbers once the physical unit is probed.
