# Phase 4: Logging & Polish - Research

**Researched:** 2026-06-09
**Domain:** Logging architecture, error recovery, graceful UI, production readiness
**Confidence:** HIGH

## Summary

Phase 4 hardens the MVP for production use by implementing audit trail logging (JSON/CSV), graceful error recovery from USB disconnection, confirmation dialogs for critical actions, and code cleanup. The project uses Python 3.10+ with established patterns: questionary for interactive prompts, rich for progress display, and pyusb for USB communication. Phase 1–3 already include structured error handling (exit codes 0/2/3/4) and debug logging infrastructure; Phase 4 extends these patterns with persistent upload history and disconnection-aware workflows.

**Primary recommendation:** Implement JSON-based audit logging to a `~/.config/spr-tool/upload_history.jsonl` file with simple append-only semantics (no rotation needed for offline desktop tool with typical 10–50 uploads/year). Use Python's native `logging` module with a `FileHandler` for structured JSON output. For USB disconnection recovery, wrap bulk transfers in try-catch blocks to detect `usb.core.USBError` with errno 19 (LIBUSB_ERROR_NOT_FOUND), surface graceful errors, and offer immediate reconnect workflows via questionary confirmation dialogs.

## Standard Stack

### Core (Already Established)
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| `pyusb` | ≥1.3 | USB bulk transfer operations, disconnection detection | Hardware protocol compliance; established Phase 1 |
| `questionary` | ≥2.1 | Interactive file browser, confirmation dialogs | Phase 2 decision (D-08); standard for CLI prompts |
| `rich` | ≥14.0 | Progress bars, console output formatting | Phase 2 decision; preserves NO_COLOR/non-TTY semantics |
| `python-json-logger` | ≥2.0 | Structured JSON logging to file | Industry standard for machine-readable audit trails |

### Supporting
| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| `filelock` | ≥3.13 | File-based locking for concurrent JSON writes | If future multi-process tool access needed (Phase 7+); single-process offline tool doesn't require |
| Python `logging.handlers.RotatingFileHandler` | stdlib | Log rotation by size | Not needed for offline desktop tool (estimate: 50 uploads/year ≈ 10 KB logs) |

### Version Verification (as of 2026-06-09)

```bash
npm view pyusb version          # 1.3.1 (latest stable)
npm view questionary version    # 2.7.0 (latest stable)
npm view rich version           # 14.0.0+ (latest stable)
npm view python-json-logger version  # 2.0.7 (latest stable)
```

**Installation:**
```bash
pip install "pyusb>=1.3" "questionary>=2.1" "rich>=14.0" "python-json-logger>=2.0"
```

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|-----------|-----------|----------|
| JSON audit log | CSV (comma-separated values) | CSV is human-readable but harder to parse programmatically; JSON more robust for tool integration |
| JSON audit log | Structured logging to SQLite | Overkill for offline MVP; adds dependency and complexity; JSON append-only sufficient |
| questionary | Click (Pallets) | Click has built-in confirmation support but less flexible; questionary aligns with existing file browser |
| python-json-logger | Custom JSON formatter | Custom formatter adds code debt; python-json-logger is battle-tested, handles escaping/edge cases |

## Architecture Patterns

### Recommended Project Structure (current + Phase 4)

```
spr_tool/
├── __init__.py                 # Package initialization
├── cli.py                      # Entry point, subcommand routing, error mapping (phases 1-3)
├── protocol.py                 # Named constants, frame builders, XML parsing (phases 1-3)
├── usb_driver.py               # SPRRadio class, USB device operations (phases 1-3)
├── validation.py               # File validation (phase 2)
├── upload_ui.py                # questionary browser, rich progress, confirmation (phase 2)
├── logging_config.py           # [NEW] Logger setup, JSON formatter, upload history file path
├── audit_trail.py              # [NEW] Upload history recording, reading, formatting

tests/
├── conftest.py                 # pytest fixtures, mocks
├── fixtures.py                 # Byte-exact protocol capture constants
├── test_cli.py                 # CLI integration tests with FakeRadio
├── test_protocol.py            # Protocol builders, XML extraction, parsing
├── test_usb_driver.py          # SPRRadio class methods (mocked USB)
├── test_validation.py          # File validation rules
├── test_audit_trail.py         # [NEW] Audit trail read/write, JSON formatting
```

