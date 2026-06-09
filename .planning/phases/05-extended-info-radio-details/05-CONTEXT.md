# Phase 5: Extended `--info` Radio Details - Context

**Gathered:** 2026-06-09
**Status:** Ready for planning

<domain>
## Phase Boundary

Extend the existing `spr-tool --info` output from 2 fields (serial_num, control_software_version)
to a comprehensive radio state summary. Phase 5 delivers:

- **Default behavior (--info with no flags):** Compact summary of key fields
  (serial number, control software version, frequency, battery voltage, GPS fix status)
- **Detailed mode (--info --detailed):** Full expanded output with all essential fields
  grouped by category (Firmware, Network, Battery, GPS, RF, Loaded Files, Audio)
- **Parsing:** Extract XML elements from the EP 0x84 status response (using existing
  mechanisms from Phase 1), with graceful handling of optional/missing fields
- **Display:** Respect NO_COLOR and non-TTY (plain text fallback, matching Phase 2 patterns)
- **Test fixtures:** Byte-exact from `spr_sus_capture.json` (mirror Phase 1/2 pattern)

**Out of scope (later phases):**
- Real-time monitoring or polling loop (future enhancement)
- Configuration/parameter setting via the tool (files are pre-created by users)
- Hardware-specific field documentation (assume radio firmware is the spec)

**⚠ Note:** Phase 5 depends on Phase 1 only (USB protocol + EP 0x04/0x84 status query).
No dependency on Phase 2 (upload) or Phase 3 (verification). Can be executed independently
after Phase 1 is complete.

</domain>

<decisions>
## Implementation Decisions

### Output Format & Presentation
- **D-01:** **Default compact output (2-3 key fields) + `--detailed` flag for full expansion.**
  - Default `spr-tool --info` prints: Serial number, Control software version, Frequency
  - `spr-tool --info --detailed` prints: Full grouped output by category (Firmware, Network,
    Battery, GPS, RF, Loaded Files, Audio)
  - Rationale: Preserves the existing quick-glance behavior while offering power users full
    visibility. Matches Phase 2 pattern of optional verbosity without breaking defaults.
  - Plain text sectioned format (not rich table) for simplicity and consistency with existing
    tool output. Sections separated by blank lines, fields indented.

### Handling of Optional/Missing Fields
- **D-02:** **Fields absent from radio response shown as "unavailable", not errors.**
  - Some fields only appear on certain radio configurations (GPS only if locked, battery
    only on battery-powered units). Parser must handle missing elements gracefully.
  - Implementation: `None` internally; display as "unavailable" in output. No exceptions raised.
  - Rationale: Firmware variations and model differences are expected; silent failures are
    worse than explicit "unavailable" indicators (matches NF1 clear messaging).

### Field Selection & Coverage
- **D-03:** **Curated essential fields only (not an exhaustive dump of all XML elements).**
  - Scope: Firmware (ipl_software_version), Network (net_name, frequency, bandwidth, radio_mode),
    Battery (battery_id, voltage, temperature), GPS (gps_fix, horizontal_accuracy),
    RF (signal_strength, tx_status, rx_status, power), Loaded Files (fill_file_details,
    key_file_details, role_file_details, system_config_file_details, cam_vector_file_details),
    Audio (headset, usbaudio, vol, alc, mic, sidetone)
  - Rationale: Focused readability; advanced users can debug using --debug logs if needed.
  - If future phases need all-fields dump, a `--all-fields` flag can be added.

### Code Architecture & Separation of Concerns
- **D-04:** **Parse in `protocol.py` (new function), present in `cli.py`.**
  - Add new `parse_extended_status(xml_text: str) -> dict` function in `protocol.py`
    that extracts all curated fields, returning `{field: value or None}`.
  - Extend `SPRRadio.read_device_info()` to return the expanded dict (or rename/wrap it).
  - CLI (`_run_info()`) uses the expanded dict to decide summary vs detailed output.
  - Rationale: Mirrors Phase 1 architecture (protocol independent, testable; CLI owns presentation).
    Maintains the clean separation that enabled Phase 2/3 to build on Phase 1.

