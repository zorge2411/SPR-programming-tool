# Phase 2: File Upload & Transfer - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-05-29
**Phase:** 02-file-upload-transfer
**Areas discussed:** Failure & retry policy, Pre-upload validation, Transfer fidelity, Phase 2 "done" boundary

---

## Area Selection

| Option | Description | Selected |
|--------|-------------|----------|
| Failure & retry policy | Behavior on a USB glitch/timeout mid-transfer | ✓ |
| Pre-upload validation | How strictly to vet the .hcpa before sending | ✓ |
| Transfer fidelity vs speed | Match capture chunking vs optimize | ✓ |
| Phase 2 "done" boundary | What counts as a successful upload | ✓ |

**User's choice:** All four areas.

---

## Failure & Retry Policy

| Option | Description | Selected |
|--------|-------------|----------|
| Fail-fast, full re-run | Abort, report offset/%, require full re-run; no auto-retry | ✓ |
| Limited auto-retry | Retry failed chunk a few times before fail-fast | |
| Resume-from-offset | Track progress, continue from where it stopped | |

**User's choice:** Fail-fast, full re-run.
**Notes:** Consistent with Phase 1 D-08 and the UI-SPEC error copy. Firmware-critical → no silent re-send/resume. → CONTEXT D-01.

---

## Pre-Upload Validation

| Option | Description | Selected |
|--------|-------------|----------|
| Minimal | Extension + exists + readable + non-empty only | |
| + Size sanity bound | Minimal plus a size guardrail | ✓ |
| Structural inspection | Parse .hcpa header / magic | |

**User's choice:** Minimal + size sanity bound.
**Follow-up — size-bound behavior:**

| Option | Description | Selected |
|--------|-------------|----------|
| Reject extremes, warn on drift | Hard-block 0-byte / above ceiling; warn (proceed) on deviation from ~587 KB | ✓ |
| Hard band | Reject outside a fixed range (e.g. 50%–200%) | |
| Warn only, never block | Never reject on size | |

**User's choice:** Reject extremes, warn on drift.
**Notes:** Only one known-good sample (~587 KB), so a tight band would be fragile. No structural inspection (no format spec). → CONTEXT D-02, D-03.

---

## Transfer Fidelity (Chunking & ACK Cadence)

| Option | Description | Selected |
|--------|-------------|----------|
| Match capture faithfully | Replay observed chunk size + ACK cadence | ✓ |
| Pragmatic chunk size | Larger chunks for speed | |
| You decide / tune on hardware | Leave to planner/researcher | |

**User's choice:** Match capture faithfully.
**Notes:** Radio is reverse-engineered; captured session is the only spec; deviating risks rejection. → CONTEXT D-04.

---

## Phase 2 "Done" Boundary

| Option | Description | Selected |
|--------|-------------|----------|
| Bytes sent + EOF ack | All bytes + radio EOF/accept ack; verification → Phase 3 | ✓ |
| Bytes sent only | No ack interpretation; all confirmation → Phase 3 | |
| Inline readback check | Pull Phase 3 verification forward (scope creep) | |

**User's choice:** Bytes sent + EOF ack.
**Follow-up — missing/timed-out EOF ack:**

| Option | Description | Selected |
|--------|-------------|----------|
| Failure (fail-fast) | Treat missing ack as a failed upload | ✓ |
| Success with warning | Report complete but flag unconfirmed ack | |

**User's choice:** Failure (fail-fast).
**Notes:** Don't claim success on an unconfirmed ack. Readback/CRC stays in Phase 3. → CONTEXT D-05, D-06, D-07.

---

## Claude's Discretion

- Upload timeout budget (per-chunk vs whole-file) and exact values — tune on hardware.
- Exact size ceiling / drift-warning threshold around the ~587 KB sample.
- Progress measurement granularity (host-side bytes sent, per UI-SPEC).
- Internal upload method naming/structure.

## Deferred Ideas

- Auto-retry / resume-from-offset — rejected for Phase 2; retry/backoff → Phase 4 / NF2.
- Structural .hcpa validation — out of scope (no spec).
- Readback + CRC verification — Phase 3.
- Inline readback in Phase 2 — rejected as scope creep.
- Upload-history logging, disconnect recovery, confirmation polish — Phase 4 / NF1-NF2.
