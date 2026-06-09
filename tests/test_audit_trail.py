"""
Unit tests for the audit trail module (spr_tool/audit_trail.py).

Tests cover:
- Recording upload attempts (success, failure, skipped)
- Reading history from JSONL
- JSON escaping and special characters
- Error handling (write failures, missing files, malformed JSON)
- Display formatting
"""

import pytest
from pathlib import Path
from spr_tool.audit_trail import (
    UploadRecord,
    record_upload_attempt,
    read_history,
    format_for_display
)


class TestAuditLoggerSetup:
    """Test audit logger initialization."""

    def test_audit_logger_setup(self, audit_logger):
        """Verify audit logger is properly configured."""
        # Ensure the logger exists and is callable
        assert audit_logger is not None
        assert audit_logger.name == "spr_tool.audit"


class TestRecordUploadSuccess:
    """Test recording successful uploads."""

    def test_record_upload_success(self, audit_logger, audit_log_path):
        """Record a successful upload and verify JSON is written."""
        record_upload_attempt(
            serial_num="046932",
            filename="spr_f4_v2_1.hcpa",
            filesize_bytes=586733,
            status="success",
            exit_code=0,
            error_message=None
        )

        # Verify file was created
        assert audit_log_path.exists()

        # Verify JSON line was written
        content = audit_log_path.read_text()
        assert "046932" in content
        assert "spr_f4_v2_1.hcpa" in content
        assert "success" in content
        assert "586733" in content
        assert '"exit_code": 0' in content


class TestRecordUploadFailure:
    """Test recording failed uploads."""

    def test_record_upload_failure(self, audit_logger, audit_log_path):
        """Record a failed upload with error message."""
        record_upload_attempt(
            serial_num="046932",
            filename="spr_f4_v2_1.hcpa",
            filesize_bytes=586733,
            status="failed",
            exit_code=2,
            error_message="USB timeout during upload"
        )

        # Verify file exists
        assert audit_log_path.exists()

        # Verify error details are captured
        content = audit_log_path.read_text()
        assert "failed" in content
        assert '"exit_code": 2' in content
        assert "USB timeout during upload" in content


class TestRecordUploadSkipped:
    """Test recording skipped uploads."""

    def test_record_upload_skipped(self, audit_logger, audit_log_path):
        """Record a skipped upload (e.g., user cancelled)."""
        record_upload_attempt(
            serial_num="046932",
            filename="spr_f4_v2_1.hcpa",
            filesize_bytes=586733,
            status="skipped",
            exit_code=1,
            error_message=None
        )

        # Verify skipped status is recorded
        assert audit_log_path.exists()
        content = audit_log_path.read_text()
        assert "skipped" in content


class TestReadUploadHistory:
    """Test reading history from JSONL."""

    def test_read_upload_history(self, audit_logger, audit_log_path):
        """Write multiple records and read them back."""
        # Record 3 uploads
        for i in range(3):
            record_upload_attempt(
                serial_num=f"04693{i}",
                filename=f"file_{i}.hcpa",
                filesize_bytes=100000 + i,
                status="success",
                exit_code=0
            )

        # Read history back
        records = read_history()
        assert len(records) == 3
        assert records[0].serial_num == "046930"
        assert records[1].serial_num == "046931"
        assert records[2].serial_num == "046932"


class TestJsonEscaping:
    """Test JSON special character handling."""

    def test_json_escaping(self, audit_logger, audit_log_path):
        """Record with special characters and verify JSON parses."""
        record_upload_attempt(
            serial_num="046932",
            filename='file_with"quotes.hcpa',
            filesize_bytes=586733,
            status="failed",
            exit_code=3,
            error_message='Error: "Connection lost"\nPlease retry'
        )

        # Verify file exists and JSON parses without error
        assert audit_log_path.exists()
        content = audit_log_path.read_text()

        # Parse JSON to verify escaping is correct
        import json
        data = json.loads(content.strip())
        assert data["filename"] == 'file_with"quotes.hcpa'
        assert 'Connection lost' in data["details"]


class TestRecordAttemptHandlesLogWriteFailure:
    """Test graceful failure of audit logging."""

    def test_record_attempt_handles_log_write_failure(
        self, tmp_path, monkeypatch
    ):
        """Verify record_upload_attempt does NOT crash if logging fails."""
        import sys
        from io import StringIO

        # Monkeypatch get_audit_logger to raise an exception
        def mock_get_audit_logger():
            raise RuntimeError("Simulated logger initialization failure")

        monkeypatch.setattr(
            "spr_tool.audit_trail.get_audit_logger",
            mock_get_audit_logger
        )

        # Capture stderr to verify warning is printed
        old_stderr = sys.stderr
        sys.stderr = StringIO()

        try:
            # This should NOT crash even though logger init fails;
            # it logs a warning to stderr and continues
            record_upload_attempt(
                serial_num="046932",
                filename="file.hcpa",
                filesize_bytes=100000,
                status="success",
                exit_code=0
            )

            # Verify stderr contains warning
            stderr_output = sys.stderr.getvalue()
            assert "WARNING" in stderr_output or "Failed" in stderr_output

        finally:
            sys.stderr = old_stderr


class TestReadHistoryEmptyFile:
    """Test reading from non-existent file."""

    def test_read_history_empty_file(self, audit_logger, audit_log_path):
        """Read from non-existent file, expect empty list."""
        # audit_logger fixture patches AUDIT_LOG_PATH to use the temp file
        records = read_history()
        assert records == []


class TestReadHistoryWithLimit:
    """Test limit parameter in read_history."""

    def test_read_history_with_limit(self, audit_logger, audit_log_path):
        """Write 5 records, read with limit=2, verify only last 2 returned."""
        # Record 5 uploads
        for i in range(5):
            record_upload_attempt(
                serial_num=f"04693{i}",
                filename=f"file_{i}.hcpa",
                filesize_bytes=100000 + i,
                status="success",
                exit_code=0
            )

        # Read with limit
        records = read_history(limit=2)
        assert len(records) == 2
        # Should be the last 2 (most recent)
        assert records[0].serial_num == "046933"
        assert records[1].serial_num == "046934"


class TestFormatForDisplay:
    """Test human-readable formatting."""

    def test_format_for_display(self, audit_logger, audit_log_path):
        """Create records and format them for display."""
        # Record a few uploads
        record_upload_attempt(
            serial_num="046932",
            filename="spr_f4_v2_1.hcpa",
            filesize_bytes=586733,
            status="success",
            exit_code=0
        )

        record_upload_attempt(
            serial_num="046932",
            filename="spr_f4_v2_0.hcpa",
            filesize_bytes=600000,
            status="failed",
            exit_code=2,
            error_message="USB timeout"
        )

        # Read and format
        records = read_history()
        formatted = format_for_display(records)

        # Verify format contains expected elements
        assert "046932" in formatted
        assert "spr_f4_v2_1.hcpa" in formatted
        assert "success" in formatted
        assert "failed" in formatted
        assert "exit 2" in formatted

    def test_format_for_display_empty(self):
        """Test formatting with empty history."""
        formatted = format_for_display([])
        assert formatted == "No upload history."
