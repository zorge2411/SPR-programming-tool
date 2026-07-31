---
phase: 09-rpi-button-and-lcd-test-script
verified: 2026-07-31T06:59:11Z
status: passed
score: 16/16 must-haves verified
---

# Phase 9: RPI button and LCD test script Verification Report

**Phase Goal:** Discover the button HAT's real BCM pin numbers and prove the 1.54" LCD driver works on the physical Pi Zero, via one permanent combined bring-up script — then write the confirmed pins into `spr_tool/pi_config.py`, unblocking Phase 8's paused 08-07 Task 3 checkpoint.

**Verified:** 2026-07-31T06:59:11Z
**Status:** passed
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

Sourced from must_haves across 09-01-PLAN.md, 09-02-PLAN.md, 09-03-PLAN.md. Hardware-only truths (09-02) are verified against 09-02-SUMMARY.md's authoritative record of the physical run, per task instructions — not re-executed.

| #   | Truth | Status | Evidence |
| --- | ----- | ------ | -------- |
| 1 | `pytest tests/test_pi_hw.py` passes on Windows, no GPIO/SPI/luma | ✓ VERIFIED | Ran locally: `python -m pytest tests/test_pi_hw.py -q` → 14 passed (10 from 09-01 Wave 0/CLI tasks + 3 guard tests from 09-03 + 1 extra hardware-bug regression test added during 09-02) |
| 2 | An unavailable/in-use candidate pin is skipped with a stderr warning; scan never crashes | ✓ VERIFIED | `build_buttons()` catches `Exception` (broadened from `GPIOZeroError` after a real hardware bug, see Deviation below), appends to `skipped`, prints `WARN:` to stderr; `test_scan_skips_unavailable_pin` and `test_scan_skips_pin_raising_non_gpiozero_error` both pass |
| 3 | A button held across multiple poll ticks records exactly one press event | ✓ VERIFIED | `detect_new_presses()` uses set-difference edge detection; `test_edge_detection_dedupes_held_press` passes |
| 4 | LCD readout composed entirely from `pi_display.py`'s existing helpers/colors/fonts — zero new drawing primitives | ✓ VERIFIED | `grep -cE "COLOR_[A-Z_]+ *=\|SIZE_[A-Z]+ *=\|SPACE_[A-Z]+ *=" scripts/test_pi_hw.py` = 0; `draw_scan_readout`/`draw_display_check` call only `pi_display._draw_heading_bar/_draw_body_lines/_draw_footer_hint/_font/_text_width` |
| 5 | A technician can run one command on the Pi and see, on the LCD, which BCM pin just fired plus last 5 presses | ✓ VERIFIED (hardware) | 09-02-SUMMARY.md: probe run on real Pi, LCD showed live `PIN {n}` readout and history rows during the actual bring-up session on 2026-07-31 |
| 6 | Script is NOT installed as part of `spr_tool` — pyproject.toml untouched, no console-script entry | ✓ VERIFIED | `grep -c "test_pi_hw" pyproject.toml` = 0; `git diff 30d4fac..HEAD --stat` confirms pyproject.toml not in the changed-files list; `scripts/__init__.py` absent |
| 7 | `scripts/test_pi_hw.py` physically present on the Pi and its imports resolve there | ✓ VERIFIED (hardware) | 09-02-SUMMARY.md: file synced to `/home/peter/spr-tool/scripts/test_pi_hw.py`, `--help` exercised the full import chain (gpiozero, pi_config, pi_display) with no traceback |
| 8 | The probe has actually been RUN against the physical Pi Zero + button HAT (D-07) | ✓ VERIFIED (hardware) | 09-02-SUMMARY.md: full run on 2026-07-31 against `peter@192.168.68.117`, all 10 physical buttons registered exactly one edge each |
| 9 | The LCD has been observed rendering the Display Check screen, proving/disproving DC/RST | ✓ VERIFIED (hardware) | 09-02-SUMMARY.md: default 23/24 produced backlight-on-blank-screen (disproved); `--dc 22 --rst 27` rendered the Display Check text legibly (proved) |
| 10 | Real BCM pin behind Button A, B, D-pad Up, Down (and Left/Right) recorded as a definite number | ✓ VERIFIED (hardware) | 09-02-SUMMARY.md press-order table: A=21, B=20, Up=5, Down=16, Left=13, Right=6 — all concrete integers |
| 11 | GPIO-23 conflict (DISPLAY_GPIO_DC=23 vs candidate KEY13=23) resolved with evidence | ✓ VERIFIED (hardware) | 09-02-SUMMARY.md: first run at DC=23 hit `lgpio.error: 'GPIO busy'` on pin 23 (display owns it); once DC moved to 22, pin 23 scanned free with `skipped: []` — conflict resolved, pin 23 unused by any physical button on this HAT |
| 12 | `pi_config.py` contains real, hardware-confirmed BCM pin numbers, not guesses | ✓ VERIFIED | Read `spr_tool/pi_config.py`: `BUTTON_A_PIN=21, BUTTON_B_PIN=20, DPAD_UP_PIN=5, DPAD_DOWN_PIN=16, DPAD_LEFT_PIN=13, DPAD_RIGHT_PIN=6, DISPLAY_GPIO_DC=22, DISPLAY_GPIO_RST=27` — every value matches 09-02-SUMMARY.md's table exactly |
| 13 | No "placeholder, hardware-gated" or "TBD" language survives anywhere in `spr_tool/` | ✓ VERIFIED | `grep -rn "TBD\|placeholder, hardware-gated" spr_tool/` → zero matches |
| 14 | A regression test fails if any two GPIO constants are ever set to the same pin (GPIO-23 class of bug) | ✓ VERIFIED | `test_pi_config_gpio_pins_are_unique` and `test_button_pins_never_collide_with_spi_bus` both present and passing in `tests/test_pi_hw.py` |
| 15 | Full existing test suite still passes after the pin-value change | ✓ VERIFIED | `python -m pytest -q` → 177 passed, 2 skipped (pre-existing Windows symlink-privilege skips, unrelated to this phase) |
| 16 | Phase 8's 08-07 Task 3 step 1 (pin confirmation) is satisfied, unblocking that paused checkpoint | ✓ VERIFIED | `pi_config.py` no longer carries guessed values (the literal blocker); STATE.md explicitly records "08-07 Task 3 step 1 (pin confirmation) now satisfied by Phase 9" |

