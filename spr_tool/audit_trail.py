"""
Audit trail module for the SPR 7800S radio programming tool.

Provides functions for recording, reading, and formatting upload history.
Each upload attempt (success, failure, skipped) is recorded as a JSON line
in the append-only audit trail file (~/.config/spr-tool/upload_history.jsonl).

This module is the foundation for:
- F5: Upload history logging and recall
- NF2: Disconnection recovery (state persistence)
- NF1: Graceful error messages (history context)
"""

from dataclasses import dataclass
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

from spr_tool.logging_config import get_audit_logger, AUDIT_LOG_PATH


@dataclass
class UploadRecord:
    """
    Represents a single upload attempt record.

    Attributes:
        timestamp: ISO 8601 timestamp string (e.g., "2026-06-09T15:30:45.123Z")
        serial_num: Radio serial number (e.g., "046932")
        filename: Basename of uploaded file (e.g., "spr_f4_v2_1.hcpa")
        filesize_bytes: Size of the file in bytes (e.g., 586733)
        status: Upload result — one of "success", "failed", "skipped"
        exit_code: Program exit code (0, 1, 2, 3, or 4 per D-04)
        error_code: Alias for exit_code (included for schema compatibility)
        details: Error message if status="failed", otherwise None
    """
    timestamp: str
    serial_num: str
    filename: str
    filesize_bytes: int
    status: str
    exit_code: int
    error_code: int | None = None
    details: str | None = None


def record_upload_attempt(
    serial_num: str,
    filename: str,
    filesize_bytes: int,
    status: str,
    exit_code: int,
    error_message: str | None = None
) -> None:
    """
    Record an upload attempt to the audit trail.

    Logs the upload attempt with a timestamp and all metadata as a JSON line.
    Handles logging failures gracefully (stderr warning, no crash).

    Args:
        serial_num: Radio serial number (e.g., "046932")
        filename: Basename of the file uploaded (e.g., "spr_f4_v2_1.hcpa")
        filesize_bytes: Size of the file in bytes
        status: Upload result — "success", "failed", or "skipped"
        exit_code: Program exit code (0, 1, 2, 3, or 4)
        error_message: Error message if status="failed", otherwise None

    Note:
        If the audit trail write fails, a WARNING is printed to stderr
        but the program does NOT crash. This ensures upload failures are
        reported even if logging is broken.
    """
    try:
        # Get the audit logger
        logger = get_audit_logger()

        # Create timestamp in ISO 8601 format with Z suffix for UTC
        # Use timezone-aware datetime.now(timezone.utc) instead of deprecated utcnow()
        timestamp = datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')

        # Build the extra dict with audit-prefixed field names to avoid conflicts
        # with reserved LogRecord attributes like 'filename'
        extra = {
            "audit_timestamp": timestamp,
            "audit_serial_num": serial_num,
            "audit_filename": filename,
            "audit_filesize_bytes": filesize_bytes,
            "audit_status": status,
            "audit_exit_code": exit_code,
            "audit_error_code": exit_code,  # Alias for schema compatibility
            "audit_details": error_message
        }

        # Log at INFO level with the extra fields
        logger.info(
            error_message or "Upload complete",
            extra=extra
        )
    except Exception as e:
        # Log warning to stderr but do NOT crash
        print(
            f"WARNING: Failed to write audit trail: {type(e).__name__}: {e}",
            file=sys.stderr
        )


def read_history(limit: int | None = None) -> list[UploadRecord]:
    """
    Read the upload history from the audit trail file.

    Parses the JSONL file and returns a list of UploadRecord instances.
    Handles missing files (returns empty list) and malformed JSON lines
    (logs warning, skips line).

    Args:
        limit: Maximum number of most recent records to return.
               If None, returns all records.

    Returns:
        list[UploadRecord]: List of upload records, sorted by timestamp.
                           If limit is specified, returns only the most recent.
    """
    records = []

    # Get the current audit log path (may be monkeypatched in tests)
    from spr_tool import logging_config
    audit_log_path = logging_config.AUDIT_LOG_PATH

    # Return empty list if file does not exist
    if not audit_log_path.exists():
        return records

    try:
        with open(audit_log_path, "r", encoding="utf-8") as f:
            for line_num, line in enumerate(f, start=1):
                line = line.strip()
                if not line:
                    continue

                try:
                    # Parse JSON line
                    data = json.loads(line)

                    # Construct UploadRecord from parsed JSON
                    record = UploadRecord(
                        timestamp=data.get("timestamp", ""),
                        serial_num=data.get("serial_num", ""),
                        filename=data.get("filename", ""),
                        filesize_bytes=data.get("filesize_bytes", 0),
                        status=data.get("status", ""),
                        exit_code=data.get("exit_code", 0),
                        error_code=data.get("error_code"),
                        details=data.get("details")
                    )
                    records.append(record)
                except json.JSONDecodeError as e:
                    # Log warning to stderr and skip malformed line
                    print(
                        f"WARNING: Malformed JSON at {audit_log_path}:{line_num}: {e}",
                        file=sys.stderr
                    )
                    continue
    except Exception as e:
        # Log warning if file read fails, but return what we have so far
        print(
            f"WARNING: Error reading audit trail: {type(e).__name__}: {e}",
            file=sys.stderr
        )

    # If limit specified, return most recent records
    if limit is not None and limit > 0:
        # Take the last N records (in insertion order, which is chronological)
        records = records[-limit:]

    return records


def format_for_display(records: list[UploadRecord]) -> str:
    """
    Format a list of upload records for human-readable display.

    Returns a multi-line string suitable for console output, with one record
    per line showing timestamp, serial, filename, filesize, and status.

    Args:
        records: List of UploadRecord instances

    Returns:
        str: Human-readable formatted string (no trailing newline)
    """
    if not records:
        return "No upload history."

    lines = []
    for record in records:
        # Extract datetime from ISO 8601 timestamp (YYYY-MM-DDTHH:MM:SS...)
        # Keep only first 16 characters: YYYY-MM-DD HH:MM
        dt_str = record.timestamp[:16].replace("T", " ")

        # Format filesize as KB or MB
        if record.filesize_bytes < 1024 * 1024:
            filesize_str = f"{record.filesize_bytes // 1024} KB"
        else:
            filesize_str = f"{record.filesize_bytes / (1024 * 1024):.1f} MB"

        # Build status indicator
        if record.status == "success":
            status_str = f"✓ success"
        elif record.status == "failed":
            status_str = f"✗ failed (exit {record.exit_code})"
        elif record.status == "skipped":
            status_str = f"⊘ skipped"
        else:
            status_str = f"? {record.status}"

        # Format the line
        line = (
            f"{dt_str} | Serial {record.serial_num} | "
            f"{record.filename} ({filesize_str}) | {status_str}"
        )
        lines.append(line)

    return "\n".join(lines)
