# Phase 1: USB Protocol Implementation - Context

**Gathered:** 2026-05-29
**Updated:** 2026-05-29 (post-research: protocol facts corrected against PCAP — see D-09/D-10)
**Status:** Ready for planning

<domain>
## Phase Boundary

Establish the low-level USB link to the Harris SPR 7800S radio — the foundation every
later phase builds on. Phase 1 delivers:

- USB device discovery and enumeration (find the radio)
- Read the radio's serial number — via the `<serial_num>` XML element in the EP 0x84 status
  response (NOT a USB string descriptor; see D-09/D-10). Requires the handshake + query first.
- Implement the vendor control-command handshake (setup phase from the PCAP)
- Open the bulk endpoints for later data transfer
- Basic, fail-fast error handling for USB operations

**Out of scope (later phases):** file selection and chunked upload (Phase 2),
readback/verification (Phase 3), logging and the full TUI polish (Phase 4).

</domain>

<decisions>
## Implementation Decisions

### Transport Library
- **D-01:** Use **pyusb with a libusb backend** for all radio communication.
  This **supersedes the `pyserial` decision in PROJECT.md / STATE.md.**
  Rationale: the capture (`spr_prog_capture.json`) shows the programming protocol uses
  USB vendor control transfers (`bmRequestType` 0x21/0xa1) and raw bulk endpoint I/O
  (OUT 0x02/0x04, IN 0x80/0x81/0x82/0x83/0x84). `pyserial` only drives a CDC-ACM serial
  stream and has no API for control transfers or endpoint-addressed bulk I/O, so it
  cannot reproduce this protocol. The device does expose CDC interfaces (interface class
  0x02 + 0x0a), but the actual programming does not flow over the serial channel.
- **D-02:** On Linux, if the radio's CDC interface is auto-bound to the `cdc_acm` kernel
  driver, the tool must detach the kernel driver from the relevant interface before
  claiming it (pyusb `detach_kernel_driver` / `set_auto_detach_kernel_driver`).
  Researcher to confirm which interface(s) carry the vendor/bulk endpoints.

### Device Discovery & Selection
- **D-03:** Auto-connect to the **first device matching VID `0x19a5` / PID `0x0012`**.
  Fits the single-radio MVP.
- **D-04:** If **multiple** matching radios are found, connect to the first and **log a
  warning** (do not block). If **zero** are found, fail fast with a clear "radio not
  found" message (see D-08).
- **D-05:** VID/PID are defined as named constants in the USB module (not scattered
  literals), so they are easy to change if a different unit/firmware is encountered.

### Phase 1 Output Surface / Architecture
- **D-06:** Phase 1 produces a **standalone USB driver module** (connect, read serial,
  run handshake, open bulk endpoints) **plus a thin CLI harness** that exercises it and
  prints results. This keeps the protocol layer independently testable and runnable
  against real hardware without UI coupling.
- **D-07:** The **`textual` TUI is deferred to Phase 2**, when there is an actual file to
  upload and progress to show. Phase 1 has no TUI. (Confirms `textual` as the eventual
  framework per PROJECT.md, just not in this phase.)

### Serial Number Source (CORRECTED post-research — supersedes the F1 "string descriptor" premise)
- **D-09:** The radio has **no USB-level serial number** (`iSerialNumber=0`). The original
  REQUIREMENTS.md/PROJECT.md assumption ("read serial from string descriptor index 0x06") is
  **factually wrong** — index 6 is the "RNDIS Communication Class Interface" label. The serial
  must instead be obtained by completing the protocol handshake and reading XML from the radio.
- **D-10:** The "serial number" the tool reads/displays/logs is the **`<serial_num>` element**
  (e.g. `046932`, **leading zero preserved, treated as a string**) returned in the radio's
  response to the `<status>` query on EP 0x84. Also capture `<control_software_version>`.
  Phase 1 reads the serial via: handshake → `<auth>` query → `<status>` query → parse response.