**Score:** 16/16 truths verified

### Required Artifacts

| Artifact | Expected | Status | Details |
| -------- | -------- | ------ | ------- |
| `scripts/test_pi_hw.py` | Standalone candidate-pin scan + live LCD readout bring-up probe, ≥120 lines, contains `CANDIDATE_PINS = [3, 5, 6, 16, 13, 26, 19, 21, 20, 15, 12, 14, 23]` | ✓ VERIFIED | 276 lines; exact `CANDIDATE_PINS` literal present (`grep -c` = 1); contains `build_buttons`, `detect_new_presses`, `draw_display_check`, `draw_scan_readout`, `format_summary`, `parse_args`, `main` |
| `tests/test_pi_hw.py` | Hardware-free unit tests, ≥80 lines, contains `def test_scan_skips_unavailable_pin` | ✓ VERIFIED | 250 lines; 14 tests total (all pass); `FakeButton`/`RecordingDraw` monkeypatch pattern present |
| `spr_tool/pi_config.py` | Confirmed BCM pin constants consumed by `pi_buttons.py`/`pi_display.py`, contains `BUTTON_A_PIN` | ✓ VERIFIED | 44 lines; all 8 pin constants present with confirmed values and dated provenance docstring |
| `.planning/phases/09-rpi-button-and-lcd-test-script/09-02-SUMMARY.md` | Confirmed press-order → BCM pin table and DC/RST outcome | ✓ VERIFIED | Contains full table, DC/RST verdict (22/27), skipped-list, and the hardware bug/fix deviation note |

### Key Link Verification

