"""Active-firmware pointer resolution (D-06/D-07).

The Pi appliance's Upload action always acts on whatever this symlink/file
currently points to. Switching the active file is done over SSH only — no
function in this module (or anywhere in the pi_* modules) writes the pointer;
it is deliberately read-only from the UI's perspective (D-07).
"""
from pathlib import Path

from spr_tool.pi_config import ACTIVE_FIRMWARE_POINTER


class NoActiveFirmwareError(FileNotFoundError):
    """Raised when the active-firmware pointer is missing or does not resolve
    to a real file. Drives the S1-empty ('No Firmware Set') screen in pi_ui.py."""


def get_active_firmware_path(pointer: Path = ACTIVE_FIRMWARE_POINTER) -> Path:
    """Resolve the active firmware file path from the pointer symlink/file.

    Args:
      pointer: path to the active-firmware pointer (symlink or plain file).
               Defaults to pi_config.ACTIVE_FIRMWARE_POINTER; tests pass a
               tmp_path-based override for hermetic isolation.

    Returns:
      The resolved, absolute Path to the active .hcpa file.

    Raises:
      NoActiveFirmwareError: if the pointer does not exist, or exists but
        resolves to a target that is not a file (broken symlink / directory).
    """
    if not pointer.exists():
        raise NoActiveFirmwareError(f"No active firmware pointer at {pointer}")
    resolved = pointer.resolve()
    if not resolved.is_file():
        raise NoActiveFirmwareError(
            f"Active firmware pointer at {pointer} does not resolve to a file: {resolved}"
        )
    return resolved