- **D-11:** **Programming/control port is EP 0x04 (OUT) / EP 0x84 (IN)** (the "SPR Application
  Port"). EP 0x02/0x82 is the radio's **RNDIS network adapter** (real IP traffic) and is
  ignored. This corrects the earlier endpoint references (0x02/0x82) in PROJECT.md. Claim
  **interfaces 2 and 3** only.

### Error Handling
- **D-08:** **Fail fast with specific diagnostics.** Every USB operation has a bounded
  timeout; on failure, raise/report a precise message identifying *which* command code,
  *which* endpoint, and *where* (byte offset / step) it failed. No silent retries in
  Phase 1 — the goal during reverse-engineering bring-up is to surface protocol problems
  immediately, not mask them. Retry/backoff and disconnect recovery are deferred to
  later phases (NF2).

### Claude's Discretion
- **Timeout values** for control/handshake operations. PROJECT.md's 30–60s figure is for
  whole-file uploads (Phase 2); Phase 1 control commands return ~16 bytes, so a short
  per-operation timeout (order of 1–5s) is appropriate. Exact values are expected to need
  tuning against real hardware (already a tracked risk) — pick sensible defaults and make
  them adjustable.
- **Module/file naming and internal structure** of the USB driver and CLI harness.
- **How the handshake command sequence is represented** (e.g. data-driven table replayed
  from the PCAP vs. explicit calls) — researcher/planner to determine from the capture.
- **Logging/output format** of the CLI harness (it is a developer smoke-test, not the
  product UI).

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Protocol source of truth (reverse-engineering)
- `spr_prog_capture.json` — tshark JSON export of a full, real programming session
  (1732 packets). The **authoritative source** for the USB protocol. Confirmed contents:
  - Device: VID `0x19a5`, PID `0x0012`; `bDeviceClass` 0x00 (class defined per-interface);
    interface classes 0x02 (CDC Communications) and 0x0a (CDC Data).
  - Setup/handshake: vendor control transfers, `bmRequestType` 0x21 (host→device) and
    0xa1 (device→host); ~50+ command codes (0x02–0xec); typical 16-byte responses.
  - Endpoints observed: OUT 0x02 (660 transfers), OUT 0x04 (54); IN 0x80 (284),
    0x81 (164, 1-byte status ACKs), 0x82 (204, large blocks), 0x83 (18), 0x84 (74).
  - Transfer-type mix: control (550), bulk (992), interrupt (182).
  - Serial number: NOT in any USB descriptor (`iSerialNumber=0`). Read from the
    `<serial_num>046932</serial_num>` XML element in the EP 0x84 status response (frame 605),
    alongside `<control_software_version>` — see D-09/D-10.
- `.planning/PROJECT.md` §"Technical Context" / "Protocol Analysis (from PCAP)" — the
  human-readable summary of the four protocol phases (enumeration, setup/command,
  data transfer, readback). **Note the pyserial reference here is superseded by D-01.**

### Requirements
- `.planning/REQUIREMENTS.md` §F1 (Device Detection & Connection), §F3 (Upload — partial
  in this phase: command/handshake and endpoint setup, not file transfer).

### Sample artifact
- `Aktiv skabelon i HVS SPR HVS 4 DEL 01012021 SA.hcpa` — a real ~587 KB `.hcpa`
  programming file. Useful for sizing/sanity context; actual upload is Phase 2.

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- None yet — this is a greenfield Python project. No `.py` source exists; Phase 1
  establishes the USB module as the first real code.

### Established Patterns
- No code conventions established yet. Phase 1 sets the initial structure (USB driver
  module + CLI harness) that later phases will extend.

### Integration Points
- The USB driver module is the integration seam for Phase 2 (file upload calls into it
  to send bulk data on 0x02 and run the surrounding command sequence) and Phase 3
  (readback reads bulk IN 0x82). Design its public surface (connect, read_serial,
  handshake, endpoint access, close) with those consumers in mind.

</code_context>

<specifics>
## Specific Ideas

- Match the captured sequence faithfully against `spr_prog_capture.json` — the capture is
  the only specification available. See the "VERIFIED PROTOCOL FACTS" block at the top of
  `01-RESEARCH.md` for byte-confirmed framing, exact query XML, and endpoint roles.
- The SPR control protocol on EP 0x04/0x84 is framed XML (8-byte header on OUT frames;
  nested/offset framing on IN frames — scan for `<?xml`).
- Serial is read from the `<serial_num>` XML element (see D-09/D-10), NOT a USB descriptor.
- NOTE (corrected): the earlier "OUT control → 0x81 → 0xa1 → 0x80" pattern and the "50+
  vendor command codes" describe the **RNDIS** stack on EP 0x02/0x81/0x82, which is Windows
  network traffic — NOT the SPR programming protocol. Ignore it.

</specifics>

<deferred>
## Deferred Ideas

- Retry-with-backoff and disconnect/reconnect recovery → later phases (NF2).
- Multi-radio selection UI → only if a multi-radio bench need emerges (Milestone 2 / F-future).
- `textual` TUI connection screen → Phase 2.
- Chunked file upload, progress tracking → Phase 2.
- Readback and CRC/verification → Phase 3.

None of the above were scope creep — they map to existing later phases.

</deferred>

---

*Phase: 01-usb-protocol-implementation*
*Context gathered: 2026-05-29*
