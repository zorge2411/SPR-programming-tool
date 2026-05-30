# Phase 3: Status & Verification - Context

**Gathered:** 2026-05-30
**Status:** Ready for planning
**Note:** User opted "no preference" on gray-area selection during discuss-phase; Claude
selected recommended defaults grounded in prior-phase patterns (D-01 fail-fast, D-04
capture-is-spec, D-08 questionary+rich, D-09 extend SPRRadio). User to review/override
any decision below before planning starts.

<domain>
## Phase Boundary

After the Phase 2 EOF-ACK terminal acknowledgment (8-byte response on EP 0x84), confirm
the radio actually **accepted and stored** the firmware before declaring upload success.
Phase 3 delivers:

- **Post-upload `<status>` poll** on EP 0x04/0x84 — confirms radio still answers, serial
  number unchanged, control software version unchanged.
- **Consume + parse** whatever the radio sends on EP 0x84 after EOF-ACK (anchored in the
  new `spr_sus_capture.json` trace — see canonical_refs). Surface any error indicators
  (Failed XML, non-zero result code, short reads, timeouts) as verification failures.
- **Verification status reporting** — `rich` success/failure copy, distinct exit codes,
  named failure modes (status mismatch, post-EOF read timeout, anomalous response).
- **Tighter `upload` command contract** — verification is now part of "upload completed
  successfully"; bare `spr-tool upload`/`--upload <path>` does not return success until
  the radio has been verified.

**Out of scope (later phases):**
- **Byte-for-byte readback + CRC/checksum compare** — explicitly deferred (see D-05).
  No `.hcpa` format spec exists; no documented radio CRC field; a fragile byte-compare
  is worse than no compare. If wanted later, lands as `--deep-verify` (D-05 / deferred).
- **Upload-history logging, audit trail with verification result, disconnect recovery,
  TUI polish** → **Phase 4 / NF1 / NF2**.

**⚠ Roadmap corrections (carry forward, MANDATORY):**
- ROADMAP.md Phase 3 says **"Readback from endpoint 0x82"**. That endpoint is the radio's
  **RNDIS network adapter** (Windows-side IP traffic) and is **ignored** — see Phase 1
  D-11 and Phase 2 domain note. The real SPR app port (and therefore the only port
  Phase 3 reads from) is **EP 0x84 (IN)**, paired with **EP 0x04 (OUT)** for status
  queries. The new `spr_sus_capture.json` is 100% EP 0x04/0x84 traffic with zero RNDIS
  contamination — confirms the port assignment.
- ROADMAP.md Phase 3 implies "CRC or checksum verification" as a deliverable. **Deferred**
  per D-05 — see rationale above.

</domain>

<decisions>
## Implementation Decisions

### Verification Scope (D-01 — "Recommended", user may override)
- **D-01:** **Status-poll + post-EOF passive read + anomaly check.** Verification
  consists of two steps after Phase 2 EOF-ACK returns:
  1. **Active:** send the same `<status>` query frame Phase 1 uses (re-use
     `protocol.build_status_frame()`), read the response on EP 0x84, parse with
     `protocol.parse_status()`, confirm `serial_num` and (if present)
     `control_software_version` match what we read at `connect()` time.
  2. **Passive:** drain any additional frames the radio sends on EP 0x84 in a bounded
     window after EOF-ACK (the `spr_sus_capture.json` capture suggests there ARE more
     IN frames — researcher to characterize). Look for `Failed` / non-zero `code=`
     XML, short reads, or timeouts; treat any of those as verification failure.
- **Rationale:** Matches Phase 2 D-04 "capture is the only spec." The radio is reverse-
  engineered; we replay exactly what the capture shows the host does post-EOF, then
  validate the responses against the patterns Phase 1/2 established (Succeeded XML,
  `code="0"`, well-formed `<status>` document).
- **NOT a byte-level CRC compare.** No `.hcpa` format spec, no documented radio CRC
  field — fragile and high-risk for false negatives. Deferred to D-05.

