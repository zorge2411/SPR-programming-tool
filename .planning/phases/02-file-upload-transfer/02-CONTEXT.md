# Phase 2: File Upload & Transfer - Context

**Gathered:** 2026-05-29
**Status:** Ready for planning

<domain>
## Phase Boundary

Send a user-selected `.hcpa` firmware file to the radio over the USB link established in
Phase 1. Phase 2 delivers:

- File selection — `questionary` browser (`spr-tool upload`) **and** a `--upload <path>`
  direct flag (both per the approved UI-SPEC).
- A radio-specific confirmation prompt before flashing (UI-SPEC).
- Chunked bulk transfer of the file on **EP 0x04 (OUT)**, preceded by the `<upload><file>`
  command frame the capture shows.
- Live progress (rich progress bar on a TTY; plain incremental text otherwise — UI-SPEC).
- Transfer-time timeout and fail-fast error handling.
- Completion when all bytes are sent **and** the radio's EOF/accept ack is received.

**Out of scope (later phases):** readback from EP 0x82/0x84, CRC/checksum verification, and
"radio accepted and verified the firmware" confirmation → **Phase 3**. Upload-history logging,
disconnect recovery, and any retry/backoff → **Phase 4 / NF2**.

**⚠ Roadmap correction (carry forward):** ROADMAP.md Phase 2 says "endpoint 0x02". That is
**wrong** — EP 0x02/0x82 is the radio's RNDIS network adapter (ignored). The programming
upload goes over **EP 0x04 (OUT) / 0x84 (IN)**, per Phase 1 D-11 and the capture. Use 0x04.

</domain>

<decisions>
## Implementation Decisions

### Mid-Transfer Failure & Retry Policy
- **D-01:** **Fail-fast, full re-run.** On any USB error or timeout during the transfer,
  abort immediately, report the byte offset / percentage reached, and require the user to
  reconnect and re-run the upload from the start. **No automatic chunk retry. No
  resume-from-offset.** Consistent with Phase 1 D-08 and the UI-SPEC error copy
  ("Radio firmware may be incomplete — do not power-cycle the radio; reconnect and re-run").
  Rationale: firmware-critical operation; the radio's state mid-flash is unknown, so silently
  re-sending or resuming risks corruption. Surface the failure plainly.

### Pre-Upload File Validation
- **D-02:** **Minimal validation + a size sanity bound.** Required checks before the
  confirmation prompt: path ends in `.hcpa`, file exists, is readable, and is non-empty
  (reuse the UI-SPEC "wrong extension" / "file not found" error copy).
- **D-03:** **Size sanity: reject extremes, warn on drift.** Hard-reject only clearly-broken
  sizes — 0-byte files and anything above a generous ceiling (Claude's discretion on the
  exact value; the one known-good `.hcpa` is ~587 KB). For files that merely *deviate* from
  that known-good size, print a warning but allow the confirmation prompt to proceed.
  Rationale: only one known-good sample exists, so a tight band would be fragile and could
  block legitimate future files. **No structural/header inspection** (no `.hcpa` format spec).

### Transfer Fidelity (Chunking & ACK Cadence)
- **D-04:** **Match the capture faithfully.** Replay the chunk size and the per-chunk
  ACK / flow-control cadence observed in `spr_prog_capture.json` (the single known-good
  session). Do **not** optimize chunk size for speed in this phase. Rationale: the radio is
  reverse-engineered; the captured session is the only specification, and deviating risks the
  radio rejecting the transfer.

### Phase 2 "Done" Boundary
- **D-05:** **Success = all bytes sent AND the radio's EOF/accept ack received.** The upload
  begins with the `<upload><file ...>` command frame (capture frame 611, msg_type 0x0016,
  channel `03 00 00 02`), streams the file as bulk chunks on EP 0x04, and finalizes with the
  radio's end-of-file acknowledgment (research-flagged `MSG_EOF_ACK = 0x0026`; researcher to
  confirm the exact post-chunk handshake from the capture).