### Stack & Driver (Carried Forward)
- **D-05:** UI stack remains **`questionary` + `rich`** (Phase 2 D-08). If `--detailed` uses
  rich formatting, keep non-TTY plain text (NO_COLOR respected). If plain text only,
  no rich dependency needed for Phase 5.
- **D-06:** Build on existing **`SPRRadio` driver** and **`protocol` module**. The
  `read_device_info()` method (used by Phase 1's `--info`) is the integration point;
  extend it to parse and return the expanded fields, or wrap it with a new method.

### Claude's Discretion
- **Exact field order/grouping** within the detailed output sections — pick sensible
  categories (Firmware together, Network together, etc.) that match user mental models.
- **Exact phrasing of field labels** in the output — make them human-readable and consistent.
- **Whether to rename `parse_status()` or create `parse_extended_status()` as a sibling** —
  planner's call; both approaches work (one updates existing, one adds new).

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Protocol Source of Truth
- `spr_sus_capture.json` — Authoritative capture of the EP 0x84 status response.
  **Researcher must mine this for:** all XML elements returned by the `<status>` query,
  their frequency (optional vs always-present), field names/structure, and representative
  values for test fixtures. This is the single source of truth for Phase 5 field extraction.
- `.planning/ROADMAP.md` §Phase 5 — Lists the intended field set (Firmware, Battery,
  Network, etc.) as user-facing categories. Planner should map capture-derived fields
  to these user categories.

### Phase 1 Decisions & Assets (Binding)
- `.planning/phases/01-usb-protocol-implementation/01-CONTEXT.md` — D-01 (pyusb
  transport), D-10 (serial_num as string with leading zeros preserved), **D-11 (EP 0x04/0x84
  = SPR app port)**. These constraints are non-negotiable.
- `.planning/phases/01-usb-protocol-implementation/01-RESEARCH.md` — "VERIFIED PROTOCOL
  FACTS" block: the exact `<status>` query frame, the parsing of EP 0x84 responses, and
  any field extraction patterns already proven in the capture.

### Phase 2 Patterns & Stack (Reuse)
- `.planning/phases/02-file-upload-transfer/02-CONTEXT.md` — D-08 (questionary + rich stack),
  D-04 ("match the capture faithfully"), D-09 (extend SPRRadio, don't replace).
  All directly apply to Phase 5 architecture.
- `.planning/phases/02-file-upload-transfer/02-UI-SPEC.md` — **NO_COLOR / non-TTY fallback
  behavior pattern.** Phase 5 must respect this (plain text when redirected or
  NO_COLOR=1, color only on interactive TTY).

### Requirements & Roadmap
- `.planning/REQUIREMENTS.md` §F1 (Device Detection & Connection — Phase 5 extends F1 output).
- `.planning/ROADMAP.md` Phase 5 deliverables — field list (Firmware, Battery, Network,
  GPS, RF, Loaded Files, Audio); acceptance criteria (shows IPL version, frequency,
  battery, GPS, loaded files in addition to serial + control version; readable on TTY
  and plain on non-TTY; missing fields show as "unavailable", not crashes).

### Code to Extend
- `spr_tool/protocol.py` — Add field extraction logic here (parse_extended_status function
  or extension to parse_status). Reuse `extract_xml_documents()`, ET.fromstring().
- `spr_tool/usb_driver.py` — `SPRRadio.read_device_info()` is the Phase 1 integration point;
  modify to return expanded dict or wrap with new method.
- `spr_tool/cli.py` — `_run_info()` function (Phase 1 lines 118-130). Extend to handle
  `--detailed` flag and format output accordingly.
- `tests/fixtures.py` — Add byte-exact frames and expected XML from `spr_sus_capture.json`.

### Sample Artifact
- `Aktiv skabelon i HVS SPR HVS 4 DEL 01012021 SA.hcpa` — same ~587 KB test file from
  Phase 1/2/3. Hardware UAT for Phase 5 uses a real radio upload to capture a fresh
  status response for detailed field extraction.

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- **`SPRRadio.read_device_info()`** (`spr_tool/usb_driver.py:149`): Already executes the
  auth/status handshake and returns a dict with serial/version. Phase 5 extends this
  to extract all curated fields (or wraps it).
- **`protocol.parse_status()`** (`spr_tool/protocol.py:162`): Parses `<serial_num>` and
  `<control_software_version>` from status XML. New code will follow this pattern for
  other fields (use ET.fromstring, walk the tree, extract element text, handle missing).
- **`protocol.extract_xml_documents()`** (`spr_tool/protocol.py:58`): Handles multi-frame
  XML buffers on EP 0x84. Directly reusable for parsing the extended status response.
- **`cli._run_info()`** (`spr_tool/cli.py:118`): Currently prints serial + version.
  Extend to accept `--detailed` flag and format output per D-01.

### Established Patterns
- **Named constants in `protocol.py`** (D-05): field names, timeouts, error modes all live
  in the protocol module, not scattered in cli.py. Phase 5 will follow this.
- **ET.fromstring() pattern for XML parsing:** Phase 1/3 code already uses ElementTree;
  Phase 5 extends the same approach.
- **Graceful error handling:** Phase 1/2/3 raise RuntimeError on protocol violations, but
  handle "missing optional data" by defaulting to empty/None (see battery fields that may
  not appear). Phase 5 inherits this pattern.
- **"No rich color outside TTY" pattern:** Phase 2 output respects NO_COLOR and non-TTY
  (plain text fallback). Phase 5 must match this (plain text sections unless explicitly
  asked for --detailed and the terminal supports it).

### Integration Points
- Phase 5 reads the same EP 0x04/0x84 that Phase 1 already uses; no new USB endpoints.
- The `read_device_info()` call from `cli._run_info()` is the integration point.
  Extend it to return expanded fields, then format in CLI per D-01.
- No new questionary prompts — Phase 5 is query-only (no user interaction beyond flags).

</code_context>

<specifics>
## Specific Ideas

- **The capture is the spec, full stop:** Same discipline as Phase 2 D-04. If `spr_sus_capture.json`
  shows an XML element, include it in the parser. If the radio doesn't always send it,
  handle as "unavailable" per D-02.
- **Field order & grouping:** When designing the detailed output, organize by logical
  category (all firmware version fields together, all battery fields together) so the user
  scans predictably. The ROADMAP categories (Firmware, Network, Battery, etc.) are good anchors.
- **Backwards compatibility:** The default `spr-tool --info` MUST remain compact (2-3 lines)
  to avoid breaking existing scripts/workflows. The `--detailed` flag is opt-in.
- **No radio reset/power-cycle needed:** Phase 5 is a read-only extension of Phase 1's
  existing query. No new state changes or side effects.

</specifics>

<deferred>
## Deferred Ideas

- **Real-time monitoring loop** (continuous polling) — future enhancement, likely Milestone 2.
- **Field-by-field filtering** (`--field frequency,voltage` style) — defer to Phase 6 if needed.
- **Structured output formats** (JSON, YAML, CSV) — future enhancement for automation/scripting.
- **Rich colored table output** (vs plain text sections) — defer; plain text is more portable
  and easier to test. Can add `--json` / `--rich` flags later.
- **Hardware-specific field documentation** — out of scope; radio firmware is the authority.
  Planner can add developer comments mapping spr_sus_capture fields to user-facing names.

None of the above were lost — each maps to a future phase or a deliberate deferral.

</deferred>

---

*Phase: 05-extended-info-radio-details*
*Context gathered: 2026-06-09*
