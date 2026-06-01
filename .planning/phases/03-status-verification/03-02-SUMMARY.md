---
phase: 03-status-verification
plan: "02"
subsystem: usb-driver
tags: [tdd, verification, usb, protocol]
dependency_graph:
  requires: ["03-01"]
  provides: ["SPRRadio.verify", "SPRRadio._drain_post_verify_window"]
  affects: ["spr_tool/usb_driver.py"]
tech_stack:
  added: []
  patterns:
    - "TDD RED->GREEN: test stubs written before implementation"
    - "Channel-byte direct check in drain (not classifier fallback) for correct broadcast discrimination"
key_files:
  created: []
  modified:
    - spr_tool/usb_driver.py
    - spr_tool/protocol.py
    - tests/fixtures.py
    - tests/test_usb_driver.py
decisions:
  - "Drain uses raw[4:8] == BROADCAST_CHANNEL instead of _classify_ep84_frame() result to avoid the Phase 2 classifier fallback returning broadcast for all unknown channels"
metrics:
  duration_s: 480
  completed_date: "2026-06-01"
  tasks_completed: 1
  files_changed: 4
requirements: [F4]
---

# Phase 03 Plan 02: SPRRadio.verify() Implementation Summary

**One-liner:** SPRRadio.verify() with active status poll, serial string-compare, and bounded GPS-skipping drain using is_failed_response() — F4-e..F4-m GREEN in 480s.

## What Was Built

### Signatures Landed in `spr_tool/usb_driver.py`

```python
def verify(self, initial_info: dict) -> None:
    """Confirm the radio still answers and reports the same identity post-upload.
    Implements D-01 (active status poll + bounded passive drain) on the
    already-open EP 0x04/0x84 (D-07).
    Raises RuntimeError if self.dev is None.
    Raises protocol.VerificationError with .mode set to one of:
      VERIFY_FAILURE_STATUS_TIMEOUT, VERIFY_FAILURE_MALFORMED_XML,
      VERIFY_FAILURE_SERIAL_MISMATCH, VERIFY_FAILURE_ANOMALOUS_RESPONSE.
    """

def _drain_post_verify_window(self, window_ms: int) -> None:
    """Read EP 0x84 for up to window_ms total, skipping GPS broadcasts.
    200ms per-slice budget. Raises VerificationError(anomalous_response) on
    Failed XML (code != 0). Clean timeout = normal exit.
    """
```

### Reusable Primitives Consumed

| Primitive | Call Site | Purpose |
|-----------|-----------|---------|
| `_ep_write(protocol.build_status_frame(), ...)` | `verify()` Step 1 | Send status query on EP 0x04 |
| `_ep_read("VERIFY status response", ...)` | `verify()` Step 1 | Read status response from EP 0x84 |
| `protocol.extract_xml_documents(raw)` | `verify()` Step 2 | Extract XML docs from raw bytes |
| `protocol.parse_status(doc)` | `verify()` Step 2 | Parse status XML, return dict |
| `protocol.is_failed_response(raw)` | `_drain_post_verify_window()` | Detect non-zero code in drain |
| `self._classify_ep84_frame(raw)` | `_drain_post_verify_window()` | Debug logging only (see deviation) |

### Phase 3 Protocol Additions (Foundation for Wave 1)

Added to `spr_tool/protocol.py`:
- `VERIFY_TIMEOUT_MS = 5000`
- `VERIFY_DRAIN_WINDOW_MS = 1000`
- `VERIFY_FAILURE_SERIAL_MISMATCH = "serial_mismatch"`
- `VERIFY_FAILURE_STATUS_TIMEOUT = "status_timeout"`
- `VERIFY_FAILURE_POST_EOF_TIMEOUT = "post_eof_timeout"`
- `VERIFY_FAILURE_ANOMALOUS_RESPONSE = "anomalous_response"`
- `VERIFY_FAILURE_MALFORMED_XML = "malformed_xml"`
- `is_failed_response(raw: bytes) -> bool` — detects `code != "0"` via regex
- `VerificationError(RuntimeError)` — `.mode` + `.detail` attributes