- **D-06:** **A missing or timed-out EOF ack is a FAILURE**, not a warning. Do not report
  success on an unconfirmed ack — treat it like any other fail-fast condition (D-01).
- **D-07:** **Readback + CRC/checksum verification is explicitly Phase 3**, not here. Phase 2
  stops at "radio acknowledged it received the file."

### Stack / Driver (carried forward — not re-decided)
- **D-08:** UI stack is **`questionary` + `rich`** (NOT `textual`), per the approved
  02-UI-SPEC.md. This **supersedes STATE.md "Key Decisions" #2** — STATE.md should be updated
  to reflect the override on the next state write. Add `questionary` + `rich` to
  `requirements.txt` and `pyproject.toml`.
- **D-09:** Build on the existing **`SPRRadio` driver** (`spr_tool/usb_driver.py`) and pure
  **`protocol`** layer (`spr_tool/protocol.py`) — extend, don't replace. Add the upload path
  as a method on `SPRRadio` reusing the already-open EP 0x04 / 0x84.

### Claude's Discretion
- **Upload timeout budget** — per-chunk vs. whole-file, and exact values. REQUIREMENTS NF2
  cites 30–60 s/upload; reuse/extend the existing `--timeout` flag as appropriate. Tune on
  real hardware (tracked risk).
- **Exact size ceiling** for the D-03 hard-reject and the drift-warning threshold — pick
  sensible defaults around the ~587 KB sample; make them adjustable, not magic literals.
- **Progress measurement** = host-side bytes written to EP 0x04 (UI-SPEC "bytes sent");
  update cadence / bar rendering follow the UI-SPEC.
- **Internal method naming and structure** of the upload code path.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Protocol source of truth (reverse-engineering)
- `spr_prog_capture.json` — tshark JSON export of the full real programming session (1732
  packets). **Authoritative** for the upload sequence: the `<upload><file ...>` command frame,
  the bulk data-chunk stream on EP 0x04, chunk sizing/ACK cadence (D-04), and the EOF ack
  (D-05). Programming endpoints are **0x04 (OUT) / 0x84 (IN)** — 0x02/0x82 is RNDIS, ignore.
- `.planning/phases/01-usb-protocol-implementation/01-RESEARCH.md` — "VERIFIED PROTOCOL FACTS"
  block: EP roles, the 8-byte LE OUT framing, the upload frame flagged as Phase 2 scope
  (frame 611, msg_type 0x0016, channel `03 00 00 02`), and the `MSG_EOF_ACK = 0x0026` /
  data-chunk constants. The primary research artifact to mine for the upload protocol.

### Phase 1 decisions that bind Phase 2
- `.planning/phases/01-usb-protocol-implementation/01-CONTEXT.md` — D-01 (pyusb transport),
  D-08 (fail-fast diagnostics), **D-11 (EP 0x04/0x84 = SPR app port; 0x02 is RNDIS)**, and
  the "USB driver is the Phase 2 integration seam" note.

### UI contract (MANDATORY for planner)
- `.planning/phases/02-file-upload-transfer/02-UI-SPEC.md` — approved design contract:
  `questionary`+`rich` stack, both entry paths (`upload` browser + `--upload <path>`),
  confirmation copy (`Upload to radio {serial} will replace firmware. Continue? [y/N]`,
  default No), progress (TTY bar / non-TTY text), 80-col layout, full error/success copy,
  and NO_COLOR / non-TTY fallback behavior. Planner MUST honor this verbatim.

### Requirements & roadmap
- `.planning/REQUIREMENTS.md` §F2 (File Selection), §F3 (Upload — full this phase), §NF2
  (Reliability — note: retry/recovery deferred to Phase 4), §NF3 (Performance).
- `.planning/ROADMAP.md` Phase 2 — **with the 0x02→0x04 correction noted in `<domain>`.**

### Code to extend
- `spr_tool/usb_driver.py` — `SPRRadio` (connect/find_radio/setup_device/cdc_handshake/
  read_device_info/close). Add the upload method here.