| From | To | Via | Status | Details |
| ---- | -- | --- | ------ | ------- |
| `scripts/test_pi_hw.py` | `spr_tool/pi_display.py` | imports/calls existing render pipeline (D-06) | ✓ WIRED | 11 call sites matching `pi_display\.(create_device\|render_frame\|_draw_heading_bar\|_draw_body_lines\|_draw_footer_hint\|_font)` |
| `scripts/test_pi_hw.py` | `spr_tool/pi_config.py` | reuses existing debounce constant | ✓ WIRED | `pi_config.BUTTON_BOUNCE_TIME_S` referenced exactly once, no second debounce constant declared |
| `scripts/test_pi_hw.py` | `gpiozero` | per-candidate Button construction guarded against construction failure | ✓ WIRED (evolved) | Originally `except GPIOZeroError` per plan; broadened to `except Exception` after the real hardware run surfaced a raw `lgpio.error` that is not a `GPIOZeroError` subclass (documented deviation, see below) — the underlying intent (D-01: scan never crashes) is more robustly satisfied than the original plan literal |
| `tests/test_pi_hw.py` | `scripts/test_pi_hw.py` | `importlib.util.spec_from_file_location` path-load | ✓ WIRED | Present once, loads under alias `spr_hw_probe`, used throughout the test file |
| `spr_tool/pi_config.py` | `spr_tool/pi_buttons.py` | `PiButtons` constructs `Button` from `BUTTON_A_PIN`/`BUTTON_B_PIN`/`DPAD_UP_PIN`/`DPAD_DOWN_PIN` | ✓ WIRED | `pi_buttons.py` reads all four constants unchanged; docstring updated to state pins are hardware-confirmed |
| `spr_tool/pi_config.py` | `spr_tool/pi_display.py` | `create_device()` passes `DISPLAY_GPIO_DC`/`DISPLAY_GPIO_RST` to luma's `spi()` | ✓ WIRED | `gpio_DC=pi_config.DISPLAY_GPIO_DC` / `gpio_RST=pi_config.DISPLAY_GPIO_RST` present in `create_device()`, executable body untouched (docstring-only edit confirmed) |

### Data-Flow Trace (Level 4)

Not applicable in the standard web/DB sense — this is a hardware CLI probe, not a data-driven UI. The equivalent trace is: does `draw_scan_readout`'s `confirmed` list actually originate from real `gpiozero.Button.is_pressed` reads rather than a static/hardcoded value?

| Artifact | Data Variable | Source | Produces Real Data | Status |
| -------- | -------------- | ------ | ------------------- | ------ |
| `draw_scan_readout` (LCD readout) | `confirmed: list[(seq, pin)]` | `main()`'s poll loop → `detect_new_presses(buttons, ...)` → `buttons[pin].is_pressed` (real `gpiozero.Button` against real GPIO on hardware) | Yes — confirmed by the actual hardware run in 09-02-SUMMARY.md (10 real button presses produced 10 real history rows on the physical LCD, no static/empty fallback) | ✓ FLOWING |

### Requirements Coverage

