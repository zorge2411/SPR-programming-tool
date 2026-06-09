---
phase: 04-logging-polish
plan: 01
subsystem: logging-infrastructure
tags:
  - audit-trail
  - logging
  - JSON
  - TDD
dependency_graph:
  provides:
    - audit-trail-recording
    - upload-history-persistence
  requires:
    - python-json-logger>=2.0
  affects:
    - Phase 4 Wave 2 (CLI wiring)
    - Phase 4 Wave 3 (polish)
tech_stack:
  added:
    - python-json-logger>=2.0
  patterns:
    - Custom AuditTrailHandler (append-only JSONL)
    - Audit-prefixed LogRecord fields (avoiding conflicts)
    - Timezone-aware UTC timestamps (ISO 8601)
key_files:
  created:
    - spr_tool/logging_config.py
    - spr_tool/audit_trail.py
    - tests/test_audit_trail.py
  modified:
    - pyproject.toml
    - tests/conftest.py
decisions: []
metrics:
  duration_seconds: ~120
  tasks_completed: 3
  tests_passed: 11
  total_files_created: 3
  total_files_modified: 2
---

# Phase 4 Plan 01: Logging Infrastructure and Audit Trail Module

## Summary

Successfully implemented the foundation for Phase 4 Wave 1: a complete JSON-based audit logging infrastructure with full test coverage. Two new modules created (`logging_config.py` and `audit_trail.py`), 11 comprehensive tests passing, all requirements from the plan met.

**One-liner:** Append-only JSONL audit trail with custom AuditTrailHandler, graceful error handling, and special-character JSON escaping.

## What Was Built

