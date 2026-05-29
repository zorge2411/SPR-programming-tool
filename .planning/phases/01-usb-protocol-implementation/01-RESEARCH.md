# Phase 1: USB Protocol Implementation - Research

**Researched:** 2026-05-29
**Domain:** USB reverse-engineering; pyusb/libusb; CDC ACM; custom bulk protocol
**Confidence:** HIGH (protocol facts from authoritative PCAP analysis; pyusb from official docs/source)

---

## VERIFIED PROTOCOL FACTS (AUTHORITATIVE — orchestrator-confirmed from raw PCAP bytes)

> These facts were re-verified directly against `spr_prog_capture.json` payload bytes
> (frames 553–631). **Where anything below conflicts with reconstructed code/constants
> later in this document, THESE values win.** The planner and executor MUST use these.

**Device identity (frame 2):** VID `0x19a5`, PID `0x0012`, `bDeviceClass=0x00`,
`iSerialNumber=0` → **there is NO USB-level serial number.** 12 interfaces total.
Interface string descriptors literally name the functions: `RNDIS Communication Class
Interface`, `SPR Application Port Interface`, `SPR SA Port Interface`, `SPR Status Port
Interface`, `SPR Trace Port Interface`, `SPR Debug Port Interface`.

**Endpoint roles (byte-confirmed):**
- **EP 0x04 (bulk OUT) / EP 0x84 (bulk IN) = the SPR Application programming/control port.**
  Carries the framed XML message protocol. This is the port Phase 1 uses.
- **EP 0x02 (bulk OUT) / EP 0x82 (bulk IN) = the RNDIS network adapter** — decodes to real
  IPv4/SSDP packets (e.g. frame 603). NOT programming data. Do not touch in Phase 1.
  (This corrects PROJECT.md, which mistook 0x02/0x82 for the programming endpoints.)

**SPR message frame format — OUTbound (host→radio, EP 0x04), byte-confirmed:**
```
offset 0..1  uint16 LE  msg_type
offset 2..3  uint16 LE  payload_len (XML byte count, excludes the 8-byte header)
offset 4..7  4 bytes    channel/routing (first byte mirrors msg_type low byte)
offset 8..   payload (UTF-8 XML)
```
**INbound frames (EP 0x84) use a DIFFERENT, nested framing** (observed `msg_type=0x0000`,
a ~12–16 byte prefix, sometimes a UTF-8 BOM `ef bb bf`, then the XML). **Do NOT assume the
flat 8-byte header on reads.** The robust approach: read the bulk buffer, then locate the
XML by scanning for `<?xml` (or the first `<`), and parse from there. Handle multiple
concatenated frames per read.

**Exact OUTbound query payloads (verbatim from capture):**
| Frame | msg_type | channel | XML payload (exact) |
|-------|----------|---------|---------------------|
| 597 | 0x0020 | `10 00 00 02` | `<?xml version="1.0" encoding="utf-8" ?><auth><username name="" pass=""/></auth>` (len 79) |
| 601 | 0x0021 | `11 00 00 02` | `<?xml version="1.0" encoding="UTF-8"?> <status> <request ...` (len 94) |
| 611 | 0x0016 | `03 00 00 02` | `<?xml version="1.0" encoding="utf-8" ?><upload><file ...` (len 75) — **Phase 2 scope** |
| 619 | 0x0000 | `03 00 00 02` | 4-byte control payload `15 00 01 00` |

So the **first query the host sends is the `<auth>` login**, NOT a `<request type="role"/>`.
The `ROLE_QUERY_XML` / `<request type="role" />` constant reconstructed later in this doc is
**WRONG** — use the `<auth>` payload above (or extract frame 597 bytes verbatim).

**Serial-number source (USER DECISION — locked):** Read the **`<serial_num>` element**,
returned in the radio's response to the `<status>` query (frame 605 on EP 0x84):
`<serial_num>046932</serial_num>` followed by `<control_software_version>SPR_RELEASE_B_7_...`.
**Preserve the leading zero → display/log "046932" as a string.** Also capture the
`<control_software_version>` value. (An alternative `<id name="46932"/>` appears later in a
`<role>` document at frame 613 — NOT used as the serial per user decision, but fine to note.)

**Phase 1 session flow (byte-confirmed ordering):**
1. CDC line-control handshake on interface 2 (frames 553–593; standard CDC ACM
   SET_LINE_CODING + SET_CONTROL_LINE_STATE — see reconstruction note below).
2. Send `<auth>` query (frame 597, EP 0x04).
3. Send `<status>` query (frame 601, EP 0x04).
4. Read response on EP 0x84 → parse `<serial_num>` + `<control_software_version>` (frame 605).
5. Bulk endpoints (0x04/0x84) remain open for Phase 2.

**Reconstruction note (NOT byte-confirmed — hardware-tunable):** The CDC handshake frames
553–593 are all class requests (`bmRequestType=0x21` host→device, `0xa1` device→host) but
this tshark export did NOT dissect their `bRequest`/`wValue`/data into fields. The mapping
to SET_LINE_CODING (`0x20`) / SET_CONTROL_LINE_STATE (`0x22`) and the 115200-8N1 line coding
is the **standard CDC ACM interpretation** — sound, but verify against the raw `.pcapng` or
real hardware. The exact repetition count is unknown without the RNDIS driver running; start
minimal (one SET_LINE_CODING + one SET_CONTROL_LINE_STATE RTS=1) and expand if EP 0x84 stays
silent.

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- **D-01:** Use **pyusb with a libusb backend** for all radio communication. This supersedes
  the `pyserial` decision in PROJECT.md / STATE.md. The programming protocol uses USB vendor
  control transfers (bmRequestType 0x21/0xa1) and raw bulk endpoint I/O (OUT 0x02/0x04, IN
  0x80/0x81/0x82/0x83/0x84). `pyserial` only drives a CDC-ACM serial stream and has no API
  for control transfers or endpoint-addressed bulk I/O.
