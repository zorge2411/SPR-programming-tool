---
phase: 05-extended-info-radio-details
plan: 01
subsystem: testing
tags: [pytest, fixtures, xml, usb, status-parsing]

# Dependency graph
requires:
  - phase: 01-usb-protocol-implementation
    provides: "EP 0x84 frame structure, status XML format, serial_num leading-zero pattern"
  - phase: 03-status-verification
    provides: "spr_sus_capture.json frames 116/132/154/164/174/178 with real status XML data"
provides:
  - "extended_status_frame pytest fixture (1655 bytes, all D-03 categories)"
  - "EXTENDED_STATUS_XML_DECODED constant with complete XML and field coverage docs"
  - "Structural documentation: battery nested under li_ion, gps_fix uses value attribute"
affects:
  - 05-02 (parser tests use extended_status_frame to validate parse_extended_status)
  - 05-03 (CLI tests use extended_status_frame to validate --info --detailed output)

# Tech tracking
tech-stack:
  added: []
  patterns:
    - "Multi-buffer status frame reconstruction (spr_sus_capture frame 116+132 = full mission XML)"
    - "Synthesized fixture with real+representative values for missing capture categories"

key-files:
  created: []
  modified:
    - tests/conftest.py
    - tests/fixtures.py

key-decisions:
  - "Synthesized fixture approach: real values from capture frames 116/132/154/164/174/178 for Firmware/Network/Battery/GPS/LoadedFiles; Audio and RF signal_strength/tx_status/rx_status synthesized (not observed in capture)"
  - "Battery fields are nested under <li_ion> XML wrapper, NOT flat top-level elements (parse_extended_status must use root.find('li_ion') then li_ion.find('voltage') etc.)"
  - "gps_fix and horizontal_accuracy use XML value attribute (not text content): root.find('gps_fix').get('value'), not .text"
  - "space_vehicle_info has 2 <satellite svid=N cno=M/> child elements; count them for display"
  - "echelon_id, fill_file_details, role_file_details present but empty (text=None) on this radio"
  - "power field (D-03 RF category) is in net_change response in capture, not a separate RF frame"

patterns-established:
  - "Extended status XML is synthesized from multiple typed status responses (radio/net_change/battery/gps/mission), not a single combined frame"
  - "EXTENDED_STATUS_XML_DECODED string constant in fixtures.py provides human-readable reference for parser implementors"

requirements-completed: []

# Metrics
duration: 25min
completed: 2026-06-09
---

# Phase 5 Plan 01: Extended Status Test Fixture Summary

**Byte-exact extended_status_frame fixture (1655B) synthesized from 5 real spr_sus_capture.json status frames covering all D-03 categories, with structural quirks (battery nesting, GPS attributes) documented for the parser**

## Performance

- **Duration:** ~25 min
- **Started:** 2026-06-09T00:00:00Z
- **Completed:** 2026-06-09
- **Tasks:** 1/1
- **Files modified:** 2

## Accomplishments

- Extracted and reconstructed real XML from spr_sus_capture.json: frames 154 (radio), 174 (net_change), 178 (battery), 164 (gps), 116+132 (mission - split across two capture buffers at 512-byte boundary)
- Synthesized unified extended status XML with all 30+ D-03 fields (36 direct XML children), resolving that separate typed responses in capture must be combined into one fixture
- Documented critical structural differences from naive D-03 field names: battery nested under `<li_ion>`, GPS attributes vs text content, empty loaded file fields on this radio
- All 104 existing tests continue to pass with zero regressions

## Task Commits

1. **Task 1: Extract/synthesize extended status XML fixture** - `922f7dd` (feat)

## Files Created/Modified

- `tests/conftest.py` - Added `extended_status_frame` fixture (1655-byte EP 0x84 frame with all D-03 categories)
- `tests/fixtures.py` - Added `EXTENDED_STATUS_XML_DECODED` constant and comprehensive field coverage comment block

## Decisions Made

1. **Synthesized fixture approach**: spr_sus_capture.json contains no single "all categories" status frame. Radio sends separate typed responses per category. The fixture combines real values from frames 154/174/178/164/116 with synthesized values for Audio (headset/usbaudio/vol/alc/mic/sidetone) and RF (signal_strength/tx_status/rx_status). `power` field comes from the net_change frame.

2. **Battery nesting (CRITICAL for parse_extended_status)**: In the real capture, all battery fields are children of `<li_ion>` wrapper: `root.find("li_ion").find("voltage")`, NOT `root.find("voltage")`. This is the most impactful structural discovery for the parser (05-02).

3. **GPS attribute format (CRITICAL for parse_extended_status)**: `<gps_fix value="0"/>` and `<horizontal_accuracy value="0"/>` store values in XML attributes, not text content. Parser must use `.get("value")` not `.text`.

4. **Mission frame split**: Frame 116 is truncated at 512 bytes (Wireshark capture limit). Frame 132 contains the continuation (ending `</power_on_bit_results></status>`) followed by null padding and a new GPS frame. The fixture uses only the completed part (fields present in both fragments).

## Deviations from Plan

None - plan executed exactly as written. The plan explicitly anticipated that spr_sus_capture.json might not contain a "sufficiently extended frame" and prescribed the synthesized approach, which was followed.

## Issues Encountered

- Wireshark capture truncates bulk transfers at 512 bytes (Wireshark default snap length). Frame 116 (mission XML, 576 bytes) was split: first 496 XML bytes in frame 116, remainder in frame 132. Reconstructed by concatenating both fragments.
- The capture contains no audio status frames at all. Audio fields (headset, usbaudio, vol, alc, mic, sidetone) are fully synthesized with representative values.
- Battery fields confirmed nested under `<li_ion>` wrapper - D-03's field list names refer to semantic fields inside that container, not flat top-level elements. This is a key implementation constraint for 05-02.

## User Setup Required

None - no external service configuration required.

## Next Phase Readiness

- `extended_status_frame` fixture ready for use in 05-02 (parse_extended_status tests) and 05-03 (CLI --info --detailed tests)
- Structural documentation in fixtures.py provides implementor guidance for 05-02 parser
- Key constraint for 05-02: `parse_extended_status()` must handle battery nesting (`li_ion` wrapper) and GPS attribute values (not text)

---
*Phase: 05-extended-info-radio-details*
*Completed: 2026-06-09*