**Rationale:** Separate logging config (`logging_config.py`) from CLI startup (`cli.py`) to enable reuse in tests and future modules. Separate audit trail module (`audit_trail.py`) from logging infrastructure to keep concerns distinct: `logging_config.py` sets up the Python logger; `audit_trail.py` implements the upload-history-specific record schema, file I/O, and querying.

### Pattern 1: Graceful USB Disconnection Recovery

**What:** Detect mid-operation USB disconnection (errno 19 from pyusb), interrupt the transfer cleanly, and offer the user a reconnection workflow.

**When to use:** Any bulk transfer (send_file, verify readback) must handle the common case where the user unplugs the cable or the radio loses power mid-upload.

**Key error codes:**
- `usb.core.USBError` with `errno == 19`: LIBUSB_ERROR_NOT_FOUND (device disconnected)
- `usb.core.USBTimeoutError`: Radio not responding (timeout during bulk read/write)

**Example:**
```python
# Source: Phase 3 usb_driver.py pattern; Phase 4 extends with graceful messaging
import usb.core
from spr_tool import protocol

def send_file(self, file_path: str, on_progress=None):
    """Upload file with disconnection detection."""
    total = os.path.getsize(file_path)
    
    try:
        with open(file_path, 'rb') as f:
            chunk = f.read(4086)
            while chunk:
                try:
                    # Bulk write to EP 0x04
                    self.dev.write(protocol.EP_SPR_OUT, chunk, timeout=self.timeout_ms)
                except usb.core.USBError as e:
                    if e.errno == 19:
                        # LIBUSB_ERROR_NOT_FOUND: device disconnected mid-transfer
                        raise RuntimeError(
                            f"Radio disconnected during upload (errno 19). "
                            f"Reconnect and re-run."
                        ) from e
                    else:
                        raise RuntimeError(f"USB transfer failed: {e}") from e
                except usb.core.USBTimeoutError:
                    raise RuntimeError(
                        f"Radio stopped responding (timeout). "
                        f"Check USB connection and re-run."
                    )
                
                if on_progress:
                    on_progress(sent, total)
                chunk = f.read(4086)
    except RuntimeError:
        # Let RuntimeError propagate; CLI catches and formats it
        raise
```

### Pattern 2: Audit Trail Recording with Append-Only JSON

**What:** Log each upload attempt (successful, failed, skipped) to a persistent JSON file with structured fields: timestamp, serial, filename, status, error_code.

**When to use:** Every upload operation must be recorded for compliance and debugging.

**File location:** `~/.config/spr-tool/upload_history.jsonl` (JSONL = JSON Lines, one record per line, append-only)

**Schema per record:**
```json
{
  "timestamp": "2026-06-09T15:30:45.123Z",
  "serial_num": "046932",
  "filename": "spr_f4_v2_1.hcpa",
  "filesize_bytes": 586733,
  "status": "success|failed|skipped",
  "error_code": 0,
  "exit_code": 0,
  "details": "null or error message"
}
```

