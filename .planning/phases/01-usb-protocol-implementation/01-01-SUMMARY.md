# Wave 0 Summary: Project Scaffolding & Mocks

## Dependencies Installed
- `pyusb==1.3.1` (installed from pip)
- `libusb-package==1.0.26.1` (installed from pip)
- `pytest==9.0.2` (pre-installed, verified by collection)

All dependencies installed successfully into the active environment with no issues.

## Files Created
- `requirements.txt`: Floor pins for `pyusb`, `libusb-package`, and `pytest`.
- `pyproject.toml`: Declarations for setuptools backend, standard dependencies, and pytest configuration pointing to the `tests/` directory.
- `spr_tool/__init__.py`: Simple versioning (`0.1.0`).
- `tests/__init__.py`: Package initialization.
- `tests/conftest.py`: VERBATIM EP 0x84 hex-captured responses from the physical radio session (frames 599, 605, 613) and `mock_radio` fixture.
- `tests/test_protocol.py`: Test stubs for pure protocol layer.
- `tests/test_usb_driver.py`: Test stubs for USB device finding, interface claiming, CDC handshake, and info reading.

## conftest.py Fixtures Exposed
1. `frame_599_response`: 112-byte status ACK ("Succeeded").
2. `frame_605_status`: 249-byte XML status doc containing `<serial_num>046932</serial_num>`.
3. `frame_613_role`: 205-byte XML role doc with a leading UTF-8 BOM (`\xef\xbb\xbf`).
4. `mock_radio`: MagicMock of `usb.core.Device` simulating standard bulk USB endpoints and a custom mock read queue pre-loaded with `frame_599_response` and `frame_605_status`.

## Validation Status
- Executed `python -c "import pytest; raise SystemExit(pytest.main(['--collect-only','-q','tests']))"`
- **Result:** Successfully collected all 7 expected tests.
- Modified `01-VALIDATION.md` frontmatter to `wave_0_complete: true`.