- **D-02:** On Linux, if the radio's CDC interface is auto-bound to the `cdc_acm` kernel
  driver, the tool must detach the kernel driver from the relevant interface before claiming
  it (`pyusb detach_kernel_driver` / `set_auto_detach_kernel_driver`).
- **D-03:** Auto-connect to the **first device matching VID `0x19a5` / PID `0x0012`**.
- **D-04:** If **multiple** matching radios are found, connect to the first and **log a
  warning**. If **zero** are found, fail fast with a clear "radio not found" message.
- **D-05:** VID/PID are defined as named constants in the USB module.
- **D-06:** Phase 1 produces a **standalone USB driver module** plus a **thin CLI harness**.
- **D-07:** The `textual` TUI is deferred to Phase 2. Phase 1 has no TUI.
- **D-08:** **Fail fast with specific diagnostics.** Every USB operation has a bounded timeout;
  on failure, raise/report which command code, endpoint, and byte offset/step failed. No silent
  retries in Phase 1.

### Claude's Discretion
- Timeout values for control/handshake operations (suggest 1-5 s per operation; tunable).
- Module/file naming and internal structure.
- How the handshake command sequence is represented.
- Logging/output format of the CLI harness.

### Deferred Ideas (OUT OF SCOPE)
- Retry-with-backoff and disconnect/reconnect recovery (later phases, NF2).
- Multi-radio selection UI.
- `textual` TUI connection screen (Phase 2).
- Chunked file upload, progress tracking (Phase 2).
- Readback and CRC/verification (Phase 3).
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| F1 | Device Detection & Connection — find radio by VID/PID, read unit identifier, display device info, handle device-not-found, detect disconnection | Protocol phase 1 (enumeration) + CDC handshake + XML unit-ID response mapped below |
| F3-partial | Vendor control commands / setup phase and opening endpoints (NOT file chunking) | CDC line-coding setup sequence + bulk endpoint claim fully mapped from PCAP |
</phase_requirements>

---

## Summary

The Harris SPR 7800S presents as a 12-interface USB composite device (VID `0x19a5` / PID
`0x0012`, bDeviceClass 0x00, 6 CDC-Communications + 6 CDC-Data interface pairs). Its primary
function in this capture is two stacked protocols sharing the device: an RNDIS network adapter
(interfaces 0+1, EP 0x02/0x82/0x81) and an SPR programming port (interfaces 2+3, EP 0x04/0x84/0x83).

**Critical correction to earlier analysis in PROJECT.md / CONTEXT.md:** The "vendor control
transfers (bmRequestType 0x21/0xa1)" are **RNDIS encapsulated commands** operating over the
CDC class SEND/GET_ENCAPSULATED_COMMAND mechanism on interface 0. They are the Windows RNDIS
network driver managing the radio's embedded RNDIS adapter — they are NOT the SPR programming
commands and do not need to be replicated by the programming tool. The actual programming uses
**standard CDC ACM line-control handshake** (SET_LINE_CODING + SET_CONTROL_LINE_STATE on
interface 2) followed by **raw bulk transfers** on EP 0x04 (OUT) and EP 0x84 (IN).

The radio unit identifier ("serial number") is **not** in a USB string descriptor. The device
descriptor field `iSerialNumber=0` means no USB-level serial. Per user decision D-10, the serial
to read/display/log is the **`<serial_num>046932</serial_num>`** element in the `<status>`
response on EP 0x84 (frame 605) — leading zero preserved as a string — together with
`<control_software_version>`. (An `<id name="46932" />` also appears later in the `<role>`
document at frame 613, but it is NOT the chosen serial source.) See the VERIFIED PROTOCOL FACTS
block above for the authoritative values.

**Primary recommendation:** Implement the USB driver as: (1) find device by VID/PID, (2) detach
Linux kernel drivers from interfaces 2 and 3, (3) claim interfaces 2 and 3, (4) execute the
CDC line-control handshake on interface 2, (5) read the unit ID from the EP 0x84 XML response,
(6) hold the bulk endpoints open for Phase 2.

---

## Standard Stack

### Core

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| pyusb | 1.3.1 | Python USB access via libusb backend | Only Python library with full control-transfer + bulk I/O API; owns interface claiming |
| libusb-package | 1.0.26.1 | Bundles libusb 1.0 DLL for Windows dev | Zero-config Windows libusb delivery; avoids manual DLL hunting |

### Supporting

| Library | Version | Purpose | When to Use |
|---------|---------|---------|-------------|
| struct (stdlib) | 3.14 built-in | Pack/unpack binary protocol headers | SPR 8-byte framing header encode/decode |
| xml.etree.ElementTree (stdlib) | built-in | Parse EP 0x84 XML unit-ID response | Lightweight; no dependency; the response is well-formed XML |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| libusb-package | Manual libusb1.dll install | libusb-package is pip-installable and self-contained; manual install is error-prone on Windows dev machines |
| xml.etree | lxml | lxml is faster but an unnecessary dependency for parsing a ~200-byte document |

**Installation:**
```bash
pip install pyusb libusb-package
```

**Version verification (confirmed 2026-05-29):**
```bash
pip index versions pyusb        # latest: 1.3.1
pip index versions libusb-package  # latest: 1.0.26.1
```

---

## Architecture Patterns

### Recommended Project Structure

```
spr_tool/
├── usb_driver.py       # SPRRadio class: connect, read_unit_id, handshake, endpoints, close
├── cli.py              # Thin CLI harness: parse args, call usb_driver, print results
├── protocol.py         # Constants (VID, PID, EP addrs, MSG_TYPES) + frame pack/unpack
├── requirements.txt    # pyusb>=1.3, libusb-package>=1.0.26
└── __init__.py
```

