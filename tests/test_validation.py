"""
Phase 2 file-validation stubs (F2-d, F2-e, F2-f).
RED — spr_tool.validation module does not exist yet.
These tests are intentionally failing until Wave 2 implements validation.
"""

import pytest


def _get_validation():
    """Import validation module or raise pytest.fail with informative message."""
    try:
        from spr_tool import validation as _v
        return _v
    except ImportError:
        pytest.fail("spr_tool.validation not implemented yet (Wave 2 RED stub)")


def test_zero_byte_file(tmp_path):
    """F2-d: D-03 — a zero-byte .hcpa file must be hard-rejected with an error."""
    validation = _get_validation()
    zero_file = tmp_path / "empty.hcpa"
    zero_file.write_bytes(b"")
    with pytest.raises(Exception):
        validation.validate_hcpa_file(str(zero_file))


def test_oversized_file(tmp_path):
    """F2-e: D-03 — a file above the hard ceiling must be rejected with an error."""
    validation = _get_validation()
    # The ceiling is intentionally above the ~587 KB known-good sample.
    # Writing 10 MB (well above any reasonable ceiling) guarantees a hard-reject.
    oversized = tmp_path / "huge.hcpa"
    oversized.write_bytes(b"\x00" * (10 * 1024 * 1024))
    with pytest.raises(Exception):
        validation.validate_hcpa_file(str(oversized))


def test_size_drift_warns(tmp_path):
    """F2-f: D-03 — a file that deviates from the known-good size returns a warning
    string but does NOT raise an exception (user may still proceed)."""
    validation = _get_validation()
    # Write a plausible-but-not-exact file: half the known-good ~587 KB sample.
    drift_file = tmp_path / "drift.hcpa"
    drift_file.write_bytes(b"\x00" * (300 * 1024))
    # validate_hcpa_file must return a non-empty warning string and not raise
    result = validation.validate_hcpa_file(str(drift_file))
    assert result is not None
    assert isinstance(result, str)
    assert len(result) > 0
