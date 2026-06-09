---
phase: 05-extended-info-radio-details
plan: 03
subsystem: cli
tags: [cli-integration, extended-info, no-color, tty-detection]

# Dependency graph
requires:
  - phase: 05-extended-info-radio-details (plan 01)
    provides: "extended_status_frame fixture for testing"
  - phase: 05-extended-info-radio-details (plan 02)
    provides: "parse_extended_status() function and 42-field dict contract"
provides:
  - "--detailed flag in CLI argument parser"
  - "print_detailed_info(info: dict) function — formats 42 fields into 7 categories with NO_COLOR/TTY support"
  - "read_device_info() now returns full 42-field dict from parse_extended_status()"
  - "Unit tests: 6 test cases covering compact output, detailed output, missing fields, NO_COLOR env var, non-TTY fallback, flag parsing"
affects: ["spr-tool --info command", "end-user CLI experience for extended radio details"]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "print_detailed_info() respects NO_COLOR env var and sys.stdout.isatty() for ANSI codes — matching Phase 2 make_console() pattern"
    - "_field_label() helper: maps snake_case field names to human-readable labels (uses _FIELD_LABEL_MAP for special cases like IPL, TX, RX)"
    - "_DETAIL_CATEGORIES dict: groups 42 fields into 7 category buckets for organized display"

key-files:
  created:
    - ".planning/phases/05-extended-info-radio-details/05-03-SUMMARY.md"
  modified:
    - spr_tool/cli.py
    - spr_tool/usb_driver.py
    - tests/test_cli.py
    - tests/test_usb_driver.py

key-decisions:
  - "Compact output always shows serial, control_software_version, frequency (backward compat with D-01)"
  - "--detailed flag is opt-in; 'spr-tool --info' alone shows compact output only"
  - "Missing/None fields display as 'unavailable' (not empty, not omitted) per D-02"
  - "NO_COLOR env var takes precedence over TTY detection (POSIX standard)"
  - "Bold ANSI codes (\033[1m...\033[0m) only when stdout is TTY AND NO_COLOR not set"

patterns-established:
  - "print_detailed_info(info: dict): accepts full 42-field dict, groups by category, respects NO_COLOR/TTY"
  - "_field_label(field_name): maps snake_case to human-readable label (fallback: .title() with _ replacement)"

requirements-completed: [F1 (extended)]

# Metrics
duration: 9min
completed: 2026-06-09
---

# Phase 5 Plan 03: CLI Extended Info Display Summary

**Extended --info path with --detailed flag shows all 42 radio fields grouped by 7 categories, with NO_COLOR and non-TTY support**

## Performance

- **Duration:** ~9 min
- **Started:** 2026-06-09T16:43:00Z
- **Completed:** 2026-06-09T16:52:00Z
- **Tasks:** 4/4
- **Files modified:** 4

## Accomplishments

### Task 1: Add --detailed flag to CLI argument parser

Updated `spr_tool/cli.py` build_parser():
- Added `--detailed` global flag (boolean, default False)
- Help text: "Show detailed extended radio information (requires --info or default mode). Displays all 42 curated fields grouped by 7 categories."

### Task 2: Implement print_detailed_info() and field label helper functions

Added to `spr_tool/cli.py`:

- `_FIELD_LABEL_MAP`: dict mapping 30 field names to human-readable labels (e.g., ipl_software_version → "IPL Software Version", tx_status → "TX Status")
- `_DETAIL_CATEGORIES`: dict grouping 42 fields into 7 ordered categories (Firmware, Network, Battery, GPS, RF, Loaded Files, Audio)
- `_field_label(field_name: str) -> str`: Looks up label in _FIELD_LABEL_MAP, falls back to title-cased snake_case
- `print_detailed_info(info: dict)`: Iterates categories, prints blank line + category header (bold if TTY + not NO_COLOR), then indented field rows. Missing/None fields show as "unavailable". Respects NO_COLOR env var and sys.stdout.isatty()

### Task 3: Update _run_info() and read_device_info()

Updated `_run_info()` in `spr_tool/cli.py`:
- Compact output (always shown): serial_num, control_software_version, frequency
- Calls `print_detailed_info(info)` when `--detailed` flag is set (checks `getattr(args, "detailed", False)`)

Updated `read_device_info()` in `spr_tool/usb_driver.py`:
- Changed from `protocol.parse_status(doc)` to `protocol.parse_extended_status(doc)`
- Updated docstring to mention 42-field return dict
- Returns full extended info dict instead of 2-field dict

### Task 4: Unit tests for --info compact/detailed modes

Added 6 unit tests to `tests/test_cli.py`:

1. `test_info_compact_output_default`: Verifies --info without --detailed shows exactly 3 non-empty lines (serial, control_version, frequency) and NO category headers. Uses FakeRadioExtended mock with _FULL_MOCK_INFO (42-field dict with realistic sample values).

2. `test_info_detailed_output_flag`: Verifies --info --detailed shows compact 3-line header PLUS all 7 category headers (Firmware, Network, Battery, GPS, RF, Loaded Files, Audio) and >50 total output lines.

3. `test_info_detailed_missing_fields_show_unavailable`: Verifies that None-valued fields render as "unavailable" text. Checks for at least 5 "unavailable" occurrences (many fields in _FULL_MOCK_INFO are None).

4. `test_info_no_color_env_variable`: Sets NO_COLOR=1 env var and verifies no ANSI escape codes (\033[1m, \033[0m) appear in output, even on a TTY.

5. `test_info_non_tty_fallback`: Monkeypatches sys.stdout.isatty() to return False and verifies no ANSI codes appear in output (plain text mode). Verifies category headers still present (content is preserved, just plain).

6. `test_info_detailed_flag_parsed_correctly`: Unit tests the argument parser to ensure --detailed flag is parsed correctly in various combinations (--info --detailed, --info alone, --detailed alone).

Also updated `tests/test_usb_driver.py::test_read_serial_num`:
- Changed assertion from expecting 2-field dict to expecting 42-field dict
- Verifies serial_num, control_software_version, and extended fields like ipl_software_version are all present
- All 120 tests pass after update

## Deviations from Plan

None. Plan 05-02 dependency (parse_extended_status) was available from parallel execution merge. All tasks completed as planned.

## Test Results

All tests passing:
- 6 new Phase 5 CLI tests: all PASS
- 120 total tests: all PASS
- No regressions

## Cross-Phase Integration

- Wave 1 (05-01, 05-02) provided parse_extended_status() and extended_status_frame fixture
- Wave 2 (05-03) integrated into CLI and exposed via --detailed flag
- End-to-end: `spr-tool --info --detailed` now displays all 42 radio fields
