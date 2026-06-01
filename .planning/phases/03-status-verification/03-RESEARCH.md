# Phase 3: Status & Verification - Research

**Researched:** 2026-06-01
**Domain:** Post-upload USB protocol reverse-engineering; status-poll-as-verification; failure-mode classification
**Confidence:** HIGH for the protocol baseline (Phase 1/2 already byte-confirmed; existing helpers cover ~80% of the work); MEDIUM for post-EOF passive-read characterization (no live post-upload capture exists yet)

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

- **D-01 — Verification Scope:** **Status-poll + post-EOF passive read + anomaly check.** Verification consists of two steps after Phase 2 EOF-ACK returns:
  1. **Active:** send the same `<status>` query frame Phase 1 uses (re-use `protocol.build_status_frame()`), read the response on EP 0x84, parse with `protocol.parse_status()`, confirm `serial_num` and (if present) `control_software_version` match what was read at `connect()` time.
  2. **Passive:** drain any additional frames the radio sends on EP 0x84 in a bounded window after EOF-ACK. Look for `Failed` / non-zero `code=` XML, short reads, or timeouts; treat any of those as verification failure.
  **NOT a byte-level CRC compare.** No `.hcpa` format spec, no documented radio CRC field. Deferred to D-05.

- **D-02 — Trigger Model:** **Verification runs automatically on every successful upload.** The bare `spr-tool upload` / `spr-tool --upload <path>` command does not exit 0 until verify passes. Tightens Phase 2 D-05.

- **D-03 — Escape Hatch:** **`--skip-verify` flag** for experts knowingly bypassing verification. Skipping produces a distinct exit code (4) and a stderr warning so it's not silent.

- **D-04 — Failure Semantics & Exit Codes:** Verification failure is loud and final, same severity as upload failure. Same "DO NOT POWER CYCLE the radio; reconnect and re-run" copy as Phase 2 D-01.
  - `0` upload + verify both succeeded
  - `1` argument / file-validation error (Phase 2 D-02/D-03)
  - `2` upload failed (Phase 2 D-01/D-06 territory)
  - `3` upload succeeded, **verification failed**
  - `4` upload succeeded, verification skipped (`--skip-verify`)
  Named failure modes (no generic "verify failed"): `serial_mismatch`, `status_timeout`, `post_eof_timeout`, `anomalous_response`, `malformed_xml`.

- **D-05 — Byte-Level CRC / Readback Compare:** **Deferred. Not delivered in Phase 3.** Future opt-in working name `--deep-verify`.

- **D-06 — UI Stack:** UI stack remains `questionary` + `rich` (carried from Phase 2 D-08). Verify success uses `rich` `Console`; failures use `ERROR:`-prefixed stderr.

- **D-07 — Driver Extension:** Extend the existing `SPRRadio` driver. Add a `verify()` method that reuses the already-open EP 0x04/0x84. **Do NOT re-open the device or re-run the CDC handshake** — `send_file()` leaves the connection in the state `verify()` needs.

- **D-08 — Constants:** Constants live in `protocol.py`. Add `VERIFY_TIMEOUT_MS` (and any new XML payload constants) there, never as scattered literals.

**Carried-forward bindings from prior phases (MUST honor):**
- **Phase 1 D-09/D-10:** `serial_num` source is the `<serial_num>` XML element, NOT a USB descriptor. Leading zeros are preserved as a string ("046932"). String compare, NOT int compare.
- **Phase 1 D-11:** EP 0x04 (OUT) / EP 0x84 (IN) is the SPR app port. EP 0x02/0x82 is RNDIS, ignored. **ROADMAP's "endpoint 0x82" wording in the Phase 3 description is a documentation bug — Phase 3 reads from EP 0x84, period.**
- **Phase 2 D-04:** "The capture is the only spec." Replay what the host actually does in the capture; do not invent optimized paths.
- **Phase 2 D-09:** Build on the existing `SPRRadio`/`protocol` layers. Extend, do not replace.

### Claude's Discretion

- **Exact timeout budget** for status poll and passive-read drain — anchor on what `spr_sus_capture.json` shows; expose via the existing `--timeout` flag.
- **Passive-read drain length / termination criteria** — how many bytes / how long to keep reading before declaring "no more data expected."
- **Whether `verify()` is a separately-callable method or fully internal to a `send_file_and_verify()` wrapper** — internal API shape, planner's call.
- **Exact success-copy phrasing** — must follow Phase 2 UI-SPEC style; use ✓ check mark, serial number with leading zero preserved.

### Deferred Ideas (OUT OF SCOPE for Phase 3)

- **Byte-for-byte readback + CRC/checksum compare** (`--deep-verify`) — Milestone 2 candidate. Blocked on `.hcpa` format reference and characterization of any post-EOF byte stream.
- **Radio-side reset / re-init / power-cycle automation on verify failure** — Phase 6 candidate. Operator-in-the-loop preferred.
- **Upload-history logging with verify result** — Phase 4 / F5.
- **Per-failure-mode telemetry / counters** — Phase 6+.
- **Sidecar `.sha256` / `.crc32` files alongside `.hcpa`** — deferred with D-05.
- **TUI progress for the verify step** — not needed; verify is sub-second.

</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| F4 | Status & Verification — confirm upload succeeded; detect timeout / corruption / mismatch; show clear pass/fail to the user | Status-poll path: reuse `protocol.build_status_frame()` + `parse_status()` (already byte-confirmed in Phase 1 capture frames 153/155). Anomaly path: reuse `protocol.is_succeeded_response()` (invert to detect Failed). Named failure modes (D-04) map 1:1 to detection sites in `verify()`. ROADMAP's "endpoint 0x82" wording is a known documentation bug — corrected to EP 0x84 per CONTEXT.md domain note and Phase 1 D-11. ROADMAP's "CRC/checksum verification" deliverable is **deferred** per D-05 (no .hcpa format spec exists). |
</phase_requirements>

**Note on ROADMAP wording vs. F4 scope (carried from CONTEXT.md):**
- ROADMAP Phase 3 says "Readback from endpoint 0x82 (large data blocks)." → Two errors. (1) 0x82 is RNDIS, not the SPR app port (Phase 1 D-11 — confirmed: `spr_sus_capture.json` has 0 packets on 0x02/0x82 and 252 packets on 0x04/0x84). (2) The "large data blocks" readback model assumes the radio echoes uploaded bytes — no evidence for this in either capture; deferred per D-05.
- ROADMAP Phase 3 says "CRC or checksum verification." → Deferred per D-05. No `.hcpa` format spec, no documented radio CRC field.
- REQUIREMENTS.md §F4 says "Read acknowledgments from endpoint 0x81 (1-byte status)" and "Parse responses from endpoint 0x80 (16-byte data)." → Both wrong; same root cause as the "0x82" error. F4 is satisfied by the EP 0x04/0x84 status-poll + anomaly-check per D-01.

---

## Summary

Phase 3 is **smaller than the ROADMAP makes it look**, because most of the work is already done in Phases 1 and 2. The locked decisions (D-01 hybrid status-poll + passive-read, no CRC compare) reduce the deliverable to:

