"""
Phase 2 file-validation tests (F2-d, F2-e, F2-f).
RED -> GREEN via Wave 2: spr_tool/validation.py with validate_hcpa_file.
"""

import pytest


def _get_validation():
    """Import validation module or raise pytest.fail with informative message."""
    try:
        from spr_tool import validation as _v
        return _v
    except ImportError:
        pytest.fail("spr_tool.validation not implemented yet (Wave 2 RED stub)")


# ---------------------------------------------------------------------------
# Hard-reject cases (ok=False)
# ---------------------------------------------------------------------------

def test_wrong_extension():
    """D-02: A path not ending in .hcpa must be hard-rejected (not_hcpa)."""
    validation = _get_validation()
    result = validation.validate_hcpa_file("firmware.bin")
    assert result.ok is False
    assert result.reason == "not_hcpa"


def test_wrong_extension_case_insensitive():
    """D-02: Extension check is case-insensitive (.HCPA is ok, .Bin is not)."""
    validation = _get_validation()
    result = validation.validate_hcpa_file("firmware.HCPA")
    # .HCPA ends with .hcpa case-insensitively -> not a wrong-extension reject
    # It will be not_found (file doesn't exist) but NOT not_hcpa
    assert result.reason != "not_hcpa"


def test_file_not_found():
    """D-02: A missing file must be hard-rejected (not_found)."""
    validation = _get_validation()
    result = validation.validate_hcpa_file("/nonexistent/path/missing.hcpa")
    assert result.ok is False
    assert result.reason == "not_found"


def test_zero_byte_file(tmp_path):
    """F2-d: D-03 — a zero-byte .hcpa file must be hard-rejected (ok=False, reason='empty')."""
    validation = _get_validation()
    zero_file = tmp_path / "empty.hcpa"
    zero_file.write_bytes(b"")
    result = validation.validate_hcpa_file(str(zero_file))
    assert result.ok is False
    assert result.reason == "empty"


def test_oversized_file(tmp_path):
    """F2-e: D-03 — a file above the hard ceiling must be hard-rejected (ok=False, reason='too_large')."""
    validation = _get_validation()
    # The ceiling is intentionally above the ~587 KB known-good sample.
    # Writing 10 MB (well above any reasonable ceiling) guarantees a hard-reject.
    oversized = tmp_path / "huge.hcpa"
    oversized.write_bytes(b"\x00" * (10 * 1024 * 1024))
    result = validation.validate_hcpa_file(str(oversized))
    assert result.ok is False
    assert result.reason == "too_large"


# ---------------------------------------------------------------------------
# Warn-and-proceed cases (ok=True, non-empty warning)
# ---------------------------------------------------------------------------

def test_size_drift_warns(tmp_path):
    """F2-f: D-03 — a file that deviates from the known-good size returns ok=True
    with a non-empty warning string (user may still proceed)."""
    validation = _get_validation()
    # Write a plausible-but-not-exact file: half the known-good ~587 KB sample.
    drift_file = tmp_path / "drift.hcpa"
    drift_file.write_bytes(b"\x00" * (300 * 1024))
    result = validation.validate_hcpa_file(str(drift_file))
    assert result.ok is True
    assert isinstance(result.warning, str)
    assert len(result.warning) > 0


# ---------------------------------------------------------------------------
# Clean-pass case (ok=True, no warning)
# ---------------------------------------------------------------------------

def test_nominal_size_no_warning(tmp_path):
    """D-03: A file within the expected size band returns ok=True with no warning."""
    validation = _get_validation()
    # Write exactly the known-good size (586,733 bytes)
    from spr_tool.validation import KNOWN_GOOD_BYTES
    nominal_file = tmp_path / "nominal.hcpa"
    nominal_file.write_bytes(b"\x00" * KNOWN_GOOD_BYTES)
    result = validation.validate_hcpa_file(str(nominal_file))
    assert result.ok is True
    assert result.warning == ""


def test_size_field_populated(tmp_path):
    """ValidationResult.size reflects the actual file size on disk."""
    validation = _get_validation()
    from spr_tool.validation import KNOWN_GOOD_BYTES
    f = tmp_path / "sized.hcpa"
    f.write_bytes(b"\x55" * KNOWN_GOOD_BYTES)
    result = validation.validate_hcpa_file(str(f))
    assert result.size == KNOWN_GOOD_BYTES
