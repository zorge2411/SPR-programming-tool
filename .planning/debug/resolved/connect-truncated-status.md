---
status: awaiting_human_verify
trigger: "spr-tool upload --upload <path.hcpa> fails during the radio handshake with a truncated status response on EP 0x84"
created: 2026-05-30T00:00:00Z
updated: 2026-05-30T00:30:00Z
symptoms_prefilled: true
---

## Current Focus

hypothesis: CONFIRMED. read_device_info() used a burst write pattern (write auth + write status before any reads), but the radio firmware requires interleaved write/read pairs as confirmed by the packet capture and already implemented in send_file(). Fix applied and offline tests pass 42/42.
test: COMPLETE. pytest tests/ -q -> 42 passed in 0.74s.
next_action: Human verification on real hardware -- run the E1/E3 experiments documented in the checkpoint.

## Symptoms

expected: spr-tool upload --upload "...SA.hcpa" connects (same handshake as --info), prints confirmation prompt, after y starts rich progress bar.
actual: Hard exit during connect() with stderr: ERROR: Failed to find valid serial number in SPR status responses (EP 0x84). Documents seen: ['<?xml version="1.0" encoding="UTF-8"?><response>']
errors: RuntimeError: Failed to find valid serial number in SPR status responses (EP 0x84). Documents seen: ['<?xml version="1.0" encoding="UTF-8"?><response>']
reproduction: Run spr-tool --info first (succeeds), then immediately run spr-tool upload --upload <path>.hcpa
started: Brand new -- first attempt at spr-tool upload against real hardware. Phase 2 just shipped.

## Eliminated

- hypothesis: H5 (process/handle leak) -- stale bytes from prior process holding USB handle
  evidence: usb.util.dispose_resources() closes the libusb handle cleanly. Each process opens and closes independently. The issue is the radio firmware state machine, not a handle leak.
  timestamp: 2026-05-30T00:10:00Z

- hypothesis: H2 (timing divergence from validate_hcpa_file()) -- validation adds latency
  evidence: validation.py is purely local filesystem I/O (extension check, existence check, 1-byte read, stat). No USB interaction. Adds <1ms. Cannot cause protocol-level truncation.
  timestamp: 2026-05-30T00:10:00Z

- hypothesis: H4 (set_configuration / interface re-claim race)
  evidence: setup_device() calls set_configuration() (idempotent), detach_kernel_driver() (no-op on Windows), claim_interface() -- all before any EP reads. The truncation happens at the first EP 0x84 read, not at setup time. H4 would manifest as USBError, not a partial XML response.
  timestamp: 2026-05-30T00:10:00Z

## Evidence

- timestamp: 2026-05-30T00:05:00Z
  checked: usb_driver.py read_device_info() (original implementation lines 149-204)
  found: Writes auth frame, writes status frame, THEN loops reading EP 0x84 up to 8 times. Burst write pattern.
  implication: Both frames sent before any read. Radio must buffer both responses for this to work.

- timestamp: 2026-05-30T00:06:00Z
  checked: spr_prog_capture.json upload session frames 1077-1083 (via 02-RESEARCH.md table)
  found: Frame sequence is strictly interleaved: 1077 (auth write OUT) -> 1079 (auth read IN) -> 1081 (status write OUT) -> 1083 (status read IN). This is the byte-confirmed protocol.
  implication: The radio firmware expects interleaved write/read pairs for auth+status.

- timestamp: 2026-05-30T00:07:00Z
  checked: usb_driver.py send_file() steps 1 and 2
  found: _ep_write(auth_frame) then _ep_read() then _ep_write(status_frame) then _ep_read(). Strictly interleaved. Matches the capture.
  implication: send_file() correctly matches the capture. read_device_info() did not. This is the divergence.

- timestamp: 2026-05-30T00:08:00Z
  checked: conftest.py mock_radio read_queue
  found: read_queue = [frame_599_response, frame_605_status]. Mock does not enforce write/read ordering. Tests passed with burst pattern because mock is order-agnostic.
  implication: Tests passing did not reveal the ordering bug. Real radio enforces the state machine.

- timestamp: 2026-05-30T00:09:00Z
  checked: protocol.extract_xml_documents() behavior on truncated auth response
  found: Slices from the first b"<?xml" to end-of-buf. If only the first USB packet of the auth Succeeded (112-byte frame) arrived before USBTimeoutError fired, buf = partial fragment. Returns ["<?xml...?><response>"]. parse_status raises ValueError. Loop breaks. Error message shows truncated doc.
  implication: The truncation symptom is fully explained by a partial first-packet read of the auth Succeeded combined with immediate timeout on subsequent reads (radio stopped sending, waiting for auth-response ACK before processing status).

- timestamp: 2026-05-30T00:20:00Z
  checked: pytest tests/ -q after fix
  found: 42 passed in 0.74s. All 42 tests green including test_read_device_info_no_serial (updated to seed auth response before bad status frame) and test_read_serial_num (unchanged -- mock queue same content, same order).
  implication: Fix is offline-verified. Hardware verification required.

## Resolution

root_cause: read_device_info() in usb_driver.py used a burst write pattern (auth_write + status_write before any reads). The radio firmware is a strict request/response state machine: it will not process the status request until the host has consumed the auth response (capture-confirmed at frames 1077-1079). On cold start the burst pattern worked by luck. On warm-start (immediately after a prior --info session), the radio enforced strict sequencing, delivering only the auth Succeeded response (or a partial fragment of it) and then going idle. The status response never arrived. USBTimeoutError fired with only the partial auth doc in the buffer, causing the "Failed to find valid serial number" error.
fix: Refactored read_device_info() to strictly interleave: (1) write auth, (2) read+discard auth response, (3) write status, (4) loop reading for status with serial_num parsing. This matches the packet capture (frames 1077-1083) and the pattern already implemented in send_file() (steps 1-2). Updated test_read_device_info_no_serial to seed [auth_response, bad_status_frame] in the queue instead of just [bad_status_frame].
verification: pytest 42/42 green offline. Awaiting human hardware confirmation.
files_changed: [spr_tool/usb_driver.py, tests/test_usb_driver.py]