1. A new `SPRRadio.verify(initial_info: dict) -> None` method on the **already-open** device. It calls `build_status_frame()` + `parse_status()` (both already in `protocol.py`), compares the post-upload `serial_num` and (optionally) `control_software_version` to the dict returned by `connect()`, then drains any additional EP 0x84 frames in a bounded window and checks for Failed/non-zero-code XML.
2. New constants in `protocol.py` for the timeout budget and the named failure mode strings (per D-08, no scattered literals).
3. A `--skip-verify` flag and the new exit codes (3, 4) in `cli.py`. The bare `spr-tool upload` runs verify automatically (D-02 / D-03).
4. New `rich` success copy (`✓ Verified` style) and named-failure-mode error copy following Phase 2 UI-SPEC.
5. Byte-exact test fixtures from `spr_sus_capture.json` for the new EP 0x84 frames not already in Phase 2 fixtures (mostly the status response shapes and the GPS broadcast format).

**The single open characterization question** — "what does the radio actually send on EP 0x84 between EOF-ACK and the next status poll?" — is answerable from the new capture (`spr_sus_capture.json`) plus the existing one (`spr_prog_capture.json`) **without** new hardware time. See "VERIFIED PROTOCOL FACTS" below.

**Primary recommendation:** Implement `verify()` as a small composition of existing helpers. The riskiest part of the phase is **not** the protocol — it's the named-failure-mode error copy and exit-code wiring (D-04), which has more UI/UX surface area than implementation surface area. Wave-0 the test fixtures and the named-failure-mode unit-test scaffolding first, then add `verify()` itself as a thin wrapper.

---

## VERIFIED PROTOCOL FACTS — Phase 3 Inputs (AUTHORITATIVE)

