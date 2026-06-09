import pytest
import sys
import os
from spr_tool.cli import main

class FakeRadio:
    """Mock SPRRadio for CLI unit testing."""
    def __init__(self, timeout_ms=3000, should_fail=False, fail_exc=None,
                 upload_fail=False, upload_exc=None):
        self.timeout_ms = timeout_ms
        self.should_fail = should_fail
        self.fail_exc = fail_exc
        self.upload_fail = upload_fail
        self.upload_exc = upload_exc
        self.close_called = False
        self.send_file_calls = []

    def connect(self):
        if self.should_fail:
            raise self.fail_exc or RuntimeError("Radio not found (VID=0x19a5 PID=0x0012)")
        return {
            "serial_num": "046932",
            "control_software_version": "SPR_RELEASE_B_7_06_00"
        }

    def send_file(self, file_path, on_progress=None):
        self.send_file_calls.append(file_path)
        if self.upload_fail:
            raise self.upload_exc or RuntimeError("Upload failed (mock)")

    def verify(self, initial_info):
        """No-op for Phase 2 happy-path tests. Phase 3 tests use FakeRadioForVerify."""
        return None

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


# ---------------------------------------------------------------------------
# Happy-path and abort tests (Task 2 additions)
# ---------------------------------------------------------------------------


def test_upload_happy_path(tmp_path, monkeypatch, capsys):
    """Happy path: valid .hcpa, confirmed → send_file called, stdout has success copy + serial."""
    import io
    from rich.console import Console

    hcpa_file = tmp_path / "firmware.hcpa"
    # Write ~600 KB to satisfy size checks (known-good range)
    hcpa_file.write_bytes(b"\x00" * 600_000)

    fake_instances = []

    def mock_radio_init(timeout_ms=3000):
        inst = FakeRadio(timeout_ms=timeout_ms)
        fake_instances.append(inst)
        return inst

    monkeypatch.setattr("spr_tool.cli.SPRRadio", mock_radio_init)
    # Bypass the interactive confirmation prompt — always confirm
    monkeypatch.setattr("spr_tool.upload_ui.confirm_upload", lambda serial: True)
    # Bypass run_upload_with_progress entirely to avoid rich Console / isatty issues
    from spr_tool.upload_ui import ProgressState

    def fake_run_upload(radio, file_path, serial, console, state=None):
        import os
        size = os.path.getsize(file_path)
        if state is None:
            state = ProgressState(sent=size, total=size)
        else:
            state.sent = size
            state.total = size
        return state

    monkeypatch.setattr("spr_tool.upload_ui.run_upload_with_progress", fake_run_upload)

    exit_code = main(["upload", "--upload", str(hcpa_file)])

    assert exit_code == 0
    captured = capsys.readouterr()
    assert "✓ Uploaded and verified:" in captured.out
    assert "radio 046932" in captured.out
    assert len(fake_instances) == 1
    assert fake_instances[0].close_called


def test_upload_abort_on_no_confirm(tmp_path, monkeypatch, capsys):
    """Abort path: user declines confirmation → Upload cancelled., exit 0, send_file not called."""
    hcpa_file = tmp_path / "firmware.hcpa"
    hcpa_file.write_bytes(b"\x00" * 600_000)

    fake_instances = []

    def mock_radio_init(timeout_ms=3000):
        inst = FakeRadio(timeout_ms=timeout_ms)
        fake_instances.append(inst)
        return inst

    monkeypatch.setattr("spr_tool.cli.SPRRadio", mock_radio_init)
    # User declines the confirmation prompt
    monkeypatch.setattr("spr_tool.upload_ui.confirm_upload", lambda serial: False)

    exit_code = main(["upload", "--upload", str(hcpa_file)])

    assert exit_code == 0
    captured = capsys.readouterr()
    assert "Upload cancelled." in captured.out
    assert len(fake_instances) == 1
    assert len(fake_instances[0].send_file_calls) == 0
    assert fake_instances[0].close_called