No formal REQ-IDs exist for this phase (v1.1 add-on, scope governed by 09-CONTEXT.md's D-01 through D-09 decisions; confirmed zero matches for "Phase 9"/"09-rpi" in `.planning/REQUIREMENTS.md`). Decisions verified in place of REQ-IDs:

| Decision | Description | Status | Evidence |
| -------- | ------------ | ------ | -------- |
| D-01 | Discovery mode: scan candidates, no assumption placeholders are correct | ✓ SATISFIED | `CANDIDATE_PINS` scanned unconditionally; skip-on-error never aborts scan |
| D-02 | Candidate list seeded from vendor (Spotpear) `key_test_gpiozero.py` leads | ✓ SATISFIED | Comment block cites the vendor script and 09-RESEARCH.md provenance |
| D-03 | One combined script, not separate button/LCD scripts | ✓ SATISFIED | Single `scripts/test_pi_hw.py` drives both buttons and LCD |
| D-04 | Lives at `scripts/test_pi_hw.py`, not installed as a package entry | ✓ SATISFIED | No `pyproject.toml`/`deploy.sh` changes; no `scripts/__init__.py` |
| D-05 | Live pin-scan readout, not a static test pattern | ✓ SATISFIED | `draw_scan_readout` shows live last-press + history, updates on change |
| D-06 | Reuse `pi_display.py`'s drawing code verbatim | ✓ SATISFIED | Zero new colors/fonts/spacing declared; all drawing routed through existing helpers |
| D-07 | Actually run the script against physical hardware via a hardware-gated checkpoint | ✓ SATISFIED | 09-02 checkpoint executed and recorded in 09-02-SUMMARY.md |
| D-08 | Update `pi_config.py` directly with confirmed values in this phase | ✓ SATISFIED | `pi_config.py` rewritten with confirmed values, placeholder language stripped |
| D-09 | Keep the script permanently as a field diagnostic tool | ✓ SATISFIED | Docstring states "KEEP THIS FILE (D-09)"; file remains in `scripts/` |

No orphaned requirements — REQUIREMENTS.md has no Phase 9 mappings to reconcile.

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
| ---- | ---- | ------- | -------- | ------ |
| — | — | None found | — | `grep -n -E "TODO\|FIXME\|XXX\|HACK"` and "coming soon/not yet implemented/not available" scans across `scripts/test_pi_hw.py`, `tests/test_pi_hw.py`, `spr_tool/pi_config.py`, `spr_tool/pi_buttons.py`, `spr_tool/pi_display.py` returned zero matches |

One noteworthy but non-blocking item: `build_buttons()`'s exception guard was widened from the plan's literal `except GPIOZeroError` to `except Exception` (with a `# noqa: BLE001` comment explaining why) after the real hardware run surfaced a raw `lgpio.error`. This is a deliberate, documented, tested fix (not a stub or regression) — flagged here only for transparency, not as a gap.

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
| -------- | ------- | ------ | ------ |
| Full test suite green | `python -m pytest -q` | 177 passed, 2 skipped (pre-existing unrelated Windows symlink-privilege skips) | ✓ PASS |
| Phase-9-specific tests green | `python -m pytest tests/test_pi_hw.py -q` | 14 passed | ✓ PASS |
| `scripts/test_pi_hw.py` imports cleanly with no hardware present | `python -c "import importlib.util,pathlib;s=importlib.util.spec_from_file_location('p',pathlib.Path('scripts/test_pi_hw.py'));m=importlib.util.module_from_spec(s);s.loader.exec_module(m)"` (implicitly exercised by every test in `tests/test_pi_hw.py` via the same load pattern) | No import errors; module loads and all 14 dependent tests pass | ✓ PASS |
| Actual GPIO/LCD hardware behavior (button presses, display rendering) | N/A — cannot run on this Windows dev machine | Verified instead against 09-02-SUMMARY.md's authoritative hardware-run record, per task instructions | ? SKIP (hardware-only, already recorded) |

### Human Verification Required

None. All observable truths are either verified programmatically on this dev machine or already verified against the authoritative 09-02-SUMMARY.md hardware-run record (the task instructions explicitly designate this SUMMARY as ground truth rather than something to re-run). No further human action is needed to close out this phase's own scope.

Note: Phase 8's 08-07 Task 3 steps 2-6 (deploy idempotency re-run, full Home Menu bring-up, radio USB smoke test, D-05 gate check, reboot test) remain a separate, explicitly out-of-scope checkpoint for Phase 8 — not a gap in Phase 9.

### Gaps Summary

No gaps found. All 16 must-have truths across the three plans (09-01 script build, 09-02 hardware bring-up, 09-03 pin write-back) are verified either by direct code/test inspection on this machine or against the authoritative hardware-run record in 09-02-SUMMARY.md. The full test suite is green with no regressions (177 passed, 2 pre-existing unrelated skips). `spr_tool/pi_config.py` holds real, hardware-confirmed pin values with all placeholder/TBD language removed, and new regression guard tests (pin uniqueness, SPI-bus collision) protect against the exact class of bug this phase was designed to catch. The phase goal — discovering real pin numbers, proving the LCD driver on physical hardware, and writing confirmed values into `pi_config.py` to unblock Phase 8 — is fully achieved.

---

*Verified: 2026-07-31T06:59:11Z*
*Verifier: Claude (gsd-verifier)*