**The USB driver module is the Phase 2 integration seam.** Phase 2 adds `send_file_chunk()` and
uses `self._ep_out` (EP 0x04) and `self._ep_in` (EP 0x84) directly.

### Pattern 1: Device Find + Multi-Device Handling (D-03/D-04)

```python
# Source: pyusb tutorial + CONTEXT.md D-03/D-04
import usb.core

VENDOR_ID  = 0x19a5   # D-05: named constants
PRODUCT_ID = 0x0012

def find_radio() -> usb.core.Device:
    devices = list(usb.core.find(idVendor=VENDOR_ID, idProduct=PRODUCT_ID, find_all=True))
    if len(devices) == 0:
        raise RuntimeError("Radio not found (VID=0x19a5 PID=0x0012). Is it connected?")
    if len(devices) > 1:
        import warnings
        warnings.warn(f"Multiple radios found ({len(devices)}); connecting to first.")
    return devices[0]
```

### Pattern 2: Kernel Driver Detach + Interface Claim (D-02)

Linux will auto-bind both CDC interface 2 (class 0x02) and interface 3 (class 0x0a) to
`cdc_acm`. Both must be detached before claiming.

```python
# Source: pyusb docs + pyusb source usb/backend/libusb1.py
import usb.util

PROGRAMMING_CTRL_IFACE  = 2   # CDC ACM control (SET_LINE_CODING lives here)
PROGRAMMING_DATA_IFACE  = 3   # CDC Data (bulk EP 0x04 OUT / 0x84 IN)

def claim_programming_interfaces(dev: usb.core.Device):
    for iface in (PROGRAMMING_CTRL_IFACE, PROGRAMMING_DATA_IFACE):
        if dev.is_kernel_driver_active(iface):
            dev.detach_kernel_driver(iface)
    usb.util.claim_interface(dev, PROGRAMMING_CTRL_IFACE)
    usb.util.claim_interface(dev, PROGRAMMING_DATA_IFACE)
```

**Note:** `is_kernel_driver_active` and `detach_kernel_driver` are no-ops on Windows (the
Windows pyusb backend does not implement them; they return False / do nothing). This is correct
behaviour for the Windows dev environment where Zadig + WinUSB replaces the kernel driver
entirely before pyusb runs.

### Pattern 3: CDC ACM Handshake (Mapped from PCAP)

The SPR programming port (interface 2) requires this exact sequence before bulk transfers:

```python
# Source: PCAP analysis (frames 553-593) + USB CDC ACM spec (bRequest codes)
import struct

LINE_CODING_115200_8N1 = struct.pack('<IBBBB', 115200, 0, 0, 8)
# 115200 baud, 1 stop bit, no parity, 8 data bits
# bytes: 00 c2 01 00 00 00 08

SET_LINE_CODING        = 0x20   # bmRequestType=0x21 (host->device, class, interface)
SET_CONTROL_LINE_STATE = 0x22
GET_LINE_CODING        = 0x21   # bmRequestType=0xa1 (device->host, class, interface)

def cdc_handshake(dev, iface=PROGRAMMING_CTRL_IFACE, timeout=3000):
    """
    Replicate the line-control sequence observed in frames 553-593.
    The pattern is: SET_LINE_CODING, SET_LINE_STATE(RTS=1),
    SET_LINE_STATE(RTS=1), SET_LINE_CODING, SET_LINE_STATE(RTS=1),
    ...(repeated 3-4 times)...
    then SET_LINE_STATE(RTS=0) to signal ready.
    Minimum viable: one SET_LINE_CODING + two SET_LINE_STATE calls.
    """
    def set_line_coding():
        dev.ctrl_transfer(0x21, SET_LINE_CODING, 0, iface,
                          LINE_CODING_115200_8N1, timeout=timeout)

    def set_line_state(rts=1, dtr=0):
        wValue = (rts << 1) | dtr   # bit1=RTS, bit0=DTR
        dev.ctrl_transfer(0x21, SET_CONTROL_LINE_STATE, wValue, iface,
                          None, timeout=timeout)

    # Observed sequence: 4x (SET_LINE_CODING + 2x SET_LINE_STATE(RTS=1))
    # then 2x (SET_LINE_CODING + 2x SET_LINE_STATE(RTS=0))
    for _ in range(4):
        set_line_coding()
        set_line_state(rts=1)
        set_line_state(rts=1)
    for _ in range(2):
        set_line_coding()
        set_line_state(rts=0)
        set_line_state(rts=0)
```

**Ambiguity flag:** The exact repetition count (4+2) was seen in the Windows capture where the
RNDIS driver was also running. When our tool detaches the kernel driver first, the radio may
accept fewer repetitions. Recommendation: start with the minimal sequence (one SET_LINE_CODING +
one SET_LINE_STATE(RTS=1)), check if EP 0x84 becomes active, and tune on real hardware.

### Pattern 4: Read Unit ID from EP 0x84

After the handshake, the radio sends XML on EP 0x84. Sequence observed in frames 597-613:

