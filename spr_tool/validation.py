"""Pre-upload .hcpa file validation (D-02 minimal checks, D-03 size sanity).
No structural/header inspection — only extension/existence/readability/size.
"""
from dataclasses import dataclass, field
from pathlib import Path

# Size bounds anchored on the one known-good sample (586,733 bytes). Tunable, not magic.
KNOWN_GOOD_BYTES  = 586_733
MAX_HCPA_BYTES    = 8 * 1024 * 1024   # generous ceiling (~14x sample); reject clearly-broken sizes
DRIFT_LOWER_RATIO = 0.60              # warn if size < known * ratio (below ~60% of sample)
DRIFT_UPPER_RATIO = 2.00              # warn if size > known * ratio (above ~2x sample, still under ceiling)


@dataclass
class ValidationResult:
    ok: bool                 # False => hard reject (CLI prints error, exits 1)
    reason: str = ""         # one of: "", not_hcpa, not_found, unreadable, empty, too_large
    warning: str = ""        # non-blocking drift warning (CLI prints, proceeds)
    size: int = 0


def validate_hcpa_file(path: str) -> ValidationResult:
    """Validate a .hcpa file path before upload.

    Returns a ValidationResult:
    - ok=False with a reason for hard rejects (wrong extension, missing, unreadable, empty, oversized)
    - ok=True with a non-empty warning for files that deviate from the known-good size band
    - ok=True with no warning for files within the expected size band

    Does NOT raise on validation failures — the caller (CLI) owns error formatting and exit codes.
    Does NOT inspect file contents beyond a single readability probe (D-02).
    """
    p = Path(path)

    # D-02: extension check (case-insensitive)
    if not str(path).lower().endswith(".hcpa"):
        return ValidationResult(ok=False, reason="not_hcpa")

    # D-02: existence check
    if not p.exists() or not p.is_file():
        return ValidationResult(ok=False, reason="not_found")

    # D-02: readability probe (single byte read — no content inspection)
    try:
        with open(p, "rb") as f:
            f.read(1)
    except OSError:
        return ValidationResult(ok=False, reason="unreadable")

    size = p.stat().st_size

    # D-03: hard-reject empty files
    if size == 0:
        return ValidationResult(ok=False, reason="empty", size=size)

    # D-03: hard-reject clearly-broken oversized files
    if size > MAX_HCPA_BYTES:
        return ValidationResult(ok=False, reason="too_large", size=size)

    # D-03: warn-and-proceed on drift from the known-good sample
    warning = ""
    lower = int(KNOWN_GOOD_BYTES * DRIFT_LOWER_RATIO)
    upper = int(KNOWN_GOOD_BYTES * DRIFT_UPPER_RATIO)
    if size < lower or size > upper:
        warning = (
            f"File size {size} bytes deviates from the known-good "
            f"~{KNOWN_GOOD_BYTES} bytes; proceeding anyway."
        )

    return ValidationResult(ok=True, warning=warning, size=size)
