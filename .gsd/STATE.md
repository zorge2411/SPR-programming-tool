---
updated: 2026-05-29T12:05:00Z
---

# Project State

## Current Position

**Milestone:** MVP
**Phase:** 1 - USB Protocol Implementation
**Status:** planning
**Plan:** 01-01-PLAN.md through 01-04-PLAN.md (review pending approval)

## Last Action

Codebase mapping complete. Generated system design architecture (`ARCHITECTURE.md`) and technology stack (`STACK.md`) based on GSD workspace patterns and reverse-engineering logs of the Harris SPR 7800S USB protocol.

## Next Steps

1. Execute `/plan` to review and approve the detailed Phase 1 execution plans.
2. Scaffold the Python package directory `spr_tool/` and set up standard Python dependencies in `requirements.txt`.
3. Configure `pytest` and develop mock-based offline test fixtures using capture bytes from `spr_prog_capture.json`.
4. Implement standard CDC-ACM control commands, bulk endpoint claims, and XML parsing in `usb_driver.py` and `protocol.py`.

## Active Decisions

Decisions made that affect current work:

| Decision | Choice | Made | Affects |
|----------|--------|------|---------|
| Transport Library | pyusb with libusb backend | 2026-05-29 | All phases (supersedes pyserial) |
| Device Discovery | Connect first matching radio (VID=0x19a5, PID=0x0012) | 2026-05-29 | Phase 1 |
| Serial Source | Parse `<serial_num>` XML element in EP 0x84 status | 2026-05-29 | Phase 1 |
| Output Surface | Standalone driver module + thin CLI harness (no TUI) | 2026-05-29 | Phase 1 (defer TUI to Phase 2) |

## Blockers

*None currently.*

## Concerns

Things to watch but not blocking:

- **Handshake Sequence:** The exact repetition count of the CDC line coding and RTS state cycle may differ on real hardware compared to RNDIS-bound captures.
- **Hardware Availability:** All local verification tests must be mocked offline using captured PCAP bytes as real hardware is required for manual smoke testing.
- **Root Permissions:** Accessing direct USB endpoints via PyUSB/libusb requires `udev` rules or elevated root privileges on standard Linux targets.

## Session Context

Codebase is mapped. System architecture is cleanly defined. Standardizing on `pyusb` and offline mocking with `pytest`. Ready for `/plan` execution.