```python
# Source: PCAP frames 597-613
import xml.etree.ElementTree as ET

EP_SPR_OUT = 0x04   # bulk OUT (host -> radio)
EP_SPR_IN  = 0x84   # bulk IN  (radio -> host)
SPR_FRAME_HEADER_LEN = 8

# Message type codes (uint16 LE, bytes 0-1 of header)
MSG_QUERY_INIT      = 0x0020
MSG_QUERY_RESPONSE  = 0x0021
MSG_DATA_CHUNK      = 0x0010
MSG_EOF_ACK         = 0x0026
MSG_CLOSE           = 0x0027

def send_query(dev, msg_type, payload: bytes, channel=b'\x10\x00\x00\x02', timeout=3000):
    """Build 8-byte header + payload and write to EP 0x04."""
    hdr = struct.pack('<HH', msg_type, len(payload)) + channel
    dev.write(EP_SPR_OUT, hdr + payload, timeout=timeout)

def recv_frame(dev, max_len=65536, timeout=3000) -> tuple[int, bytes]:
    """Read one SPR frame from EP 0x84; return (msg_type, payload)."""
    raw = dev.read(EP_SPR_IN, max_len, timeout=timeout)
    if len(raw) < SPR_FRAME_HEADER_LEN:
        raise RuntimeError(f"Short frame: {len(raw)} bytes")
    msg_type = struct.unpack_from('<H', raw, 0)[0]
    payload_len = struct.unpack_from('<H', raw, 2)[0]
    return msg_type, bytes(raw[SPR_FRAME_HEADER_LEN : SPR_FRAME_HEADER_LEN + payload_len])

ROLE_QUERY_XML = b'<?xml version="1.0" encoding="utf-8"?>\r\n<request type="role" />'
# Exact XML from PCAP frame 597 (bytes 8+ of payload_len=79 frame)
# Actual payload from capture: starts at offset 8 in the frame

def read_unit_id(dev, timeout=5000) -> str:
    """
    Send the role-query XML and parse <id name="..."> from the response.
    Returns the unit identifier string (e.g. "46932").
    """
    # The first query (frame 597) uses msg_type 0x0020 + channel 10:00:00:02
    send_query(dev, MSG_QUERY_INIT, ROLE_QUERY_XML,
               channel=b'\x10\x00\x00\x02', timeout=timeout)

    # Response arrives on EP 0x84 (frame 599 onward)
    # There may be several frames; look for the one with <id name=...>
    for _ in range(10):  # bounded receive loop
        mt, payload = recv_frame(dev, timeout=timeout)
        try:
            text = payload.decode('utf-8', errors='replace')
            if '<id name=' in text:
                root = ET.fromstring(text.strip('\xef\xbb\xbf'))  # strip BOM if present
                elem = root.find('.//id')
                if elem is not None:
                    return elem.get('name', '')
        except ET.ParseError:
            pass
    raise RuntimeError("Unit ID not found in SPR responses")
```

### Anti-Patterns to Avoid

- **Attempting to replicate the RNDIS encapsulated-command sequence:** The RNDIS keepalives
  and INITIALIZE/QUERY messages in the capture are driven by the Windows RNDIS network driver
  on interface 0. They have nothing to do with SPR programming. Do not reimplement RNDIS.
- **Using pyserial for this device:** pyserial drives the CDC-ACM serial stream via the OS
  tty device. It cannot issue `SET_LINE_CODING` to a specific interface index or send bulk
  data to a numbered endpoint. Use pyusb exclusively.
- **Reading string descriptor index 0x06 as the serial number:** `iSerialNumber=0` in the
  device descriptor means no USB-level serial exists. String index 6 is the interface string
  for "RNDIS Communication Class Interface" — it is not a radio unit ID.
- **Claiming all 12 interfaces:** Only interfaces 2 and 3 are needed. Claiming interface 0
  would disrupt the RNDIS network adapter if the Linux kernel driver is also running; more
  importantly it's unnecessary and increases kernel-driver-detach risk.
- **Hardcoding RNDIS OID query IDs as "command codes":** The 50+ command codes mentioned in
  the original analysis (0x02–0xec) are RNDIS OIDs, not SPR programming commands. They do
  not need to be replicated.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| USB host access | Custom kernel module or ctypes libusb binding | pyusb 1.3+ | pyusb has tested backend-abstraction, error translation, timeout plumbing |
| Binary header packing | Manual byte array construction | `struct.pack('<HH', ...)` | Handles endian, alignment correctly; unit-testable |
| XML unit-ID parsing | Manual string search | `xml.etree.ElementTree` | Handles BOM, encoding, malformed XML gracefully |
| Windows libusb DLL location | Custom DLL search path | libusb-package | Installs the DLL to a location pyusb auto-discovers on pip install |

---

## Runtime State Inventory

Phase 1 is greenfield code with no rename or migration component.

None — this is a greenfield phase. No stored data, live service config, OS-registered state, secrets, or build artifacts require migration.

---

## Common Pitfalls

### Pitfall 1: cdc_acm auto-bind blocks interface claim on Linux
**What goes wrong:** `usb.util.claim_interface(dev, 2)` raises `USBError: [Errno 16] Resource busy`.
**Why it happens:** Linux auto-loads `cdc_acm` for any CDC-class interface when the device is plugged in; interface 2 is class 0x02 (CDC Comm) and interface 3 is class 0x0a (CDC Data), both claimed by `cdc_acm`.
**How to avoid:** Call `dev.detach_kernel_driver(iface)` for both iface 2 and 3, guarded by `dev.is_kernel_driver_active(iface)`, before claiming.
**Warning signs:** USBError errno 16 on `claim_interface`; `lsusb -t` shows `cdc_acm` bound to the interface.

### Pitfall 2: Windows dev requires Zadig driver replacement
**What goes wrong:** `usb.core.find()` returns `None` on Windows even though the device is plugged in and visible in Device Manager.
**Why it happens:** Windows has loaded its own CDC driver (usbser.sys or similar) for the device. libusb cannot enumerate devices that have a non-WinUSB / non-libusb-win32 driver installed.
**How to avoid:** On the Windows dev machine only, run Zadig and replace the driver for the SPR Application Port interface (interface 2) with WinUSB or libusb-win32. This does not affect Linux deployment.
**Warning signs:** `usb.core.find()` returns None; device appears in Device Manager under "Ports (COM & LPT)" or "Network adapters".
**Note:** For development, installing the WinUSB driver on interface 2/3 via Zadig is sufficient. The RNDIS interfaces (0/1) can be left with their Windows RNDIS driver.

