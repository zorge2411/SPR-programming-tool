# Phase 3: Status & Verification - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-05-30
**Phase:** 03-status-verification
**Mode:** Interactive (user opted "no preference" on area selection → Claude selected
recommended defaults across all 4 surfaced gray areas using prior-phase patterns).
**Areas discussed:** Verification scope, Trigger / UX model, Failure semantics & exit
codes, Readback reference source.

---

## Pre-discussion: Domain framing & roadmap corrections

Two ROADMAP errors flagged before gray-area selection:
1. **"Readback from endpoint 0x82"** is wrong — 0x82 is RNDIS (Windows network
   adapter), ignored per Phase 1 D-11. Real SPR app port is **EP 0x04/0x84**. The
   new `spr_sus_capture.json` confirms: 86 OUT on 0x04, 166 IN on 0x84, 0 frames
   on 0x02/0x82.
2. **"CRC or checksum verification"** implies byte-level compare. No `.hcpa` format
   spec exists and no documented radio CRC field — fragile. Deferred to D-05.

These corrections were locked into the CONTEXT.md `<domain>` section before
discussing implementation choices.

---

## Area 1 — Verification scope

| Option | Description | Selected |
|--------|-------------|----------|
| Status-poll only | Post-upload `<status>` query, confirm radio answers + serial matches. No byte-level comparison. | |
| Byte-level readback compare | Read back what was uploaded, validate with checksum/compare. | |
| Hybrid (consume + sanity-check) | Status poll **plus** drain and parse any frames the radio sends post-EOF on EP 0x84. Surface error indicators. NOT byte-for-byte. | ✓ |
| Hybrid (full byte compare) | Status poll **plus** byte-for-byte CRC compare. | |

**User's choice:** "No preference" → Claude selected **Hybrid (consume + sanity-check)**.

**Notes:** Chosen for two reasons: (1) the new capture has 166 IN frames on EP 0x84
vs only 86 OUT — there IS post-EOF inbound traffic the host must consume regardless
(otherwise the bulk endpoint may stall); since we're reading it, we may as well
validate it; (2) byte-level CRC deferred to D-05 because no `.hcpa` spec / no
documented radio CRC → fragile. Recorded as **D-01** in CONTEXT.md.

---

## Area 2 — Trigger / UX model

| Option | Description | Selected |
|--------|-------------|----------|
| Always automatic after upload | Bare `upload` command isn't done until verified. No flag needed. | ✓ |
| Opt-in `--verify` flag | Preserve fast default, add explicit thoroughness mode. | |
| New `program` subcommand | `spr-tool program <path>` = upload + verify; keep `upload` as raw bytes-out. | |

**User's choice:** "No preference" → Claude selected **Always automatic after upload**.