- `spr_tool/protocol.py` — `pack_out_frame`, `build_*_frame`, `extract_xml_documents`,
  constants (`EP_SPR_OUT 0x04`, framing). Extend with the upload-frame builder + chunk codes.
- `spr_tool/cli.py` — argparse harness (`--info`/`--timeout`/`--debug`, USBError→message
  mapping). Add the `upload` path / `--upload <path>` here in the same flag style.

### Sample artifact
- `Aktiv skabelon i HVS SPR HVS 4 DEL 01012021 SA.hcpa` — real ~587 KB `.hcpa`. Use it to
  calibrate the D-03 size sanity bound and as the end-to-end transfer test file.

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- **`SPRRadio`** (`spr_tool/usb_driver.py`): already discovers the radio, claims interfaces
  2/3, runs the CDC handshake, and keeps `self.dev` (EP 0x04/0x84) open — exactly the state
  the upload needs. Add `send_file()` here; do not re-open the device.
- **`protocol.pack_out_frame()` / `build_auth_frame()` / `build_status_frame()`**: the
  8-byte LE header + 4-byte channel framing the upload command frame also uses.
- **`protocol.extract_xml_documents()` / `parse_status()`**: pattern for reading the radio's
  XML responses on EP 0x84 (reusable for parsing the EOF/accept ack if it's XML).
- **`cli.py` error-mapping pattern**: USBError errno → actionable message (Errno 13 udev,
  Errno 16 busy). Extend with the UI-SPEC upload error copy.

### Established Patterns
- **8-byte LE OUT framing** (`<HH msg_type, payload_len>` + 4-byte channel) for EP 0x04.
- **Fail-fast `RuntimeError` with precise context** (which EP, which step, byte counts) —
  matches D-01/D-06.
- **Module loggers** named `spr_tool.*`; CLI prints `ERROR:`-prefixed messages to stderr.
- **Constants live in `protocol.py`**, never scattered literals (Phase 1 D-05).

### Integration Points
- Add an upload method to `SPRRadio` using the retained EP 0x04/0x84.
- Add the `upload` subcommand / `--upload <path>` flag to `cli.py` (UI-SPEC flag style).
- Add `questionary` + `rich` to `requirements.txt` and `pyproject.toml` `dependencies`
  (D-08); the connect→confirm→upload flow needs the radio serial from `connect()` for the
  confirmation copy.

</code_context>

<specifics>
## Specific Ideas

- The upload starts with an `<upload><file ...>` XML command frame (capture frame 611,
  msg_type `0x0016`, channel `03 00 00 02`) **before** the raw bulk data chunks on EP 0x04.
  Researcher to extract the exact frame + the surrounding command sequence from the capture.
- Finalization uses an EOF/accept acknowledgment (research-flagged `MSG_EOF_ACK = 0x0026`);
  confirm the exact post-chunk handshake from `spr_prog_capture.json`.
- **The capture is the only spec — match it faithfully** (D-04). When in doubt, replicate the
  observed bytes/timing rather than inventing an "optimized" path.
- Serial number in all confirmation/progress/success copy preserves leading zeros
  (e.g. `046932`, string), per UI-SPEC and Phase 1 D-10.

</specifics>

<deferred>
## Deferred Ideas

- **Auto-retry of failed chunks / resume-from-offset** — considered and **explicitly rejected
  for Phase 2** (firmware safety, D-01). Transient-glitch retry/backoff remains a Phase 4 /
  NF2 item only if real hardware shows it's needed.
- **Structural / header `.hcpa` validation** — out of scope; no file-format spec exists (D-02).
- **Readback + CRC/checksum verification** ("radio accepted & verified") → **Phase 3** (D-07).
- **Inline readback during upload** — raised as an option, rejected as Phase 3 scope creep.
- **Upload-history logging, disconnect recovery, confirmation polish** → Phase 4 / NF1-NF2.

None of the above were lost — each maps to an existing later phase or a deliberate rejection.

</deferred>

---

*Phase: 02-file-upload-transfer*
*Context gathered: 2026-05-29*
