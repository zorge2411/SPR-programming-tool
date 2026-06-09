---
phase: 05-extended-info-radio-details
plan: "05"
subsystem: protocol-parser
tags: [gps, xml-attribute, bug-fix, gap-closure]
dependency_graph:
  requires: ["05-01"]
  provides: ["gps_fix attribute extraction", "horizontal_accuracy attribute extraction"]
  affects: ["spr_tool/protocol.py", "tests/test_protocol.py"]
tech_stack:
  added: []
  patterns: ["_safe_attr() XML attribute helper parallel to _safe_text()"]
key_files:
  modified:
    - spr_tool/protocol.py
    - tests/test_protocol.py
decisions:
  - "GPS fields use XML value attribute format — _safe_attr() helper added alongside _safe_text() (Decision 26 / Gap 2)"
  - "Pre-existing test XML updated to match real radio attribute format"
metrics:
  duration_s: 420
  completed_date: "2026-06-09"
  tasks_completed: 2
  files_changed: 2
requirements: ["F1"]
---

# Phase 05 Plan 05: GPS Attribute Extraction Fix (Gap 2 Closure) Summary

Gap 2 closed: `_safe_attr()` helper added to `protocol.py`; GPS fields `gps_fix` and
`horizontal_accuracy` now read the XML `value` attribute (`<gps_fix value="0"/>`) instead of
`.text`, returning real radio values instead of silent None.

## Tasks Completed

| # | Task | Commit | Files |
|---|------|--------|-------|
| 1 | Extract GPS fields from value attribute | 56f3456 | spr_tool/protocol.py |
| 2 | Add GPS attribute-extraction regression tests | 0f6ae6d | tests/test_protocol.py |

## What Was Built

**Task 1 — `_safe_attr()` helper and GPS extraction fix (`spr_tool/protocol.py`)**

Added `_safe_attr(elem, attr="value")` alongside `_safe_text()`. The helper returns
`elem.get(attr)` as a string if present and non-empty, else None — never raises. Changed
the `# --- GPS (3) ---` block to call `_safe_attr()` for `gps_fix` and `horizontal_accuracy`.
Added a comment citing Decision 26 / Gap 2. `space_vehicle_info` block left unchanged.

**Task 2 — Regression tests (`tests/test_protocol.py`)**

Added three new tests in the Phase 5 section:
- `test_parse_extended_status_gps_from_value_attribute` — uses `extended_status_frame`
  fixture, asserts gps_fix == "0", horizontal_accuracy == "0", space_vehicle_info == "2".
- `test_parse_extended_status_gps_absent_returns_none` — minimal XML, no GPS elements,
  both fields must be None (D-02 coverage).
- `test_parse_extended_status_gps_value_attribute_inline` — inline XML with non-zero
  attribute values ("3", "12") proving attribute reading independent of fixture.

Also fixed `test_parse_extended_status_all_fields_present` (pre-existing) whose XML used
text-content format `<gps_fix>locked</gps_fix>` — updated to real attribute format
`<gps_fix value="locked"/>` (Rule 1 auto-fix, same task).

## Verification

```
python -m pytest -q
123 passed in 0.98s
```

Gap 2 verification:
```python
r = parse_extended_status(EXTENDED_STATUS_XML_DECODED)
r['gps_fix']              # "0"   (was None)
r['horizontal_accuracy']  # "0"   (was None)
r['space_vehicle_info']   # "2"   (unchanged)
len(r)                    # 42    (unchanged)
```

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Updated pre-existing test XML to use real attribute format**

- **Found during:** Task 2 full suite run
- **Issue:** `test_parse_extended_status_all_fields_present` used text-content format
  `<gps_fix>locked</gps_fix>` for GPS fields. After the Task 1 fix, `_safe_attr()` no
  longer reads `.text`, so this test failed with `AssertionError: None == 'locked'`.
  The XML in that test pre-dated Discovery of the real radio attribute format (Decision 26).
- **Fix:** Changed the two GPS elements in the test XML to use value-attribute format:
  `<gps_fix value="locked"/>` and `<horizontal_accuracy value="10.5"/>`.
- **Files modified:** `tests/test_protocol.py` lines 390-391
- **Commit:** 0f6ae6d (combined with Task 2 test additions)

## Known Stubs

None — GPS fields are fully wired from real XML to parse_extended_status() output.

## Self-Check: PASSED

- `spr_tool/protocol.py` — modified, `_safe_attr` present, GPS block uses it
- `tests/test_protocol.py` — 3 new GPS tests present, pre-existing test XML fixed
- Commit 56f3456 exists (Task 1)
- Commit 0f6ae6d exists (Task 2)
- 123 tests pass
