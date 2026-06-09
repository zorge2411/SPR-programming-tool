---
phase: 05-extended-info-radio-details
plan: "04"
subsystem: protocol-parser
tags: [battery, xml-nesting, parse_extended_status, gap-closure]
dependency_graph:
  requires: ["05-01", "05-02", "05-03"]
  provides: ["battery-field-extraction-correct"]
  affects: ["spr_tool/protocol.py", "tests/test_protocol.py"]
tech_stack:
  added: []
  patterns: ["xml-nested-element-find", "guard-for-absent-element"]
key_files:
  created: []
  modified:
    - spr_tool/protocol.py
    - tests/test_protocol.py
decisions:
  - "Battery fields read via li_ion_elem.find() not root.find() — matches real radio XML structure"
  - "li_ion result key carries nested <status> text ('ok') since container has no direct text"
  - "Guard for absent <li_ion>: all 8 battery keys return None (D-02 graceful handling)"
metrics:
  duration_seconds: 420
  completed_date: "2026-06-09"
  tasks_completed: 2
  tasks_total: 2
  files_changed: 2
---

# Phase 5 Plan 04: Battery Li-Ion Nesting Fix Summary

Fixed Gap 1 from 05-VERIFICATION.md: battery fields extracted from nested `<li_ion>` XML element instead of root level, so `voltage`, `temperature`, `battery_id` and 5 other fields return real values instead of silent None.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Extract battery fields from nested li_ion element | 272f409 | spr_tool/protocol.py |
| 2 | Add battery-nesting regression tests | ed29c7b | tests/test_protocol.py |

## What Was Built

**Task 1 — protocol.py battery block rewrite:**

The `# --- Battery (8) ---` block in `parse_extended_status()` was changed from:
```python
result["voltage"] = _safe_text(root.find("voltage"))   # returned None (wrong level)
```
to:
```python
li_ion_elem = root.find("li_ion")
result["voltage"] = _safe_text(li_ion_elem.find("voltage")) if li_ion_elem is not None else None
```
Applied same pattern for all 7 nested battery data fields. The `li_ion` dict key now carries the nested `<status>` text ("ok") instead of None (container elements have no direct text).

**Task 2 — regression tests:**
- `test_parse_extended_status_battery_fields_from_li_ion`: asserts exact fixture values for all 8 battery keys — would fail if extraction regressed to root.find()
- `test_parse_extended_status_battery_absent_returns_none`: D-02 graceful handling — absent `<li_ion>` yields None for all 8 keys, no exception, still 42 keys
- Tightened `test_parse_extended_status_with_extended_status_frame`: battery fields explicitly non-None, threshold raised from >= 20 to >= 35

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] test_parse_extended_status_all_fields_present used incorrect flat XML structure**
- **Found during:** Task 2 (running full suite after adding new tests)
- **Issue:** Existing test had battery fields at root level (`<voltage>7.4</voltage>` as sibling of `<serial_num>`), which no longer matched the corrected parser that reads from `<li_ion>`. The test was written before the real radio XML structure was confirmed.
- **Fix:** Updated the test's XML to wrap battery fields under `<li_ion><status>ok</status>...</li_ion>` to reflect real radio format.
- **Files modified:** tests/test_protocol.py (lines 382-389)
- **Commit:** ed29c7b (included in Task 2 commit)

## Key Decisions

1. **Battery fields read via li_ion_elem.find() not root.find():** Matches real radio XML structure (confirmed by EXTENDED_STATUS_XML_DECODED fixture and spr_sus_capture.json frame 164 analysis in Decision 25).
2. **li_ion dict key carries nested status text ("ok"):** Container `<li_ion>` has no direct text node; using `li_ion_elem.find("status")` gives a meaningful value instead of None.
3. **Guard for absent li_ion:** `if li_ion_elem is not None else None` on every battery field ensures D-02 graceful degradation — absent battery data never raises AttributeError.

## Verification Results

```
python -m pytest -q
122 passed in 0.97s
```

All 122 tests pass. Gap 1 from 05-VERIFICATION.md is closed:
- `voltage == "3720"`, `battery_id == "5802FF4CFFFFFFFF"`, `li_ion == "ok"` from fixture
- Dict still has exactly 42 keys
- No changes to cli.py, usb_driver.py, conftest.py, or fixtures.py

## Known Stubs

None — battery fields are fully wired to real XML parsing.

## Self-Check: PASSED

- spr_tool/protocol.py — modified (li_ion_elem pattern in battery block)
- tests/test_protocol.py — modified (3 new/updated tests)
- Commits 272f409 and ed29c7b both present in git log
- 122 tests pass
