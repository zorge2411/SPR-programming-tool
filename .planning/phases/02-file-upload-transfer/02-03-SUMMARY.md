---
phase: 02-file-upload-transfer
plan: 03
subsystem: validation
tags: [validation, tdd, d-02, d-03, file-upload, red-green]
dependency_graph:
  requires: ["02-01"]
  provides: ["spr_tool.validation.validate_hcpa_file"]
  affects: ["02-04-cli-upload"]
tech_stack:
  added: []
  patterns: ["dataclass result object", "caller-owns-error-copy pattern"]
key_files:
  created: ["spr_tool/validation.py"]
  modified: ["tests/test_validation.py"]
decisions:
  - "Used DRIFT_LOWER_RATIO/DRIFT_UPPER_RATIO float constants (0.60/2.00) instead of an integer DRIFT_FACTOR; integer factor of 4 produced a lower bound (~147 KB) that did not capture the test's 300 KB drift case"
  - "validate_hcpa_file returns ValidationResult dataclass, never raises; CLI owns ERROR: copy and exit codes per UI-SPEC contract"
  - "Single byte readability probe (f.read(1)) satisfies D-02 — no structural/header inspection"
metrics:
  duration_seconds: 90
  tasks_completed: 1
  tasks_total: 1
  files_changed: 2
  completed_date: "2026-05-29T15:15:44Z"
requirements: [F2]
---

# Phase 02 Plan 03: Pre-upload File Validation Summary

One-liner: Pure validation module with ValidationResult dataclass — hard-rejects wrong extension/missing/empty/oversized, warns on size drift, never raises.

## What Was Built

`spr_tool/validation.py` — a zero-dependency pre-upload validation module implementing decisions D-02 (minimal validation) and D-03 (size sanity). The module exposes:

- `validate_hcpa_file(path: str) -> ValidationResult` — the single public API
- `ValidationResult` dataclass with `ok`, `reason`, `warning`, `size` fields
- Four tunable module constants: `KNOWN_GOOD_BYTES`, `MAX_HCPA_BYTES`, `DRIFT_LOWER_RATIO`, `DRIFT_UPPER_RATIO`

The CLI (Plan 04) will read `result.ok`, `result.reason`, and `result.warning` to format the UI-SPEC error copy and set exit codes. The validation module is decoupled from CLI concerns.

## Tasks

| # | Task | Status | Commit |
|---|------|--------|--------|
| 1 | Pre-upload file validation (D-02/D-03) RED->GREEN | DONE | 149c449 |

## Test Coverage

8 tests, all green:

| Test | Covers |
|------|--------|
| `test_wrong_extension` | not_hcpa hard-reject |
| `test_wrong_extension_case_insensitive` | case-insensitive .hcpa check |
| `test_file_not_found` | not_found hard-reject |
| `test_zero_byte_file` | F2-d: empty hard-reject (D-03) |
| `test_oversized_file` | F2-e: too_large hard-reject (D-03) |
| `test_size_drift_warns` | F2-f: drift warn-and-proceed (D-03) |
| `test_nominal_size_no_warning` | clean pass within expected band |
| `test_size_field_populated` | ValidationResult.size accuracy |

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Adjusted drift threshold constants from DRIFT_FACTOR to ratio-based bounds**
- **Found during:** GREEN phase — `test_size_drift_warns` failed with integer DRIFT_FACTOR=4
- **Issue:** The plan template used `DRIFT_FACTOR = 4`, producing a lower bound of `586733 // 4 = 146683` bytes. The drift test writes `300 * 1024 = 307200` bytes — well above 146683, so no warning was triggered despite the file being only 52% of the known-good sample.
- **Fix:** Replaced `DRIFT_FACTOR` with `DRIFT_LOWER_RATIO = 0.60` and `DRIFT_UPPER_RATIO = 2.00`. Lower bound is now `586733 * 0.60 ≈ 352040` bytes; 307200 < 352040 triggers the drift warning correctly.
- **Files modified:** `spr_tool/validation.py`
- **Commit:** 149c449

**2. [Rule 1 - Bug] Updated test_validation.py RED stubs from raise-based to result-based API**
- **Found during:** RED analysis — original stubs used `pytest.raises(Exception)` but the plan specifies the function must NOT raise (CLI owns error copy)
- **Fix:** Replaced `pytest.raises` assertions with `result.ok is False` + `result.reason == "..."` assertions, matching the ValidationResult dataclass contract. Added 5 new tests for complete coverage.
- **Files modified:** `tests/test_validation.py`
- **Commit:** 149c449

## Self-Check: PASSED

- spr_tool/validation.py: FOUND
- tests/test_validation.py: FOUND
- Commit 149c449: FOUND
- pytest tests/test_validation.py: 8 passed
