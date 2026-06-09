---
phase: 05-extended-info-radio-details
plan: 02
subsystem: protocol
tags: [xml-parsing, elementtree, status-fields, extended-info]

# Dependency graph
requires:
  - phase: 01-usb-protocol-implementation
    provides: "parse_status() pattern, ET.fromstring() XML parsing, D-10 leading-zero preservation, D-11 EP 0x84"
  - phase: 05-extended-info-radio-details (plan 01)
    provides: "extended_status_frame fixture (conftest.py) — used by test_parse_extended_status_with_extended_status_frame"
provides:
  - "parse_extended_status(xml_text: str) -> dict — extracts all 42 curated fields from EP 0x84 status XML"
  - "_safe_text(elem) -> str | None — helper for safe optional-element extraction"
  - "Unit tests covering: valid all-fields XML, minimal serial-only, missing optional fields, ValueError cases, leading zeros, UTF-8 BOM, field count (42), _safe_text edge cases"
affects: [05-03-cli-extended-info-display, "any future phase using parse_extended_status"]

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "_safe_text() helper pattern: wraps ET.find() result, returns str or None, never raises"
    - "parse_extended_status() mirrors parse_status() pattern: BOM-strip, ET.fromstring, mandatory-field guard, optional via _safe_text"
    - "space_vehicle_info special case: returns child-count as str if has sub-elements, _safe_text otherwise"

key-files:
  created: []
  modified:
    - spr_tool/protocol.py
    - tests/test_protocol.py

key-decisions:
  - "_safe_text() treats whitespace-only text as None (consistent with 'field absent' semantics)"
  - "space_vehicle_info returns len(sv_elem) as str when element has child elements (GPS satellite objects)"
  - "test_parse_extended_status_with_extended_status_frame requires extended_status_frame fixture from 05-01; all other 8 tests are standalone"
  - "Backward compatible: parse_status() unchanged; parse_extended_status() is a new sibling function"

patterns-established:
  - "_safe_text(elem): optional-field extraction helper — call with ET.find() result, returns str or None"
  - "42-field dict contract: serial_num mandatory, 41 optional returning None when absent"

requirements-completed: []

# Metrics
duration: 3min
completed: 2026-06-09
---

# Phase 5 Plan 02: Extended Status Parser Summary

**parse_extended_status() extracts all 42 EP 0x84 status fields to a dict using _safe_text() helper, with mandatory serial_num validation and graceful None returns for optional fields**

## Performance

- **Duration:** ~3 min
- **Started:** 2026-06-09T16:40:00Z
- **Completed:** 2026-06-09T16:43:00Z
- **Tasks:** 2/2
- **Files modified:** 2

## Accomplishments

### Task 1: parse_extended_status() and _safe_text() in protocol.py

Added two functions to `spr_tool/protocol.py`:

- `_safe_text(elem)`: Takes optional ET element (from ET.find()), returns element.text as str or None. Handles None input, empty text, whitespace-only text — never raises.
- `parse_extended_status(xml_text: str) -> dict`: Strips BOM, parses XML, validates mandatory serial_num, extracts all 42 fields (1 mandatory + 41 optional) using _safe_text(). Returns dict with exactly 42 keys. Special handling for space_vehicle_info (child-element count vs text).

Field categories covered:
- Firmware (2): control_software_version, ipl_software_version
- Network (11): net_name, frequency, bandwidth, radio_mode, covert_mode, beacon_mode, plain_text_mode, relay_net, active_relay, role_id, echelon_id
- Battery (8): battery_id, voltage, temperature, design_capacity, nominal_available_capacity, last_measured_discharge, compensated_available_capacity, li_ion
- GPS (3): gps_fix, horizontal_accuracy, space_vehicle_info
- RF (4): signal_strength, tx_status, rx_status, power
- Loaded Files (7): fill_file_details, key_file_details, role_file_details, system_config_file_details, cam_vector_file_details, crypto, modem
- Audio (6): headset, usbaudio, vol, alc, mic, sidetone

### Task 2: Unit tests for parse_extended_status()

Added 9 tests to `tests/test_protocol.py` (8 standalone + 1 fixture-dependent):

1. `test_parse_extended_status_all_keys_present` — 42 keys matching exact D-03 field set
2. `test_parse_extended_status_minimal_only_serial` — only serial_num, all optional None
3. `test_parse_extended_status_missing_fields` — partial XML, absent categories are None
4. `test_parse_extended_status_missing_serial_num` — ValueError with "serial_num" in message
5. `test_parse_extended_status_invalid_xml` — ValueError with "XML parsing error" for malformed XML
6. `test_parse_extended_status_preserves_leading_zeros` — "046932" and "04.05" preserved as str
7. `test_parse_extended_status_handles_utf8_bom` — BOM stripped, parse succeeds
8. `test_safe_text_helper` — text/empty/None/whitespace element coverage
9. `test_parse_extended_status_all_fields_present` — 42-field full XML, 42 non-None values
10. `test_parse_extended_status_with_extended_status_frame` — uses extended_status_frame fixture (05-01 dependency)

**Results:** 8 standalone tests pass (29/29 total protocol tests pass); 1 test requires extended_status_frame fixture from 05-01 (parallel plan).

## Commits

| Task | Commit | Files | Description |
|------|--------|-------|-------------|
| 1    | 3dcd72d | spr_tool/protocol.py | feat: parse_extended_status() and _safe_text() |
| 2    | ac33200 | tests/test_protocol.py | test: 9 tests for parse_extended_status() |

## Deviations from Plan

None — plan executed exactly as written.

## Known Stubs

None — parse_extended_status() is a pure parser with no stub logic.

## Self-Check: PASSED

- [x] `spr_tool/protocol.py` modified with parse_extended_status() and _safe_text()
- [x] `tests/test_protocol.py` updated with 9 tests
- [x] Commit 3dcd72d exists (Task 1)
- [x] Commit ac33200 exists (Task 2)
- [x] 29/29 tests pass (excluding fixture-dependent test which requires 05-01)
- [x] `from spr_tool.protocol import parse_extended_status, _safe_text` importable
- [x] parse_extended_status() returns dict with exactly 42 keys