# ---------------------------------------------------------------------------
# Phase 3 — F4-n..F4-q (CLI --skip-verify, exit codes, copy)
#
# These tests are RED until Wave 2 (plan 03-03) wires verify into _run_upload.
# ---------------------------------------------------------------------------

import pytest as _pytest
import os as _os
import sys as _sys
import tempfile as _tempfile
from spr_tool import protocol


class FakeRadioForVerify(FakeRadio):
    """Extends FakeRadio with a verify() method whose behavior is configurable."""
    def __init__(self, verify_fail_mode=None, **kwargs):
        super().__init__(**kwargs)
        self.verify_fail_mode = verify_fail_mode
        self.verify_calls = 0

    def verify(self, initial_info):
        self.verify_calls += 1
        if self.verify_fail_mode is not None:
            raise protocol.VerificationError(self.verify_fail_mode, "synthesized in test")


def _write_temp_hcpa(content: bytes = b"x" * 200_000) -> str:
    """Write a temp .hcpa file (size within size-sanity bounds) and return its path."""
    fd, path = _tempfile.mkstemp(suffix=".hcpa")
    with _os.fdopen(fd, "wb") as f:
        f.write(content)
    return path


def test_upload_skip_verify_exit_4(monkeypatch, capsys):
    """F4-n — --skip-verify causes exit code 4, verify() never called."""
    instances = []
    def _mkradio(timeout_ms=3000):
        r = FakeRadioForVerify(timeout_ms=timeout_ms)
        instances.append(r)
        return r
    monkeypatch.setattr("spr_tool.cli.SPRRadio", _mkradio)
    monkeypatch.setattr("spr_tool.upload_ui.confirm_upload", lambda serial: True)
    path = _write_temp_hcpa()
    try:
        exit_code = main(["upload", "--upload", path, "--skip-verify"])
    finally:
        _os.unlink(path)
    assert exit_code == 4, f"expected exit 4 for --skip-verify, got {exit_code}"
    assert len(instances) == 1
    assert instances[0].verify_calls == 0, "verify() must not be called with --skip-verify"


@_pytest.mark.parametrize("mode,exit_expected", [
    (protocol.VERIFY_FAILURE_SERIAL_MISMATCH,    3),
    (protocol.VERIFY_FAILURE_STATUS_TIMEOUT,     3),
    (protocol.VERIFY_FAILURE_ANOMALOUS_RESPONSE, 3),
    (protocol.VERIFY_FAILURE_MALFORMED_XML,      3),
])
def test_upload_verify_failure_modes(monkeypatch, capsys, mode, exit_expected):
    """F4-o — every verify failure mode returns exit 3 + names the mode on stderr."""
    def _mkradio(timeout_ms=3000):
        return FakeRadioForVerify(timeout_ms=timeout_ms, verify_fail_mode=mode)
    monkeypatch.setattr("spr_tool.cli.SPRRadio", _mkradio)
    monkeypatch.setattr("spr_tool.upload_ui.confirm_upload", lambda serial: True)
    path = _write_temp_hcpa()
    try:
        exit_code = main(["upload", "--upload", path])
    finally:
        _os.unlink(path)
    captured = capsys.readouterr()
    assert exit_code == exit_expected, f"mode {mode}: expected exit {exit_expected}, got {exit_code}"
    assert mode in captured.err, f"mode {mode}: stderr must name the failure mode; got: {captured.err}"
    assert "ERROR:" in captured.err
    assert "do not power-cycle" in captured.err.lower() or \
           "do not power cycle" in captured.err.lower(), \
           "stderr must include the DO NOT POWER CYCLE language (D-04)"


