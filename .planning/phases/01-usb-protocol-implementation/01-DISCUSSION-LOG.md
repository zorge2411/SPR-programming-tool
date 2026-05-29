# Phase 1: USB Protocol Implementation - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-05-29
**Phase:** 1-usb-protocol-implementation
**Areas discussed:** USB transport library, Device discovery & selection, Phase 1 output surface, Error handling depth

---

## USB Transport Library

| Option | Description | Selected |
|--------|-------------|----------|
| pyusb + libusb | Matches the PCAP exactly: control transfers, descriptor reads, bulk endpoint I/O. Supersedes the pyserial decision in PROJECT.md. May need to detach cdc_acm kernel driver on Linux. | ✓ |
| Keep pyserial | Stay with documented decision. Only viable if protocol can go over CDC-ACM serial channel — capture suggests it cannot. High dead-end risk. | |
| Hybrid | pyserial for CDC-ACM serial, pyusb for control/bulk. Adds complexity; only worth it if some commands require the serial channel. | |

**User's choice:** pyusb + libusb
**Notes:** Grounded in PCAP evidence — device VID 0x19a5/PID 0x0012 exposes CDC interfaces (class 0x02 + 0x0a) but programs via vendor control transfers (bmRequestType 0x21/0xa1) and raw bulk endpoints. pyserial has no API for either. This explicitly supersedes the locked pyserial decision in PROJECT.md/STATE.md.

---

## Device Discovery & Selection

| Option | Description | Selected |
|--------|-------------|----------|
| Auto-connect first 19a5:0012 | Scan for VID 0x19a5 / PID 0x0012, connect to first match. Simplest, fits single-radio MVP. Warn if multiple found. | ✓ |
| Enumerate & user picks | List matching radios by serial, user chooses. Better for multi-radio benches; needs selection UI not present in Phase 1. | |
| Auto-connect, error if >1 | Connect only when exactly one radio present; refuse if multiple. Safest against programming wrong unit. | |

**User's choice:** Auto-connect first 19a5:0012
**Notes:** On multiple matches → connect first + warn (not block). On zero matches → fail fast with clear message (folded into error-handling decision D-08). VID/PID captured as named constants (D-05).

---

## Phase 1 Output Surface

| Option | Description | Selected |
|--------|-------------|----------|
| USB module + CLI harness | Standalone USB driver module + thin CLI that prints results. Independently testable; defers textual TUI to Phase 2. | ✓ |
| Start the textual TUI now | Stand up textual app shell with a connection screen in Phase 1. More upfront UI; couples protocol bring-up to UI. | |
| Library only, no harness | Importable module only, validate via tests/REPL. Leanest, but no quick manual hardware smoke-test. | |

**User's choice:** USB module + CLI harness
**Notes:** Confirms textual as the eventual framework (PROJECT.md) but defers all TUI work to Phase 2 when there's a file to upload and progress to show.

---

## Error Handling Depth

| Option | Description | Selected |
|--------|-------------|----------|
| Fail fast + clear diagnostics | Bounded timeout per op; on failure report which command/endpoint/offset failed. No silent retries — surfaces protocol bugs during bring-up. Retry logic deferred. | ✓ |
| Retry with backoff | Auto-retry transient failures before giving up. More robust, but can mask real protocol bugs during reverse-engineering. | |
| Fail fast + limited retry on timeout | Fail fast on most errors, retry timeouts a small fixed number of times. Middle ground; slightly more complex. | |

**User's choice:** Fail fast + clear diagnostics
**Notes:** Reverse-engineering bring-up prioritizes diagnosability over resilience. Retry/backoff and disconnect recovery deferred to later phases (NF2).

## Claude's Discretion

- Timeout values for control/handshake ops (Phase 1 ops return ~16 bytes; short 1–5s defaults, tunable against hardware).
- Module/file naming and internal structure.
- Representation of the handshake command sequence (data-driven table vs explicit calls).
- CLI harness logging/output format (developer smoke-test, not product UI).

## Deferred Ideas

- Retry-with-backoff and disconnect recovery → later phases (NF2).
- Multi-radio selection UI → Milestone 2 if needed.
- textual TUI connection screen → Phase 2.
- Chunked file upload, progress tracking → Phase 2.
- Readback and CRC/verification → Phase 3.
