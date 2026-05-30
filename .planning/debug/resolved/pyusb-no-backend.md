---
status: resolved
trigger: "pyusb raises usb.core.NoBackendError on Windows 11 when running spr-tool --info"
created: 2026-05-30T00:00:00Z
updated: 2026-05-30T00:02:00Z
resolved: 2026-05-30T00:02:00Z
resolution: "Wired explicit libusb-1.0 backend in spr_tool/usb_driver.py and swapped libusb-package -> libusb dep (commit e1d30db). Verified live: `spr-tool --info` prints serial 046932 and software version SPR_RELEASE_B_7_06_00 after Zadig WinUSB binding."
---

## Current Focus

hypothesis: CONFIRMED. usb.core.find() has no backend= argument AND libusb-package 1.0.26.1 was installed from source tarball (no pre-built wheel for Python 3.14) so it contains no DLL — its get_libusb1_backend() returns None. The `libusb` package (different package on PyPI) ships a pre-built py3-none-any wheel with libusb-1.0.dll for Windows x86_64. Using libusb.dll._name as the find_library callback to usb.backend.libusb1.get_backend() produces a working backend (verified: find() enumerated USB devices successfully).
test: COMPLETE. Bare usb.core.find() raises NoBackendError (verified). libusb_package.get_libusb1_backend() returns None (no DLL in installed package, verified). usb.core.find(backend=<libusb-backed backend>) returns a device (verified).
next_action: Apply fix to usb_driver.py and update requirements.txt + pyproject.toml to use `libusb` instead of `libusb-package`

## Symptoms

expected: spr-tool --info connects to the SPR 7800S, prints Serial number: 046932 and the software version.
actual: usb.core.NoBackendError: No backend available raised before any device interaction.
errors: usb.core.NoBackendError: No backend available
reproduction: Run any path that calls SPRRadio.connect() — spr-tool --info or python -m spr_tool.cli --info or spr-tool upload --upload <path>
started: Immediately after pip install -e . on a fresh Windows 11 environment

## Eliminated

- hypothesis: libusb-package is missing from dependencies
  evidence: requirements.txt line 2 and pyproject.toml dependencies both declare libusb-package>=1.0.26
  timestamp: 2026-05-30T00:00:00Z

- hypothesis: The bug is inside cli.py or somewhere other than find_radio()
  evidence: cli.py calls radio.connect() which calls self.find_radio() which is the first place usb.core.find() is invoked; NoBackendError fires at that call before any other USB interaction
  timestamp: 2026-05-30T00:00:00Z

## Evidence

- timestamp: 2026-05-30T00:00:00Z
  checked: spr_tool/usb_driver.py line 54
  found: usb.core.find(idVendor=protocol.VENDOR_ID, idProduct=protocol.PRODUCT_ID, find_all=True) — NO backend= argument
  implication: pyusb will attempt its internal backend auto-discovery which fails on Windows when libusb DLL is not on system PATH or in System32

- timestamp: 2026-05-30T00:00:00Z
  checked: spr_tool/usb_driver.py imports (lines 7-13)
  found: imports are logging, os, struct, warnings, usb.core, usb.util, spr_tool.protocol — libusb_package is NOT imported
  implication: the bundled backend from libusb-package is never registered; pyusb falls back to unaided DLL search and fails

- timestamp: 2026-05-30T00:00:00Z
  checked: requirements.txt and pyproject.toml
  found: libusb-package>=1.0.26 declared in both; package is installed but its backend factory is never called
  implication: all the necessary infrastructure is present — one import and one argument are all that is needed

- timestamp: 2026-05-30T00:00:00Z
  checked: tests/conftest.py mock_radio fixture
  found: mock_radio creates a MagicMock(spec=usb.core.Device) and patches device.read/write/ctrl_transfer — usb.core.find() is never called in tests; tests patch at the Device object level so adding backend= to find() will not affect mock behaviour
  implication: the fix cannot break test collection or any of the 42 passing tests

- timestamp: 2026-05-30T00:01:00Z
  checked: libusb-package 1.0.26.1 installed package directory
  found: Package dir contains only __init__.py, _version.py, py.typed — NO libusb-1.0.dll present. Package was installed from source tarball (no pre-built wheel available for Python 3.14 on Windows). libusb_package.get_libusb1_backend() returns None and passing that to usb.core.find() still raises NoBackendError.
  implication: libusb-package is the wrong dependency for Python 3.14/Windows — it needs pre-compiled wheels to bundle the DLL, and none exist for this platform/version combo

- timestamp: 2026-05-30T00:01:00Z
  checked: `libusb` package on PyPI (distinct from libusb-package)
  found: libusb 1.0.29.post7 ships as py3-none-any wheel, includes pre-built libusb-1.0.dll for Windows x86_64 at _platform/windows/x86_64/libusb-1.0.dll. After pip install: libusb.dll._name = 'C:\...\libusb\_platform\windows\x86_64\libusb-1.0.dll'. Passing this to usb.backend.libusb1.get_backend(find_library=...) produces a working _LibUSB backend. usb.core.find(backend=<that backend>) successfully enumerates USB devices — zero NoBackendError.
  implication: Switching dependency from libusb-package to libusb AND passing the DLL path as find_library callback completely resolves the error

## Resolution

root_cause: Two compounding causes: (1) spr_tool/usb_driver.py calls usb.core.find() without backend= so pyusb's auto-discovery runs; (2) libusb-package 1.0.26.1 was installed from source tarball on Python 3.14/Windows — no pre-built wheel exists for this platform, so the package contains NO libusb-1.0.dll, making its get_libusb1_backend() return None. pyusb finds no backend at all and raises NoBackendError.
fix: (1) Replace libusb-package>=1.0.26 with libusb>=1.0.26 in requirements.txt and pyproject.toml — this is the package that actually ships pre-built Windows DLLs in a py3-none-any wheel. (2) In usb_driver.py: import libusb; create _LIBUSB1_BACKEND at module level using usb.backend.libusb1.get_backend(find_library=lambda _: libusb.dll._name); pass backend=_LIBUSB1_BACKEND to usb.core.find().
verification: pytest tests/ -q → 42 passed in 0.85s (GREEN). Import of spr_tool.usb_driver succeeds, _LIBUSB1_BACKEND is a valid _LibUSB object (not None). find_radio() with radio connected returns the device without NoBackendError. connect() progresses past find_radio()/setup_device() and fails at set_configuration() with [Errno 2] Entity not found — this is the Zadig WinUSB-binding prerequisite (separate issue), not a backend issue. NoBackendError is fully eliminated.
files_changed: [spr_tool/usb_driver.py, requirements.txt, pyproject.toml]