def test_upload_verify_success_copy(monkeypatch, capsys):
    """F4-p — successful verify prints '✓ Uploaded and verified: ... → radio 046932.' (leading zero)."""
    def _mkradio(timeout_ms=3000):
        return FakeRadioForVerify(timeout_ms=timeout_ms)  # verify passes
    monkeypatch.setattr("spr_tool.cli.SPRRadio", _mkradio)
    monkeypatch.setattr("spr_tool.upload_ui.confirm_upload", lambda serial: True)
    path = _write_temp_hcpa()
    try:
        exit_code = main(["upload", "--upload", path])
    finally:
        _os.unlink(path)
    captured = capsys.readouterr()
    assert exit_code == 0
    assert "✓ Uploaded and verified" in captured.out
    assert "radio 046932" in captured.out
    assert "radio 46932" not in captured.out  # leading zero must survive


def test_skip_verify_warns_stderr(monkeypatch, capsys):
    """F4-q — Pitfall 6: --skip-verify is NOT silent; stderr WARNING required."""
    def _mkradio(timeout_ms=3000):
        return FakeRadioForVerify(timeout_ms=timeout_ms)
    monkeypatch.setattr("spr_tool.cli.SPRRadio", _mkradio)
    monkeypatch.setattr("spr_tool.upload_ui.confirm_upload", lambda serial: True)
    path = _write_temp_hcpa()
    try:
        main(["upload", "--upload", path, "--skip-verify"])
    finally:
        _os.unlink(path)
    captured = capsys.readouterr()
    assert "WARNING" in captured.err
    assert "--skip-verify" in captured.err or "skip-verify" in captured.err.lower()


def test_upload_midstream_runtimeerror_exit_2(monkeypatch, capsys):
    """RED stub — Phase 2 exit-code-2 tightening (D-04).

    The mid-upload RuntimeError catch in cli._run_upload currently returns 1.
    Plan 03-03 changes it to return 2 per D-04 (exit 2 = upload failure).
    This stub defines the contract; Wave 2 (03-03) makes it GREEN.
    """
    def _mkradio(timeout_ms=3000):
        r = FakeRadio(timeout_ms=timeout_ms, upload_fail=True,
                      upload_exc=RuntimeError("mid-upload disconnect"))
        return r
    monkeypatch.setattr("spr_tool.cli.SPRRadio", _mkradio)
    monkeypatch.setattr("spr_tool.upload_ui.confirm_upload", lambda serial: True)
    path = _write_temp_hcpa()
    try:
        exit_code = main(["upload", "--upload", path])
    finally:
        _os.unlink(path)
    assert exit_code == 2, (
        f"expected exit 2 for mid-upload RuntimeError (D-04), got {exit_code}"
    )


# ---------------------------------------------------------------------------
# Task 2 — Audit Trail Recording Tests
# ---------------------------------------------------------------------------

def test_upload_records_success(tmp_path, monkeypatch, capsys, audit_logger):
    """Task 2: Successful upload records success with exit code 0."""
    hcpa_file = tmp_path / "firmware.hcpa"
    hcpa_file.write_bytes(b"\x00" * 600_000)

    def mock_radio_init(timeout_ms=3000):
        return FakeRadio(timeout_ms=timeout_ms)

    monkeypatch.setattr("spr_tool.cli.SPRRadio", mock_radio_init)
    monkeypatch.setattr("spr_tool.upload_ui.confirm_upload", lambda serial: True)
    from spr_tool.upload_ui import ProgressState
    from io import StringIO

    def fake_run_upload(radio, file_path, serial, console, state=None):
        size = os.path.getsize(file_path)
        if state is None:
            state = ProgressState(sent=size, total=size)
        else:
            state.sent = size
            state.total = size
        return state

    monkeypatch.setattr("spr_tool.upload_ui.run_upload_with_progress", fake_run_upload)
    # Capture print output to avoid Unicode issues
    monkeypatch.setattr("sys.stdout", StringIO())

    exit_code = main(["upload", "--upload", str(hcpa_file)])
    assert exit_code == 0

    # Verify audit trail recorded success
    from spr_tool import audit_trail
    history = audit_trail.read_history()
    assert len(history) == 1
    assert history[0].status == "success"
    assert history[0].serial_num == "046932"
    assert history[0].filename == "firmware.hcpa"
    assert history[0].exit_code == 0


