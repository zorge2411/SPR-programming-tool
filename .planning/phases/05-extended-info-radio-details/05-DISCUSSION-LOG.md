# Phase 5: Extended `--info` Radio Details - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-06-09
**Phase:** 05-extended-info-radio-details
**Areas discussed:** Output Format, Optional Fields, Field Coverage, Code Architecture

---

## Output Format

| Option | Description | Selected |
|--------|-------------|----------|
| Rich table layout | Structured columns with color on TTY, plaintext fallback on non-TTY. Matches Phase 2's rich progress bar style. | |
| Grouped text sections | Organized by category headers with indentation. Easier manual parsing. | |
| Compact single-line summary + detailed option | Default: 2-3 key fields. Add --detailed flag for full output. | ✓ |
| You decide | Recommend whatever balances readability and consistency with the rest of the tool. | |

**User's choice:** Compact single-line summary + detailed option

**Notes:** User prefers keeping the default --info output short and quick, with a `--detailed` flag for power users who want the full breakdown. This maintains backwards compatibility and follows the "minimal surprise" principle.

---

## Optional Fields

| Option | Description | Selected |
|--------|-------------|----------|
| Show as 'unavailable' | Fields the radio doesn't return are displayed as 'unavailable'. Matches NF1 (clear messaging). | ✓ |
| Silently omit missing fields | Only display fields present in the XML. Simpler parsing, but potentially confusing. | |
| Warn on missing fields | Log a debug message if expected fields are absent. Helps troubleshoot radio firmware variations. | |
| You decide | Pick the approach that balances clarity with implementation simplicity. | |

**User's choice:** Show as 'unavailable'

**Notes:** Explicit "unavailable" is clearer than silent omission. Users can see that the field exists in the tool but the radio isn't returning it (e.g., GPS fix unavailable on a ground radio without GPS module). Consistency with Phase 1 D-10 (lead zeros preserved = explicit about data types).

---

## Field Coverage

| Option | Description | Selected |
|--------|-------------|----------|
| Curated essential fields | Show the most important fields from ROADMAP list. Keeps output readable and focused. | ✓ |
| All parsed fields | Display every field the radio returns. Comprehensive but can be verbose. | |
| Configurable via --all-fields flag | Default to curated list, add flag to show everything. Gives both options. | |

**User's choice:** Curated essential fields

**Notes:** Essential fields focus on what operators care about: firmware versions, network config (frequency, mode), battery state, GPS lock, RF signal. Advanced debugging can use --debug logs. Prevents output bloat while remaining useful for the primary use case.

---

## Code Architecture

| Option | Description | Selected |
|--------|-------------|----------|
| Parse in protocol.py, present in cli.py | Add parse_extended_status() in protocol.py, format in cli.py. Mirrors Phase 1's separation. | ✓ |
| All in protocol.py | protocol.py handles both parsing and formatting. CLI just prints. | |
| You decide | Whatever keeps the code clean and the protocol layer independently testable. | |

**User's choice:** Parse in protocol.py, present in cli.py

**Notes:** Maintains the clean separation that worked well in Phases 1-3. protocol.py is independently testable (can test XML parsing against fixtures without touching CLI). CLI owns presentation details (TTY detection, --detailed flag logic, field ordering). Aligns with established patterns and makes Phase 5 easier to extend in future phases.

---

## Claude's Discretion

Areas where implementation details were left to planner/executor:
- Exact field order/grouping within detailed output sections (sensible logical grouping)
- Exact phrasing of field labels (human-readable, consistent)
- Whether to rename `parse_status()` or create `parse_extended_status()` as a sibling
- Exact plain-text section format (indentation style, spacing)

---

## Deferred Ideas

None were raised during discussion. Phase 5 scope is well-defined; future enhancements
(real-time monitoring, structured output formats, field filtering) are clearly out of scope.