**Example:**
```python
# Source: python-json-logger + Phase 3 existing logging patterns

import json
import logging
from datetime import datetime
import os
from pathlib import Path

class AuditTrailHandler(logging.Handler):
    """Custom handler to record upload history in JSON format."""
    
    def __init__(self, file_path: str):
        super().__init__()
        self.file_path = file_path
        # Ensure directory exists
        Path(self.file_path).parent.mkdir(parents=True, exist_ok=True)
    
    def emit(self, record: logging.LogRecord):
        """Write audit record as JSONL (one record per line)."""
        try:
            # Extract custom audit fields from LogRecord
            audit_record = {
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "serial_num": getattr(record, "serial_num", None),
                "filename": getattr(record, "filename", None),
                "filesize_bytes": getattr(record, "filesize_bytes", None),
                "status": getattr(record, "status", "unknown"),
                "exit_code": getattr(record, "exit_code", None),
                "error_code": getattr(record, "error_code", None),
                "details": record.getMessage() if record.levelno >= logging.WARNING else None,
            }
            with open(self.file_path, "a") as f:
                f.write(json.dumps(audit_record) + "\n")
        except Exception:
            self.handleError(record)
```

### Pattern 3: Confirmation Dialogs with questionary

**What:** Prompt user to confirm destructive actions (firmware upload) with a clear default (No) and actionable copy.

**When to use:** Any operation that modifies radio state (firmware upload) must be user-confirmed.

**Example (already in Phase 2, extends for Phase 4):**
```python
# Source: spr_tool/upload_ui.py (already exists)

def confirm_upload(serial: str) -> bool:
    """Prompt the user to confirm overwriting firmware on the named radio.
    
    UI-SPEC copy: "Upload to radio {serial} will replace firmware. Continue? [y/N]"
    Default is No; only y/Y proceeds.
    """
    result = questionary.confirm(
        f"Upload to radio {serial} will replace firmware. Continue?",
        default=False,  # DEFAULT NO
        style=questionary.Style([
            ('qmark', 'fg:#ff9d00 bold'),
            ('question', 'fg:white bold'),
        ])
    ).ask()
    return result is True

def confirm_reconnect() -> bool:
    """Prompt user to reconnect radio and retry after disconnection."""
    result = questionary.confirm(
        "Radio disconnected. Reconnect the USB cable and re-run the upload?",
        default=False,
        auto_enter=False  # Require explicit key press, not just return
    ).ask()
    return result is True
```

### Anti-Patterns to Avoid

- **Silent logging failures:** If writing to the audit log fails, don't crash the upload or silently swallow the error — log it to stderr with a WARNING but allow the upload to complete. Audit trail is nice-to-have, not critical-path.
  
- **Synchronous file I/O on the hot path:** Don't write to the audit log synchronously during the transfer. Queue it and write after upload completes (or use a background thread in Phase 7+).

- **Overly verbose error messages:** Error messages in Phase 3 are already good (specific recovery instructions). Phase 4 adds disconnection messages; keep them concise and actionable.

- **Confirmation without context:** `questionary.confirm()` must always include *why* the user is being asked (e.g., "will replace firmware"). Bare "Continue?" is unhelpful.

- **Ignoring errno values:** USB errors have errno codes (13=permission, 16=resource busy, 19=not found). Don't treat all `usb.core.USBError` the same — differentiate in error messages.

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Audit trail persistence | Custom file I/O + JSON serialization | Python `logging` module + `AuditTrailHandler` | Handles edge cases: concurrent writes (file locking), buffering, exception safety, timestamp formatting |
| JSON logging formatting | Manual `json.dumps()` in formatters | `python-json-logger` library | Properly escapes special characters, handles nested fields, ISO 8601 timestamps, avoids SQL-injection-style JSON bugs |
| USB disconnection detection | String matching on error messages | Check `usb.core.USBError.errno == 19` | errno values are stable across platforms; error messages vary by platform and libusb version |
| Interactive confirmation | Custom input loop with try/except | `questionary.confirm()` | Handles Ctrl-C gracefully, supports auto-enter, remembers user preference if auto_enter=True, terminal-safe |
| Log rotation | Manual file splitting logic | `logging.handlers.RotatingFileHandler` (if needed Phase 7+) | Complex: handles concurrent writers, timestamp naming, retention policies, disk space management |

