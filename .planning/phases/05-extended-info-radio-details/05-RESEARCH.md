# Phase 5: Extended `--info` Radio Details - Research

**Researched:** 2026-06-09
**Domain:** XML status response parsing, extended field extraction, CLI output formatting
**Confidence:** HIGH (protocol constants from Phase 1; current parse_status behavior verified in code; expected fields listed in CONTEXT.md D-03; field extraction patterns proven in Phase 1/2/3)

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

**D-01: Default compact output (2-3 key fields) + `--detailed` flag for full expansion**
- Default `spr-tool --info` prints: Serial number, Control software version, Frequency
- `spr-tool --info --detailed` prints: Full grouped output by category (Firmware, Network, Battery, GPS, RF, Loaded Files, Audio)
- Plain text sectioned format (not rich table) for simplicity and consistency with existing tool output. Sections separated by blank lines, fields indented.

**D-02: Fields absent from radio response shown as "unavailable", not errors**
- Some fields only appear on certain radio configurations (GPS only if locked, battery only on battery-powered units).
- Parser must handle missing elements gracefully: `None` internally; display as "unavailable" in output.
- No exceptions raised for missing fields.

**D-03: Curated essential fields only (not an exhaustive dump of all XML elements)**
- **Firmware:** ipl_software_version
- **Network:** net_name, frequency, bandwidth, radio_mode, covert_mode, beacon_mode, plain_text_mode, relay_net, active_relay, role_id, echelon_id
- **Battery:** battery_id, voltage, temperature, design_capacity, nominal_available_capacity, last_measured_discharge, compensated_available_capacity, li_ion
- **GPS:** gps_fix, horizontal_accuracy, space_vehicle_info count
- **RF:** signal_strength, tx_status, rx_status, power
- **Loaded Files:** fill_file_details, key_file_details, role_file_details, system_config_file_details, cam_vector_file_details, crypto, modem
- **Audio:** headset, usbaudio, vol, alc, mic, sidetone

**D-04: Parse in `protocol.py` (new function), present in `cli.py`**
- Add new `parse_extended_status(xml_text: str) -> dict` function in `protocol.py` extracting all curated fields, returning `{field: value or None}`.
- Extend `SPRRadio.read_device_info()` to return the expanded dict or wrap it.
- CLI (`_run_info()`) uses expanded dict to decide summary vs detailed output.

**D-05: UI stack remains `questionary` + `rich` (Phase 2 D-08)**
- If `--detailed` uses rich formatting, keep non-TTY plain text (NO_COLOR respected).
- If plain text only, no rich dependency needed for Phase 5.

