import pytest
import sys
from spr_tool.cli import main

class FakeRadio:
    """Mock SPRRadio for CLI unit testing."""
    def __init__(self, timeout_ms=3000, should_fail=False, fail_exc=None):
        self.timeout_ms = timeout_ms
        self.should_fail = should_fail
        self.fail_exc = fail_exc
        self.close_called = False

    def connect(self):
        if self.should_fail:
            raise self.fail_exc or RuntimeError("Radio not found (VID=0x19a5 PID=0x0012)")
        return {
            "serial_num": "046932",
            "control_software_version": "SPR_RELEASE_B_7_06_00"
        }

    def close(self):
        self.close_called = True

def test_cli_info_prints_serial(monkeypatch, capsys):
    """Verify that --info flag successfully connects and prints serial and software version."""
    fake_instances = []

    def mock_radio_init(timeout_ms=3000):
        inst = FakeRadio(timeout_ms=timeout_ms)
        fake_instances.append(inst)
        return inst

    monkeypatch.setattr("spr_tool.cli.SPRRadio", mock_radio_init)

    exit_code = main(["--info"])
    
    assert exit_code == 0
    captured = capsys.readouterr()
    
    # Assert serial and version are in standard output
    assert "Serial number: 046932" in captured.out
    assert "Control software version: SPR_RELEASE_B_7_06_00" in captured.out
    
    # Verify resources closed cleanly
    assert len(fake_instances) == 1
    assert fake_instances[0].close_called

def test_cli_serial_is_string_with_leading_zero(monkeypatch, capsys):
    """Verify that serial number preserves its leading zero in stdout (string format)."""
    def mock_radio_init(timeout_ms=3000):
        return FakeRadio(timeout_ms=timeout_ms)

    monkeypatch.setattr("spr_tool.cli.SPRRadio", mock_radio_init)

    main([])
    captured = capsys.readouterr()
    
    assert "Serial number: 046932" in captured.out
    assert "Serial number: 46932" not in captured.out

def test_cli_not_found_exit_nonzero(monkeypatch, capsys):
    """Verify that if device not found error is raised, CLI prints error and exits non-zero."""
    fake_instances = []

    def mock_radio_init(timeout_ms=3000):
        inst = FakeRadio(
            timeout_ms=timeout_ms,
            should_fail=True,
            fail_exc=RuntimeError("Radio not found (VID=0x19a5 PID=0x0012)")
        )
        fake_instances.append(inst)
        return inst

    monkeypatch.setattr("spr_tool.cli.SPRRadio", mock_radio_init)

    exit_code = main(["--info"])

    assert exit_code == 1
    captured = capsys.readouterr()

    # Assert clean error is printed to standard error, not stdout
    assert "ERROR: Radio not detected. Check USB cable and power." in captured.err
    assert len(fake_instances) == 1
    assert fake_instances[0].close_called


# ---------------------------------------------------------------------------
# Phase 2 upload CLI stubs (F2-a, F2-b, F2-c)
# RED — upload subcommand / --upload flag does not exist yet.
# These tests are intentionally failing until Wave 3 implements the CLI upload path.
# ---------------------------------------------------------------------------


def test_upload_flag_wrong_ext(tmp_path, monkeypatch, capsys):
    """F2-a: --upload with a non-.hcpa file → exit 1 and exact error string to stderr."""
    txt_file = tmp_path / "foo.txt"
    txt_file.write_bytes(b"not a firmware file")

    def mock_radio_init(timeout_ms=3000):
        return FakeRadio(timeout_ms=timeout_ms)

    monkeypatch.setattr("spr_tool.cli.SPRRadio", mock_radio_init)

    exit_code = main(["upload", "--upload", str(txt_file)])

    assert exit_code == 1
    captured = capsys.readouterr()
    assert f"ERROR: Not a .hcpa file: {txt_file}" in captured.err


def test_upload_flag_not_found(monkeypatch, capsys):
    """F2-b: --upload with a missing file path → exit 1 and error string mentions 'File not found'."""

    def mock_radio_init(timeout_ms=3000):
        return FakeRadio(timeout_ms=timeout_ms)

    monkeypatch.setattr("spr_tool.cli.SPRRadio", mock_radio_init)

    exit_code = main(["upload", "--upload", "/nope/missing.hcpa"])

    assert exit_code == 1
    captured = capsys.readouterr()
    assert "ERROR: File not found:" in captured.err


def test_upload_no_tty(monkeypatch, capsys):
    """F2-c: 'upload' with no --upload path and no TTY → exit 1 and exact error string to stderr."""

    def mock_radio_init(timeout_ms=3000):
        return FakeRadio(timeout_ms=timeout_ms)

    monkeypatch.setattr("spr_tool.cli.SPRRadio", mock_radio_init)
    monkeypatch.setattr("sys.stdout", type("FakeStdout", (), {"isatty": lambda self: False, "write": lambda self, s: None, "flush": lambda self: None})())

    exit_code = main(["upload"])

    assert exit_code == 1
    captured = capsys.readouterr()
    assert "ERROR: Interactive file browser requires a terminal. Re-run with --upload <path>." in captured.err