### Trigger Model (D-02)
- **D-02:** **Verification runs automatically on every successful upload.** The bare
  `spr-tool upload` / `spr-tool --upload <path>` command does not exit 0 until verify
  passes. **Tightens Phase 2 D-05** ("success = all bytes sent AND EOF/accept ack
  received") — Phase 2 acknowledged this was provisional pending Phase 3.
- **D-03:** **Escape hatch flag: `--skip-verify`.** For experts knowingly bypassing
  verification (e.g. operating against an unfamiliar radio firmware version). Skipping
  produces a distinct exit code (`4` reserved) and a stderr warning so it's not silent.
- Matches PROJECT.md MVP step 5 ("Verify completion and capture radio serial number")
  as part of the default flow.

### Failure Semantics & Exit Codes (D-04)
- **D-04:** **Verification failure is loud and final, same severity as upload failure.**
  - Same "DO NOT POWER CYCLE the radio; reconnect and re-run" language as Phase 2 D-01.
    The radio state IS uncertain — half-verified is more dangerous than not-uploaded
    because the operator might think they're done.
  - **Distinct exit codes** for downstream tooling / Phase 4 logging:
    - `0` — upload + verify both succeeded
    - `1` — argument / file-validation error (Phase 2 D-02/D-03)
    - `2` — upload failed (Phase 2 D-01/D-06 territory)
    - `3` — upload succeeded, **verification failed** (Phase 3, this phase)
    - `4` — upload succeeded, verification skipped (`--skip-verify`)
  - **Named failure modes in error copy** (no generic "verify failed"):
    - `serial_mismatch` — status poll returned a different serial_num post-upload
    - `status_timeout` — radio didn't answer status query within timeout budget
    - `post_eof_timeout` — radio went silent before passive-read drain completed
    - `anomalous_response` — radio sent a Failed / non-zero-code XML on EP 0x84
    - `malformed_xml` — radio sent something we can't parse
  - These map cleanly to Phase 4 logging fields (failure_mode column).

### Byte-Level CRC / Readback Compare (D-05)
- **D-05:** **Deferred. Not delivered in Phase 3.** Future opt-in flag (working name
  `--deep-verify`) would read N bytes from EP 0x84 and compare against a hash of the
  uploaded `.hcpa`. Blocked on:
  1. Researcher characterizing whether the radio actually sends a meaningful byte-
     stream post-EOF (vs. just acks/status), and at what offsets/lengths.
  2. A `.hcpa` format reference, or evidence that the radio echoes input bytes back
     verbatim.
  3. A decision on reference source (hash on the fly vs. sidecar `.sha256` vs. radio-
     reported checksum) — see deferred section.

### Stack / Driver (carried forward — not re-decided)
- **D-06:** UI stack remains **`questionary` + `rich`** (Phase 2 D-08). Phase 3 verify
  status uses `rich` for the success line ("✓ Verified — firmware ... on radio 046932")
  and `ERROR:`-prefixed stderr for the failure modes above.
- **D-07:** Extend the existing **`SPRRadio` driver** (Phase 2 D-09) — add a `verify()`
  method on `SPRRadio` that reuses the already-open EP 0x04/0x84. Do **not** re-open
  the device or re-run the CDC handshake; `send_file()` leaves the connection in the
  state `verify()` needs.
- **D-08:** Constants live in `protocol.py` (Phase 1 D-05). Add `VERIFY_TIMEOUT_MS`
  and any new XML payload constants there, never as scattered literals.

### Claude's Discretion
- **Exact timeout budget** for the status poll and the passive-read drain — pick
  sensible defaults around what `spr_sus_capture.json` shows; expose via the existing
  `--timeout` flag (Phase 1 reuse).
- **Passive-read drain length / termination** — how many bytes / how long to keep
  reading before declaring "no more data expected." Anchor in the capture; tune on
  real hardware if needed (tracked risk).
- **Whether `verify()` is a separately-callable method or fully internal to a
  `send_file_and_verify()` wrapper** — internal API shape, planner's call.
- **Exact success-copy phrasing** — must use the `rich` style of Phase 2 UI-SPEC; use
  ✓ check mark, serial number with leading zero preserved.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Protocol source of truth (post-upload flow)
- `spr_sus_capture.json` — **NEW capture (2026-05-30, 564 packets, committed
  `151d7f7`).** Pure SPR-app traffic on EP 0x04/0x84 with **zero RNDIS contamination**
  (0 frames on 0x02/0x82). 86 OUT writes on 0x04, 166 IN reads on 0x84. **Authoritative
  for the Phase 3 post-EOF / status / verification sequence.** Researcher must mine
  this for: (a) the exact post-EOF IN frame sequence on 0x84, (b) any new msg_type
  codes that don't appear in the Phase 2 capture, (c) the status-poll byte sequence
  if the host re-issues `<status>` post-upload, (d) any failed-state responses if the
  capture happens to include one.
- `spr_prog_capture.json` — Phase 1/2's authoritative capture. Already mined for the
  upload sequence (frames 1077-1145). Relevant for Phase 3 only as a **comparison
  baseline** — anything the new capture shows that this one doesn't is novel Phase 3
  behavior.

### Phase 1 / 2 decisions that bind Phase 3
- `.planning/phases/01-usb-protocol-implementation/01-CONTEXT.md` — D-01 (pyusb),
  **D-09/D-10 (serial source = `<serial_num>` XML, NOT USB descriptor; leading zero
  preserved as string)**, **D-11 (EP 0x04/0x84 = SPR app port; 0x02/0x82 = RNDIS,
  ignored)**.
- `.planning/phases/02-file-upload-transfer/02-CONTEXT.md` — D-01 (fail-fast no
  retry), D-04 (match the capture faithfully), **D-05/D-06 (success = bytes sent +
  EOF/accept ack; missing ack is FAILURE, not warning — Phase 3 tightens this further
  via D-02 above)**, **D-07 (readback + CRC = Phase 3 — deferred here per D-05)**,
  D-08 (questionary+rich), D-09 (extend SPRRadio).
- `.planning/phases/02-file-upload-transfer/02-RESEARCH.md` — "VERIFIED PROTOCOL FACTS"
  block, frames 1131-1145 (EOF / Succeeded / EOF-ACK / 8-byte terminal ack).
  Phase 3 picks up exactly where this ends.

### UI contract (MANDATORY for planner)
- `.planning/phases/02-file-upload-transfer/02-UI-SPEC.md` — `rich` success/error
  copy style, `ERROR:` stderr prefix, NO_COLOR / non-TTY fallback, 80-col layout.
  Phase 3 success/failure copy MUST honor this verbatim. Planner SHOULD draft new
  copy lines for the named failure modes (D-04) and the `--skip-verify` warning.

### Requirements & roadmap
- `.planning/REQUIREMENTS.md` **§F4 (Status & Verification — primary)**, §NF1 (clear
  error messages), §NF2 (timeout handling — Phase 3 inherits the same fail-fast
  pattern as Phase 1/2; NF2's "graceful recovery" stays a Phase 4 item).
- `.planning/ROADMAP.md` Phase 3 — **with the EP 0x82→EP 0x84 correction and the
  "CRC compare deferred to D-05" correction noted in `<domain>`.**

### Code to extend
- `spr_tool/usb_driver.py` — `SPRRadio.send_file()` (Phase 2). Add `SPRRadio.verify()`
  here; do not re-open the device. The `_ep_write` / `_ep_read` / `_check_eof_response`
  helpers and the `_classify_ep84_frame` classifier are reusable.
- `spr_tool/protocol.py` — `build_status_frame()`, `parse_status()`,
  `extract_xml_documents()`, `is_succeeded_response()` are all directly reusable.
  Add any new constants (verify timeout, new XML payloads) and any new builders for
  Phase 3 frames here.
- `spr_tool/cli.py` — wire `verify()` into the `upload` / `--upload <path>` path.
  Add `--skip-verify` flag. Wire the new exit codes (3, 4). Extend the error-mapping
  pattern with the named failure modes from D-04.
- `tests/fixtures.py` — extend with byte-exact frames mined from `spr_sus_capture.json`
  (mirror the Phase 1/2 pattern).

### Sample artifact
- `Aktiv skabelon i HVS SPR HVS 4 DEL 01012021 SA.hcpa` — same ~587 KB known-good
  file. Phase 3 hardware UAT uses an upload of this file to drive the end-to-end
  verify path on radio 046932.

### STATE.md sync flag (for the next state write)
- STATE.md still lists Phase 2 status as "plan 5 paused at hardware checkpoint."
  Commit `99dc19b` actually resolved this — the 587 KB upload was verified live on
  radio 046932 on 2026-05-30. **Planner should update STATE.md** (or the next state
  write should) to reflect Phase 2 = complete before checking off Phase 3 plans.

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- **`SPRRadio._ep_write` / `_ep_read`** (`spr_tool/usb_driver.py`): exact helpers
  `verify()` needs — bounded timeout, RuntimeError on USBError, byte-count checks.
  Drop-in.
- **`SPRRadio._classify_ep84_frame`**: classifies inbound frames as `ack` /
  `compound_ack` / `segment_marker` / `broadcast`. Already handles GPS broadcasts on
  the broadcast channel (`00 02 0e 00`) — Phase 3 passive-read drain MUST skip these
  too, or the radio's 1 Hz NMEA broadcasts will be mistaken for verification data.
- **`protocol.build_status_frame()`** + **`protocol.parse_status()`**: direct reuse
  for the post-upload status poll — same XML, same parser, returns the same dict
  shape (`{serial_num, control_software_version}`) Phase 1 returns.
- **`protocol.extract_xml_documents()`**: handles multi-frame XML buffers, BOM,
  whitespace — exactly what the passive-read drain needs to parse a stream of XML
  responses.
- **`protocol.is_succeeded_response()`**: dual-check (`Succeeded` + `code="0"`)
  matches Phase 3's "anomalous response" detector — invert it to detect failure.
- **`cli.py` error-mapping pattern**: USBError errno → actionable message. Extend
  with the named failure modes (D-04).

### Established Patterns
- **8-byte LE OUT framing** + **`<HH msg_type, payload_len>` + 4-byte channel** — any
  new Phase 3 frames follow this.
- **Fail-fast `RuntimeError` with precise context** (which step, which EP, what was
  expected vs got) — Phase 3 verify failures follow the same shape.
- **Module loggers `spr_tool.*`**; CLI prints `ERROR:`-prefixed messages to stderr.
- **Constants in `protocol.py`** — never scattered literals.
- **Byte-exact test fixtures from the capture** (`tests/fixtures.py` pattern) —
  Phase 3 tests mine `spr_sus_capture.json` the same way Phase 2 mined the original.

### Integration Points
- Add `SPRRadio.verify(initial_info: dict) -> None` (or similar) — takes the
  `{serial_num, control_software_version}` dict from `connect()` so it can compare.
- Wire into the CLI upload path so the bare `upload` command runs `verify()`
  immediately after `send_file()` returns. Add `--skip-verify`. Add new exit codes.
- No new questionary prompts — verification is automatic and produces output, not
  interaction.

</code_context>

<specifics>
## Specific Ideas

- **The new capture is the spec, full stop.** Same discipline as Phase 2 D-04: if the
  capture shows the host doing X, do X — even if we don't know why. Don't invent an
  "optimized" path. Researcher mines `spr_sus_capture.json` frame-by-frame for the
  post-EOF-ACK sequence.
- **Serial-number comparison must preserve leading zeros as a string** (Phase 1 D-10).
  The `serial_num` returned by `parse_status()` is already a string; `verify()` does
  a string compare, not an int compare.
- **GPS/NMEA broadcasts on `00 02 0e 00`** WILL appear during the verify window — the
  radio's 1 Hz broadcast timer doesn't care that we're verifying. Skip them the same
  way `_read_chunk_ack` does (Phase 2 chunk-65-ack-mismatch fix).
- **"Verification skipped" is a real outcome** the user must see — silent skip is worse
  than no `--skip-verify` flag at all. Stderr warning + distinct exit code (4).
- **CLI success copy idea (planner / UI-SPEC sub-update):**
  `✓ Uploaded and verified — radio 046932 (firmware 1.2.3)`
  vs Phase 2's current copy which says "Uploaded — radio 046932" (no verify mention).
  The "and verified" clause is the user-facing signal that the contract changed.

</specifics>

<deferred>
## Deferred Ideas

- **Byte-for-byte readback + CRC/checksum compare** — explicitly deferred per D-05.
  Blocked on (a) researcher characterizing the post-EOF byte stream, (b) `.hcpa`
  format reference or evidence of byte echo, (c) reference-source decision.
  Future flag working name: `--deep-verify`. Most likely lands in **Milestone 2**
  if it lands at all.
- **Radio-side reset / re-init / power-cycle automation on verify failure** —
  considered, rejected for Phase 3. The DO-NOT-POWER-CYCLE-then-reconnect copy
  is intentional: operator-in-the-loop is safer than automation for a firmware-
  critical recovery. Could revisit in **Phase 6 (Operations & Monitoring)**.
- **Upload-history logging with verify result** — **Phase 4 / F5**. Phase 3 only
  produces the exit code + stderr; Phase 4 persists it.
- **Per-failure-mode telemetry / counters** — **Phase 6 or later**, if multi-radio
  ops needs it.
- **Sidecar `.sha256` / `.crc32` files alongside `.hcpa`** — deferred with D-05.
  Not decided which approach.
- **TUI progress for the verify step** — not needed; verify is sub-second per the
  capture, no need for a progress bar.

None of the above were lost — each maps to an existing later phase or a deliberate
rejection.

</deferred>

---

*Phase: 03-status-verification*
*Context gathered: 2026-05-30*