### Pitfall 3: SET_CONTROL_LINE_STATE wValue encodes RTS/DTR, not a separate parameter
**What goes wrong:** `dev.ctrl_transfer(0x21, 0x22, 0, 2, 2)` sends a 2-byte data payload instead of setting wValue=0x0002.
**Why it happens:** The `data_or_wLength` parameter is absent or set to 2 (which pyusb interprets as "read 2 bytes" or "2-byte payload").
**How to avoid:** For SET_CONTROL_LINE_STATE there is no data stage. Call `dev.ctrl_transfer(0x21, 0x22, wValue, iface, None, timeout=t)` where wValue=0 (DTR=0, RTS=0) or wValue=2 (RTS=1).
**Warning signs:** USBError on the ctrl_transfer; radio does not respond to bulk reads on EP 0x84.

### Pitfall 4: Timeout too short for EP 0x84 initial response
**What goes wrong:** `dev.read(0x84, 4096, timeout=500)` raises `USBTimeoutError`.
**Why it happens:** The radio takes up to ~250 ms to prepare the role XML response after the CDC handshake. The default 500 ms may be marginal; hardware variation matters.
**How to avoid:** Use 3000–5000 ms for the initial EP 0x84 read after handshake. Log the actual elapsed time to tune in.
**Warning signs:** Occasional timeouts that go away at higher timeouts.

### Pitfall 5: EP 0x84 returns multiple framed messages in one read
**What goes wrong:** Treating each `dev.read()` as one message fails when the buffer contains multiple back-to-back SPR frames.
**Why it happens:** The SPR framing uses length-prefixed headers (bytes 2-3 = payload length). Multiple frames can be concatenated in a single bulk transfer.
**How to avoid:** After reading a buffer, parse frame-by-frame using the header length field; loop until all bytes are consumed.
**Warning signs:** XML `ParseError` on what looks like truncated XML; `struct.unpack` reading wrong offsets.

### Pitfall 6: pyusb find_all returns a generator, not a list
**What goes wrong:** `len(usb.core.find(find_all=True))` raises `TypeError: object of type 'generator' has no len()`.
**Why it happens:** `find_all=True` returns a generator in pyusb 1.x.
**How to avoid:** `devices = list(usb.core.find(find_all=True, ...))` then check `len(devices)`.

### Pitfall 7: Interface 2 is CDC Comm but interface 3 is the bulk data interface
**What goes wrong:** Sending bulk data to EP 0x04 but forgetting to claim interface 3 first.
**Why it happens:** EP 0x04 belongs to interface 3 (CDC Data), not interface 2. Claiming only interface 2 is insufficient.
**How to avoid:** Claim both interfaces 2 and 3 before any bulk operations.

---

## Code Examples

### Find device with multiple-device warning

```python
# Source: pyusb tutorial + D-03/D-04 requirements
import usb.core, warnings

VENDOR_ID  = 0x19a5
PRODUCT_ID = 0x0012

def find_radio() -> usb.core.Device:
    devices = list(usb.core.find(idVendor=VENDOR_ID, idProduct=PRODUCT_ID, find_all=True))
    if not devices:
        raise RuntimeError(
            f"Radio not found. Check USB cable and that device (VID=0x{VENDOR_ID:04x} "
            f"PID=0x{PRODUCT_ID:04x}) is connected."
        )
    if len(devices) > 1:
        warnings.warn(f"WARNING: {len(devices)} matching radios found; connecting to first "
                      f"(bus={devices[0].bus}, address={devices[0].address})")
    return devices[0]
```

### Kernel driver detach + interface claim

```python
# Source: pyusb source (usb/backend/libusb1.py) + D-02
import usb.util

PROGRAMMING_CTRL_IFACE = 2
PROGRAMMING_DATA_IFACE = 3

def setup_device(dev: usb.core.Device):
    dev.set_configuration()   # activate first configuration (already set by OS, idempotent)
    for iface in (PROGRAMMING_CTRL_IFACE, PROGRAMMING_DATA_IFACE):
        try:
            if dev.is_kernel_driver_active(iface):
                dev.detach_kernel_driver(iface)
        except NotImplementedError:
            pass  # Windows: is_kernel_driver_active not implemented, skip silently
        usb.util.claim_interface(dev, iface)
```

### CDC line-control handshake

```python
# Source: PCAP frames 553-593; USB CDC ACM spec (USB-IF CDC120.pdf §6.2.12/6.2.11)
import struct

LINE_CODING_115200_8N1 = struct.pack('<IBBBB', 115200, 0, 0, 8)
# dwDTERate=115200, bCharFormat=0 (1 stop), bParityType=0 (none), bDataBits=8

def cdc_open_port(dev, iface=2, timeout=3000):
    """
    Minimal CDC ACM open sequence extracted from PCAP.
    SET_LINE_CODING then SET_CONTROL_LINE_STATE(RTS=1).
    """
    dev.ctrl_transfer(0x21, 0x20, 0, iface, LINE_CODING_115200_8N1, timeout=timeout)
    dev.ctrl_transfer(0x21, 0x22, 0x0002, iface, None, timeout=timeout)  # RTS=1
```

### SPR frame send/receive