Added to `tests/fixtures.py`:
- `FRAME_SUS_155_STATUS_RADIO` — 249 B byte-exact from spr_sus_capture.json f155, carries serial 046932
- `FRAME_SYNTH_FAILED_STATUS` — synthesized Failed XML (code="2") for drain anomaly tests

## Failure Modes — All Five Raise Correctly Under Mock

| Mode | Trigger | Test |
|------|---------|------|
| `status_timeout` | `_ep_read` raises RuntimeError (USBTimeoutError wrapped) on status read | F4-h |
| `malformed_xml` | No `<?xml` in status response bytes | F4-i |
| `serial_mismatch` | post `serial_num` != initial `serial_num` (string compare) | F4-f, F4-g |
| `anomalous_response` | Drain reads frame with `code != "0"` | F4-j |
| *(GPS broadcast)* | `raw[4:8] == BROADCAST_CHANNEL` — skipped, no raise | F4-k |

Note: `post_eof_timeout` is a named constant defined in protocol.py for completeness (D-04) but is not raised by `verify()` — it is reserved for a future passive-EOF-drain path if needed.

## Test IDs Green / Red

| ID | Test Name | Status |
|----|-----------|--------|
| F4-e | `test_verify_happy_path` | GREEN |
| F4-f | `test_verify_serial_mismatch` | GREEN |
| F4-g | `test_verify_leading_zero_mismatch` | GREEN |
| F4-h | `test_verify_status_timeout` | GREEN |
| F4-i | `test_verify_malformed_xml` | GREEN |
| F4-j | `test_verify_anomalous_drain` | GREEN |
| F4-k | `test_verify_drain_skips_gps_broadcast` | GREEN |
| F4-l | `test_verify_without_connect_raises` | GREEN |
| F4-m | `test_verify_reuses_open_device` | GREEN |
| F4-n | `test_upload_skip_verify_exit_4` | RED (Wave 2 — 03-03) |
| F4-o | `test_upload_verify_failure_modes` | RED (Wave 2 — 03-03) |
| F4-p | `test_upload_verify_success_copy` | RED (Wave 2 — 03-03) |
| F4-q | `test_skip_verify_warns_stderr` | RED (Wave 2 — 03-03) |

Full test suite (excluding CLI): 55 tests pass, 0 failures.

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Drain broadcaster discrimination via raw channel bytes, not classifier output**

- **Found during:** Task 1 (GREEN run: `test_verify_anomalous_drain` failed)
- **Issue:** The plan specifies using `_classify_ep84_frame()` result `"broadcast"` to skip frames. But the Phase 2 classifier's final fallback returns `"broadcast"` for ANY frame on an unknown channel (not just NMEA/GPS channel `00020e00`). `FRAME_SYNTH_FAILED_STATUS` is on channel `00021100` (status channel), which the classifier incorrectly classifies as `"broadcast"`, causing the drain to skip it instead of raising `VerificationError(anomalous_response)`.
- **Fix:** Replace `kind == "broadcast"` check with `raw[4:8] == protocol.BROADCAST_CHANNEL` (direct channel byte comparison). Only genuine GPS broadcasts on `00020e00` are skipped. All other frames (including Failed XML on status/other channels) are inspected by `is_failed_response()`.
- **Files modified:** `spr_tool/usb_driver.py` (`_drain_post_verify_window`)
- **Commit:** d97be4b (part of feat commit)

The fix is strictly more correct: it matches the specification ("skip GPS broadcasts on channel 00020e00") without relying on the Phase 2 classifier's convenient-but-incorrect fallback behavior for this new use case.

## Known Stubs

None — all nine verify() failure paths are fully implemented and tested.

## Self-Check

- [x] `spr_tool/usb_driver.py` modified: `def verify(self, initial_info` present
- [x] `spr_tool/usb_driver.py` modified: `def _drain_post_verify_window` present
- [x] No `int(...serial...)` pattern in usb_driver.py
- [x] F4-e..F4-m all GREEN: 9 passed, 0 failed
- [x] Phase 1/2 tests unaffected: 47 tests pass in test_protocol.py + test_usb_driver.py
- [x] Full suite minus CLI: 55 tests pass

## Self-Check: PASSED