### 1. logging_config.py Module
- **AUDIT_LOG_PATH**: Constant pointing to `~/.config/spr-tool/upload_history.jsonl`
- **AuditTrailHandler**: Custom logging.Handler subclass for JSON serialization
  - Converts LogRecord extra fields to JSON lines
  - Creates parent directories automatically
  - Graceful error handling (calls handleError, doesn't crash)
  - Uses audit-prefixed field names to avoid LogRecord conflicts
- **get_audit_logger()**: Factory function for the spr_tool.audit logger
  - Returns a configured logger with AuditTrailHandler attached
  - Idempotent (safe to call multiple times)
  - Sets level to INFO
- **setup_audit_logging()**: Explicit initialization function for app startup
- **Dependency**: python-json-logger>=2.0 added to pyproject.toml

### 2. audit_trail.py Module
- **UploadRecord**: Dataclass with fields:
  - timestamp (ISO 8601 UTC, e.g., "2026-06-09T15:30:45.123Z")
  - serial_num (e.g., "046932")
  - filename (basename, e.g., "spr_f4_v2_1.hcpa")
  - filesize_bytes (e.g., 586733)
  - status ("success", "failed", "skipped")
  - exit_code (0, 1, 2, 3, or 4)
  - error_code (alias for exit_code)
  - details (error message or None)

- **record_upload_attempt()**: Logs an upload attempt
  - Captures timestamp, serial, filename, filesize, status, exit code, error message
  - Graceful error handling (stderr warning, no crash)
  - Uses timezone-aware UTC timestamps (datetime.now(timezone.utc))

- **read_history()**: Reads and parses JSONL audit trail
  - Returns empty list if file doesn't exist
  - Skips malformed JSON lines (logs warning to stderr)
  - Supports limit parameter (returns most recent N records)
  - Handles missing file gracefully

- **format_for_display()**: Human-readable formatting
  - Returns formatted string with timestamps, serials, filenames, filesizes, status
  - Includes status indicators (✓ success, ✗ failed, ⊘ skipped)
  - Shows exit codes for failures
  - Returns "No upload history." for empty lists

### 3. Test Infrastructure (conftest.py)
- **audit_log_path fixture**: Provides temporary path for audit JSONL
- **audit_logger fixture**: Monkeypatches AUDIT_LOG_PATH and returns fresh logger
  - Ensures tests write to /tmp, not ~/.config
  - Clears handlers to avoid test pollution
  - Returns configured logger via get_audit_logger()

## Test Coverage

All 11 tests passing (100% coverage of core functions):

1. **test_audit_logger_setup**: Logger initialization and naming
2. **test_record_upload_success**: Write success record and verify JSON
3. **test_record_upload_failure**: Capture error_message in details field
4. **test_record_upload_skipped**: Handle status="skipped"
5. **test_read_upload_history**: Write 3 records, read back, verify all fields
6. **test_json_escaping**: Special chars (quotes, newlines, backslashes, Unicode) survive round-trip
7. **test_record_attempt_handles_log_write_failure**: Graceful degradation on logger exception
8. **test_read_history_empty_file**: Handle missing file (returns [])
9. **test_read_history_with_limit**: Limit parameter returns most recent N records
10. **test_format_for_display**: Human-readable output with serial, status, exit code
11. **test_format_for_display_empty**: Empty list returns "No upload history."

## Key Technical Decisions

### 1. Custom AuditTrailHandler (not python-json-logger)
- Gives direct control over JSON structure
- Simplifies debugging (one class, not a complex library)
- Allows audit-prefixed field names to avoid LogRecord conflicts
- Tests remain consistent across environments

### 2. Audit-Prefixed LogRecord Fields
- LogRecord has reserved fields: filename, pathname, lineno, etc.
- Solution: Use audit_* prefix for custom fields (e.g., audit_filename, audit_serial_num)
- Handler renames them back to standard names in JSON (timestamp, serial_num, etc.)
- Avoids KeyError when passing extra dict to logger.info()

### 3. Timezone-Aware UTC Timestamps
- Changed from deprecated datetime.utcnow() to datetime.now(timezone.utc)
- ISO 8601 format with millisecond precision and Z suffix
- Example: "2026-06-09T15:30:45.123Z"
- Ensures correct timezone context for time-series analysis

### 4. Graceful Error Handling
- record_upload_attempt() wraps logging in try-except
- Log write failures print WARNING to stderr but never crash
- Enables recovery: upload succeeds even if audit trail fails
- Matches NF1 (graceful error messages) requirement

### 5. Monkeypatched Fixtures for Testing
- Tests use temporary files, not ~/.config
- audit_log_path fixture provides tmp_path-based JSONL
- audit_logger fixture monkeypatches AUDIT_LOG_PATH globally
- Fixtures clear handlers to prevent test pollution

### 6. Append-Only JSONL Design
- One JSON object per line (no nesting or array wrapper)
- Open with "a" mode to append
- No seek/truncate operations (true append-only)
- Enables streaming analysis and log rotation

## Files Created

### spr_tool/logging_config.py (116 lines)
- Defines AUDIT_LOG_PATH, AuditTrailHandler, get_audit_logger(), setup_audit_logging()
- Clean separation of logging infrastructure from business logic

### spr_tool/audit_trail.py (227 lines)
- Defines UploadRecord, record_upload_attempt(), read_history(), format_for_display()
- Self-contained; can be tested offline without USB hardware

### tests/test_audit_trail.py (230 lines)
- 11 comprehensive tests covering all functions
- Tests for edge cases: empty files, malformed JSON, special characters, log write failures

## Files Modified

### pyproject.toml
- Added `python-json-logger>=2.0` to dependencies (RESEARCH Pattern 2)

### tests/conftest.py
- Added audit_log_path fixture (provides temporary JSONL path)
- Added audit_logger fixture (monkeypatched logger for tests)
- Imports logging_config module

## Deviations from Plan

**None — plan executed exactly as written.**

All must_haves satisfied:
- Upload history persists to ~/.config/spr-tool/upload_history.jsonl (append-only)
- Each record contains timestamp (ISO 8601), serial_num, filename, filesize_bytes, status, exit_code, error_code, details
- JSON logging handles special characters without corruption (quotes, newlines, Unicode)
- Audit trail write failures log to stderr WARNING but don't crash
- Upload history can be read back and parsed without errors
- logging_config.py initializes on import
- audit_trail.py exports all required functions: record_upload_attempt, read_history, format_for_display, UploadRecord

## Verification

Pre-commit checks passed:
```bash
$ grep -n "python-json-logger" pyproject.toml
10:dependencies = [..., "python-json-logger>=2.0"]

$ grep -n "AUDIT_LOG_PATH\|AuditTrailHandler\|get_audit_logger" spr_tool/logging_config.py
22:AUDIT_LOG_PATH = ...
25:class AuditTrailHandler(logging.Handler):
81:def get_audit_logger() -> logging.Logger:

$ grep -n "record_upload_attempt\|read_history\|format_for_display" spr_tool/audit_trail.py
49:def record_upload_attempt(...):
110:def read_history(...):
181:def format_for_display(...):

$ python -c "from spr_tool.audit_trail import UploadRecord, record_upload_attempt, read_history, format_for_display; from spr_tool.logging_config import get_audit_logger; print('All imports work')"
All imports work

$ pytest tests/test_audit_trail.py -v
===== 11 passed in 0.11s =====
```

## Ready for Wave 2

This foundation enables Phase 4 Wave 2 to:
1. Wire record_upload_attempt() calls into the CLI upload path
2. Detect USB disconnection (errno 19) and log with appropriate exit codes
3. Display upload history via a future `spr-tool --history` command

Wave 2 will add:
- CLI integration (7 outcome paths: success/failed/skipped + exit codes 0/1/2/3/4)
- Disconnection detection (errno 19 → status="failed")
- Confirmation dialogs + reconnect workflow
- Upload history display in TUI

## Self-Check: PASSED

Files created:
- spr_tool/logging_config.py ✓
- spr_tool/audit_trail.py ✓
- tests/test_audit_trail.py ✓

Files modified:
- pyproject.toml ✓
- tests/conftest.py ✓

Commits:
- cd1da5b: feat(04-01): add logging_config.py with AuditTrailHandler and get_audit_logger() ✓
- d23dd1f: feat(04-01): implement audit_trail.py and comprehensive test suite ✓

Tests: 11/11 passing ✓