**D-06: Build on existing `SPRRadio` driver and `protocol` module**
- `read_device_info()` method (used by Phase 1's `--info`) is the integration point.
- Extend it to parse and return expanded fields, or wrap with new method.

### Claude's Discretion
- Exact field order/grouping within the detailed output sections — pick sensible categories matching user mental models.
- Exact phrasing of field labels in the output — make them human-readable and consistent.
- Whether to rename `parse_status()` or create `parse_extended_status()` as a sibling.

### Deferred Ideas (OUT OF SCOPE)
- Real-time monitoring loop (continuous polling).
- Field-by-field filtering (`--field frequency,voltage` style).
- Structured output formats (JSON, YAML, CSV).
- Rich colored table output (vs plain text sections).
- Hardware-specific field documentation.

</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| F1-extended | Device Detection & Connection — read radio serial number + expand info output to show IPL version, frequency, battery, GPS, loaded files in addition to serial + control version | Status XML structure proven in fixtures; existing parse_status pattern replicable for additional fields; Phase 1 D-11 EP 0x84 confirmed as source |
| INF-01 | Compact default output shows: serial number, control software version, frequency | Frequency field present in ROADMAP D-03; default compact pattern mirrors Phase 2 D-08 optional verbosity |
| INF-02 | Detailed mode (--info --detailed) shows all curated fields grouped by category | Categories (Firmware, Network, Battery, GPS, RF, Loaded Files, Audio) defined in CONTEXT.md D-03; grouping is CLI presentation, not protocol responsibility |
| INF-03 | Missing/optional fields display as "unavailable" not crashes or empty rows | CONTEXT.md D-02 explicit; matches Phase 2/3 pattern of graceful None handling |
| INF-04 | Output respects NO_COLOR / non-TTY (plain text fallback on redirection) | Phase 2 UI-SPEC pattern; Phase 2 upload_ui.py provides `make_console()` and TTY detection |

</phase_requirements>

---

## Summary

Phase 5 extends the existing `spr-tool --info` output from 2 fields (serial_num, control_software_version) to a comprehensive radio state summary. The foundation is already in place: Phase 1 established the EP 0x84 status query mechanism, and existing `parse_status()` in `protocol.py` successfully extracts serial and control_software_version from the XML response.

The core task is to expand the XML parser to extract 30+ additional fields from the same EP 0x84 response, organize them into 7 user-facing categories (Firmware, Network, Battery, GPS, RF, Loaded Files, Audio), and implement two output modes: compact (2-3 lines, default) and detailed (full grouped output, opt-in via `--detailed` flag).

The current Phase 1 test fixture (frame_605_status in conftest.py) contains a minimal status XML with only 4 elements:
```xml
<?xml version="1.0" encoding="UTF-8"?>
<status>
  <request type="radio"/>
  <serial_num>046932</serial_num>
  <control_software_version>SPR_RELEASE_B_7_06_00</control_software_version>
  <ipl_software_version>04.05</ipl_software_version>
</status>
```

A full radio status response (from real hardware or spr_sus_capture.json) would include all the fields listed in CONTEXT.md D-03. The research challenge is to verify the exact XML element names and structure for each category without access to the full capture or real hardware—the planner must extract these from captured data or accept CONTEXT.md D-03 as the source of truth.

**Primary recommendation:** Create `parse_extended_status()` as a new function in `protocol.py` that mirrors `parse_status()` but extracts all 30+ curated fields. Use ElementTree's `find()` method for each field with a fallback to `None`. Return a single dict with all fields. Extend `SPRRadio.read_device_info()` to call the new parser. Update `cli._run_info()` to accept `--detailed` flag and format output accordingly (compact by default, full expanded grouped output with flag).

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| xml.etree.ElementTree | stdlib | Parse EP 0x84 status XML for extended field extraction | Proven in Phase 1; handles missing elements gracefully; no additional dependencies |
| questionary | 1.10.0 | *(already present from Phase 2)* | No new dependencies added in Phase 5 |
| rich | 13.7.0 | *(already present from Phase 2; optional for --detailed color)* | Phase 2 UI-SPEC foundation; Phase 5 plain text also works without rich |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| struct (stdlib) | built-in | *(Phase 1, unchanged)* | SPR 8-byte framing header parsing (reused from Phase 1) |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Custom field extraction loop | lxml or xml.dom | xml.etree.ElementTree is already in stdlib and proven in Phase 1; lxml adds external dependency for marginal speed gain on a ~250-byte document |
| None as missing-field marker | Empty string or "N/A" | None is internally cleaner and matches Phase 2/3 pattern; display layer converts to "unavailable" |

**Installation:** No new packages needed; reuse existing Phase 1/2/3 stack.

**Version verification (from existing pyproject.toml):** pyusb 1.3.1, questionary 1.10.0, rich 13.7.0 (confirmed current).

---

## Architecture Patterns

### Recommended Project Structure (Unchanged)

```
spr_tool/
├── protocol.py           # Add parse_extended_status() here
├── usb_driver.py         # Extend read_device_info() or add new method
├── cli.py                # Add --detailed flag; extend _run_info()
├── upload_ui.py          # Reuse make_console() for TTY detection
└── tests/
    ├── test_protocol.py  # Add tests for parse_extended_status()
    ├── fixtures.py       # Add extended status frame from spr_sus_capture.json
    └── conftest.py       # Reuse frame_605_status; add extended frame
```

### Pattern 1: Extend parse_status() → parse_extended_status()

**What:** Create a new function `parse_extended_status(xml_text: str) -> dict` that extracts all 30+ curated fields per CONTEXT.md D-03. Internally, loop through each field name and use `ET.fromstring().find(field_name)` with graceful None handling. Return a dict with *all* fields (present or None).

**When to use:** When the planner needs to extract all categorical radio state. Candidates: `read_device_info()` caller (usually CLI), verification checks (Phase 3 already reads serial), any logging/reporting that needs full state.

**Example:**
```python
# Source: Phase 1 parse_status() pattern, extended to 30+ fields
def parse_extended_status(xml_text: str) -> dict:
    """
    Parses a full status XML document, extracting all curated fields.
    
    Returns a dict with all field names as keys. Values are:
    - string (preserved as-is, e.g. "046932" with leading zero)
    - int (parsed from numeric elements, e.g. voltage, GPS accuracy)
    - None (if element not found or empty)
    
    Does NOT raise ValueError for missing fields; all fields are optional
    except serial_num (to maintain backward compatibility with Phase 1).
    
    Raises ValueError if <serial_num> is absent (D-02 / D-10).
    """
    xml_text = xml_text.lstrip("﻿").strip()
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as e:
        raise ValueError(f"Status XML parsing error: {e}") from e
    
    # Mandatory field (D-10)
    serial_elem = root.find("serial_num")
    if serial_elem is None or not serial_elem.text:
        raise ValueError("status response missing <serial_num> element (EP 0x84)")
    
    result = {
        "serial_num": str(serial_elem.text),
    }
    
    # Firmware category
    result["control_software_version"] = _safe_text(root.find("control_software_version"))
    result["ipl_software_version"] = _safe_text(root.find("ipl_software_version"))
    
    # Network category
    result["net_name"] = _safe_text(root.find("net_name"))
    result["frequency"] = _safe_text(root.find("frequency"))
    result["bandwidth"] = _safe_text(root.find("bandwidth"))
    result["radio_mode"] = _safe_text(root.find("radio_mode"))
    result["covert_mode"] = _safe_text(root.find("covert_mode"))
    result["beacon_mode"] = _safe_text(root.find("beacon_mode"))
    result["plain_text_mode"] = _safe_text(root.find("plain_text_mode"))
    result["relay_net"] = _safe_text(root.find("relay_net"))
    result["active_relay"] = _safe_text(root.find("active_relay"))
    result["role_id"] = _safe_text(root.find("role_id"))
    result["echelon_id"] = _safe_text(root.find("echelon_id"))
    
    # Battery category
    result["battery_id"] = _safe_text(root.find("battery_id"))
    result["voltage"] = _safe_text(root.find("voltage"))
    result["temperature"] = _safe_text(root.find("temperature"))
    result["design_capacity"] = _safe_text(root.find("design_capacity"))
    result["nominal_available_capacity"] = _safe_text(root.find("nominal_available_capacity"))
    result["last_measured_discharge"] = _safe_text(root.find("last_measured_discharge"))
    result["compensated_available_capacity"] = _safe_text(root.find("compensated_available_capacity"))
    result["li_ion"] = _safe_text(root.find("li_ion"))
    
    # GPS category
    result["gps_fix"] = _safe_text(root.find("gps_fix"))
    result["horizontal_accuracy"] = _safe_text(root.find("horizontal_accuracy"))
    # space_vehicle_info is a complex element; count children or store raw text
    sv_elem = root.find("space_vehicle_info")
    result["space_vehicle_info"] = str(len(sv_elem)) if sv_elem is not None else None
    
    # RF category
    result["signal_strength"] = _safe_text(root.find("signal_strength"))
    result["tx_status"] = _safe_text(root.find("tx_status"))
    result["rx_status"] = _safe_text(root.find("rx_status"))
    result["power"] = _safe_text(root.find("power"))
    
    # Loaded Files category
    result["fill_file_details"] = _safe_text(root.find("fill_file_details"))
    result["key_file_details"] = _safe_text(root.find("key_file_details"))
    result["role_file_details"] = _safe_text(root.find("role_file_details"))
    result["system_config_file_details"] = _safe_text(root.find("system_config_file_details"))
    result["cam_vector_file_details"] = _safe_text(root.find("cam_vector_file_details"))
    result["crypto"] = _safe_text(root.find("crypto"))
    result["modem"] = _safe_text(root.find("modem"))
    
    # Audio category
    result["headset"] = _safe_text(root.find("headset"))
    result["usbaudio"] = _safe_text(root.find("usbaudio"))
    result["vol"] = _safe_text(root.find("vol"))
    result["alc"] = _safe_text(root.find("alc"))
    result["mic"] = _safe_text(root.find("mic"))
    result["sidetone"] = _safe_text(root.find("sidetone"))
    
    return result

def _safe_text(elem) -> str | None:
    """Helper: return element text or None if element is absent/empty."""
    if elem is None:
        return None
    return str(elem.text) if elem.text else None
```

### Pattern 2: CLI Output Formatting (Compact vs Detailed)

**What:** Extend `cli._run_info()` to check for `--detailed` flag. If absent, print compact 2-3 lines. If present, organize expanded dict by category and print grouped output.

**Example:**
```python
# Source: Phase 2 upload_ui.py NO_COLOR pattern
def _run_info(radio: SPRRadio, args: argparse.Namespace) -> int:
    """Run the --info path: connect and print device info."""
    try:
        logger.debug("Connecting to target SPR radio...")
        info = radio.connect()
        
        # Compact default output (D-01)
        print(f"Serial number: {info['serial_num']}")
        print(f"Control software version: {info['control_software_version']}")
        
        # Add frequency to compact output if available
        if info.get('frequency'):
            print(f"Frequency: {info['frequency']}")
        
        # Detailed output if --detailed flag present (D-01)
        if args.detailed:
            print_detailed_info(info)
        
        return 0

    except Exception as e:
        return _handle_usb_error(e, args.debug)
    finally:
        radio.close()

def print_detailed_info(info: dict) -> None:
    """Print full grouped output by category (Firmware, Network, Battery, GPS, RF, Loaded Files, Audio)."""
    
    categories = {
        "Firmware": ["control_software_version", "ipl_software_version"],
        "Network": ["net_name", "frequency", "bandwidth", "radio_mode", "covert_mode", 
                    "beacon_mode", "plain_text_mode", "relay_net", "active_relay", "role_id", "echelon_id"],
        "Battery": ["battery_id", "voltage", "temperature", "design_capacity", 
                    "nominal_available_capacity", "last_measured_discharge", "compensated_available_capacity", "li_ion"],
        "GPS": ["gps_fix", "horizontal_accuracy", "space_vehicle_info"],
        "RF": ["signal_strength", "tx_status", "rx_status", "power"],
        "Loaded Files": ["fill_file_details", "key_file_details", "role_file_details", 
                         "system_config_file_details", "cam_vector_file_details", "crypto", "modem"],
        "Audio": ["headset", "usbaudio", "vol", "alc", "mic", "sidetone"],
    }
    
    # Respect NO_COLOR / non-TTY (Phase 2 pattern)
    use_color = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None
    
    for category, fields in categories.items():
        print()  # Blank line before category
        if use_color:
            print(f"\033[1m{category}:\033[0m")  # Bold category name
        else:
            print(f"{category}:")
        
        for field_name in fields:
            value = info.get(field_name)
            display = value if value is not None else "unavailable"
            # Convert field_name from snake_case to Title Case for display
            label = field_name.replace("_", " ").title()
            print(f"  {label}: {display}")
```

### Anti-Patterns to Avoid

- **Raising exceptions for missing fields:** Phase 5 must handle optional fields gracefully (D-02). A GPS-less radio is valid; don't crash on missing `<gps_fix>`.
- **Hardcoding field order in test fixtures without verifying capture:** The exact XML element order and presence patterns must be verified against spr_sus_capture.json or real hardware, not assumed.
- **Using rich tables / colored output without TTY detection:** Phase 2 D-08 / UI-SPEC requires plain text fallback on non-TTY. Store the NO_COLOR / isatty check result once, reuse throughout.
- **Mixing parsing concerns with display:** `parse_extended_status()` should return raw values (None, strings, ints). CLI layer decides "unavailable" text, grouping, color. Keep them separate.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| XML element extraction with optional fields | Manual string matching / fallback try/except | `ET.find() + None` pattern | ET.find returns None gracefully; avoiding stringly-typed field lists reduces bugs |
| Field value formatting / type coercion | Custom if/elif chains | Single _safe_text() helper or descriptor pattern | Reduces copy-paste; easier to debug |
| TTY / color detection | Custom isatty + env var checks scattered in CLI | Centralized helper (reuse Phase 2 upload_ui.py pattern) | Phase 2 already solved this; avoid duplication |
| Category grouping / field-to-category mapping | Hardcoded nested dicts in cli.py | Dict constant in protocol.py or cli.py top-level | Makes testing easier; planner can adjust grouping if needed |

---

## Common Pitfalls

### Pitfall 1: Assuming all fields are always present in status XML
**What goes wrong:** Code does `info["gps_fix"]` directly; crashes with KeyError on GPS-disabled radios.
**Why it happens:** Phase 1 fixture (frame_605_status) has only 4 elements. Real radios may omit entire sections.
**How to avoid:** Use `info.get("gps_fix")` or initialize `parse_extended_status()` to include *all* D-03 fields as keys, with None values for missing elements.
**Warning signs:** KeyError in `_run_info()` on real hardware; optional fields working on fixture but failing in field.

### Pitfall 2: Field names don't match capture XML exactly
**What goes wrong:** Code looks for `<voltage>` but radio sends `<batt_voltage>` or `<voltage_mv>`.
**Why it happens:** Without access to full capture or real hardware, field names are guessed from CONTEXT.md D-03.
**How to avoid:** Planner / executor must verify exact XML element names from spr_sus_capture.json or hardware capture before writing `parse_extended_status()`. Treat CONTEXT.md D-03 as the *semantic* list (e.g., "battery voltage") not the literal XML tag name.
**Warning signs:** All "unavailable" in a category despite radio having the data; test fixtures with minimal XML that don't cover all categories.

### Pitfall 3: Forgetting to preserve leading zeros when parsing numeric fields
**What goes wrong:** `ipl_software_version` is "04.05" but code parses to `int` (4) and displays as "4".
**Why it happens:** Phase 1 D-10 requires string preservation for serial_num, but code may assume all numeric-*looking* fields should be coerced.
**How to avoid:** Keep all values as strings from ET.find().text unless explicit int conversion is needed (e.g., voltage_mv → int). Document which fields are numeric vs formatted strings.
**Warning signs:** Version fields displayed without leading zeros; tests passing on fixture but failing on real hardware.

### Pitfall 4: NO_COLOR / non-TTY check scattered across multiple functions
**What goes wrong:** One function respects NO_COLOR but another checks isatty differently; inconsistent output.
**Why it happens:** Phase 2 already solved this in upload_ui.py but Phase 5 code might reimplement instead of reusing.
**How to avoid:** Call `upload_ui.make_console()` once in `_run_info()` or create a helper function in cli.py that wraps the TTY/NO_COLOR logic.
**Warning signs:** Output differs between `upload_ui.py` and new `_run_info()` detailed code; color leaks when NO_COLOR is set.

### Pitfall 5: Extended status frame fixture too minimal or missing categories
**What goes wrong:** Tests pass with fixture but real radio returns additional fields that code doesn't handle.
**Why it happens:** Phase 1 fixture (frame_605_status) is minimal (~249 bytes, 4 elements). A full radio may send 500+ bytes with all categories.
**How to avoid:** Extract a representative status frame from spr_sus_capture.json or hardware capture that includes *at least one example from each category* (Firmware, Network, Battery, GPS, RF, Loaded Files, Audio). If not available, create a synthesized fixture with all D-03 fields as empty/minimal placeholders.
**Warning signs:** Test coverage shows "parse_extended_status correctly returns all None for missing fields" but doesn't test parsing when fields *are* present.

---

## Code Examples

### parse_extended_status() helper and safe_text()

```python
# Source: Phase 1 parse_status() + CONTEXT.md D-03 field list
def _safe_text(elem) -> str | None:
    """Return element text as string, or None if element absent/empty."""
    if elem is None:
        return None
    return str(elem.text) if elem.text else None

def parse_extended_status(xml_text: str) -> dict:
    """
    Parses a full status XML document from EP 0x84, extracting all curated fields.
    
    Returns a dict with all field names as keys (per D-03). Values are strings or None.
    Raises ValueError if mandatory <serial_num> is absent (preserving Phase 1 D-10 behavior).
    """
    xml_text = xml_text.lstrip("﻿").strip()
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as e:
        raise ValueError(f"Status XML parsing error: {e}") from e
    
    # Mandatory field (D-10)
    serial_elem = root.find("serial_num")
    if serial_elem is None or not serial_elem.text:
        raise ValueError("status response missing <serial_num> element (EP 0x84)")
    
    result = {"serial_num": str(serial_elem.text)}
    
    # Firmware
    result["control_software_version"] = _safe_text(root.find("control_software_version"))
    result["ipl_software_version"] = _safe_text(root.find("ipl_software_version"))
    
    # Network (11 fields)
    result["net_name"] = _safe_text(root.find("net_name"))
    result["frequency"] = _safe_text(root.find("frequency"))
    result["bandwidth"] = _safe_text(root.find("bandwidth"))
    result["radio_mode"] = _safe_text(root.find("radio_mode"))
    result["covert_mode"] = _safe_text(root.find("covert_mode"))
    result["beacon_mode"] = _safe_text(root.find("beacon_mode"))
    result["plain_text_mode"] = _safe_text(root.find("plain_text_mode"))
    result["relay_net"] = _safe_text(root.find("relay_net"))
    result["active_relay"] = _safe_text(root.find("active_relay"))
    result["role_id"] = _safe_text(root.find("role_id"))
    result["echelon_id"] = _safe_text(root.find("echelon_id"))
    
    # Battery (8 fields)
    result["battery_id"] = _safe_text(root.find("battery_id"))
    result["voltage"] = _safe_text(root.find("voltage"))
    result["temperature"] = _safe_text(root.find("temperature"))
    result["design_capacity"] = _safe_text(root.find("design_capacity"))
    result["nominal_available_capacity"] = _safe_text(root.find("nominal_available_capacity"))
    result["last_measured_discharge"] = _safe_text(root.find("last_measured_discharge"))
    result["compensated_available_capacity"] = _safe_text(root.find("compensated_available_capacity"))
    result["li_ion"] = _safe_text(root.find("li_ion"))
    
    # GPS (3 fields)
    result["gps_fix"] = _safe_text(root.find("gps_fix"))
    result["horizontal_accuracy"] = _safe_text(root.find("horizontal_accuracy"))
    sv_elem = root.find("space_vehicle_info")
    result["space_vehicle_info"] = str(len(sv_elem)) if sv_elem is not None and len(sv_elem) > 0 else None
    
    # RF (4 fields)
    result["signal_strength"] = _safe_text(root.find("signal_strength"))
    result["tx_status"] = _safe_text(root.find("tx_status"))
    result["rx_status"] = _safe_text(root.find("rx_status"))
    result["power"] = _safe_text(root.find("power"))
    
    # Loaded Files (7 fields)
    result["fill_file_details"] = _safe_text(root.find("fill_file_details"))
    result["key_file_details"] = _safe_text(root.find("key_file_details"))
    result["role_file_details"] = _safe_text(root.find("role_file_details"))
    result["system_config_file_details"] = _safe_text(root.find("system_config_file_details"))
    result["cam_vector_file_details"] = _safe_text(root.find("cam_vector_file_details"))
    result["crypto"] = _safe_text(root.find("crypto"))
    result["modem"] = _safe_text(root.find("modem"))
    
    # Audio (6 fields)
    result["headset"] = _safe_text(root.find("headset"))
    result["usbaudio"] = _safe_text(root.find("usbaudio"))
    result["vol"] = _safe_text(root.find("vol"))
    result["alc"] = _safe_text(root.find("alc"))
    result["mic"] = _safe_text(root.find("mic"))
    result["sidetone"] = _safe_text(root.find("sidetone"))
    
    return result
```

### CLI argument parser extension

```python
# Source: Phase 5 D-01 + existing cli.py argparse pattern
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Harris SPR 7800S Radio USB Programming Tool CLI.")
    
    # ... existing arguments (--info, --timeout, --debug) ...
    
    # Phase 5: add --detailed flag
    parser.add_argument(
        "--detailed",
        action="store_true",
        help="Show extended radio details grouped by category (Firmware, Network, Battery, GPS, RF, Loaded Files, Audio). Only used with --info."
    )
    
    # ... rest of parser ...
    return parser
```

### Compact vs detailed output formatter

```python
# Source: Phase 5 D-01 output logic + Phase 2 NO_COLOR pattern
def _format_info_output(info: dict, detailed: bool = False) -> str:
    """Format device info as compact (default) or detailed (--detailed)."""
    
    lines = []
    
    # Compact output: serial + control version + frequency
    lines.append(f"Serial number: {info['serial_num']}")
    lines.append(f"Control software version: {info.get('control_software_version', 'unavailable')}")
    if info.get('frequency'):
        lines.append(f"Frequency: {info['frequency']}")
    
    if not detailed:
        return "\n".join(lines)
    
    # Detailed output: grouped by category
    categories = {
        "Firmware": {
            "control_software_version": "Control Software Version",
            "ipl_software_version": "IPL Software Version",
        },
        "Network": {
            "net_name": "Network Name",
            "frequency": "Frequency",
            "bandwidth": "Bandwidth",
            "radio_mode": "Radio Mode",
            "covert_mode": "Covert Mode",
            "beacon_mode": "Beacon Mode",
            "plain_text_mode": "Plain Text Mode",
            "relay_net": "Relay Network",
            "active_relay": "Active Relay",
            "role_id": "Role ID",
            "echelon_id": "Echelon ID",
        },
        "Battery": {
            "battery_id": "Battery ID",
            "voltage": "Voltage",
            "temperature": "Temperature",
            "design_capacity": "Design Capacity",
            "nominal_available_capacity": "Nominal Available Capacity",
            "last_measured_discharge": "Last Measured Discharge",
            "compensated_available_capacity": "Compensated Available Capacity",
            "li_ion": "Li-Ion",
        },
        "GPS": {
            "gps_fix": "GPS Fix",
            "horizontal_accuracy": "Horizontal Accuracy",
            "space_vehicle_info": "Space Vehicle Count",
        },
        "RF": {
            "signal_strength": "Signal Strength",
            "tx_status": "TX Status",
            "rx_status": "RX Status",
            "power": "Power",
        },
        "Loaded Files": {
            "fill_file_details": "Fill File",
            "key_file_details": "Key File",
            "role_file_details": "Role File",
            "system_config_file_details": "System Config File",
            "cam_vector_file_details": "CAM Vector File",
            "crypto": "Crypto",
            "modem": "Modem",
        },
        "Audio": {
            "headset": "Headset",
            "usbaudio": "USB Audio",
            "vol": "Volume",
            "alc": "ALC",
            "mic": "Microphone",
            "sidetone": "Sidetone",
        },
    }
    
    for category, field_map in categories.items():
        lines.append("")  # Blank line before category
        lines.append(f"{category}:")
        for field_key, field_label in field_map.items():
            value = info.get(field_key)
            display = value if value is not None else "unavailable"
            lines.append(f"  {field_label}: {display}")
    
    return "\n".join(lines)
```

---

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 7.4.3 |
| Config file | `pytest.ini` (existing from Phase 1) |
| Quick run command | `pytest tests/test_protocol.py::test_parse_extended_status -x` |
| Full suite command | `pytest tests/test_protocol.py -x` |

### Phase Requirements → Test Map
| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| INF-01 | Compact output shows serial + control version + frequency | unit | `pytest tests/test_cli.py::test_info_compact_output -x` | ❌ Wave 0 |
| INF-02 | Detailed mode shows all curated fields grouped by category | unit | `pytest tests/test_cli.py::test_info_detailed_output -x` | ❌ Wave 0 |
| INF-03 | Missing fields display as "unavailable" not crashes | unit | `pytest tests/test_protocol.py::test_parse_extended_status_missing_fields -x` | ❌ Wave 0 |
| INF-04 | Output respects NO_COLOR / non-TTY (plain text fallback) | integration | `pytest tests/test_cli.py::test_info_no_color -x` | ❌ Wave 0 |

### Sampling Rate
- **Per task commit:** `pytest tests/test_protocol.py::test_parse_extended_status -x` (parsing unit tests)
- **Per wave merge:** `pytest tests/test_cli.py -x` (full CLI integration with fixtures)
- **Phase gate:** Full suite green before `/gsd:verify-work`

### Wave 0 Gaps
- [ ] `tests/test_protocol.py::test_parse_extended_status_*` — covers INF-03 (missing fields)
- [ ] `tests/test_protocol.py::test_parse_extended_status_with_all_fields` — covers INF-02/INF-03 (parser correctness)
- [ ] `tests/test_cli.py::test_info_compact_output` — covers INF-01 (default 2-3 line output)
- [ ] `tests/test_cli.py::test_info_detailed_output` — covers INF-02 (grouped detailed output)
- [ ] `tests/test_cli.py::test_info_no_color` — covers INF-04 (NO_COLOR / non-TTY plain text)
- [ ] `tests/fixtures.py` — add extended status frame with all D-03 categories present (or synthesized if not in capture)
- [ ] `parser --detailed` integration test (end-to-end with mock radio) — validates cli._run_info() wiring

---

## Environment Availability

Phase 5 requires only the existing Phase 1/2/3 stack. No new external tools, services, or runtimes are needed.

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python | Runtime | ✓ | 3.10+ | — |
| pyusb | USB I/O (Phase 1) | ✓ | 1.3.1 | — |
| libusb-package | libusb DLL (Phase 1, Windows) | ✓ | 1.0.26.1 | — |
| pytest | Testing | ✓ | 7.4.3 | — |
| questionary | Interaction (Phase 2) | ✓ | 1.10.0 | — |
| rich | TTY color (Phase 2) | ✓ | 13.7.0 | Plain text if unavailable (no blocker) |

**Missing dependencies:** None. All required libraries already present from Phase 1/2/3.

---

## Open Questions

1. **Exact XML element names and structure for D-03 fields**
   - What we know: CONTEXT.md D-03 lists semantic field names (e.g., "frequency", "voltage"); Phase 1 confirms `<serial_num>` and `<control_software_version>` as exact XML tags.
   - What's unclear: Do fields like "battery_id" appear as `<battery_id>` or `<batt_id>` or nested in `<battery><id>`? Do GPS fields nest under `<gps>` or are flat?
   - Recommendation: Planner must extract a representative full status XML from spr_sus_capture.json or real hardware before writing parse_extended_status(). If the capture/hardware is unavailable, create a synthesized fixture with all D-03 fields as flat top-level elements (conservative assumption).

2. **Field presence patterns across radio configurations**
   - What we know: Phase 1 fixture (frame_605_status) has only 4 elements; some fields are optional (GPS, battery).
   - What's unclear: Are certain network fields always present? Battery fields only on battery-powered models? Loaded Files fields always populated?
   - Recommendation: Per CONTEXT.md D-02, treat all fields except `<serial_num>` as optional. Test with fixture where some categories are completely absent (e.g., no GPS, no battery).

3. **space_vehicle_info cardinality**
   - What we know: Field name is "space_vehicle_info"; likely refers to GPS satellite count or list.
   - What's unclear: Is it a text field (`<space_vehicle_info>5</space_vehicle_info>`), a count, or a container with child elements?
   - Recommendation: Extract the element and handle both cases: if it has `.text`, return text; if it has children, count them or concatenate; if absent, return None. Document the behavior in the code comment.

4. **Frequency and other "simple" fields — units and format**
   - What we know: CONTEXT.md lists "frequency" as a curated field.
   - What's unclear: Is it in Hz, MHz, kHz? Is it "400.000000" or "400 MHz"? Raw or formatted?
   - Recommendation: Return the raw string value from XML (no coercion). Units/formatting are CLI presentation concerns, not parser responsibility. If units differ by radio model, that's a future enhancement (--all-fields flag or detailed view with unit notes).

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| Single-field extraction (serial_num only) | Multi-field categorical extraction | Phase 5 (2026-06) | Enables full radio state visibility; supports monitoring and diagnostics without --debug |
| Monolithic parse_status() for all fields | Separate parse_extended_status() new function | Phase 5 design choice | Backward-compatible; Phase 1 code unchanged; Phase 5 can call either |

**Deprecated/outdated:**
- None. Phase 5 is additive; no prior code removed or superseded.

---

## Sources

### Primary (HIGH confidence)
- **Phase 1 protocol.py**: Existing `parse_status()` function (lines 162-187); proven pattern for ElementTree extraction, leading-zero preservation, mandatory field validation.
- **Phase 1 01-RESEARCH.md**: Verified protocol facts (EP 0x04/0x84, message types, CDC handshake), frame structure from spr_prog_capture.json.
- **CONTEXT.md D-03**: Curated field list (30+ fields across 7 categories) — definitive for Phase 5 scope.
- **conftest.py frame_605_status fixture**: Byte-exact status XML with serial_num, control_software_version, ipl_software_version (249 bytes); authoritative current format.

### Secondary (MEDIUM confidence)
- **CONTEXT.md D-01/D-02**: Output format requirements (compact + detailed, unavailable vs error) — validated against Phase 2 patterns.
- **Phase 2 UI-SPEC / upload_ui.py**: NO_COLOR and non-TTY handling; `make_console()` helper; reusable for Phase 5 detailed output.
- **Phase 3 protocol.py**: Graceful error handling (ValueError for missing critical fields, None for optional); pattern proven in verify() flow.

### Tertiary (LOW confidence)
- Field names and XML structure for Battery, GPS, RF, Loaded Files, Audio categories — assumed from CONTEXT.md D-03 semantic names without capture verification (Pitfall 2 flag). Planner must verify exact XML tags before implementation.

---

## Metadata

**Confidence breakdown:**
- Standard stack: **HIGH** — All Phase 1/2/3 libraries confirmed in pyproject.toml; no new dependencies.
- Architecture (parse_extended_status pattern): **HIGH** — Direct extension of Phase 1 proven parse_status() pattern; ElementTree and None handling already validated.
- Field extraction (exact XML element names): **MEDIUM** — CONTEXT.md D-03 provides semantic list; exact XML tags must be verified from capture or hardware.
- CLI integration (--detailed flag, output grouping): **HIGH** — Phase 2 patterns (NO_COLOR, isatty) proven; argparse extension straightforward.
- Common pitfalls: **HIGH** — Based on Phase 1/2/3 lessons (optional field handling, leading-zero preservation, TTY detection).

**Research date:** 2026-06-09
**Valid until:** 2026-06-30 (3 weeks; XML structure unlikely to change; field list per locked CONTEXT.md D-03)
**Refresh triggers:** If real hardware captures new XML structure or CONTEXT.md D-03 field list is updated post-research.