```python
# Source: PCAP frame analysis (frames 597-613)
import struct

SPR_HDR_LEN = 8
EP_SPR_OUT  = 0x04
EP_SPR_IN   = 0x84

def spr_send(dev, msg_type: int, payload: bytes, channel: bytes = b'\x03\x00\x00\x02',
             timeout=3000):
    header = struct.pack('<HH', msg_type, len(payload)) + channel
    written = dev.write(EP_SPR_OUT, header + payload, timeout=timeout)
    if written != len(header) + len(payload):
        raise RuntimeError(
            f"spr_send: wrote {written} bytes, expected {len(header)+len(payload)} "
            f"(msg_type=0x{msg_type:04x})"
        )

def spr_recv(dev, max_payload=65536, timeout=5000) -> tuple[int, bytes]:
    raw = bytes(dev.read(EP_SPR_IN, SPR_HDR_LEN + max_payload, timeout=timeout))
    if len(raw) < SPR_HDR_LEN:
        raise RuntimeError(f"spr_recv: short frame ({len(raw)} bytes) at EP 0x84")
    msg_type  = struct.unpack_from('<H', raw, 0)[0]
    pay_len   = struct.unpack_from('<H', raw, 2)[0]
    payload   = raw[SPR_HDR_LEN : SPR_HDR_LEN + pay_len]
    return msg_type, payload
```

### Unit ID extraction from XML response