> All bytes/frames are direct observations from `spr_prog_capture.json` (Phase 2's capture) and `spr_sus_capture.json` (the new sustainment capture, committed `151d7f7`). Frame numbers cited. Where these facts conflict with REQUIREMENTS.md or ROADMAP.md, THESE WIN.

### Fact 1 — Post-EOF terminal sequence (confirmed end of upload session)

From `spr_prog_capture.json` frames 1131–1145, byte-confirmed in Phase 2 RESEARCH and verified live on radio 046932 on 2026-05-30 (commit `99dc19b`):

```
f1131 OUT  8 B  msg=0x0027  chan=03000002       EOF (host)
f1136 IN  112 B msg=0x0000  chan=00020300       Succeeded XML (radio)
f1143 OUT  8 B  msg=0x0026  chan=02000002       EOF-ACK (host, channel 02 — Pitfall 1)
f1145 IN   8 B  all zeros except routing       Terminal 8-byte ack (radio)
[capture ends]
```

After f1145, **the Phase 2 capture stops** — the SPR control software disconnected. There is **no observed post-EOF-ACK "readback" or "verification handshake"** in the Phase 2 capture. This rules out the ROADMAP's "large data blocks" readback model from byte evidence, not just from policy.

**Implication for Phase 3:** `verify()` starts after f1145. It does NOT need to consume any pending EOF-related frames; `send_file()` already does that. The first thing `verify()` does is send a fresh `<status>` query.

### Fact 2 — Status query is the verification ping (byte-confirmed reusable)

From `spr_prog_capture.json` (Phase 1 frames 601/605) and `spr_sus_capture.json` frames 153/155:

**Host OUT (radio status query, 62 bytes total):**
```
21 00 36 00 11 00 00 02  3c 3f 78 6d 6c ...   msg=0x0021 paylen=54 chan=11000002
Payload XML: <?xml version="1.0" encoding="UTF-8"?><status><request type="radio" report="now"/></status>
```

**Radio IN (status response, 249 bytes total — `spr_sus_capture.json` frame 155):**
```
Outer: 00 00 00 00 00 02 11 00   (status OK, no embedded ack)
Inner: 01 00 e9 00 00 02 11 00   (msg=0x0001 paylen=233 chan=00021100)
XML payload (233 chars, verbatim):
  <?xml version="1.0" encoding="UTF-8"?>
  <status><request type="radio"/>
    <serial_num>046932</serial_num>
    <control_software_version>SPR_RELEASE_B_7_06_00</control_software_version>
    <ipl_software_version>04.05</ipl_software_version>
  </status>
```

`protocol.parse_status()` already extracts `serial_num` and `control_software_version` from this exact XML shape. **No new parser needed for the status path.** (`ipl_software_version` is currently dropped silently by `parse_status()` — that's a Phase 5 concern, not Phase 3.)

### Fact 3 — The post-upload "passive read" window is essentially silent

This is the question the focus_areas calls out. Honest answer from the available evidence:

**`spr_prog_capture.json`** ends at f1145 (the 8-byte terminal ack). The SPR control software closed the device immediately after — there is **no captured byte stream between f1145 and "next status poll"** for the upload session, because there was no next status poll.

**`spr_sus_capture.json`** is a separate capture session — it covers a fresh boot of the control software with a **config DOWNLOAD** (not upload) operation. Frames 349–463 show the radio pushing its config to the host as 0x0010 chunks on EP 0x84 (paylen=4088), with the host sending periodic 12-byte 0x0000 ACKs on EP 0x04. After f463 (host's final `<response><result code="0"/></response>`), there is a **1.45 s gap** before the next host action (f465 t=53.119, a `<status type="gps" report="now"/>` poll). The radio does **NOT** spontaneously send anything on EP 0x84 during this gap.

**Conclusion:** In both captures, after a complete request/response cycle the radio is **silent on EP 0x84 until the host pings it again**. The only unsolicited frames during the captured "idle" windows are:

1. **GPS/NMEA broadcasts** on the broadcast channel `00 02 0e 00` (msg_type=0x0031, ~60 B). Fires at roughly 1 Hz (e.g. `spr_sus_capture.json` f213 t=22.611s; f471 t=53.561s — see Pitfall 3 below).
2. **Subscription pushes** on channel `00 02 11 00` (msg_type=0x0023, 229–441 B). These ONLY arrive if the host previously sent `<status request type="X" report="on"/>` to subscribe. Phase 1 and Phase 2 code do NOT subscribe — they send `report="now"` (one-shot) only. So Phase 3 will not see these.

**Implication for the D-01 "passive read" step:** The bounded passive-read window will, in the normal case, return a `USBTimeoutError` after the budget expires with no new frames seen, *unless* a GPS broadcast happens to fire during the window. The window's purpose is **defensive** — to surface any unexpected Failed XML that a future radio firmware version might emit — not to confirm a known-good payload. The drain MUST skip GPS broadcasts the same way `_read_chunk_ack` does (channel `00 02 0e 00`). It MUST classify any non-broadcast XML on channel `00 02 03 00` or `00 02 11 00` and check it for Failed/non-zero-code per D-01.

### Fact 4 — `<status request type="info">` payload shape (for control_software_version comparison)

`spr_sus_capture.json` shows the host also sends `<status request type="info" report="on"/>` queries (frame 149). The radio's responses to these are subscription pushes (msg 0x0023) like frame 469:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<status>
  <request type="info"/>
  <signal_strength>0</signal_strength>
  <tx_status>false</tx_status>
  <rx_status group="breakin">false</rx_status>
  <vox_triggered>false</vox_triggered>
</status>
```

**Note:** This XML does NOT contain `<serial_num>` or `<control_software_version>`. Those live in the **`type="radio"`** response (Fact 2), not the `type="info"` response. **Phase 3 verify MUST use `<status request type="radio">`** — which is exactly what `protocol.build_status_frame()` already constructs. No change needed.

### Fact 5 — Failure-mode shapes the radio CAN emit

The Phase 2 capture and the SUS capture both show only **Succeeded** XML responses (`code="0"` + `string="Succeeded"`). Neither capture includes a `Failed` response — the SPR control software's test environment didn't produce one. So:

- **`anomalous_response`** detection logic must invert `protocol.is_succeeded_response()` rather than match a positive `Failed` pattern (we don't know the exact byte sequence of a Failed response, only that it would have `code!="0"` or no `Succeeded` substring).
- **`malformed_xml`** is detected by `protocol.parse_status()` raising `ValueError` (existing behavior).
- **`serial_mismatch`** is a string compare against the dict from `connect()` (Phase 1 D-10 — preserve leading zeros).
- **`status_timeout`** and **`post_eof_timeout`** come from `_ep_read()` raising `RuntimeError` with "stopped responding (timeout)" / underlying `USBTimeoutError` — same pattern as Phase 2.

### Fact 6 — Frame 463 shows a Succeeded variant Phase 3 should accept

In `spr_sus_capture.json` f463, the host sends `<response><result code="0" /></response>` (note: NO `string="Succeeded"` attribute). The current `is_succeeded_response()` checks `b"Succeeded" in raw AND b'code="0"' in raw` — it would REJECT this shorter Succeeded variant. The Phase 2 capture's radio responses always include `string="Succeeded"`, so this hasn't broken anything in practice, but **the planner should consider whether the passive-read anomaly check should accept `code="0"` alone as success** (vs. require both `Succeeded` and `code="0"`). My recommendation: keep `is_succeeded_response()` strict, but add a separate `is_failed_response()` that triggers on `code=` with a non-zero value rather than absence of `Succeeded` — that's the actually-correct semantic for "anomalous response."

---

## Standard Stack

### Core (Phase 3 adds nothing — all components carry over from Phases 1/2)

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| pyusb | 1.3.1 | EP 0x04/0x84 reads/writes — already in use | Already in stack; Phase 3 reuses `SPRRadio._ep_write` / `_ep_read` |
| libusb-package | latest stable | pyusb backend (Windows DLL discovery) | Already in stack |
| xml.etree.ElementTree (stdlib) | built-in | XML status parsing | Already used in `protocol.parse_status` |
| struct (stdlib) | built-in | LE uint16 framing | Already used in `protocol.pack_out_frame` |
| rich | 14.3.3 | `✓ Verified` success copy on `Console`; failure copy via stderr ERROR: pattern | Already in stack from Phase 2 D-08 |
| pytest | already installed | unit + integration testing | Already in stack from Phase 1 |
| pytest-mock or unittest.mock | stdlib | mock `dev.read`/`dev.write` for unit tests | Already used in `tests/test_usb_driver.py` |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Reuse `parse_status()` for the verify status response | Write a slimmer dedicated parser | Existing parser is byte-confirmed against the same XML shape — replacing it adds risk for zero benefit. Phase 5 will expand this parser; Phase 3 reuses it as-is. |
| Reuse `is_succeeded_response()` for the passive-read anomaly check | Add `is_failed_response()` and `is_anomalous_response()` siblings | RECOMMENDED. The semantics differ — "Succeeded" detection vs "Failed" detection are not symmetric (cf. Fact 6). Add the new helpers, don't overload the existing one. |
| `--skip-verify` as a top-level flag | `upload --skip-verify` as a subcommand flag | Decision per CONTEXT.md is `--skip-verify` (no scope on subcommand vs global — planner's call). Recommend scoping to the `upload` subcommand to mirror `--upload`'s scoping, but a top-level flag also works since `--info` doesn't run verify anyway. |
| New `verify()` method on `SPRRadio` | Internal helper inside `send_file_and_verify()` wrapper | CONTEXT.md leaves this to Claude's discretion. RECOMMEND a public `SPRRadio.verify(initial_info: dict) -> None` method — easier to test in isolation (mirrors `send_file()`), and the cleaner separation matches the natural CLI flow (`send_file()` then `verify()` in `_run_upload`). |

**Installation:**
- No new pip installs. All dependencies already declared from Phases 1/2.

**Version verification (2026-06-01):**
- pyusb 1.3.1 (current), libusb-package latest, rich 14.3.3 (current per Phase 2 verification, 2026-05-29). No change needed.

---

## Architecture Patterns

### Recommended Project Structure

No new modules. Phase 3 adds methods/constants to existing files:

```
spr_tool/
├── protocol.py      ← add: VERIFY_TIMEOUT_MS, is_failed_response() helper,
│                              named-failure-mode string constants
├── usb_driver.py    ← add: SPRRadio.verify(initial_info, timeout_ms) method
├── cli.py           ← add: --skip-verify flag, exit codes 3/4 wiring,
│                              named-failure-mode error copy mapping
└── upload_ui.py     ← (no changes — verify is sub-second, no progress UI)

tests/
├── fixtures.py      ← add: status-response fixtures mined from spr_sus_capture.json
│                              (f155 status w/ serial 046932, GPS broadcast f471)
├── test_protocol.py ← add: is_failed_response() unit tests
├── test_usb_driver.py ← add: SPRRadio.verify() unit tests (happy + each failure mode)
└── test_cli.py      ← add: --skip-verify flag, exit code 3/4 tests
```

### Pattern 1: `verify()` as a thin composition of existing helpers

```python
# Source: spr_prog_capture.json f1145 → spr_sus_capture.json f155 (byte-confirmed)
# Pattern: extend SPRRadio with verify(); reuse all existing primitives.

# Failure mode names (per D-04). Define as module constants in protocol.py per D-08.
VERIFY_FAILURE_SERIAL_MISMATCH    = "serial_mismatch"
VERIFY_FAILURE_STATUS_TIMEOUT     = "status_timeout"
VERIFY_FAILURE_POST_EOF_TIMEOUT   = "post_eof_timeout"
VERIFY_FAILURE_ANOMALOUS_RESPONSE = "anomalous_response"
VERIFY_FAILURE_MALFORMED_XML      = "malformed_xml"

# Timeout budget (per D-08 — never as a scattered literal).
# Anchored on spr_sus_capture.json: status round-trip is ~30 ms;
# the post-EOF 1.45 s gap (Phase 2 Pitfall 5) is already accounted for by
# eof_timeout in send_file(). Verify's own status round-trip is well under 1 s.
# Passive-drain window: 1000 ms is plenty given the 1.45 s observed silence.
VERIFY_TIMEOUT_MS         = 5000   # for the active status round-trip
VERIFY_DRAIN_WINDOW_MS    = 1000   # bounded passive read after status response

class VerificationError(RuntimeError):
    """Raised by SPRRadio.verify() with a named failure_mode attribute."""
    def __init__(self, failure_mode: str, detail: str):
        super().__init__(f"verify failed: {failure_mode} — {detail}")
        self.failure_mode = failure_mode

def verify(self, initial_info: dict) -> None:
    """Confirm the radio still answers and reports the same identity post-upload.

    Per D-01 (hybrid status-poll + passive-read), D-07 (reuse open EP 0x04/0x84),
    D-08 (constants in protocol.py).

    Args:
      initial_info: the dict returned by self.connect() before send_file().
                    Used to compare serial_num and control_software_version.
    Raises:
      VerificationError(failure_mode, detail) on any verification failure.
                       failure_mode is one of the VERIFY_FAILURE_* constants.
    """
    # Step 1 — Active: send <status type="radio"> and read the response.
    try:
        self._ep_write(protocol.build_status_frame(), "VERIFY status query",
                       protocol.VERIFY_TIMEOUT_MS)
    except RuntimeError as e:
        raise VerificationError(protocol.VERIFY_FAILURE_STATUS_TIMEOUT, str(e)) from e
    try:
        raw = self._ep_read("VERIFY status response", protocol.VERIFY_TIMEOUT_MS)
    except RuntimeError as e:
        raise VerificationError(protocol.VERIFY_FAILURE_STATUS_TIMEOUT, str(e)) from e

    # Step 2 — Parse and compare.
    docs = protocol.extract_xml_documents(raw)
    post_info = None
    for doc in docs:
        try:
            post_info = protocol.parse_status(doc)
            break
        except ValueError:
            continue
    if post_info is None:
        raise VerificationError(
            protocol.VERIFY_FAILURE_MALFORMED_XML,
            f"could not parse any status XML from {len(raw)} B response"
        )

    # D-01 + Phase 1 D-10: string compare, leading zero preserved.
    if post_info["serial_num"] != initial_info["serial_num"]:
        raise VerificationError(
            protocol.VERIFY_FAILURE_SERIAL_MISMATCH,
            f"pre={initial_info['serial_num']} post={post_info['serial_num']}"
        )
    # control_software_version is optional in initial_info; only compare if both present.
    pre_csv  = initial_info.get("control_software_version", "")
    post_csv = post_info.get("control_software_version", "")
    if pre_csv and post_csv and pre_csv != post_csv:
        raise VerificationError(
            protocol.VERIFY_FAILURE_SERIAL_MISMATCH,
            f"control_software_version pre={pre_csv} post={post_csv}"
        )

    # Step 3 — Passive: drain a bounded window for any anomalous Failed XML.
    self._drain_post_verify_window(protocol.VERIFY_DRAIN_WINDOW_MS)

def _drain_post_verify_window(self, window_ms: int) -> None:
    """Read EP 0x84 for up to window_ms, skipping GPS broadcasts.
    Any non-broadcast frame is inspected — Failed XML / non-zero code raises
    VerificationError(ANOMALOUS_RESPONSE). Timeout = clean drain, no anomaly."""
    deadline_ms = window_ms
    while deadline_ms > 0:
        slice_ms = min(deadline_ms, 200)
        try:
            raw = self._ep_read("VERIFY drain", slice_ms)
        except RuntimeError:
            return  # clean drain — radio went silent, that's the normal case
        kind = self._classify_ep84_frame(raw)
        if kind == "broadcast":
            # GPS/NMEA — ignore.
            deadline_ms -= slice_ms
            continue
        # Non-broadcast frame in the drain window — check it for Failed XML.
        if protocol.is_failed_response(raw):
            raise VerificationError(
                protocol.VERIFY_FAILURE_ANOMALOUS_RESPONSE,
                f"radio reported failure during drain: {raw[:200].hex()}"
            )
        # Unexpected but not Failed — log at DEBUG and continue draining.
        logger.debug("VERIFY drain: ignoring %d B frame kind=%s", len(raw), kind)
        deadline_ms -= slice_ms
```

### Pattern 2: New `is_failed_response()` in protocol.py

```python
# Source: inverse of is_succeeded_response (D-01 anomaly check semantics).
# Note Fact 6 — the radio can emit <result code="0" /> without a string attribute,
# so "absence of Succeeded" is NOT a reliable failure indicator. Instead, detect a
# code attribute with a non-zero value.
_CODE_PATTERN = re.compile(rb'code="(\d+)"')

def is_failed_response(raw: bytes) -> bool:
    """True iff the EP 0x84 response contains a <result code="X"/> with X != 0.
    Returns False if no code attribute is found (no opinion — not a failure indicator)."""
    for m in _CODE_PATTERN.finditer(raw):
        if m.group(1) != b"0":
            return True
    return False
```

### Pattern 3: CLI wiring (extend `_run_upload`)

```python
# Source: spr_tool/cli.py _run_upload — add verify() between Step 5 (upload) and Step 6 (success copy).
# Note exit codes per D-04.

# After successful send_file() and before the success print:
if not args.skip_verify:
    try:
        radio.verify(info)
    except VerificationError as ve:
        # Failure copy uses Phase 2 D-01 "DO NOT POWER CYCLE" language plus the named mode.
        mode = ve.failure_mode
        if mode == VERIFY_FAILURE_SERIAL_MISMATCH:
            print(
                f"ERROR: Verification failed ({mode}). The radio's serial number changed "
                "between upload start and verification — the radio may not be the one programmed. "
                "Do not power-cycle the radio; reconnect and re-run.",
                file=sys.stderr,
            )
        elif mode in (VERIFY_FAILURE_STATUS_TIMEOUT, VERIFY_FAILURE_POST_EOF_TIMEOUT):
            print(
                f"ERROR: Verification failed ({mode}). The radio did not respond to the "
                "post-upload status query. Radio firmware state is uncertain — do not power-cycle "
                "the radio; reconnect and re-run the upload.",
                file=sys.stderr,
            )
        elif mode == VERIFY_FAILURE_ANOMALOUS_RESPONSE:
            print(
                f"ERROR: Verification failed ({mode}). The radio reported a non-success status "
                "after the upload. Radio firmware state is uncertain — do not power-cycle the "
                "radio; reconnect and re-run the upload.",
                file=sys.stderr,
            )
        elif mode == VERIFY_FAILURE_MALFORMED_XML:
            print(
                f"ERROR: Verification failed ({mode}). The radio's post-upload status response "
                "could not be parsed. Radio firmware state is uncertain — do not power-cycle "
                "the radio; reconnect and re-run the upload.",
                file=sys.stderr,
            )
        else:
            print(f"ERROR: Verification failed ({mode}). {ve}", file=sys.stderr)
        return 3  # D-04 exit code
else:
    print(
        "WARNING: --skip-verify set; upload not verified against the radio.",
        file=sys.stderr,
    )
    # Print the success-but-skipped copy and return exit code 4 (D-04).
    print(
        f"Upload complete (unverified): {filename} ({total} bytes) → radio {serial}."
    )
    return 4

# Verified path:
print(f"✓ Uploaded and verified: {filename} ({total} bytes) → radio {serial}.")
return 0
```

### Anti-Patterns to Avoid

- **Re-running `find_radio()` / `cdc_handshake()` in `verify()`.** Per D-07, `verify()` reuses `self.dev` and the already-claimed interfaces. Re-opening the device would orphan the kernel-driver-detach state and cause errno 16 (busy) on Linux.
- **Comparing `serial_num` as an int.** Phase 1 D-10 — `serial_num` is a string with a preserved leading zero ("046932"). `int("046932") == int("46932")` is True in Python, which would silently MASK a real mismatch.
- **Treating a clean passive-drain timeout as a verification failure.** Per Fact 3, the radio is normally silent during the drain window. Timeout = success (or at least, "not an anomaly"). Only a *non-broadcast* frame with a non-zero `code=` is a failure.
- **Trying to characterize a "post-EOF readback byte stream" that doesn't exist.** Per Fact 1 and Fact 3, no readback exists in either capture. Don't synthesize one; let `--deep-verify` (D-05, deferred) handle that question if/when it lands.
- **Stripping `string="Succeeded"` from `is_succeeded_response()`.** That's a Phase 2 invariant (STATE.md Key Decision #7 — dual-check on `Succeeded` + `code="0"` for robustness). Leave the Phase 2 helper alone; add a NEW `is_failed_response()` for the verify path (Pattern 2 above).

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| EP 0x04 write with short-write detection | New `_write_with_check` helper | `SPRRadio._ep_write` (already in usb_driver.py) | Existing helper raises RuntimeError with step + EP context. Phase 3 inherits it for free. |
| EP 0x84 read with timeout-as-RuntimeError | New `_read_with_timeout` helper | `SPRRadio._ep_read` (already in usb_driver.py) | Existing helper converts USBTimeoutError → RuntimeError with consistent message. |
| Status query XML construction | Hand-build the `<status>` XML | `protocol.build_status_frame()` (already byte-confirmed) | Already returns the exact 62 B frame matching capture frame 1081/153. |
| Status response XML parsing | New parser | `protocol.parse_status()` (already byte-confirmed) | Already returns `{serial_num, control_software_version}` from the exact 249 B response shape (Fact 2). |
| XML extraction from raw EP 0x84 stream | New BOM/whitespace handling | `protocol.extract_xml_documents()` | Already handles UTF-8 BOM, whitespace, multi-frame concatenation. |
| GPS/NMEA broadcast skip during drain | New broadcast detector | `SPRRadio._classify_ep84_frame()` (returns `"broadcast"` for channel `00 02 0e 00`) | Already implements the exact filter Phase 3 needs — reuse it verbatim. |
| Failed response detection by inverting Succeeded | "not is_succeeded_response()" check | New `protocol.is_failed_response()` per Pattern 2 | Per Fact 6, absence of `Succeeded` is NOT a reliable failure indicator (radio sometimes emits `<result code="0" />` with no string). Detect a code attribute with non-zero value instead. |
| `--skip-verify` flag implementation | Custom argparse subaction | Standard `argparse` `store_true` action on the `upload` subparser | Same pattern as `--info`, `--debug`, `--timeout`. |

**Key insight:** Phase 3 is mostly composition, not construction. The single new primitive worth writing is `is_failed_response()` (Pattern 2). Everything else is wiring.

---

## Runtime State Inventory

Phase 3 is **not** a rename/refactor/migration phase. It adds a new code path (verify) and new CLI flags (`--skip-verify`, exit codes 3/4).

| Category | Items Found | Action Required |
|----------|-------------|------------------|
| Stored data | None — verify produces no persistent state in Phase 3 (Phase 4/F5 will log it). | None |
| Live service config | None — no external services. | None |
| OS-registered state | None. | None |
| Secrets/env vars | None — no auth keys; `NO_COLOR` env-var honored by existing `make_console()`. | None |
| Build artifacts | None — pure Python additions. | None |

**Nothing found in any category** — verified by reading existing Phase 1/2 code paths and `.planning/STATE.md`. No migration tasks needed.

---

## Common Pitfalls

### Pitfall 1: Reading EP 0x82 instead of EP 0x84
**What goes wrong:** Following ROADMAP.md's "Readback from endpoint 0x82" literally and trying to open EP 0x82 in `verify()`. EP 0x82 is the RNDIS network adapter — pyusb will either fail to find the endpoint or read garbage Ethernet/IP frames.
**Why it happens:** ROADMAP.md and REQUIREMENTS.md §F4 were written before the Phase 1 reverse-engineering distinguished SPR app traffic from RNDIS traffic.
**How to avoid:** Use `protocol.EP_SPR_IN` (0x84) and `protocol.EP_SPR_OUT` (0x04). Confirmed by 252 packets on 0x04/0x84 and 0 packets on 0x02/0x82 in `spr_sus_capture.json`. **All Phase 3 reads go through `self._ep_read()` which already targets EP 0x84.**
**Warning signs:** `usb.core.USBError: [Errno 19] No such device` (endpoint not in claimed interface), or reading frames that don't start with `<?xml` or an SPR 8-byte header.

### Pitfall 2: `int()` comparison of `serial_num` masks leading-zero mismatch
**What goes wrong:** Writing `if int(post_info["serial_num"]) != int(initial_info["serial_num"])`. Both `"046932"` and `"46932"` parse to int 46932 — a mismatch where the leading zero changes is silently accepted.
**Why it happens:** Python coerces leading-zero strings the same as their integer counterparts.
**How to avoid:** `if post_info["serial_num"] != initial_info["serial_num"]` — string compare per Phase 1 D-10. `parse_status()` already returns `str(...)`.
**Warning signs:** Unit test `test_verify_serial_mismatch_with_leading_zero` (must exist, must FAIL on `int()` compare and PASS on `str()` compare).

### Pitfall 3: GPS/NMEA broadcasts during the passive-read drain
**What goes wrong:** The radio's 1 Hz GPS broadcast timer fires on EP 0x84 during the verify drain window. If the drain treats every received frame as a verification candidate, `is_failed_response()` returns False (broadcasts have no `code=` attribute) but the drain code may still flag the unexpected frame as anomalous and raise.
**Why it happens:** Confirmed in `spr_sus_capture.json` — GPS broadcast at f213 (t=22.6s), f471 (t=53.5s). The broadcast cadence is roughly 1 Hz. A 1000 ms drain window will see 0–1 broadcasts on average.
**How to avoid:** Use `SPRRadio._classify_ep84_frame(raw)` and skip frames classified as `"broadcast"`. Same pattern as `_read_chunk_ack` (Phase 2 chunk-65 fix). The broadcast channel `b"\x00\x02\x0e\x00"` is already defined as `protocol.BROADCAST_CHANNEL`.
**Warning signs:** Verification randomly fails ~1 in N runs depending on GPS broadcast timing; or `verify()` raises `anomalous_response` with a hex payload starting `31 00 ...` (msg_type=0x0031 = NMEA broadcast).

### Pitfall 4: Sub-second drain window will time out via the libusb backend timeout, not the drain budget
**What goes wrong:** Passing `timeout=200` to `pyusb`'s `dev.read()` and expecting it to return promptly with no data. On some libusb backends, the timeout is the *maximum* wait — the read may return immediately with a 0-byte / "no data" result, or it may block. The semantics depend on the underlying URB / bulk transfer state.
**Why it happens:** USB bulk reads are not poll-style on Windows USBPcap-bound devices.
**How to avoid:** Reuse `SPRRadio._ep_read()` which already wraps `usb.core.USBTimeoutError` → `RuntimeError`. Treat the RuntimeError as "drain complete." If the drain is consistently slower than expected on real hardware, tune `VERIFY_DRAIN_WINDOW_MS` down to 500 ms or reduce the loop slice from 200 ms to 100 ms.
**Warning signs:** Verify wall-clock time consistently > 2 s for an otherwise-clean upload. Capture-anchored expectation: status RTT ~30 ms + drain ~1000 ms = ~1 s total in the normal case.

### Pitfall 5: `verify()` called without an open `self.dev`
**What goes wrong:** `verify()` is invoked standalone (e.g. by an experimental CLI command or test) without first running `connect()` + `send_file()`. `self.dev` is None and `self._ep_write` raises AttributeError.
**Why it happens:** D-07 requires verify to reuse the already-open EP — but doesn't enforce the precondition.
**How to avoid:** First line of `verify()`: `if self.dev is None: raise RuntimeError("verify called before connect(): no open device")`. Same pattern as `send_file()` already has.

### Pitfall 6: Exit-code 3 vs 4 confusion in scripts
**What goes wrong:** Downstream automation (Phase 4 logging, CI scripts) treats `exit 4` (`--skip-verify`) the same as `exit 3` (verification failed). The whole point of distinct exit codes (D-04) is lost.
**Why it happens:** Easy to write `if exit_code != 0: error` without distinguishing the modes.
**How to avoid:** Document the exit codes in the `--help` text on the upload subcommand. Add a unit test asserting that bare `upload --upload <file>` with verification disabled via `--skip-verify` returns exactly 4, not 3 and not 0. Add another asserting that verify failure returns exactly 3.

### Pitfall 7: `control_software_version` absent from `initial_info` triggers false mismatch
**What goes wrong:** If the radio's first `<status>` response omits `<control_software_version>` (currently `parse_status()` returns `""` in that case — see protocol.py:181), and the post-upload response includes it, a naive string compare flags a mismatch.
**Why it happens:** `parse_status()` defaults `version_text` to `""` if the element is missing.
**How to avoid:** Pattern 1 above handles this: compare `control_software_version` only if BOTH sides are non-empty. Document this nuance in the verify() docstring.

---

## Code Examples

Verified patterns from existing codebase + the new helpers Phase 3 needs.

### Example 1 — Existing helper that Phase 3 reuses: `_ep_read` with timeout-as-RuntimeError
```python
# Source: spr_tool/usb_driver.py lines 262-269 (Phase 2 — already in production)
def _ep_read(self, step: str, timeout: int) -> bytes:
    """Read from EP 0x84, wrapping USB exceptions as RuntimeError."""
    try:
        return bytes(self.dev.read(protocol.EP_SPR_IN, 65536, timeout=timeout))
    except usb.core.USBTimeoutError as e:
        raise RuntimeError(f"{step}: radio stopped responding (timeout) on EP 0x84") from e
    except usb.core.USBError as e:
        raise RuntimeError(f"{step}: USB error on EP 0x84: {e}") from e
```

### Example 2 — Existing helper that Phase 3 reuses: GPS broadcast detection
```python
# Source: spr_tool/usb_driver.py lines 298-371 (Phase 2 chunk-65 fix)
# Phase 3 verify drain uses _classify_ep84_frame(raw) and skips kind == "broadcast".
# The relevant rule: any frame on channel BROADCAST_CHANNEL (00 02 0e 00) → "broadcast".
def _classify_ep84_frame(self, raw: bytes) -> str:
    # ... (full implementation already exists)
    if channel == protocol.BROADCAST_CHANNEL:
        return "broadcast"
    # ...
```

### Example 3 — New helper Phase 3 adds: `is_failed_response`
```python
# Source: protocol.py — NEW. Pattern is the symmetric counterpart of
# is_succeeded_response (Phase 2). See Pattern 2 above for full code.
import re
_CODE_PATTERN = re.compile(rb'code="(\d+)"')

def is_failed_response(raw: bytes) -> bool:
    """True iff the EP 0x84 response contains a <result code="X"/> with X != 0."""
    for m in _CODE_PATTERN.finditer(raw):
        if m.group(1) != b"0":
            return True
    return False
```

### Example 4 — Test pattern: byte-exact status response fixture
```python
# Source: spr_sus_capture.json frame 155 (byte-confirmed; payload verbatim)
# Add to tests/fixtures.py mirroring the existing FRAME_xxx pattern.
FRAME_SUS_155_STATUS_RADIO = bytes.fromhex(
    "00000000000211002300e90000021100"  # outer + inner header
    "3c3f786d6c2076657273696f6e3d22312e302220656e636f64696e673d22"
    "5554462d38223f3e3c7374617475733e3c7265717565737420747970653d"
    "22726164696f222f3e3c73657269616c5f6e756d3e3034363933323c2f73"
    "657269616c5f6e756d3e3c636f6e74726f6c5f736f6674776172655f7665"
    "7273696f6e3e5350525f52454c454153455f425f375f30365f30303c2f63"
    "6f6e74726f6c5f736f6674776172655f76657273696f6e3e3c69706c5f73"
    "6f6674776172655f76657273696f6e3e30342e30353c2f69706c5f736f66"
    "74776172655f76657273696f6e3e3c2f7374617475733e"
)
# Sanity: total length 249 bytes (matches capture data_len)
assert len(FRAME_SUS_155_STATUS_RADIO) == 249

# Synthesized failure variant: same shape but with code="2" (anomaly trigger).
FRAME_SYNTH_FAILED_STATUS = bytes.fromhex(
    "00000000000211002300620000021100"
    + b'<?xml version="1.0" encoding="UTF-8"?><response><result code="2" string="Failed"/></response>'.hex()
)
```

### Example 5 — Test pattern: mock-driven verify happy-path test
```python
# Source: extends tests/test_usb_driver.py — mirrors test_send_file_happy_path
def test_verify_happy_path(mock_radio):
    from spr_tool import protocol
    from spr_tool.usb_driver import SPRRadio
    radio = SPRRadio(timeout_ms=3000)
    radio.dev = mock_radio
    # Seed the read queue: status response on first read, then USBTimeoutError on drain
    mock_radio._read_queue[:] = [FRAME_SUS_155_STATUS_RADIO, None]  # None → timeout
    initial = {"serial_num": "046932", "control_software_version": "SPR_RELEASE_B_7_06_00"}
    radio.verify(initial)  # must NOT raise

def test_verify_serial_mismatch_with_leading_zero(mock_radio):
    # If radio post-upload returns "46932" (no leading zero), MUST be detected.
    # The fixture's serial is "046932" — synthesize a mismatched response.
    ...
```

---

## State of the Art

| Old Approach (REQUIREMENTS / ROADMAP) | Current Approach (Phase 3 D-01) | When Changed | Impact |
|---------------------------------------|---------------------------------|--------------|--------|
| "Read acknowledgments from endpoint 0x81 (1-byte status)" (REQUIREMENTS §F4) | Status response on EP 0x84 is a 245-249 B XML document | Phase 1 reverse-engineering (2026-05-29) | REQUIREMENTS §F4 is documentation-outdated; CONTEXT.md is the source of truth |
| "Parse responses from endpoint 0x80 (16-byte data)" (REQUIREMENTS §F4) | EP 0x80 is RNDIS control; SPR app data is on EP 0x84 | Phase 1 D-11 | Same — REQUIREMENTS wording is wrong; use EP 0x84 |
| "Readback from endpoint 0x82 (large data blocks)" (ROADMAP Phase 3) | No "large data blocks readback" exists in either capture; Phase 3 does NOT read back uploaded bytes (deferred to `--deep-verify`, D-05) | CONTEXT.md domain note (2026-05-30) | ROADMAP Phase 3 wording carries forward as known-wrong; CONTEXT.md governs |
| "CRC or checksum verification" (ROADMAP Phase 3) | Status-poll + passive-read anomaly check (D-01); CRC compare deferred (D-05) | CONTEXT.md D-01 / D-05 (2026-05-30) | No CRC in Phase 3; revisit in Milestone 2 |
| Phase 2's "success = bytes sent + EOF ack" (Phase 2 D-05) | Phase 3 D-02 tightens: "success = upload + verify"; bare `upload` does not exit 0 until verify passes | CONTEXT.md D-02 (2026-05-30) | The upload contract is now strictly tighter; documented in success copy ("✓ Uploaded and verified") |

**Deprecated/outdated from earlier docs:**
- REQUIREMENTS.md §F4 "endpoint 0x81 / 0x80 / 0x82" wording — superseded by Phase 1 D-11 + Phase 3 CONTEXT.md domain note. Don't read these endpoints; they're either RNDIS or not present on the SPR app interface.
- ROADMAP.md Phase 3 "CRC or checksum verification" deliverable — deferred per D-05. Planner should NOT create a CRC task.

---

## Open Questions

The CONTEXT.md describes Phase 3 as having three risks called out in ROADMAP. Here is the concrete unknown-vs-known split:

1. **"Readback data format unknown → may need reverse-engineering" (ROADMAP risk)**
   - **What we know:** The Phase 2 capture ends at the 8-byte terminal ack (f1145) with no further EP 0x84 data. The SUS capture's post-DOWNLOAD silence (f463 → f465, 1.45 s gap with nothing on EP 0x84) demonstrates the same idle pattern. No "large data block readback" exists in any captured byte stream. Per D-05, Phase 3 does NOT attempt one.
   - **What's unclear:** Whether the radio's behavior changes on the EP 0x84 channel **after** a real upload (i.e. could the radio spontaneously emit a Failed XML or a verification token that didn't appear in the SUS capture because the SUS capture didn't include an upload?). Best estimate from Fact 3: no. The radio is request/response — it answers what the host asks.
   - **Recommendation:** Implement `verify()` per Pattern 1 (active status poll + bounded passive drain). The passive drain is the answer to this unknown — if the radio DOES emit something, the drain will see it and `is_failed_response()` will classify it. If the radio emits nothing, the drain times out (the normal case). No further investigation needed pre-implementation.

2. **"Verification algorithm → depends on file format" (ROADMAP risk)**
   - **What we know:** No `.hcpa` file format spec exists. The file is a .NET BinaryFormatter object (Phase 2 RESEARCH §"Multi-Segment Protocol"). The radio does not expose a CRC field for uploaded firmware in either capture.
   - **What's unclear:** Whether a future opt-in `--deep-verify` would be feasible without the spec. Two paths exist: (a) host-side hash of `.hcpa` content + hope-the-radio-returns-the-same on a future protocol, or (b) sidecar `.sha256` files. CONTEXT.md D-05 explicitly defers this question.
   - **Recommendation:** Out of scope for Phase 3 by D-05. Planner should not create a CRC task.

3. **"Timeout tuning → hardware-dependent" (ROADMAP risk)**
   - **What we know:** Status round-trip is ~30 ms in both captures. The 1.45 s post-EOF gap (Phase 2 Pitfall 5) is consumed by `send_file()` before `verify()` is called. GPS broadcasts arrive at ~1 Hz cadence.
   - **What's unclear:** Whether a different firmware version on a different SPR 7800S unit (not radio 046932) might take longer for the post-upload status response. We have a sample size of one radio.
   - **Recommendation:** Default `VERIFY_TIMEOUT_MS = 5000` (~165x observed). Default `VERIFY_DRAIN_WINDOW_MS = 1000` (~33x observed status RTT; covers up to 1 GPS broadcast). Expose via the existing `--timeout` flag for field tuning. Tracked risk for hardware UAT.

4. **Is there a `string="Succeeded"` vs `<result code="0" />` distinction the verify path needs to handle?** (Fact 6)
   - **What we know:** `spr_sus_capture.json` f463 shows the host sending `<response><result code="0" /></response>` (no string attribute) while the radio's responses always include `string="Succeeded"`. The Phase 2 helper `is_succeeded_response()` requires both.
   - **What's unclear:** Whether a future radio firmware could respond with only `code="0"` (no string).
   - **Recommendation:** Resolved by adding `is_failed_response()` (Pattern 2) that detects non-zero `code` rather than absence of "Succeeded." Phase 2's `is_succeeded_response()` stays untouched.

---

## Environment Availability

Phase 3 adds no new external dependencies — all libraries are carried over from Phases 1/2.

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python 3 | All code | Yes | 3.14.0 | — |
| pyusb | EP 0x04/0x84 transport | Yes | 1.3.1 | — |
| libusb-package | pyusb Windows backend | Yes | latest | — |
| rich | Success-line styling | Yes | 14.3.3 | NO_COLOR / non-TTY fallback already in upload_ui.make_console() |
| questionary | (NOT used in verify path) | Yes (carried) | 2.1.1 | — |
| pytest | Unit/integration tests | Yes | already configured | — |
| Physical SPR 7800S (serial 046932) | Hardware UAT | User-controlled | — | All offline tests mock `dev.read`/`dev.write` from `mock_radio` fixture |
| `Aktiv skabelon i HVS SPR HVS 4 DEL 01012021 SA.hcpa` (~587 KB) | UAT — drives the end-to-end upload+verify path | User-controlled | — | Smaller test `.hcpa` could substitute for a developer-side smoke test |

**Missing dependencies with no fallback:**
- Physical SPR 7800S — required for end-to-end verify UAT. Standalone offline test suite covers all named failure modes via mocks.

**Missing dependencies with fallback:**
- None. The whole stack is in place from Phase 2.

---

## Validation Architecture

`workflow.nyquist_validation` is absent from `.planning/config.json` → treat as enabled.

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest (installed since Phase 1) |
| Config file | `pyproject.toml [tool.pytest.ini_options]` (already configured) |
| Quick run command | `pytest tests/ -x -q` |
| Full suite command | `pytest tests/ -v` |
| Current count | 54 tests (Phase 2 verified state); Phase 3 will add ~8-12 |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| F4-a | `is_failed_response()` returns True for `code="2"`, False for `code="0"`, False for no code attribute | unit | `pytest tests/test_protocol.py::test_is_failed_response -x` | Wave 0 |
| F4-b | `is_failed_response()` returns False for the bare `<result code="0" />` variant (Fact 6) | unit | `pytest tests/test_protocol.py::test_is_failed_response_bare_code_zero -x` | Wave 0 |
| F4-c | `VERIFY_FAILURE_*` constants defined in `protocol.py` | unit | `pytest tests/test_protocol.py::test_verify_failure_constants -x` | Wave 0 |
| F4-d | `VERIFY_TIMEOUT_MS` and `VERIFY_DRAIN_WINDOW_MS` defined; no scattered literals in `verify()` | unit / inspection | `pytest tests/test_protocol.py::test_verify_timeouts_in_protocol_module -x` | Wave 0 |
| F4-e | `SPRRadio.verify(initial_info)` happy path: status response with matching serial → no raise | unit (mock dev.read seeded with `FRAME_SUS_155_STATUS_RADIO`) | `pytest tests/test_usb_driver.py::test_verify_happy_path -x` | Wave 0 |
| F4-f | `verify()` raises `VerificationError(serial_mismatch)` when post `serial_num` differs (string compare) | unit (synthesize response with `<serial_num>146932</serial_num>`) | `pytest tests/test_usb_driver.py::test_verify_serial_mismatch -x` | Wave 0 |
| F4-g | `verify()` raises `VerificationError(serial_mismatch)` when "046932" vs "46932" differ (leading-zero guard, Pitfall 2) | unit | `pytest tests/test_usb_driver.py::test_verify_leading_zero_mismatch -x` | Wave 0 |
| F4-h | `verify()` raises `VerificationError(status_timeout)` when status read times out | unit (mock USBTimeoutError) | `pytest tests/test_usb_driver.py::test_verify_status_timeout -x` | Wave 0 |
| F4-i | `verify()` raises `VerificationError(malformed_xml)` when status response is not parseable XML | unit (mock random bytes) | `pytest tests/test_usb_driver.py::test_verify_malformed_xml -x` | Wave 0 |
| F4-j | `verify()` raises `VerificationError(anomalous_response)` when drain sees a `<result code="2"/>` Failed XML | unit (seed drain with `FRAME_SYNTH_FAILED_STATUS`) | `pytest tests/test_usb_driver.py::test_verify_anomalous_drain -x` | Wave 0 |
| F4-k | `verify()` succeeds when drain sees a GPS broadcast (`FRAME_NMEA_BROADCAST` from Phase 2 fixtures) then timeout | unit | `pytest tests/test_usb_driver.py::test_verify_drain_skips_gps_broadcast -x` | Wave 0 |
| F4-l | `verify()` raises before any I/O if `self.dev is None` (Pitfall 5) | unit | `pytest tests/test_usb_driver.py::test_verify_without_connect_raises -x` | Wave 0 |
| F4-m | `verify()` does NOT call `find_radio` / `set_configuration` / `cdc_handshake` (D-07) | unit (assert mock methods not called) | `pytest tests/test_usb_driver.py::test_verify_reuses_open_device -x` | Wave 0 |
| F4-n | `cli.py` `--skip-verify` flag is accepted and causes `verify()` to be skipped; exit code is 4 (D-04) | unit | `pytest tests/test_cli.py::test_upload_skip_verify_exit_4 -x` | Wave 0 |
| F4-o | CLI verification failure (any mode) returns exit code 3 with the named-mode error copy on stderr (D-04) | unit (parametrize over each failure mode) | `pytest tests/test_cli.py::test_upload_verify_failure_modes -x` | Wave 0 |
| F4-p | CLI success copy after verify: `✓ Uploaded and verified: ... → radio 046932.` (leading zero preserved) | unit | `pytest tests/test_cli.py::test_upload_verify_success_copy -x` | Wave 0 |
| F4-q | CLI `--skip-verify` emits the stderr warning (Pitfall 6 — not silent) | unit | `pytest tests/test_cli.py::test_skip_verify_warns_stderr -x` | Wave 0 |
| F4-r | End-to-end: upload + verify against real SPR 7800S 046932 with the 587 KB .hcpa returns exit 0 and prints the verified-success line | integration (hardware-gated, mirrors F3-m) | manual: `spr-tool upload --upload <file>` | hardware-gated |
| F4-s | End-to-end: upload + `--skip-verify` against real radio returns exit 4 with the unverified copy | integration (hardware-gated) | manual: `spr-tool upload --upload <file> --skip-verify` | hardware-gated |

### Sampling Rate

- **Per task commit:** `pytest tests/ -x -q`
- **Per wave merge:** `pytest tests/ -v`
- **Phase gate:** Full offline suite green + hardware UAT (F4-r, F4-s) before `/gsd:verify-work`

### Wave 0 Gaps

- [ ] `tests/fixtures.py` — add `FRAME_SUS_155_STATUS_RADIO` (249 B byte-exact from `spr_sus_capture.json`) and `FRAME_SYNTH_FAILED_STATUS` (synthesized failure XML).
- [ ] `tests/test_protocol.py` — add F4-a, F4-b, F4-c, F4-d (constants + helper).
- [ ] `tests/test_usb_driver.py` — add F4-e through F4-m (verify() unit tests with mock_radio fixture).
- [ ] `tests/test_cli.py` — add F4-n through F4-q (CLI flag + exit codes + copy).
- [ ] No framework install needed (pytest already configured).
- [ ] No new dependencies (everything carried from Phase 2).

---

## Sources

### Primary (HIGH confidence)
- `spr_prog_capture.json` — Phase 2's authoritative capture. Frames 1131–1145 byte-confirm the post-EOF terminal sequence (Fact 1). Verified live on radio 046932 on 2026-05-30 (commit `99dc19b`).
- `spr_sus_capture.json` — NEW Phase 3 capture (564 packets, committed `151d7f7`). Provides the byte-exact status response shape (frame 155, Fact 2), the post-DOWNLOAD silence pattern (frames 463–465, Fact 3), the `<status type="info">` payload shape (frame 469, Fact 4), and the bare `<result code="0" />` host-side variant (frame 463, Fact 6). 252 packets on EP 0x04/0x84; 0 packets on EP 0x02/0x82 — confirms Phase 1 D-11 RNDIS exclusion.
- `spr_tool/protocol.py` — current implementation. `build_status_frame()`, `parse_status()`, `extract_xml_documents()`, `is_succeeded_response()` are all directly reusable for Phase 3.
- `spr_tool/usb_driver.py` — current implementation. `SPRRadio._ep_write`, `_ep_read`, `_classify_ep84_frame` are directly reusable. The `_classify_ep84_frame` GPS-broadcast handling (lines 298-371) is exactly what the verify drain needs.
- `.planning/phases/01-usb-protocol-implementation/01-CONTEXT.md` — D-09/D-10 (serial source + leading zero), D-11 (EP 0x04/0x84 = SPR app port).
- `.planning/phases/02-file-upload-transfer/02-CONTEXT.md` — D-04 (capture is spec), D-05/D-06 (success = bytes + ack), D-07 (CRC = Phase 3 — now deferred per Phase 3 D-05).
- `.planning/phases/02-file-upload-transfer/02-RESEARCH.md` — VERIFIED PROTOCOL FACTS for Phase 2; "Pitfall 5" post-EOF timing 1.45 s.
- `.planning/phases/02-file-upload-transfer/02-UI-SPEC.md` — Copywriting Contract pattern Phase 3 inherits.
- `.planning/phases/02-file-upload-transfer/02-VERIFICATION.md` — confirms Phase 2 verification scope and 7/7 must-haves verified.

### Secondary (MEDIUM confidence)
- `.planning/REQUIREMENTS.md` §F4 — text descriptions; **endpoint numbers are wrong** (see "State of the Art" deprecation list). Use the *intent* (confirm upload succeeded) not the *wording*.
- `.planning/ROADMAP.md` Phase 3 — text descriptions; **EP 0x82 and CRC wording are wrong** per CONTEXT.md domain note. Use the *acceptance* (clear pass/fail to user) not the *deliverable list*.

### Tertiary (LOW confidence — flagged for hardware validation)
- `VERIFY_TIMEOUT_MS = 5000` and `VERIFY_DRAIN_WINDOW_MS = 1000` are anchored on capture timing but only validated against one radio (046932). Field-tunable via `--timeout`.
- Whether a "Failed" status response uses `string="Failed"` + `code!="0"`, or only `code!="0"`, is unobserved in either capture. The `is_failed_response()` design detects on `code!="0"` alone for robustness.
- Whether GPS broadcast cadence is constant 1 Hz on all SPR 7800S units, or varies. Observed 1 Hz in both captures.

---

## Metadata

**Confidence breakdown:**
- Post-EOF terminal sequence (Fact 1): HIGH — Phase 2 capture frames 1131-1145 + live hardware verification 2026-05-30
- Status query/response shape (Fact 2): HIGH — byte-confirmed in both captures
- Post-EOF passive read characterization (Fact 3): MEDIUM — derived from two captures; no live post-upload-then-verify capture exists yet
- Status info payload shape (Fact 4): HIGH — byte-confirmed in `spr_sus_capture.json` frames 175/179/469
- Failure-mode shapes (Fact 5): LOW — no Failed XML observed in any capture; `is_failed_response` heuristic is the best-effort detector
- Bare `code="0"` variant (Fact 6): HIGH — byte-confirmed at `spr_sus_capture.json` f463 (host-side; informs the symmetric helper design)
- Architecture pattern (verify as composition): HIGH — every primitive it uses is already in production and tested
- Timeout values: MEDIUM — anchored on capture but only one radio sampled
- Named failure-mode error copy: MEDIUM — patterns established by Phase 2 UI-SPEC; exact strings need planner refinement

**Research date:** 2026-06-01
**Valid until:** 2026-08-01 (60 days; PCAP facts immutable; library APIs stable; hardware behavior subject to firmware-version risk → flagged for hardware UAT)