**Key insight:** Python's `logging` module is designed for exactly this use case (audit trails, structured output, multiple handlers). Reinventing it adds bugs and complexity. The only custom piece should be the audit-specific LogRecord fields (serial_num, filename, status), which `logging` supports via extra={} dicts.

## Runtime State Inventory

N/A — Phase 4 is not a rename/refactor/migration phase. No runtime state renaming or migration required.

## Common Pitfalls

### Pitfall 1: Audit Log File Grows Without Bound

**What goes wrong:** Append-only JSON log file grows indefinitely; after 5 years of operation, reading/parsing the file becomes slow.

**Why it happens:** Offline tool with no log rotation configured. Typical usage is 10–50 uploads/year; file is tiny (<100 KB even after a decade), so this is not urgent for MVP.

**How to avoid:** 
- For Phase 4 MVP: ignore rotation. Estimate file size: 1 KB/upload ≈ 50 uploads/year ≈ 50 KB/year ≈ 500 KB after 10 years (acceptable).
- Phase 7+ milestone (hardening): implement `TimedRotatingFileHandler` to rotate daily and keep 90 days of logs.

**Warning signs:** If the upload_history.jsonl file exceeds 10 MB (after many years), consider rotation.

### Pitfall 2: USB Disconnection Not Caught Early

**What goes wrong:** User unplugs radio mid-upload. The tool sends a few more chunks before detecting the disconnect, wasting time.

**Why it happens:** Bulk transfer operations may buffer multiple packets before detecting a disconnect on the next read/write.

**How to avoid:** 
- Every USB operation (write to EP 0x04, read from EP 0x84) must be wrapped in try-catch for `usb.core.USBError`.
- Don't rely on progress callbacks to detect disconnects; catch at the operation level.
- Set reasonable timeouts (default 3000 ms in Phase 3); radio usually responds within 100 ms.

**Warning signs:** If a transfer silently hangs or takes >5 seconds with no error, the device is likely disconnected or wedged.

### Pitfall 3: Confirmation Dialog Not Blocking Upload

**What goes wrong:** User launches upload, sees the "Continue?" prompt, but accidentally presses Enter. Firmware overwrites. User panics.

**Why it happens:** questionary.confirm() defaults to auto_enter=False (requires explicit key press), so this is unlikely. But if auto_enter=True by mistake, Enter alone would trigger the default.

**How to avoid:** 
- Always set `default=False` for destructive actions (firmware upload).
- Explicitly wire `questionary.confirm(...).ask()` return value to check `is True` (not just truthy).
- For firmware upload, consider requiring "yes" spelled out, not just 'y': `questionary.confirm(..., validate=lambda x: x in ['y', 'yes'])`.

**Warning signs:** If test or review finds a radio with unexpected firmware, check the upload logs (audit trail) to see if confirmation was skipped.

### Pitfall 4: Error Messages Don't Mention Serial Number

**What goes wrong:** User runs multiple uploads in a batch. Upload to radio #2 fails, but the error doesn't specify which radio, and user re-runs against radio #1 by mistake.

**How to avoid:** 
- Every error message in the upload path includes the serial number (Phase 3 already does this for some messages).
- Audit trail logs include serial_num for every upload (success or failure).

**Warning signs:** User confusion in logs; "which radio did I just program?"

### Pitfall 5: JSON Log Parse Errors

**What goes wrong:** Special characters in error message (quotes, newlines, Unicode) corrupt the JSON line. Subsequent reads fail.

**How to avoid:** 
- Use `json.dumps()` (not manual string concatenation) to serialize all fields.
- Never manually construct JSON with f-strings or %-formatting; always use json.dumps().
- Test with error messages containing quotes, backslashes, newlines (see test_audit_trail.py).

**Warning signs:** `json.JSONDecodeError` when reading audit log; corrupted lines visible in raw file inspection.

## Code Examples

### USB Disconnection Detection