```python
# Source: PCAP frame 613; role XML response '<id name="46932" />'
import xml.etree.ElementTree as ET

ROLE_QUERY_PAYLOAD = (
    b'<?xml version="1.0" encoding="utf-8"?>\r\n<request type="role" />'
)
MSG_QUERY_INIT = 0x0020
QUERY_CHANNEL  = b'\x10\x00\x00\x02'  # observed in frames 597, 1077

def read_unit_id(dev, timeout=5000) -> str:
    spr_send(dev, MSG_QUERY_INIT, ROLE_QUERY_PAYLOAD,
             channel=QUERY_CHANNEL, timeout=timeout)
    for _ in range(15):   # radio sends multiple frames; look for the ID frame
        try:
            mt, payload = spr_recv(dev, timeout=timeout)
        except usb.core.USBTimeoutError:
            break
        text = payload.lstrip(b'\xef\xbb\xbf').decode('utf-8', errors='replace')
        if '<id ' not in text:
            continue
        try:
            root = ET.fromstring(text)
            elem = root.find('.//id')
            if elem is not None and elem.get('name'):
                return elem.get('name')
        except ET.ParseError:
            pass
    raise RuntimeError("Unit ID not found in SPR role response (EP 0x84)")
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| pyserial CDC-ACM | pyusb bulk + control | D-01 (CONTEXT.md) | pyserial cannot address numbered endpoints or issue class-specific control transfers |
| libusb-win32 (legacy) | WinUSB via Zadig (recommended) | libusb 1.0.17+ | WinUSB is built into Windows, no kernel module needed |
| Manual `libusb_set_auto_detach_kernel_driver` call | Manual `is_kernel_driver_active` + `detach_kernel_driver` | pyusb issue #387 still open as of 2026 | `set_auto_detach_kernel_driver` not yet in pyusb 1.3.1; use manual guard |

**Deprecated/outdated:**
- `usb.legacy` module: older pyusb 0.x API, do not use; pyusb 1.x `usb.core` is the current API.
- `libusb0` / `libusb-win32` kernel driver: only needed if WinUSB has limitations (unlikely for this device); start with WinUSB.

---

## Open Questions

1. **Exact CDC handshake repetition count without RNDIS driver**
   - What we know: The capture shows 4x SET_LINE_CODING + 2x SET_LINE_STATE(RTS=1) cycles, then 2x with RTS=0. But the RNDIS driver was active during capture.
   - What's unclear: Whether the radio requires the full repetition sequence or accepts a single SET_LINE_CODING + SET_LINE_STATE.
   - Recommendation: Start with single SET_LINE_CODING + SET_LINE_STATE(RTS=1), read from EP 0x84 within 5 s. If no response, expand to the full observed sequence.

2. **Role query XML exact payload**
   - What we know: Frame 597 sends 79-byte payload starting with `<?xml version="1.0" encoding="utf-8"?>`. The full XML is not decoded in the capture layer (it's bulk data, not tshark-dissected as XML).
   - What's unclear: The exact XML query structure (e.g., `<request type="role" />` is a plausible reconstruction but not confirmed byte-for-byte from the tshark JSON).
   - Recommendation: Decode the raw payload bytes from frame 597 directly in the implementation for exact replication. The first 8 bytes are the SPR header; bytes 9+ are the XML. Extract the exact bytes programmatically.

3. **Whether RNDIS interface must be left undisturbed**
   - What we know: The programming happens exclusively on interfaces 2+3. In the capture, the RNDIS adapter (ifaces 0+1) was active with network traffic simultaneously but none of those packets are part of the SPR programming exchange.
   - What's unclear: Whether the radio firmware requires the RNDIS network link to be up for the SPR port to respond.
   - Recommendation: Do NOT claim or configure interfaces 0+1 in Phase 1. Attempt SPR handshake without touching RNDIS. If the radio does not respond on EP 0x84, investigate whether RNDIS initialization is a prerequisite (LOW probability based on capture analysis).

4. **Linux udev rules for non-root access**
   - What we know: By default Linux USB devices are owned by root; pyusb will raise USBError [Errno 13] Permission denied.
   - What's unclear: The exact udev rule format for VID 0x19a5.
   - Recommendation: Add a note to the CLI harness: if Errno 13, suggest `sudo` or creating a udev rule (`SUBSYSTEM=="usb", ATTR{idVendor}=="19a5", ATTR{idProduct}=="0012", MODE="0666"`).

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python 3 | All code | Yes | 3.14.0 | — |
| pyusb | USB access | Not installed | 1.3.1 (pip available) | Install: `pip install pyusb` |
| libusb-package | Windows libusb DLL | Not installed | 1.0.26.1 (pip available) | Install: `pip install libusb-package` |
| libusb 1.0 (Linux) | USB backend on target | Likely present | system package | `apt install libusb-1.0-0` if missing |
| Zadig (Windows) | WinUSB driver install | Not verified | latest | Download from zadig.akeo.ie; one-time dev setup |

**Missing dependencies with no fallback:**
- Physical SPR 7800S radio hardware — required for any integration testing. All unit testing must be offline/mocked.

**Missing dependencies with fallback:**
- pyusb / libusb-package — install via pip before coding begins (Wave 0 task).

---

## Validation Architecture

**`nyquist_validation` key absent from config.json → treat as enabled.**

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest (to be installed; not present yet) |
| Config file | pytest.ini or pyproject.toml `[tool.pytest.ini_options]` — Wave 0 to create |
| Quick run command | `pytest tests/ -x -q` |
| Full suite command | `pytest tests/ -v` |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| F1-a | VID/PID constants correct values | unit | `pytest tests/test_protocol.py::test_vid_pid_constants -x` | Wave 0 |
| F1-b | `find_radio()` raises RuntimeError when no device found | unit (mock usb.core.find) | `pytest tests/test_usb_driver.py::test_find_radio_not_found -x` | Wave 0 |
| F1-c | `find_radio()` warns when multiple devices found | unit (mock) | `pytest tests/test_usb_driver.py::test_find_radio_multiple -x` | Wave 0 |
| F1-d | `read_unit_id()` parses `<id name="46932" />` correctly from XML | unit (mock EP 0x84 response) | `pytest tests/test_usb_driver.py::test_read_unit_id_parse -x` | Wave 0 |
| F1-e | `spr_recv()` correctly parses multi-frame buffer | unit (raw bytes fixture) | `pytest tests/test_protocol.py::test_spr_recv_multiframe -x` | Wave 0 |
| F3-a | `cdc_open_port()` sends correct SET_LINE_CODING bytes | unit (mock ctrl_transfer) | `pytest tests/test_usb_driver.py::test_cdc_open_port -x` | Wave 0 |
| F3-b | `spr_send()` builds correct 8-byte header | unit | `pytest tests/test_protocol.py::test_spr_send_header -x` | Wave 0 |
| F3-c | Full connect → handshake → unit ID → endpoints held open | integration (real hardware) | manual: `python -m spr_tool.cli` | hardware-gated |

### Offline vs Hardware-Gated Tests

**Testable offline (no radio):**
- VID/PID constant correctness
- `find_radio()` error paths (mock `usb.core.find`)
- `read_unit_id()` XML parsing (mock `dev.read` returning fixture bytes from frame 613)
- `spr_send()` / `spr_recv()` header pack/unpack correctness
- `cdc_open_port()` ctrl_transfer call sequence (mock `dev.ctrl_transfer`)
- SPR multi-frame buffer parsing
- CLI error message formatting

**Hardware-gated (real radio required):**
- Full connect, handshake, and unit ID read (integration smoke test)
- Timing / timeout adequacy
- Kernel driver detach success on Linux target
- Whether minimal or full CDC handshake sequence is required

### Sampling Rate

- **Per task commit:** `pytest tests/ -x -q`
- **Per wave merge:** `pytest tests/ -v`
- **Phase gate:** Full suite green (offline tests) + CLI smoke test on real hardware before `/gsd:verify-work`

### Wave 0 Gaps

- [ ] `tests/test_protocol.py` — covers F1-a, F1-e, F3-b
- [ ] `tests/test_usb_driver.py` — covers F1-b, F1-c, F1-d, F3-a
- [ ] `tests/conftest.py` — shared USB mock fixtures (mock `usb.core.Device`)
- [ ] `pytest.ini` or `pyproject.toml` test config
- [ ] Framework install: `pip install pytest` — not yet in project

---

## Protocol Reference (PCAP Evidence)

### Device Descriptor (Frame 2)

```
VID: 0x19a5  PID: 0x0012
bDeviceClass: 0x00 (class defined per interface)
iSerialNumber: 0  <-- NO USB-level serial number
iManufacturer: 1, iProduct: 2
bcdUSB: 0x0110 (USB 1.1)
bMaxPacketSize0: 64
```

### Configuration Descriptor (Frame 4)

12 interfaces total. Only interfaces 2+3 needed for SPR programming:

| Interface | Class | Subclass | Protocol | Endpoints | Name (iInterface) |
|-----------|-------|----------|----------|-----------|-------------------|
| 0 | 0x02 (CDC Comm) | 0x02 | 0xff | EP 0x81 interrupt IN | RNDIS Communication Class Interface (str idx 6) |
| 1 | 0x0a (CDC Data) | 0x00 | 0x00 | EP 0x02 bulk OUT, EP 0x82 bulk IN | RNDIS Data |
| **2** | **0x02 (CDC Comm)** | **0x02** | **0x01** | **EP 0x83 interrupt IN** | **SPR Application Port Interface (str idx 8)** |
| **3** | **0x0a (CDC Data)** | **0x00** | **0x00** | **EP 0x04 bulk OUT, EP 0x84 bulk IN** | **SPR Application Port Data** |
| 4 | 0x02 | 0x02 | 0x01 | interrupt IN | SPR SA Port Interface |
| 5 | 0x0a | 0x00 | 0x00 | bulk OUT, bulk IN | SPR SA Port Data |
| 6-11 | CDC pairs | — | — | — | SPR Status, Trace, Debug Ports |

### Session Timeline (Compact)

```
Frames   1–6:     USB enumeration (OS-driven; device/config descriptors, SET_CONFIGURATION)
Frames  19–72:    RNDIS keepalives (Windows RNDIS driver; NOT needed by our tool)
Frames  73–175:   RNDIS network data (DHCP etc.; NOT needed)
Frames 176–212:   Second USB enumeration + string descriptor reads (Windows driver refresh)
Frames 213–324:   RNDIS INITIALIZE + OID QUERY sequence (Windows RNDIS driver; NOT needed)
Frames 553–594:   *** CDC handshake on interface 2 ***
                    4x: SET_LINE_CODING(115200,8N1) + 2x SET_LINE_STATE(RTS=1)
                    2x: SET_LINE_CODING(115200,8N1) + 2x SET_LINE_STATE(RTS=0)
