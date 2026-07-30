import pytest

from spr_tool.pi_firmware_pointer import (
    NoActiveFirmwareError,
    get_active_firmware_path,
)


def _symlink_or_skip(pointer, target):
    """Create pointer -> target symlink, or skip the test if the current host
    lacks symlink privileges (e.g. Windows without Developer Mode/admin).

    This is a test-environment accommodation only; the Pi target is Linux,
    where symlinks always work unprivileged.
    """
    try:
        pointer.symlink_to(target)
    except OSError as exc:
        pytest.skip(
            f"symlink creation requires elevated privileges on this host: {exc}"
        )


def test_missing_pointer_raises(tmp_path):
    pointer = tmp_path / "active.hcpa"
    with pytest.raises(NoActiveFirmwareError):
        get_active_firmware_path(pointer=pointer)


def test_symlink_to_existing_file_resolves(tmp_path):
    target = tmp_path / "radio_v2.hcpa"
    target.write_bytes(b"fake hcpa contents")
    pointer = tmp_path / "active.hcpa"
    _symlink_or_skip(pointer, target)

    resolved = get_active_firmware_path(pointer=pointer)

    assert resolved == target.resolve()
    assert resolved.is_file()


def test_broken_symlink_raises(tmp_path):
    missing_target = tmp_path / "does_not_exist.hcpa"
    pointer = tmp_path / "active.hcpa"
    _symlink_or_skip(pointer, missing_target)

    with pytest.raises(NoActiveFirmwareError):
        get_active_firmware_path(pointer=pointer)


def test_plain_file_pointer_resolves(tmp_path):
    pointer = tmp_path / "active.hcpa"
    pointer.write_bytes(b"fake hcpa contents")

    resolved = get_active_firmware_path(pointer=pointer)

    assert resolved == pointer.resolve()
