---
phase: 09-rpi-button-and-lcd-test-script
plan: 02
type: execute
status: complete
autonomous: false
completed: 2026-07-31
requirements: [D-07]
key-files:
  created:
    - .planning/phases/09-rpi-button-and-lcd-test-script/09-02-SUMMARY.md
  modified: []
---

# 09-02 SUMMARY — Hardware bring-up on the physical Pi Zero

The probe `scripts/test_pi_hw.py` was deployed to the real Pi Zero
(`peter@192.168.68.117`) and run against the physical button HAT + 1.54" LCD on
**2026-07-31**. This produced the confirmed BCM pin numbers Plan 09-03 writes into
`spr_tool/pi_config.py`, and settled both the DC/RST question and the GPIO-23
conflict with observed evidence (D-07).

## Deployment

- The repo had **never been deployed** — `/home/peter/spr-tool` and the venv did
  not exist. Ran the full `./deploy/deploy.sh` (passwordless sudo confirmed on the
  Pi). All 6 steps succeeded; the `spr-tool-pi` systemd service was installed,
  enabled and started, then **stopped** for the duration of the probe so it did not
  hold the SPI/GPIO pins.
- The probe imports cleanly on the Pi (`--help` exercises gpiozero +
  spr_tool.pi_display + spr_tool.pi_config with no traceback).

## Confirmed pin mapping (press order → BCM pin)

The physical HAT is a **gamepad-style layout** (not the A/B assumed by the plan):
D-pad + Start, Select, Y, X, A, B = **10 buttons**. Pressed in this order:

| seq | physical button | BCM pin | maps to pi_config constant |
|-----|-----------------|---------|----------------------------|
| 1   | **A**           | **21**  | `BUTTON_A_PIN`   (was 5)   |
| 2   | **B**           | **20**  | `BUTTON_B_PIN`   (was 6)   |
| 3   | **D-pad Up**    | **5**   | `DPAD_UP_PIN`    (was 13)  |
| 4   | **D-pad Down**  | **16**  | `DPAD_DOWN_PIN`  (was 19)  |
| 5   | **D-pad Left**  | **13**  | `DPAD_LEFT_PIN`  (was 12)  |
| 6   | **D-pad Right** | **6**   | `DPAD_RIGHT_PIN` (was 16)  |
| 7   | X               | 15      | (extra — not used by appliance) |
| 8   | Y               | 12      | (extra — not used by appliance) |
| 9   | Start           | 19      | (extra — not used by appliance) |
| 10  | Select          | 26      | (extra — not used by appliance) |

**Every one of the six placeholder guesses was wrong.** The vendor's pin *values*
were real HAT pins, just assigned to the wrong physical buttons.

### The six values Plan 09-03 writes into pi_config.py

```
BUTTON_A_PIN    = 21
BUTTON_B_PIN    = 20
DPAD_UP_PIN     = 5
DPAD_DOWN_PIN   = 16
DPAD_LEFT_PIN   = 13
DPAD_RIGHT_PIN  = 6
DISPLAY_GPIO_DC  = 22
DISPLAY_GPIO_RST = 27
```

All eight are distinct, and none is on the SPI0 bus (7/8/9/10/11) — the 09-03 guard
tests will pass.

## DC/RST verdict — CONFIRMED as 22 / 27 (NOT the 23/24 placeholders)

- With the default `DISPLAY_GPIO_DC=23 / RST=24`, the LCD showed **backlight on but
  a blank screen** — the panel was powered but no image rendered, i.e. the DC/RST
  guesses were wrong (09-RESEARCH.md Open Question 2, as anticipated).
- Retried the documented alternates one at a time. **`--dc 22 --rst 27` rendered the
  Display Check screen legibly** ("If you can read this, DC/RST pins OK."). `--dc 25
  --rst 27` and `--dc 24 --rst 25` did not.
- Verdict: **DISPLAY_GPIO_DC = 22, DISPLAY_GPIO_RST = 27.**

## GPIO-23 conflict — RESOLVED

- On the **first** run (default config, DC=23), the scan hit `lgpio.error: 'GPIO
  busy'` on pin 23: the display's DC line (then 23) had already claimed it, and the
  button scan could not. This both (a) confirmed the display genuinely owns its DC
  pin, and (b) exposed a real bug — see Deviation below.
- Once DC moved to **22**, pin 23 was **free**. In the successful `--dc 22 --rst 27`
  run, all 13 candidates constructed with **`skipped: []`** (no pin busy). Pin 23 is
  simply not wired to a physical button on this HAT (it was never pressed; unused
  candidates were 3, 14, 23).

## Deviation from Plan 09-01 (bug found on hardware, fixed under 09-02)

`build_buttons()` originally caught only `GPIOZeroError`. On this Pi's **lgpio**
backend, an already-claimed pin raises a **raw `lgpio.error`** (`'GPIO busy'`),
which is *not* a `GPIOZeroError` — so the guard let it through and crashed the whole
scan, violating D-01 ("the scan never crashes"). Fixed in commit `045e7f8`:
`build_buttons()` now skips a pin on **any** `Exception`, with a regression test
(`test_scan_skips_pin_raising_non_gpiozero_error`) simulating a non-GPIOZeroError
factory. Full suite green (11 tests in `tests/test_pi_hw.py`). The corrected file was
re-synced to the Pi before the successful run.

## Anomalies

None. All 10 buttons registered exactly one edge each, in order; no double-fires, no
always-pressed pins (no `--pull-down` needed), no dead buttons.

## Pi state left behind

- `scripts/test_pi_hw.py` present at `/home/peter/spr-tool/scripts/test_pi_hw.py`
  (fixed version).
- `spr-tool-pi` service is installed + enabled but **currently stopped**. It still
  runs the OLD placeholder pinout in its deployed `pi_config.py`; it should not be
  restarted for field use until Plan 09-03's corrected `pi_config.py` is deployed
  (a redeploy/restart is follow-on work, tracked against Phase 8's 08-07 Task 3
  step 2).

## Handoff to Plan 09-03

Write the eight confirmed values above into `spr_tool/pi_config.py`, strip the
placeholder/TBD language, and add the uniqueness + SPI-bus guard tests. D-pad
Left/Right DO have physical keys (pins 13 and 6), so neither becomes `None`.