**Notes:** Matches PROJECT.md MVP step 5 ("Verify completion and capture radio serial
number") as part of the default flow, not as an opt-in. Tightens Phase 2 D-05 —
Phase 2 always knew its "success = EOF ack received" boundary was provisional pending
Phase 3. Escape hatch: `--skip-verify` flag with stderr warning + distinct exit code.
Recorded as **D-02 / D-03** in CONTEXT.md.

---

## Area 3 — Failure semantics & exit codes

| Option | Description | Selected |
|--------|-------------|----------|
| Same as upload failure | Reuse Phase 2 D-01 copy verbatim (DO NOT POWER CYCLE, reconnect, re-run). Same exit code. | |
| Softer message | "Uploaded OK, but verification failed — radio may still be programmed." Separate exit code. | |
| Distinct mode, same severity | DO NOT POWER CYCLE language preserved (severity warranted) **plus** distinct exit code + named failure modes. | ✓ |

**User's choice:** "No preference" → Claude selected **Distinct mode, same severity**.

**Notes:** Softer messaging rejected — half-verified is more dangerous than
not-uploaded because the operator might assume they're done. Same-exit-code rejected
because Phase 4 logging needs to distinguish upload-fail from verify-fail in the
audit trail. Distinct mode gives both: serious operator-facing copy AND machine-
distinguishable exit codes. Exit code scheme:
- `0` upload + verify both succeeded
- `1` arg / file-validation error
- `2` upload failed
- `3` upload succeeded, verification failed
- `4` upload succeeded, verification skipped (`--skip-verify`)

Named failure modes: `serial_mismatch`, `status_timeout`, `post_eof_timeout`,
`anomalous_response`, `malformed_xml`. Recorded as **D-04** in CONTEXT.md.

---

## Area 4 — Readback reference source

| Option | Description | Selected |
|--------|-------------|----------|
| Hash `.hcpa` from disk on the fly | Re-read uploaded file, compute checksum, compare. | |
| Sidecar `.sha256` file | Pre-computed checksum stored next to the `.hcpa`. | |
| Radio-reported checksum | Trust whatever CRC the radio reports (if any). | |
| **Deferred** | Not delivered in Phase 3; revisit if/when `--deep-verify` lands. | ✓ |

**User's choice:** "No preference" → Claude selected **Deferred** (consequence of
choosing "Hybrid (consume + sanity-check)" in Area 1, which excludes byte-level
compare).

**Notes:** When/if `--deep-verify` is added (Milestone 2 candidate), the reference-
source decision will be made then with real data from research. Current best guess:
hash `.hcpa` from disk on the fly (no sidecar files to manage, no dependency on a
radio CRC field we haven't confirmed exists). Not decided here. Recorded as **D-05**
in CONTEXT.md.

---

## Claude's Discretion

Per CONTEXT.md `<decisions>` block, Claude has flexibility on:
- Exact timeout budget for the status poll and the passive-read drain.
- Passive-read drain length / termination criteria.
- Whether `verify()` is a separately-callable method or fully internal to a
  `send_file_and_verify()` wrapper.
- Exact success-copy phrasing (must follow Phase 2 UI-SPEC style).

## Deferred Ideas

Captured in CONTEXT.md `<deferred>` block:
- Byte-for-byte CRC compare (future `--deep-verify`, Milestone 2 candidate).
- Radio-side reset / re-init / power-cycle automation on verify failure (Phase 6
  candidate; operator-in-the-loop preferred for now).
- Upload-history logging with verify result (Phase 4 / F5).
- Per-failure-mode telemetry / counters (Phase 6+).
- Sidecar `.sha256` / `.crc32` files (deferred with D-05).
- TUI progress for the verify step (not needed — sub-second operation).

## Pre-discussion artifacts referenced

- `.planning/ROADMAP.md` — Phase 3 entry (corrections noted in CONTEXT.md domain).
- `.planning/REQUIREMENTS.md` — §F4 (Status & Verification).
- `.planning/PROJECT.md` — MVP step 5 ("Verify completion and capture radio serial
  number").
- `.planning/STATE.md` — current state (note: still says Phase 2 = "plan 5 paused at
  hardware checkpoint"; commit `99dc19b` actually resolved this — flagged in
  CONTEXT.md for next state write).
- `.planning/phases/01-usb-protocol-implementation/01-CONTEXT.md` — D-01, D-09/D-10,
  D-11.
- `.planning/phases/02-file-upload-transfer/02-CONTEXT.md` — D-01, D-04, D-05, D-06,
  D-07, D-08, D-09.
- `.planning/phases/02-file-upload-transfer/02-RESEARCH.md` — verified upload
  sequence frames 1077-1145.
- `spr_sus_capture.json` (new, committed `151d7f7`) — Phase 3 authoritative capture.
- `spr_prog_capture.json` — Phase 2 authoritative capture (comparison baseline only
  for Phase 3).
- `spr_tool/usb_driver.py`, `spr_tool/protocol.py`, `spr_tool/cli.py` — extension
  targets.