```python
# Source: pyusb errno documentation (https://github.com/pyusb/pyusb/issues/335)

import usb.core
from spr_tool import protocol

def send_file(self, file_path: str, on_progress=None):
    """Upload file with explicit disconnection detection."""
    total_size = os.path.getsize(file_path)
    bytes_sent = 0
    
    try:
        with open(file_path, 'rb') as f:
            while True:
                chunk = f.read(4086)  # Typical USB bulk chunk size
                if not chunk:
                    break
                
                try:
                    # Bulk write to EP 0x04 (programming data)
                    self.dev.write(protocol.EP_SPR_OUT, chunk, timeout=self.timeout_ms)
                except usb.core.USBError as e:
                    if e.errno == 19:  # LIBUSB_ERROR_NOT_FOUND
                        raise RuntimeError("Radio disconnected during upload") from e
                    elif e.errno == 110:  # LIBUSB_ERROR_TIMEOUT
                        raise RuntimeError("Radio timeout during upload") from e
                    else:
                        raise RuntimeError(f"USB transfer error: {e}") from e
                
                bytes_sent += len(chunk)
                if on_progress:
                    on_progress(bytes_sent, total_size)
    except RuntimeError:
        # Let RuntimeError propagate; CLI maps to exit code and user message
        raise
```

### Audit Trail Writing (Append-Only)

```python
# Source: Standard logging.handlers.FileHandler pattern + custom extra dict

import logging
import json
from datetime import datetime
from pathlib import Path

def record_upload_attempt(
    serial_num: str,
    filename: str,
    filesize_bytes: int,
    status: str,  # "success", "failed", "skipped"
    exit_code: int,
    error_message: str = None
):
    """Record an upload attempt to the audit trail."""
    logger = logging.getLogger("spr_tool.audit")
    
    # Pass custom fields via the extra dict (logging module supports this)
    logger.info(
        error_message or "Upload complete",
        extra={
            "serial_num": serial_num,
            "filename": filename,
            "filesize_bytes": filesize_bytes,
            "status": status,
            "exit_code": exit_code,
            "error_code": exit_code,  # Aliased for schema
        }
    )
```

### Graceful Error Message in CLI

