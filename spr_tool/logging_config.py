"""
Logging configuration for the SPR 7800S radio programming tool.

Establishes JSON-based audit logging with AuditTrailHandler for recording
upload history to an append-only JSONL file. This module is the foundation
for audit trail (F5), graceful error messages (NF1), and disconnection
recovery (NF2).

The audit trail logger logs at INFO level with custom fields (serial_num,
filename, filesize_bytes, status, exit_code, error_code, details) that are
serialized as JSON. The AuditTrailHandler manages the file path and creates
parent directories as needed.
"""

import logging
import json
from datetime import datetime, timezone
from pathlib import Path


# Audit trail file path: append-only JSONL log of all upload attempts
AUDIT_LOG_PATH = Path.home() / ".config" / "spr-tool" / "upload_history.jsonl"


class AuditTrailHandler(logging.Handler):
    """
    Custom logging handler that writes audit trail records as JSON lines (JSONL).

    Each log record is serialized to a single JSON object and appended to a file.
    Handles directory creation, JSON escaping, and exceptions gracefully.
    """

    def __init__(self, file_path):
        """
        Initialize the audit trail handler.

        Args:
            file_path: Path (str or Path) to the audit trail JSONL file.
                      Parent directories will be created if they don't exist.
        """
        super().__init__()
        self.file_path = Path(file_path)
        # Create parent directories with exist_ok=True (no error if already exists)
        self.file_path.parent.mkdir(parents=True, exist_ok=True)

    def emit(self, record: logging.LogRecord) -> None:
        """
        Write the log record as a JSON line to the audit trail file.

        Extracts custom fields from record (stored as non-standard attributes)
        and formats them as JSON. Catches exceptions and calls handleError()
        to avoid crashing.

        Args:
            record: logging.LogRecord instance with custom audit fields
        """
        try:
            # Build the JSON object from custom fields in the LogRecord
            # These are added as custom attributes via the extra dict in audit_trail.py
            # We use getattr() to safely get custom attributes that may not exist
            json_dict = {
                "timestamp": getattr(record, "audit_timestamp", ""),
                "serial_num": getattr(record, "audit_serial_num", ""),
                "filename": getattr(record, "audit_filename", ""),
                "filesize_bytes": getattr(record, "audit_filesize_bytes", 0),
                "status": getattr(record, "audit_status", ""),
                "exit_code": getattr(record, "audit_exit_code", 0),
                "error_code": getattr(record, "audit_error_code", 0),
                "details": getattr(record, "audit_details")
            }

            # Serialize to JSON string and append as a line
            json_line = json.dumps(json_dict, ensure_ascii=False)
            with open(self.file_path, "a", encoding="utf-8") as f:
                f.write(json_line + "\n")
        except Exception:
            # Don't let JSON write failures crash the program
            self.handleError(record)


def get_audit_logger() -> logging.Logger:
    """
    Get or create the audit trail logger.

    Returns a logger named "spr_tool.audit" with an AuditTrailHandler
    attached (if not already set up). The logger is set to INFO level.

    Returns:
        logging.Logger: The configured audit trail logger.
    """
    logger = logging.getLogger("spr_tool.audit")

    # Check if handler is already attached to avoid duplicates
    has_audit_handler = any(
        isinstance(h, AuditTrailHandler) for h in logger.handlers
    )

    if not has_audit_handler:
        handler = AuditTrailHandler(AUDIT_LOG_PATH)
        handler.setLevel(logging.INFO)
        logger.addHandler(handler)

    logger.setLevel(logging.INFO)
    return logger


def setup_audit_logging(level=logging.INFO) -> None:
    """
    Explicitly initialize audit logging with a specified level.

    This function can be called at application startup to ensure the
    audit trail logger is set up and ready before any uploads occur.

    Args:
        level: logging level (default: logging.INFO)
    """
    logger = get_audit_logger()
    logger.setLevel(level)