def test_upload_records_user_cancelled(tmp_path, monkeypatch, capsys, audit_logger):
    """Task 2: User declined confirmation records skipped with exit code 0."""
    hcpa_file = tmp_path / "firmware.hcpa"
    hcpa_file.write_bytes(b"\x00" * 600_000)

    def mock_radio_init(timeout_ms=3000):
        return FakeRadio(timeout_ms=timeout_ms)

    monkeypatch.setattr("spr_tool.cli.SPRRadio", mock_radio_init)
    monkeypatch.setattr("spr_tool.upload_ui.confirm_upload", lambda serial: False)

    exit_code = main(["upload", "--upload", str(hcpa_file)])
    assert exit_code == 0
    captured = capsys.readouterr()
    assert "Upload cancelled." in captured.out

    # Verify audit trail recorded skipped
    from spr_tool import audit_trail
    history = audit_trail.read_history()
    assert len(history) == 1
    assert history[0].status == "skipped"
    assert history[0].serial_num == "046932"
    assert history[0].exit_code == 0
    assert "declined" in history[0].details.lower()


def test_upload_records_failure_disconnection(tmp_path, monkeypatch, capsys, audit_logger):
    """Task 2: Disconnection error records failed with exit code 2."""
    hcpa_file = tmp_path / "firmware.hcpa"
    hcpa_file.write_bytes(b"\x00" * 600_000)

    def mock_radio_init(timeout_ms=3000):
        return FakeRadio(
            timeout_ms=timeout_ms,
            upload_fail=True,
            upload_exc=RuntimeError("Radio disconnected during upload (errno 19).")
        )

    monkeypatch.setattr("spr_tool.cli.SPRRadio", mock_radio_init)
    monkeypatch.setattr("spr_tool.upload_ui.confirm_upload", lambda serial: True)
    from spr_tool.upload_ui import ProgressState
    from io import StringIO

    def fake_run_upload(radio, file_path, serial, console, state=None):
        # Simulate partial upload then failure
        size = os.path.getsize(file_path)
        if state is None:
            state = ProgressState(sent=int(size/2), total=size)
        else:
            state.sent = int(size / 2)
            state.total = size
        # Now fail
        radio.send_file(file_path)
        return state

    monkeypatch.setattr("spr_tool.upload_ui.run_upload_with_progress", fake_run_upload)
    monkeypatch.setattr("sys.stdout", StringIO())

    exit_code = main(["upload", "--upload", str(hcpa_file)])
    assert exit_code == 2
    captured = capsys.readouterr()
    assert "disconnected" in captured.err.lower()

    # Verify audit trail recorded failure
    from spr_tool import audit_trail
    history = audit_trail.read_history()
    assert len(history) == 1
    assert history[0].status == "failed"
    assert history[0].serial_num == "046932"
    assert history[0].exit_code == 2
    assert "disconnected" in history[0].details.lower()


def test_upload_records_validation_failure(tmp_path, monkeypatch, capsys, audit_logger):
    """Task 2: Validation failure records skipped with exit code 1."""
    def mock_radio_init(timeout_ms=3000):
        return FakeRadio(timeout_ms=timeout_ms)

    monkeypatch.setattr("spr_tool.cli.SPRRadio", mock_radio_init)

    exit_code = main(["upload", "--upload", "/nope/missing.hcpa"])
    assert exit_code == 1

    # Verify audit trail recorded skipped
    from spr_tool import audit_trail
    history = audit_trail.read_history()
    assert len(history) == 1
    assert history[0].status == "skipped"
    assert history[0].serial_num == "unknown"
    assert history[0].exit_code == 1
    assert "validation" in history[0].details.lower()
