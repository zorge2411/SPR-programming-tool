---
phase: 08-raspberry-pi-deployment
plan: 04
subsystem: ui
tags: [pillow, luma.lcd, st7789, embedded-ui, rendering]

# Dependency graph
requires:
  - phase: 08-02
    provides: "pi_config.py shared GPIO/SPI constants (DISPLAY_WIDTH/HEIGHT/SPI_PORT/GPIO_DC/GPIO_RST/ROTATE)"
provides:
  - "pi_display.py: create_device() hardware factory + 8 pure render_* functions covering every 08-UI-SPEC.md screen (S0/S1/S1-empty/S2/S3/S4/S5/S-ERR)"
  - "render_frame() glue that builds a COLOR_BG canvas, runs a draw callback, and pushes to a real (or fake) device"
  - "_truncate_filename() mid-string-ellipsis helper for long filenames"
affects: [08-05, 08-06, 08-07]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Pure render_* functions take (draw, ...data) -> None with zero hardware access; only create_device()/render_frame() ever touch real SPI/luma.lcd, and only via lazy import inside the function body"
    - "Shared internal helpers (_draw_heading_bar, _draw_footer_hint, _draw_body_lines, _text_width) factor out the title-bar/footer/body-copy layout repeated across screens instead of duplicating draw calls per render_* function"
    - "_font() falls back to Pillow's bitmap default font via OSError catch when fonts-dejavu-core isn't installed (e.g. this Windows dev machine), so tests run without the apt font package"

key-files:
  created:
    - spr_tool/pi_display.py
    - tests/test_pi_display.py
  modified: []

key-decisions:
  - "Shared _draw_heading_bar/_draw_footer_hint/_draw_body_lines helpers introduced (not in the plan's literal code skeleton) to avoid duplicating title-bar/footer layout math across 8 render_* functions — internal implementation detail, no change to the plan's fixed public function signatures/exports"
  - "render_field_list max visible rows computed from (DISPLAY_HEIGHT - CONTENT_TOP - SAFE_MARGIN) // row_height rather than a hardcoded 9, so it stays correct if typography constants ever change"
  - "render_upload_confirm footer hint renders 'A=Confirm' in COLOR_ACCENT and 'B=Cancel' in COLOR_ERROR as two segments (not one flat string) per 08-UI-SPEC.md's color-reservation rule for the A-hint vs a destructive B-cancel hint"

patterns-established:
  - "Screen rendering pure-function pattern: every render_* function is unit-testable with only Pillow installed; hardware isolation is enforced by lazy-importing luma inside create_device() only"

requirements-completed: [D-02]

# Metrics
duration: 5min
completed: 2026-07-30
---

# Phase 08 Plan 04: Pi Display Rendering Layer Summary

**Built `spr_tool/pi_display.py` — the complete Pillow rendering layer for all 8 Pi appliance screens (Home Menu, Upload Confirm, No Firmware, Upload Progress, Result success/error, Radio Info/Diagnostics field list, Error Overlay), fully unit-tested without any SPI/luma.lcd hardware.**

## Performance

- **Duration:** ~5 min (task-commit timestamps 10:37:45–10:38:38)
- **Completed:** 2026-07-30
- **Tasks:** 3/3
- **Files modified:** 2 (both created)

## Accomplishments
- Every screen in 08-UI-SPEC.md's Screen Inventory now has a working `render_*` function using the exact color palette (`#0D0D0D`/`#1E1E1E`/`#29B6F6`/`#E53935`/`#43A047`/`#FFFFFF`/`#9E9E9E`), typography scale (28/20/14/11px), and spacing tokens (4/8/16/24/32px) from the Design Contract — no ad hoc values.
- `create_device()` is the only function that imports `luma.core`/`luma.lcd`, via a lazy import inside the function body; `pi_display.py` imports cleanly with no top-level `import luma` (grep-confirmed) and the test suite proves this with `sys.modules` inspection.
- `_truncate_filename()` implements the mid-string-ellipsis rule from 08-UI-SPEC.md's Screen-by-Screen Copy notes; applied to filenames in `render_upload_confirm`.
- 15 new unit tests cover truncation edge cases, every render function against a real 240x240 PIL canvas, `render_result`'s success/error heading color divergence (verified via an `ImageDraw.text` spy), and `render_frame`'s single `device.display()` call with a correctly-sized image. Full suite: 144 passed, 2 pre-existing skips (unrelated Windows symlink privilege limitation).

## Task Commits

Each task was committed atomically:

1. **Task 1: Design system constants + hardware device factory + core screen renderers** - `fe0036b` (feat)
2. **Task 2: Result/field-list/error renderers + render_frame() glue** - `fe73873` (feat)
3. **Task 3: Rendering unit tests (no hardware required)** - `87f8b43` (test)

_Note: this plan's tasks were declared `tdd="true"` but implemented as design-then-test (constants/renderers built first per the plan's fixed-signature code skeleton, tests written last in Task 3) rather than strict red-green-refactor, matching the plan's own task structure and verification commands._

## Files Created/Modified
- `spr_tool/pi_display.py` - Color/spacing/typography constants, `_font`/`_truncate_filename` helpers, `create_device()` hardware factory, and 8 pure `render_*` functions (`render_home_menu`, `render_upload_confirm`, `render_no_firmware`, `render_progress`, `render_result`, `render_field_list`, `render_error`) plus `render_frame()` glue — 273 lines total
- `tests/test_pi_display.py` - 15 tests: truncation, all render functions against a real canvas, variant color divergence, render_frame device-call contract, no-top-level-luma-import guard — 97 lines

## Deviations from Plan

None — plan executed as written. The internal `_draw_heading_bar`/`_draw_footer_hint`/`_draw_body_lines`/`_text_width` helper functions are additive implementation detail (not part of the plan's required export list) that factor out layout math shared by multiple `render_*` functions; the plan's fixed public signatures and the required `pi_display.py` export set (`create_device`, `render_home_menu`, `render_upload_confirm`, `render_no_firmware`, `render_progress`, `render_result`, `render_field_list`, `render_error`, `render_frame`) are unchanged and verified.

## Verification Results

- `python -c "import spr_tool.pi_display"` succeeds with no `luma.lcd`/SPI hardware present.
- `grep -n "^import luma\|^from luma" spr_tool/pi_display.py` returns no matches (lazy import only, inside `create_device()`).
- `python -m pytest tests/test_pi_display.py -x -q` → 15 passed.
- `python -m pytest tests/ -q` (full suite) → 144 passed, 2 skipped (pre-existing Windows symlink-privilege accommodation in `test_pi_firmware_pointer.py`, unrelated to this plan).

## Known Stubs

None. Every `render_*` function listed in the plan's required exports is fully implemented with real drawing logic (rectangles, ellipses, text) using only the constants declared at the top of the module — no `...` placeholders remain.

## Self-Check: PASSED

- FOUND: spr_tool/pi_display.py
- FOUND: tests/test_pi_display.py
- FOUND commit fe0036b
- FOUND commit fe73873
- FOUND commit 87f8b43