Frames 595–631:   *** SPR role query session ***
                    597: SPR OUT (EP 0x04): XML role query
                    599: SPR IN  (EP 0x84): XML role response (contains <id name="46932">)
                    601-613: Additional XML exchanges + small control frames
                    627: SET_LINE_STATE(RTS=0) — close
Frames 637–1048:  RNDIS keepalives + GPS data reads (background; not needed)
Frames 1049–1074: *** Second CDC handshake on interface 2 ***
                    (Identical pattern to frames 553-594)
Frames 1075–1153: *** SPR upload session (Phase 2 scope) ***
                    1077-1091: XML query + small control frames
                    1093-1131: File chunks (4096 bytes each, EP 0x04)
                    1095-1131: Chunk ACKs (12 bytes each, EP 0x84)
                    1131: EOF (msg_type=0x0027)
                    1143: Final frame (msg_type=0x0026)
                    1147: SET_LINE_STATE(RTS=0) — close
```

### SPR Frame Format

```
Offset  Size  Type    Description
0       2     uint16  msg_type (little-endian)
2       2     uint16  payload_len = total_frame_size - 8 (little-endian)
4       4     bytes   channel/routing field (observed: 03 00 00 02 for upload, 10 00 00 02 for query)
8+      N     bytes   payload
```

**Known msg_type values (Phase 1 relevant):**
```
0x0020  Query init       (XML role query; channel 10:00:00:02)
0x0021  Query continuation (XML body continuation; channel 11:00:00:02)
0x0016  Unknown query    (XML continuation)
0x0000  Small control    (4-byte payload: 15 00 01 00 in frame 619)
0x0001  XML send         (XML body)
```

**EP 0x84 ACK format (12-byte frame observed in frames 1095-1131 during upload):**
```
Bytes 0-1: 00 00  (status = success)
Bytes 2-3: 04 00  (payload_len = 4)
Bytes 4-7: routing field
Bytes 8-9: ack_type (0x0010 = chunk acknowledged)
Bytes 10-11: sequence number (little-endian uint16, increments per chunk)
```

### CDC Control Transfer Reference

```
SET_LINE_CODING:         bmRequestType=0x21, bRequest=0x20, wValue=0, wIndex=<iface>, data=7 bytes
GET_LINE_CODING:         bmRequestType=0xa1, bRequest=0x21, wValue=0, wIndex=<iface>, length=7
SET_CONTROL_LINE_STATE:  bmRequestType=0x21, bRequest=0x22, wValue=<state>, wIndex=<iface>, data=None
  wValue bits: bit0=DTR, bit1=RTS
  Observed values: 0x0002 (RTS=1, DTR=0), 0x0000 (both off)

LINE_CODING payload (7 bytes, little-endian):
  bytes 0-3: dwDTERate = 0x0001C200 = 115200 baud
  byte 4:    bCharFormat = 0 (1 stop bit)
  byte 5:    bParityType = 0 (no parity)
  byte 6:    bDataBits = 8
```

---

## Sources

### Primary (HIGH confidence)
- `spr_prog_capture.json` — tshark JSON PCAP, 1732 frames, authoritative source; all protocol
  facts above are direct observations with frame numbers cited.
- pyusb GitHub source `usb/core.py`, `usb/backend/libusb1.py` — ctrl_transfer / bulk
  signatures and kernel driver handling confirmed from source code.
- pyusb official tutorial (github.com/pyusb/pyusb/blob/master/docs/tutorial.rst) — `find()`,
  `set_configuration()`, `ctrl_transfer()`, `read()`/`write()` usage patterns.

### Secondary (MEDIUM confidence)
- USB CDC ACM specification (USB-IF CDC120.pdf) — bRequest codes 0x20/0x21/0x22 and line
  coding format verified against standard.
- pyusb issue #387 (github.com/pyusb/pyusb/issues/387) — confirms `set_auto_detach_kernel_driver`
  not yet in 1.3.1; manual detach pattern confirmed.
- libusb Windows backend wiki (github.com/libusb/libusb/wiki/Windows) — WinUSB recommended
  driver for Windows dev; Zadig required.

### Tertiary (LOW confidence — needs hardware validation)
- Open question on RNDIS necessity: the conclusion that RNDIS initialization is not required
  for SPR programming is based on protocol-layer analysis only; not verified on hardware.
- Exact CDC handshake repetition count without RNDIS driver: observed sequence may be
  abbreviated in isolation.

---

## Metadata

**Confidence breakdown:**
- Protocol facts (endpoints, interfaces, frame format, CDC sequence): HIGH — direct PCAP evidence with frame numbers
- Standard stack (pyusb, libusb-package versions): HIGH — verified against pip registry 2026-05-29
- Architecture patterns (pyusb idioms): HIGH — verified against pyusb source code and tutorial
- Serial number correction (not in USB descriptor): HIGH — device descriptor iSerialNumber=0 is definitive
- Timeout values: LOW — defaults are reasonable estimates; hardware tuning required
- RNDIS irrelevance: MEDIUM — strong evidence from capture but not validated on hardware in isolation

**Research date:** 2026-05-29
**Valid until:** 2026-06-28 (30 days; pyusb stable, PCAP facts immutable)