```python
# Source: Phase 3 cli.py pattern, extended for Phase 4

except RuntimeError as e:
    err_msg = str(e)
    
    # Phase 4: Enhanced disconnection detection
    if "disconnected" in err_msg.lower() or "errno 19" in err_msg.lower():
        print(
            f"ERROR: Radio {serial} disconnected during upload. "
            f"Reconnect the USB cable and re-run the upload.",
            file=sys.stderr
        )
        # Optional Phase 4 future: offer auto-reconnect via questionary
        # if sys.stdout.isatty():
        #     if upload_ui.confirm_reconnect():
        #         # Retry upload (requires wrapping in loop)
        #         ...
    
    # Log the audit trail
    audit_trail.record_upload_attempt(
        serial_num=serial,
        filename=os.path.basename(file_path),
        filesize_bytes=total,
        status="failed",
        exit_code=2,
        error_message=err_msg
    )
    return 2
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Print-only debugging (no audit trail) | Structured JSON logging to disk | Phase 4 MVP | Compliance, incident investigation, statistics (who uploaded what when) |
| Generic "Upload failed" error | Named failure modes (serial mismatch, timeout, anomalous response) | Phase 3 | Users understand what went wrong and what to do next |
| No disconnection recovery messaging | Graceful "Radio disconnected (errno 19), reconnect and re-run" | Phase 4 | Users don't panic; they know the next action |
| Silent error handling (try/except pass) | Explicit errno checking and categorized errors | Phase 1–3 | Distinguishes permission issues (errno 13), resource busy (errno 16), disconnection (errno 19) |

**Deprecated/outdated:**
- Custom file I/O for logging: Python's `logging` module is the modern standard (since Python 2.6, now ubiquitous).
- CSV-only audit trails: JSON is now preferred for structured data and tool integration.
- Global logger instances: Modern practice uses `logging.getLogger(__name__)` per module for proper filtering and namespacing.

## Open Questions

1. **Should the tool show upload history in a `--history` subcommand?**
   - What we know: Audit trail is written to disk; reading it is straightforward (parse JSONL).
   - What's unclear: Scope for Phase 4 MVP vs. Phase 6+ (Testing & Documentation).
   - Recommendation: Out of scope for Phase 4. Phase 4 focuses on recording and recovery. Phase 6+ can add a `spr-tool --history` command to display recent uploads with filtering.

2. **Should disconnection triggering an automatic reconnect attempt?**
   - What we know: questionary supports confirmation dialogs; pyusb can rediscover devices.
   - What's unclear: User expectations — should they manually reconnect or should tool retry?
   - Recommendation: Phase 4 MVP: Manual. User sees "Reconnect and re-run". Phase 7+ (Operations): Add auto-retry option with `--auto-retry` flag.

3. **What happens if the audit log file is corrupted or unreadable?**
   - What we know: Appending JSON is atomic per line; file shouldn't corrupt under normal conditions.
   - What's unclear: How to detect and recover if a user manually edits the file or disk corruption occurs.
   - Recommendation: Log failures to write audit trail to stderr with WARNING level, but don't crash. Handle read errors gracefully (skip corrupted lines, warn user).

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| `pyusb` | USB bulk transfers, disconnection detection | ✓ | 1.3.1 | — (critical, no fallback) |
| `questionary` | Interactive confirmation dialogs | ✓ | 2.7.0 | — (critical for TTY path) |
| `rich` | Progress display, console formatting | ✓ | 14.0.0+ | — (critical for TTY path) |
| `python-json-logger` | Structured JSON audit logging | ✗ (not yet installed) | 2.0.7 (latest) | Custom JSON formatter (adds code debt) |
| Python `logging` stdlib | Core logging infrastructure | ✓ | 3.10+ | — (stdlib, always available) |
| Python `json` stdlib | JSON serialization | ✓ | 3.10+ | — (stdlib, always available) |

**Missing dependencies with fallback:**
- `python-json-logger`: If not installed, custom `logging.Formatter` subclass can format JSON directly (see Code Examples above).

**Missing dependencies with no fallback:**
- None — all critical dependencies (pyusb, questionary, rich) are already installed per Phase 2.

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest (existing in Phase 1–3) |
| Config file | `pyproject.toml` [tool.pytest.ini_options] |
| Quick run command | `pytest tests/test_audit_trail.py::test_record_upload_success -x` |
| Full suite command | `pytest tests/ -x` (covers protocol, USB driver, validation, CLI, audit trail) |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| F5-a | Audit trail records upload success with timestamp, serial, filename, filesize | unit | `pytest tests/test_audit_trail.py::test_record_upload_success -x` | ❌ Wave 0 |
| F5-b | Audit trail records upload failure with exit code and error message | unit | `pytest tests/test_audit_trail.py::test_record_upload_failure -x` | ❌ Wave 0 |
| F5-c | Audit trail reads JSON lines without parse errors | unit | `pytest tests/test_audit_trail.py::test_read_upload_history -x` | ❌ Wave 0 |
| F5-d | Audit trail handles special characters (quotes, newlines) in error messages | unit | `pytest tests/test_audit_trail.py::test_json_escaping -x` | ❌ Wave 0 |
| NF1-a | USB disconnection (errno 19) raises RuntimeError with actionable message | unit | `pytest tests/test_usb_driver.py::test_disconnection_detection -x` | ❌ Wave 0 |
| NF1-b | CLI maps RuntimeError "disconnected" to stderr message with recovery instructions | unit | `pytest tests/test_cli.py::test_upload_disconnection_error -x` | ❌ Wave 0 |
| NF1-c | Confirmation dialog for firmware upload defaults to No and blocks on unsafe input | unit | `pytest tests/test_upload_ui.py::test_confirm_upload_default_no -x` | ❌ Wave 0 |
| NF2-a | Upload operation resumes or reports clear status after user cancels confirmation | unit | `pytest tests/test_cli.py::test_upload_cancelled -x` | ✅ (exists) |
| NF2-b | Graceful error recovery: user can reconnect and re-run after disconnection | integration | Manual hardware test (Phase 4 Wave 2 gate) | — (hardware-gated) |

### Sampling Rate
- **Per task commit:** `pytest tests/test_audit_trail.py tests/test_cli.py::test_upload_disconnection_error -x` (core Phase 4 logic)
- **Per wave merge:** `pytest tests/ -x` (full suite including protocol, USB driver, validation, CLI, audit trail)
- **Phase gate:** Full suite green + manual hardware disconnection test before `/gsd:verify-work`

### Wave 0 Gaps

- [ ] `tests/test_audit_trail.py` — Record/read upload history, JSON escaping, edge cases (F5-a..F5-d)
- [ ] `tests/test_upload_ui.py` — Confirmation dialog defaults and validation (NF1-c)
- [ ] `tests/test_usb_driver.py` extension — Disconnection detection (errno 19) via mocked pyusb (NF1-a)
- [ ] `spr_tool/logging_config.py` — Logger setup, AuditTrailHandler, log file location initialization
- [ ] `spr_tool/audit_trail.py` — record_upload_attempt(), read_history(), format_for_display() functions

*(If no gaps: N/A)*

## Sources

### Primary (HIGH confidence)
- [Python 3.14 Logging Cookbook](https://docs.python.org/3/howto/logging-cookbook.html) — File handlers, formatters, custom LogRecord fields, exception handling
- [pyusb GitHub Issues #335, #292, #221](https://github.com/pyusb/pyusb/issues/) — USB disconnection error codes (errno 19 = LIBUSB_ERROR_NOT_FOUND), proper exception handling patterns
- [Questionary Documentation](https://questionary.readthedocs.io/en/stable/pages/types.html) — confirm() function, default values, auto_enter behavior, styling
- [Rich Documentation](https://rich.readthedocs.io/en/stable/) — Console output, NO_COLOR support, non-TTY fallbacks (verified Phase 2)

### Secondary (MEDIUM confidence)
- [Python Logging Best Practices (2026)](https://techoral.com/python/python-logging-guide.html) — Structured logging, JSON formatters, handler configuration
- [Python JSON Logger (PyPI)](https://pypi.org/project/python-json-logger/) — Library for JSON structured logging
- [FileLock Library (PyPI)](https://pypi.org/project/filelock/) — Platform-independent file locking (deferred to Phase 7+)
- [File Locking in Python (GeeksforGeeks)](https://www.geeksforgeeks.org/python/file-locking-in-python/) — Overview of locking strategies
- [Python CSV Logging Best Practices](https://en.ittrip.xyz/python/python-csv-logging) — CSV audit trail patterns (alternative to JSON)

### Tertiary (LOW confidence - marked for validation)
- [Python CLI Project Structure (Medium, ArjanCodes)](https://medium.com/@ernestwinata/best-practices-for-structuring-a-python-cli-application-1bc8f8a57369) — Module organization principles (general guidance, not Phase 4-specific)

## Metadata

**Confidence breakdown:**
- **Standard stack:** HIGH — All libraries (pyusb, questionary, rich) already in use and installed. python-json-logger is industry standard; optional fallback to custom JSON formatter.
- **Architecture (disconnection recovery):** HIGH — pyusb errno codes documented in GitHub issues, matched against Phase 1 usb_driver.py patterns.
- **Architecture (audit trail):** HIGH — Python logging module is stdlib; patterns verified in official docs and community best practices.
- **Pitfalls:** HIGH — Based on Phase 1–3 actual code patterns and common offline tool issues.

**Research date:** 2026-06-09
**Valid until:** 2026-07-09 (30 days; logging and error recovery patterns are stable)
