# Phase 2: File Upload & Transfer - Research

**Researched:** 2026-05-29
**Domain:** USB bulk-transfer protocol reverse-engineering; Python TUI (questionary + rich); file chunking
**Confidence:** HIGH (protocol facts byte-confirmed from capture; UI stack from official docs; open questions flagged explicitly)

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions
- **D-01:** Fail-fast, full re-run on any USB error or timeout during transfer. No automatic chunk retry. No resume-from-offset. Report byte offset/percentage reached, then require reconnect and re-run.
- **D-02:** Pre-upload validation: `.hcpa` extension check, file-exists, readable, non-empty. Reuse UI-SPEC error copy for wrong-extension / not-found.
- **D-03:** Size sanity: hard-reject 0-byte files and anything above a generous ceiling (one known-good ~587 KB). Warn on drift but allow prompt to proceed. No structural/header inspection.
- **D-04:** Match the capture faithfully. Replay the chunk size and per-chunk ACK cadence observed in `spr_prog_capture.json`. Do NOT optimize chunk size this phase.
- **D-05:** Success = all bytes sent AND the radio's EOF/accept ack received. Upload begins with `<upload><file ...>` command frame, streams file as bulk chunks on EP 0x04, finalizes with radio's EOF ack.
- **D-06:** Missing or timed-out EOF ack is a FAILURE, not a warning. Treat like any fail-fast condition.
- **D-07:** Readback + CRC/checksum verification is Phase 3, not Phase 2.
- **D-08:** UI stack is `questionary` + `rich` (NOT `textual`). Supersedes STATE.md "Key Decisions" #2. Add both to `requirements.txt` and `pyproject.toml`.
- **D-09:** Build on existing `SPRRadio` driver and pure `protocol` layer — extend, don't replace. Add upload path as a method on `SPRRadio` reusing the already-open EP 0x04 / 0x84.

### Claude's Discretion
- Upload timeout budget — per-chunk vs. whole-file, and exact values. REQUIREMENTS NF2 cites 30–60 s/upload; reuse/extend the existing `--timeout` flag as appropriate. Tune on real hardware (tracked risk).
- Exact size ceiling for D-03 hard-reject and drift-warning threshold — pick sensible defaults around the ~587 KB sample; make them adjustable, not magic literals.
- Progress measurement = host-side bytes written to EP 0x04 (UI-SPEC "bytes sent"); update cadence / bar rendering follow the UI-SPEC.
- Internal method naming and structure of the upload code path.

### Deferred Ideas (OUT OF SCOPE)
- Auto-retry of failed chunks / resume-from-offset — explicitly rejected for Phase 2 (D-01). Phase 4/NF2 only.
- Structural / header `.hcpa` validation — no file-format spec exists (D-02).
- Readback + CRC/checksum verification ("radio accepted and verified") — Phase 3 (D-07).
- Inline readback during upload — rejected as Phase 3 scope creep.
- Upload-history logging, disconnect recovery, confirmation polish — Phase 4/NF2.
</user_constraints>

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| F2 | File Selection — browse filesystem, filter `.hcpa` only, show size/path, support `--upload <path>` direct flag | `questionary` file-path prompt; argparse flag; D-02/D-03 validation logic; UI-SPEC entry paths |
| F3 | Upload Programming File — full: send `<upload><file>` command, stream file in chunks via EP 0x04, per-chunk ACK cadence, EOF handshake, progress display | Byte-confirmed from capture; full sequence documented below |
</phase_requirements>

---

## Summary

Phase 2 delivers file selection (F2) and the complete upload protocol (F3). The upload
protocol is fully reverse-engineered from the authoritative `spr_prog_capture.json` capture,
which recorded a real successful programming session. All protocol facts below are
byte-confirmed from that capture with frame numbers cited.

**Important capture limitation:** The capture session used a small test file (~23 KB) that was
transferred as a single multi-segment upload. The known-good `.hcpa` sample file is 586,733
bytes — 25x larger. The core protocol (8-byte framing, chunk format, ACK cadence, EOF
handshake) is confirmed and will scale directly. One open question — whether the larger file
requires additional segment types (msg 0x0011/0x0015) beyond the primary 0x0010 stream — must
be resolved on real hardware (tracked risk; see Open Questions).

**Primary recommendation:** Extend `SPRRadio` with a `send_file()` method that executes the
10-step upload sequence below, sends all `.hcpa` bytes as `MSG_DATA_CHUNK` (0x0010) chunks of
4088 bytes each (2-byte LE seq + 4086 bytes file data), waits for a per-chunk ACK, sends the
EOF frame (0x0027), waits for the Succeeded XML response, sends the EOF-ACK frame (0x0026),
waits for the final 8-byte acknowledgment, and returns success. Fail-fast on any timeout or
non-success response.

---

## VERIFIED PROTOCOL FACTS — Upload Session (AUTHORITATIVE)

> All bytes are direct observations from `spr_prog_capture.json`. Frame numbers cited.
> Where these facts conflict with anything elsewhere, THESE WIN.

### The Complete 10-Step Upload Sequence (byte-confirmed, session 3: frames 1077–1145)

The upload session is the third and final SPR session in the capture. It begins with a fresh
CDC handshake (frames 1049–1074), then these 10 steps:

```
Step  Frame  EP    Dir  Msg     Payload  Description
────  ─────  ────  ─── ──────  ───────  ─────────────────────────────────────────────
 1    1077   0x04  OUT  0x0020  79 B     AUTH XML (same as Phase 1 — reuse Phase 1 sequence)
      1079   0x84  IN   —       112 B    Auth response (Succeeded XML nested)
 2    1081   0x04  OUT  0x0021  94 B     STATUS XML (same as Phase 1 — reuse Phase 1 sequence)
      1083   0x84  IN   —       249 B    Status response (serial_num, firmware version)
 3    1085   0x04  OUT  0x0016  75 B     UPLOAD COMMAND — <?xml...><upload><file type="role"/></upload>
      1087   0x84  IN   —       205 B    Role XML (gate open signal: <role><id name="46932"/>...)
 4    1089   0x04  OUT  0x0000  4 B      CTRL_PRE handshake — payload: 15 00 01 00
 5    1091   0x04  OUT  0x0001  96 B     CTRL_RESPONSE — send Succeeded XML back to radio
                                          (host sends XML to radio — this is the data-transfer gate)
 6    1093+  0x04  OUT  0x0010  var      DATA CHUNKS — stream until file exhausted
      1095+  0x84  IN   —       12 B     PER-CHUNK ACK (every chunk, see format below)
 7    1131   0x04  OUT  0x0027  0 B      EOF frame — header only, no payload
      1136   0x84  IN   —       112 B    Succeeded XML (radio confirms file received)
 8    1143   0x04  OUT  0x0026  0 B      EOF-ACK frame — header only, no payload
      1145   0x84  IN   —       8 B      Final acknowledgment (8-byte response)
```

**Step 5 is non-obvious:** The host sends an outbound `<response><result code="0" string="Succeeded"/>` XML to the radio (msg 0x0001, EP 0x04). The radio had just sent a 4-byte challenge (0x0000, payload `15 00 01 00`) which the host acknowledges with this Succeeded frame before streaming file data. This is the data-transfer gate handshake.

**Total time for the ~23 KB test upload:** ~4 seconds from Step 1 to Step 8.

---

### Exact Frame Bytes

**Frame 1085 — UPLOAD COMMAND (msg 0x0016):**
```
Raw (83 bytes): 16 00 4b 00 03 00 00 02 3c 3f 78 6d 6c ...
Header breakdown:
  offset 0–1:  16 00      = msg_type 0x0016 (LE)
  offset 2–3:  4b 00      = payload_len 75 (LE)
  offset 4–7:  03 00 00 02 = channel
  offset 8+:   75-byte XML payload (below)

XML payload (75 bytes, verbatim):
  <?xml version="1.0" encoding="utf-8" ?><upload><file type="role"/></upload>
```
This is identical to frame 611 (Phase 1 upload query) and frame 957. The upload command XML
is fixed — it does NOT contain a filename, size, or path. The radio does not need the
filename; it receives the file data blindly in the subsequent chunk stream.

**Frame 1089 — CTRL_PRE handshake (msg 0x0000):**
```
Raw (12 bytes): 00 00 04 00 03 00 00 02 15 00 01 00
  msg_type:    0x0000
  payload_len: 4
  channel:     03 00 00 02
  payload:     15 00 01 00  (constant — always this value)
```

**Frame 1091 — CTRL_RESPONSE (msg 0x0001, sent BY host):**
```
Raw (104 bytes): 01 00 60 00 03 00 00 02 3c 3f 78 6d 6c ...
  msg_type:    0x0001
  payload_len: 96
  channel:     03 00 00 02
  payload:     <?xml version="1.0" encoding="UTF-8"?><response><result code="0" string="Succeeded"/></response>
```

**Frame 1093 — First DATA CHUNK (msg 0x0010):**
```
Raw (4096 bytes): 10 00 f8 0f 03 00 00 02 01 00 [4086 bytes file data]
  msg_type:    0x0010  (MSG_DATA_CHUNK)
  payload_len: 4088    (= 0x0FF8)
  channel:     03 00 00 02
  payload[0:2]: 01 00  = sequence number 1 (LE uint16)
  payload[2:]:  4086 bytes of .hcpa file data (raw binary)
```

**Frame 1095 — Chunk ACK (12-byte IN frame from radio):**
```
Raw (12 bytes): 00 00 04 00 00 02 03 00 10 00 01 00
  Outer header bytes[0:2]:  00 00   = status OK
  Outer header bytes[2:4]:  04 00   = inner payload_len = 4
  Outer header bytes[4:8]:  00 02 03 00  = routing
  Inner payload bytes[0:2]: 10 00   = ack_type 0x0010 (mirrors the chunk msg_type)
  Inner payload bytes[2:4]: 01 00   = ack_seq = 1 (mirrors the chunk sequence)
```

**Frame 1131 — EOF frame (msg 0x0027):**
```
Raw (8 bytes): 27 00 00 00 03 00 00 02
  msg_type:    0x0027  (MSG_EOF = "close/done")
  payload_len: 0
  channel:     03 00 00 02
```

**Frame 1136 — Succeeded response after EOF (112-byte IN from radio):**
```
Outer: 00 00 00 00 00 02 03 00  (status OK, no chunk-ack)
Inner: 01 00 60 00 00 02 03 00  (msg=0x0001, paylen=96)
XML:   <?xml version="1.0" encoding="UTF-8"?><response><result code="0" string="Succeeded"/></response>
```
**This is the gate signal for Step 8** — only after receiving this Succeeded does the host send 0x0026.

**Frame 1143 — EOF-ACK frame (msg 0x0026):**
```
Raw (8 bytes): 26 00 00 00 02 00 00 02
  msg_type:    0x0026  (MSG_EOF_ACK — confirmed this is SENT by host, not received)
  payload_len: 0
  channel:     02 00 00 02  (NOTE: DIFFERENT channel from upload channel 03 00 00 02)
```
This corrects the research-flagged assumption. `MSG_EOF_ACK = 0x0026` is sent BY the HOST
to the radio as the final acknowledgment of having received the Succeeded. The radio then
responds with the 8-byte final response.

**Frame 1145 — Final acknowledgment (8-byte IN from radio):**
```
Raw (8 bytes): 00 00 00 00 00 02 02 00
  All zeros except routing field — this is the terminal "success" confirmation.
```
Success = receiving this 8-byte response. A missing/timed-out response here is FAILURE (D-06).

---

### Data Chunk Format

```
Chunk frame on EP 0x04 (total = 8-byte header + 2-byte seq + N-byte file data):

  offset 0–1:  msg_type = 0x0010 (LE uint16)
  offset 2–3:  payload_len = 2 + file_data_len  (LE uint16; 4088 for full chunks, less for last)
  offset 4–7:  channel = 03 00 00 02  (4 bytes, constant for all upload chunks)
  offset 8–9:  sequence number (LE uint16, starts at 1, increments +1 per chunk)
  offset 10+:  file data bytes (4086 bytes for full chunks, remainder bytes for last)
```

**Chunk data size = 4086 bytes per full chunk** (frame captures show 4096-byte USB frames:
27-byte USB pcap header + 8-byte SPR header + 4088-byte payload = 4123 bytes captured;
payload = 2-byte seq + 4086-byte data).

**Full chunk paylen = 4088** (0x0FF8). Last chunk paylen = 2 + (file_size mod 4086), or
2 + 4086 if file_size is exactly divisible.

**Sequence counter resets to 1 for each segment type** (0x0010, 0x0011, 0x0015 each start
their own seq=1 series). For a single-segment upload (all 0x0010), seq runs 1…N.

---

### Per-Chunk ACK Cadence (CONFIRMED: every chunk, stop-and-wait)

The radio acknowledges EVERY chunk individually. The host must wait for the ACK before
sending the next chunk. This is strict stop-and-wait flow control — no pipelining observed.

**Timing observed (sample from capture):**
| Chunk | Send Frame | ACK Frame | RTT |
|-------|-----------|-----------|-----|
| 1 | 1093 | 1095 | 175 ms |
| 2 | 1098 | 1105 | 150 ms |
| 3 | 1107 | 1109 | 145 ms |
| 4 | 1111 | 1113 | 161 ms |
| 5 | 1115 | 1117 | 169 ms |
| 6 (last 0x0010) | 1119 | 1121 | 737 ms (compound ACK+XML) |

The last chunk of each segment type gets a **compound response** (116 bytes instead of 12):
the 12-byte chunk ack PLUS an appended `<response result="Succeeded"/>` XML. The compound
ACK signals end-of-segment. **This is the mechanism for detecting last-chunk of each segment
type.** All intermediate chunks receive plain 12-byte acks.

**How to detect end-of-segment:** Check if the response from EP 0x84 is 12 bytes (plain ack)
or > 12 bytes (compound ack = segment complete). Only the compound ack triggers move to next
step.

---

### Multi-Segment Protocol (MEDIUM confidence — observed in small file; behavior for 587 KB file is an open question)

The capture shows THREE distinct data segment types in sequence:

| Step | Msg Type | Segment | Chunk count | Payload bytes | Data size |
|------|----------|---------|-------------|---------------|-----------|
| 6a | 0x0010 | Primary (XML config) | 6 (5 full+1 short) | 4088×5 + 2103 | 22,529 B |
| 6b | 0x0011 | Secondary (binary) | 1 | 578 | 574 B |
| 6c | 0x0015 | Tertiary (binary) | 1 | 231 | 227 B |

Each segment starts its sequence counter at 1. Each segment ends when the compound ACK is received (12-byte ack + Succeeded XML). Then the next segment starts.

**The `.hcpa` file structure is a .NET BinaryFormatter-serialized object** (magic bytes `00 01 00 00 00` = `System.Runtime.Serialization.Formatters.Binary.BinaryFormatter` header). It contains:
- `Harris.RF7800S.FirmwareDownloadTool, Version=3.1.2181.1644` (C# class metadata at offset 4096)
- `SPRRadio+UploadType` field
- An AES1 key XML document at offset 247,825 (UTF-16 encoded)

The three upload segments likely correspond to sections within this serialized object. However, the exact byte offsets where 0x0010 ends and 0x0011/0x0015 begin are **unknown from the capture alone** — the captured file was 23 KB, not 587 KB.

**Implementation options for Phase 2 (see Open Questions):**
- **Option A (conservative):** Send all 587 KB as a single 0x0010 stream. The radio may accept
  this or may require the multi-segment protocol for the full firmware file. Risk: unknown.
- **Option B (faithful to capture):** Determine the 3-segment boundaries by analyzing the
  .hcpa binary format on the sample file, then apply the same split logic at runtime. Risk: the
  split logic may be file-specific and brittle.

Given D-04 ("match the capture faithfully"), Option B is preferred but requires additional
investigation at implementation time. The planner should include a Wave 0 task to determine
segment boundaries from the sample file.

---

## Standard Stack

### Core (for Phase 2 additions)

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| questionary | 2.1.0 | File-path prompts, confirmation, interactive browser | Approved in UI-SPEC (D-08); simple, well-tested |
| rich | 14.0.0 | Progress bar, styled output, NO_COLOR fallback | Approved in UI-SPEC (D-08); TTY detection built in |
| pyusb | 1.3.1 | Bulk EP 0x04/0x84 reads/writes | Already in use from Phase 1 |
| struct (stdlib) | built-in | Pack 8-byte LE SPR headers | Already in use from Phase 1 |
| pathlib (stdlib) | built-in | File existence/extension checks | Cleaner than os.path |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| questionary | prompt_toolkit directly | questionary wraps prompt_toolkit cleanly; simpler API |
| rich Progress | tqdm | rich already decided (D-08); tqdm not in stack |
| rich.console NO_COLOR | Manual sys.stdout.isatty | rich.Console handles NO_COLOR env var per spec automatically |

**Installation:**
```bash
pip install questionary rich
```

**Version verification (confirmed 2026-05-29 against PyPI):**
- questionary 2.1.0 — latest stable
- rich 14.0.0 — latest stable

---

## Architecture Patterns

### Upload Method on SPRRadio

Add `send_file(file_path, on_progress=None)` to `SPRRadio` (`spr_tool/usb_driver.py`).
This method uses the already-open `self.dev` (EP 0x04 / 0x84) and follows the 10-step sequence.

```python
# Source: spr_prog_capture.json frames 1077-1145 (byte-confirmed)
# Pattern: extend existing send/receive helpers in usb_driver.py

def send_file(self, file_path: str, on_progress=None) -> None:
    """
    Execute the complete upload sequence for the .hcpa file at file_path.
    Calls on_progress(sent_bytes, total_bytes) after each chunk ACK.
    Raises RuntimeError with precise context on any failure (D-01/D-06).
    """
    # Step 1-2: Re-run auth + status (capture shows upload session repeats these)
    # Step 3: Send UPLOAD_CMD (0x0016)
    # Step 4: Send CTRL_PRE (0x0000, payload 15 00 01 00)
    # Step 5: Send CTRL_RESPONSE (0x0001, Succeeded XML)
    # Step 6: Stream data chunks (stop-and-wait, per-chunk ACK)
    # Step 7: Send EOF (0x0027)
    # Step 8: Send EOF-ACK (0x0026, channel 02 00 00 02)
    # Final: Confirm 8-byte terminal response
```

### New Constants for protocol.py

```python
# Source: spr_prog_capture.json — byte-confirmed
MSG_UPLOAD_CMD   = 0x0016   # host->radio: <upload><file type="role"/>
MSG_CTRL_PRE     = 0x0000   # host->radio: 4-byte payload 15 00 01 00
MSG_CTRL_RESP    = 0x0001   # host->radio: Succeeded XML
MSG_DATA_CHUNK   = 0x0010   # host->radio: file data chunk
MSG_EOF          = 0x0027   # host->radio: end of file (no payload)
MSG_EOF_ACK      = 0x0026   # host->radio: final acknowledgment (no payload)

CHANNEL_UPLOAD   = b'\x03\x00\x00\x02'  # used for steps 3-7
CHANNEL_EOF_ACK  = b'\x02\x00\x00\x02'  # used for step 8 only (different!)

CHUNK_DATA_SIZE     = 4086   # file data bytes per full chunk
CHUNK_PAYLOAD_SIZE  = 4088   # = 2 seq bytes + CHUNK_DATA_SIZE

CTRL_PRE_PAYLOAD    = b'\x15\x00\x01\x00'  # constant 4-byte payload for step 4
SUCCEEDED_XML       = b'<?xml version="1.0" encoding="UTF-8"?><response><result code="0" string="Succeeded"/></response>'

UPLOAD_CMD_XML = b'<?xml version="1.0" encoding="utf-8" ?><upload><file type="role"/></upload>'
```

### Chunk ACK Detection Pattern

```python
# Source: capture analysis — 12 bytes = plain ack, >12 bytes = compound (last chunk in segment)
def read_chunk_ack(dev, chunk_seq: int, msg_type: int, timeout_ms: int) -> bool:
    """
    Read chunk ACK from EP 0x84. Returns True if this is the final chunk in the segment
    (compound ACK = 12-byte ack + Succeeded XML). Raises RuntimeError on timeout or error.
    """
    raw = bytes(dev.read(EP_SPR_IN, 65536, timeout=timeout_ms))
    if len(raw) < 12:
        raise RuntimeError(f"Short chunk ACK ({len(raw)} bytes) for seq={chunk_seq}")
    # Validate ack_type mirrors msg_type and seq echoes sent seq
    ack_type = struct.unpack_from('<H', raw, 8)[0]
    ack_seq  = struct.unpack_from('<H', raw, 10)[0]
    if ack_type != msg_type:
        raise RuntimeError(f"ACK type mismatch: expected 0x{msg_type:04x}, got 0x{ack_type:04x}")
    if ack_seq != chunk_seq:
        raise RuntimeError(f"ACK seq mismatch: expected {chunk_seq}, got {ack_seq}")
    is_last = len(raw) > 12  # compound response = segment complete
    return is_last
```

### questionary File-Path Prompt Pattern

```python
# Source: questionary 2.x docs — path prompt with validation
import questionary

def select_hcpa_file() -> str:
    """Interactive .hcpa file selection using questionary."""
    path = questionary.path(
        "Select firmware file to upload:",
        validate=lambda p: (
            p.endswith('.hcpa') or "Not a .hcpa file"
        ),
        only_directories=False,
    ).ask()
    if path is None:
        raise SystemExit(0)  # User aborted (Ctrl-C)
    return path
```

### rich Progress Bar Pattern (TTY vs non-TTY)

```python
# Source: rich docs + UI-SPEC §Non-TTY / NO_COLOR Fallback
import os
import sys
from rich.console import Console
from rich.progress import Progress, BarColumn, TextColumn, TimeElapsedColumn

def make_console() -> Console:
    no_color = 'NO_COLOR' in os.environ
    is_tty   = sys.stdout.isatty()
    return Console(no_color=no_color, force_terminal=is_tty if not no_color else False)

def upload_with_progress(radio, file_path: str) -> None:
    console = make_console()
    is_tty  = console.is_terminal

    total = os.path.getsize(file_path)
    filename = os.path.basename(file_path)
    serial   = radio.serial_num  # set during connect()

    if is_tty:
        with Progress(
            TextColumn(f"Uploading [bold]{filename}[/bold] → radio [bold]{serial}[/bold]"),
            BarColumn(style="cyan"),
            "[progress.percentage]{task.percentage:>3.0f}%",
            TimeElapsedColumn(),
            console=console,
        ) as progress:
            task = progress.add_task("upload", total=total)
            def on_progress(sent, total_bytes):
                progress.update(task, completed=sent)
            radio.send_file(file_path, on_progress=on_progress)
    else:
        # Non-TTY: emit periodic plain-text lines (UI-SPEC §Non-TTY Fallback)
        last_pct = -1
        def on_progress(sent, total_bytes):
            nonlocal last_pct
            pct = int(sent / total_bytes * 100)
            if pct >= last_pct + 25 or sent == total_bytes:
                console.print(f"Uploaded {pct}% ({sent}/{total_bytes} bytes)")
                last_pct = pct
        radio.send_file(file_path, on_progress=on_progress)
```

### Anti-Patterns to Avoid

- **Sending 0x0026 immediately after the last data chunk:** The correct order is
  last_chunk → 0x0027 EOF → wait for Succeeded XML → THEN 0x0026. Skipping the Succeeded
  wait breaks the handshake.
- **Using channel `03 00 00 02` for the EOF-ACK frame:** The 0x0026 frame uses
  `02 00 00 02`, not `03 00 00 02`. This is byte-confirmed from frame 1143.
- **Treating ALL EP 0x84 responses as 12-byte acks:** The compound (last-chunk) ACK is 116
  bytes. Reads must use a large buffer (65536) not a 12-byte read.
- **Not re-running auth+status in the upload session:** The capture shows the upload session
  starts with AUTH (0x0020) + STATUS (0x0021) before the UPLOAD_CMD. The Phase 1 session
  and the upload session are separate CDC sessions.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| TTY detection + NO_COLOR | Manual `sys.stdout.isatty()` + env check | `rich.Console(no_color=..., force_terminal=...)` | Console handles both automatically |
| Interactive file path prompt | `input()` loop with os.walk | `questionary.path()` | Handles keyboard navigation, completion, validation |
| Confirmation prompt with default-No | `input()` parsing | `questionary.confirm(..., default=False)` | Correctly handles Enter=No, Ctrl-C |
| LE uint16 packing | `bytes([seq % 256, seq // 256])` | `struct.pack('<H', seq)` | Correct, readable, already in codebase |
| Binary file chunking | Custom generator | `iter(lambda: f.read(CHUNK_DATA_SIZE), b'')` | Idiomatic; last chunk is automatically shorter |

---

## Runtime State Inventory

Phase 2 is not a rename/refactor/migration phase.

None — no stored data, live service config, OS-registered state, secrets, or build artifacts require migration. Phase 2 adds new Python modules and CLI flags only.

---

## Common Pitfalls

### Pitfall 1: EOF-ACK channel is different from upload channel
**What goes wrong:** Sending `MSG_EOF_ACK` (0x0026) with channel `03 00 00 02` (the upload
channel) instead of `02 00 00 02`.
**Why it happens:** All other upload frames use `03 00 00 02`. The 0x0026 frame is the
exception (byte-confirmed from frame 1143: `26 00 00 00 02 00 00 02`).
**How to avoid:** Define `CHANNEL_EOF_ACK = b'\x02\x00\x00\x02'` as a separate constant.
**Warning signs:** Radio does not respond to the 0x0026 frame, or responds with an error.

### Pitfall 2: Compound ACK not parsed correctly
**What goes wrong:** Read loop terminates after the 12-byte plain ACK for chunk N-1, then
reads the compound ACK for chunk N and mistakes it for the first ACK of the next segment.
**Why it happens:** Reading exactly 12 bytes instead of using a large buffer.
**How to avoid:** Always read with `max_len=65536`. Inspect `len(raw)`: 12 bytes = plain ack,
> 12 bytes = compound (segment end). The Succeeded XML in the compound response does not need
to be parsed — presence is sufficient.
**Warning signs:** Sequence mismatch errors on the "first chunk" of a non-existent next segment.

### Pitfall 3: Not waiting for Succeeded XML before sending 0x0026
**What goes wrong:** Sending 0x0026 immediately after 0x0027 (EOF) without reading the
Succeeded XML response from the radio. Radio disconnects or returns an error.
**Why it happens:** Treating EOF as the terminal operation rather than the penultimate one.
**How to avoid:** After sending 0x0027, do `ep84_read()` and verify the response contains
`<result code="0" string="Succeeded"/>`. Then send 0x0026.

### Pitfall 4: Upload session requires re-running AUTH + STATUS
**What goes wrong:** Sending UPLOAD_CMD (0x0016) directly on the already-open endpoint from
Phase 1, without first re-sending AUTH + STATUS. Radio may not respond or may return an error.
**Why it happens:** Assumption that the Phase 1 auth state carries over.
**How to avoid:** The capture shows the upload session (frames 1077–1085) repeats AUTH and
STATUS before the UPLOAD_CMD. The `send_file()` method must repeat these steps, even if the
connection is already open. Reuse `build_auth_frame()` and `build_status_frame()`.

### Pitfall 5: Large per-chunk timeout for EOF Succeeded response
**What goes wrong:** `USBTimeoutError` when reading the Succeeded XML after sending 0x0027.
**Why it happens:** The radio takes ~1.4 seconds to respond after the last data chunk and EOF
(frame 1136 arrives 1.45 seconds after the last chunk ACK). A default 3000ms timeout is
likely fine but margin is slim.
**How to avoid:** Use a larger timeout for the post-EOF read (recommend 10,000 ms = 10 s,
adjustable via `--timeout` flag).
**Warning signs:** Occasional USBTimeoutError only after successful data streaming.

### Pitfall 6: questionary browser requires a TTY
**What goes wrong:** `spr-tool upload` (no path) fails silently or crashes in non-TTY context.
**Why it happens:** `questionary.path()` requires an interactive terminal.
**How to avoid:** Per UI-SPEC: detect `sys.stdout.isatty()`; if not TTY and no `--upload`
path, emit the no-TTY error and exit 1.

### Pitfall 7: Multi-segment protocol behavior for 587 KB file is unconfirmed
**What goes wrong:** Upload starts, streams all 587 KB as 0x0010 chunks, radio accepts
~22 KB then returns an error or goes silent — because the radio expects segment 0x0011 at a
specific offset.
**Why it happens:** The capture only shows a 23 KB upload (3 short segments). The segment
boundaries for the 587 KB .NET BinaryFormatter file are unknown.
**How to avoid:** Wave 0 task: analyze the sample `.hcpa` binary structure to identify
section boundaries. Test on real hardware with the 587 KB file as the very first integration
test.
**Warning signs:** Upload stalls mid-way through a large file (not on last chunk of the
captured file size).

---

## Code Examples

### Build upload command frame
```python
# Source: spr_prog_capture.json frame 1085 (byte-confirmed)
def build_upload_cmd_frame() -> bytes:
    return pack_out_frame(MSG_UPLOAD_CMD, UPLOAD_CMD_XML, CHANNEL_UPLOAD)
# Result: 16 00 4b 00 03 00 00 02 3c 3f 78 6d 6c ... (83 bytes)
```

### Build CTRL_PRE frame
```python
# Source: spr_prog_capture.json frame 1089 (byte-confirmed)
def build_ctrl_pre_frame() -> bytes:
    return pack_out_frame(MSG_CTRL_PRE, CTRL_PRE_PAYLOAD, CHANNEL_UPLOAD)
# Result: 00 00 04 00 03 00 00 02 15 00 01 00 (12 bytes)
```

### Build CTRL_RESPONSE frame (Succeeded)
```python
# Source: spr_prog_capture.json frame 1091 (byte-confirmed)
def build_ctrl_response_frame() -> bytes:
    return pack_out_frame(MSG_CTRL_RESP, SUCCEEDED_XML, CHANNEL_UPLOAD)
# Result: 01 00 60 00 03 00 00 02 <?xml...Succeeded...> (104 bytes)
```

### Build a data chunk frame
```python
# Source: spr_prog_capture.json frames 1093, 1098 (byte-confirmed)
def build_data_chunk_frame(seq: int, data: bytes, msg_type: int = MSG_DATA_CHUNK) -> bytes:
    payload = struct.pack('<H', seq) + data  # 2-byte LE seq + file data
    return pack_out_frame(msg_type, payload, CHANNEL_UPLOAD)
# seq=1, data=4086 bytes -> paylen=4088 -> frame=4096 bytes
```

### Build EOF frame
```python
# Source: spr_prog_capture.json frame 1131 (byte-confirmed)
def build_eof_frame() -> bytes:
    return pack_out_frame(MSG_EOF, b'', CHANNEL_UPLOAD)
# Result: 27 00 00 00 03 00 00 02 (8 bytes)
```

### Build EOF-ACK frame
```python
# Source: spr_prog_capture.json frame 1143 (byte-confirmed)
def build_eof_ack_frame() -> bytes:
    return pack_out_frame(MSG_EOF_ACK, b'', CHANNEL_EOF_ACK)
# Result: 26 00 00 00 02 00 00 02 (8 bytes)  — note channel 02, not 03!
```

### Detect Succeeded response
```python
# Source: spr_prog_capture.json frames 1121, 1125, 1129, 1136 (byte-confirmed)
def is_succeeded_response(raw: bytes) -> bool:
    """Return True if EP 0x84 response contains the Succeeded XML."""
    return b'Succeeded' in raw and b'code="0"' in raw
    # Robust: scan for the XML anywhere in the nested framing
```

### Chunk streaming loop (stop-and-wait)
```python
# Source: spr_prog_capture.json chunk sequence 1093–1119 (byte-confirmed cadence)
def stream_chunks(dev, data: bytes, msg_type: int, chunk_timeout_ms: int,
                  on_progress=None, sent_so_far: int = 0) -> int:
    """
    Stream data as stop-and-wait chunks.
    Returns total bytes sent including sent_so_far.
    Raises RuntimeError on any failure.
    """
    total_file = len(data) + sent_so_far  # for progress reporting
    seq = 1
    offset = 0
    while offset < len(data):
        chunk = data[offset : offset + CHUNK_DATA_SIZE]
        frame = build_data_chunk_frame(seq, chunk, msg_type)
        written = dev.write(EP_SPR_OUT, frame, timeout=chunk_timeout_ms)
        if written != len(frame):
            raise RuntimeError(
                f"Chunk write failed: wrote {written}/{len(frame)} bytes "
                f"(chunk seq={seq}, offset={sent_so_far + offset}, "
                f"msg_type=0x{msg_type:04x})"
            )
        raw = bytes(dev.read(EP_SPR_IN, 65536, timeout=chunk_timeout_ms))
        if len(raw) < 12:
            raise RuntimeError(f"Short chunk ACK ({len(raw)} B) for seq={seq}")
        ack_type = struct.unpack_from('<H', raw, 8)[0]
        ack_seq  = struct.unpack_from('<H', raw, 10)[0]
        if ack_type != msg_type or ack_seq != seq:
            raise RuntimeError(
                f"ACK mismatch: expected type=0x{msg_type:04x} seq={seq}, "
                f"got type=0x{ack_type:04x} seq={ack_seq}"
            )
        offset += len(chunk)
        sent = sent_so_far + offset
        if on_progress:
            on_progress(sent, total_file)
        seq += 1
    return sent_so_far + len(data)
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| `textual` TUI | `questionary` + `rich` | Phase 2 CONTEXT.md D-08 | STATE.md must be updated; lighter stack |
| Generic USB endpoint write | 10-step upload sequence with gates | Phase 2 research | Protocol gates (CTRL_PRE/CTRL_RESP) are required, not optional |
| REQUIREMENTS.md "endpoint 0x02" | EP 0x04 (OUT) / EP 0x84 (IN) | Phase 1 D-11 | 0x02 is RNDIS; never use for upload |

**Deprecated/outdated from earlier docs:**
- REQUIREMENTS.md §F3 "256–512 byte chunks": WRONG. Capture shows 4096-byte bulk frames (4088-byte payload = 2-byte seq + 4086-byte data). Use 4086 bytes of file data per chunk.
- REQUIREMENTS.md §F3 "via bulk endpoint 0x02": WRONG. Use EP 0x04.
- ROADMAP.md Phase 2 "endpoint 0x02": WRONG per CONTEXT.md domain correction.

---

## Open Questions

1. **Multi-segment protocol for 587 KB .hcpa file**
   - What we know: The capture used a 23 KB file split into 3 segments (0x0010, 0x0011, 0x0015) totaling 23,330 bytes. The 587 KB sample file is a .NET BinaryFormatter object with identifiable sections.
   - What's unclear: Whether the 587 KB file requires the same 3-segment split or can be streamed entirely as 0x0010 chunks. The `.hcpa` format is not documented.
   - Recommendation (Wave 0 task): Analyze the sample `.hcpa` file binary to identify section boundaries. Check if the AES key XML at offset 247,825 corresponds to the 0x0011 segment. If the upload stalls at real hardware, investigate multi-segment protocol. For initial implementation, send all data as 0x0010 chunks and observe radio behavior.

2. **Confirmed `MSG_EOF_ACK` semantics**
   - What we know: Frame 1143 shows the HOST sending 0x0026 (not the radio). The Phase 1 research labeled it as something received. The research artifact misidentified it.
   - Correction confirmed: `MSG_EOF_ACK = 0x0026` is SENT by the host after receiving the post-EOF Succeeded XML. The 8-byte response at frame 1145 is the true terminal signal.
   - Action: Define clearly in `protocol.py` with a comment that this is host-sent.

3. **Per-chunk timeout value**
   - What we know: RTT per chunk is 145–175 ms for intermediate chunks, ~737 ms for the last chunk in a segment. Post-EOF Succeeded arrives ~1.45 s after last chunk.
   - Recommendation: Use 5,000 ms per-chunk timeout (5x the observed worst case) for intermediate chunks; use 10,000 ms for post-EOF and final reads. Expose via `--timeout` flag and tune on hardware.

4. **Whether Auth+Status must be re-run in upload session**
   - What we know: Frame 1077 (upload session start) sends AUTH, then STATUS. This matches the Phase 1 session pattern exactly.
   - Risk: If the existing Phase 1 connection state carries enough auth, re-running AUTH may be redundant. But failing to re-run if required is a silent failure.
   - Recommendation: Always re-run AUTH + STATUS at the start of `send_file()`, matching the capture. The overhead is negligible (~80 ms total).

---

## Environment Availability

Phase 2 adds questionary and rich to an existing Python project. No new external services or CLIs.

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python 3 | All code | Yes | 3.14.0 | — |
| pyusb | USB transport | Yes (Phase 1) | 1.3.1 | — |
| questionary | File browser / confirmation | Not installed | 2.1.0 (pip) | Install: `pip install questionary` |
| rich | Progress bar / styling | Not installed | 14.0.0 (pip) | Install: `pip install rich` |
| SPR 7800S radio | Integration test | Not verified (hardware) | — | All offline tests use mock |

**Missing dependencies with no fallback:**
- Physical SPR 7800S radio — required for end-to-end upload testing.

**Missing dependencies with fallback:**
- questionary, rich — install via pip (Wave 0).

---

## Validation Architecture

`nyquist_validation` key absent from `.planning/config.json` → treat as enabled.

### Test Framework

| Property | Value |
|----------|-------|
| Framework | pytest (installed in Phase 1) |
| Config file | `pyproject.toml [tool.pytest.ini_options]` or `pytest.ini` |
| Quick run command | `pytest tests/ -x -q` |
| Full suite command | `pytest tests/ -v` |

### Phase Requirements → Test Map

| Req ID | Behavior | Test Type | Automated Command | File Exists? |
|--------|----------|-----------|-------------------|-------------|
| F2-a | `--upload <path>` flag with non-.hcpa file → error + exit 1 | unit | `pytest tests/test_cli.py::test_upload_flag_wrong_ext -x` | Wave 0 |
| F2-b | `--upload <path>` flag with missing file → error + exit 1 | unit | `pytest tests/test_cli.py::test_upload_flag_not_found -x` | Wave 0 |
| F2-c | `spr-tool upload` with no TTY → error + exit 1 | unit (mock isatty) | `pytest tests/test_cli.py::test_upload_no_tty -x` | Wave 0 |
| F2-d | D-03: zero-byte file → hard reject | unit | `pytest tests/test_validation.py::test_zero_byte_file -x` | Wave 0 |
| F2-e | D-03: oversized file → hard reject | unit | `pytest tests/test_validation.py::test_oversized_file -x` | Wave 0 |
| F2-f | D-03: drift-sized file → warning + proceed | unit | `pytest tests/test_validation.py::test_size_drift_warns -x` | Wave 0 |
| F3-a | `build_upload_cmd_frame()` produces exact bytes matching frame 1085 | unit | `pytest tests/test_protocol.py::test_upload_cmd_frame -x` | Wave 0 |
| F3-b | `build_ctrl_pre_frame()` produces exact bytes matching frame 1089 | unit | `pytest tests/test_protocol.py::test_ctrl_pre_frame -x` | Wave 0 |
| F3-c | `build_ctrl_response_frame()` produces exact bytes matching frame 1091 | unit | `pytest tests/test_protocol.py::test_ctrl_response_frame -x` | Wave 0 |
| F3-d | `build_data_chunk_frame(seq=1, data=4086 bytes)` produces paylen=4088, header correct | unit | `pytest tests/test_protocol.py::test_data_chunk_frame -x` | Wave 0 |
| F3-e | `build_eof_frame()` exact bytes match frame 1131 | unit | `pytest tests/test_protocol.py::test_eof_frame -x` | Wave 0 |
| F3-f | `build_eof_ack_frame()` exact bytes match frame 1143 (channel `02 00 00 02`) | unit | `pytest tests/test_protocol.py::test_eof_ack_frame_channel -x` | Wave 0 |
| F3-g | Chunk count for 586733-byte file = 144 chunks (math check) | unit | `pytest tests/test_protocol.py::test_chunk_count_math -x` | Wave 0 |
| F3-h | ACK mismatch (type or seq) raises RuntimeError with details | unit (mock dev.read) | `pytest tests/test_usb_driver.py::test_ack_mismatch_raises -x` | Wave 0 |
| F3-i | Timeout on chunk ACK raises RuntimeError with byte offset | unit (mock timeout) | `pytest tests/test_usb_driver.py::test_chunk_timeout_raises -x` | Wave 0 |
| F3-j | Compound ACK (>12 bytes) detected as end-of-segment | unit (raw bytes fixture) | `pytest tests/test_usb_driver.py::test_compound_ack_detection -x` | Wave 0 |
| F3-k | is_succeeded_response() returns True for Succeeded XML bytes | unit | `pytest tests/test_protocol.py::test_succeeded_detection -x` | Wave 0 |
| F3-l | Missing EOF Succeeded raises RuntimeError (D-06) | unit (mock) | `pytest tests/test_usb_driver.py::test_missing_eof_succeeded_raises -x` | Wave 0 |
| F3-m | Full send_file() → auth+status+upload_cmd+ctrl+chunks+eof+eof_ack | integration (real radio) | manual: `spr-tool upload --upload <file>` | hardware-gated |

### Offline vs Hardware-Gated Tests

**Testable offline (no radio):**
- All unit tests above (F2-a through F3-l): mock `dev.write` / `dev.read` with fixture bytes
- Frame-exact byte assertions using bytes from the capture
- Chunk count math, last-chunk size arithmetic
- CLI error path formatting
- questionary TTY detection

**Hardware-gated (real radio required):**
- Full end-to-end upload with 587 KB file (F3-m)
- Per-chunk timeout adequacy (real radio latency varies)
- Multi-segment protocol behavior for the large file (Open Question 1)
- Post-EOF Succeeded timing (~1.4 s observed in capture)

### Key Fixture Bytes (from capture, for unit tests)

```python
# tests/fixtures.py — exact bytes from spr_prog_capture.json
FRAME_1085_HEX = "16004b0003000002" + bytes.fromhex("3c3f786d6c2076657273696f6e3d22312e302220656e636f64696e673d227574662d38222"
                                                     "03f3e3c75706c6f61643e3c66696c6520747970653d22726f6c65222f3e3c2f75706c6f61643e").hex()

FRAME_1089_HEX = "000004000300000215000100"           # CTRL_PRE (12 bytes)
FRAME_1091_PAYLOAD = b'<?xml version="1.0" encoding="UTF-8"?><response><result code="0" string="Succeeded"/></response>'
FRAME_1093_HEADER  = bytes.fromhex("1000f80f03000002")  # 8-byte header for chunk seq=1
FRAME_1095_HEX     = "000004000002030010000100"         # plain chunk ACK seq=1
FRAME_1121_HEX     = "00000400000203001000060001006000000203003c3f786d6c..."  # compound ACK
FRAME_1131_HEX     = "2700000003000002"                 # EOF (8 bytes)
FRAME_1143_HEX     = "2600000002000002"                 # EOF-ACK (8 bytes, channel=02!)
FRAME_1145_HEX     = "000000000002 0200"                # final 8-byte response
```

### Sampling Rate

- **Per task commit:** `pytest tests/ -x -q`
- **Per wave merge:** `pytest tests/ -v`
- **Phase gate:** Full offline suite green + manual hardware upload of 587 KB file before `/gsd:verify-work`

### Wave 0 Gaps

- [ ] `tests/test_protocol.py` — covers F3-a through F3-g, F3-k
- [ ] `tests/test_usb_driver.py` — covers F3-h through F3-l (new upload method tests)
- [ ] `tests/test_cli.py` — covers F2-a, F2-b, F2-c
- [ ] `tests/test_validation.py` — covers F2-d, F2-e, F2-f
- [ ] `tests/fixtures.py` — exact capture bytes for frame-comparison assertions
- [ ] Framework already installed (Phase 1), but add `questionary` + `rich` to requirements: `pip install questionary rich`

---

## Sources

### Primary (HIGH confidence)
- `spr_prog_capture.json` — tshark JSON PCAP, 1732 frames. Upload session: frames 1077–1145. All protocol facts above are direct byte observations with frame numbers cited.
- `spr_tool/protocol.py`, `spr_tool/usb_driver.py`, `spr_tool/cli.py` — current Phase 1 implementation. Provides extension points and existing constants.
- `.planning/phases/01-usb-protocol-implementation/01-RESEARCH.md` — "VERIFIED PROTOCOL FACTS" block with Phase 1 session flow, framing, and constants.

### Secondary (MEDIUM confidence)
- questionary 2.x documentation (pypi.org/project/questionary) — `questionary.path()` prompt, `questionary.confirm()` with default parameter
- rich documentation (rich.readthedocs.io) — `Console(no_color=...)`, `Progress` components, `Console.is_terminal`
- `.planning/phases/02-file-upload-transfer/02-UI-SPEC.md` — approved UI contract (questionary + rich, copywriting, TTY fallback behavior)
- `.planning/phases/02-file-upload-transfer/02-CONTEXT.md` — locked decisions

### Tertiary (LOW confidence — hardware validation required)
- Multi-segment protocol for 587 KB file: behavior unconfirmed (capture used 23 KB file only)
- Per-chunk timeout values: 145–175 ms observed in capture; real hardware may vary
- Whether Auth+Status re-run is strictly required for upload session (capture shows it, but necessity unconfirmed in isolation)

---

## Metadata

**Confidence breakdown:**
- Protocol sequence (10 steps): HIGH — direct byte observation, all 10 steps confirmed with frame numbers
- Frame byte values: HIGH — hex-decoded from capture using automated Python analysis
- Chunk format (paylen, seq, channel): HIGH — verified across 6 chunks in capture
- Per-chunk ACK cadence (stop-and-wait, every chunk): HIGH — confirmed from all 6 chunks
- EOF/EOF-ACK frame bytes: HIGH — frame 1131/1143/1145 byte-confirmed
- Multi-segment behavior for large file: LOW — observed only for 23 KB file; large file unconfirmed
- Timeout values: LOW — based on capture timing; hardware tuning required
- questionary + rich API usage: MEDIUM — based on official docs; no hardware test yet

**Research date:** 2026-05-29
**Valid until:** 2026-07-29 (60 days; PCAP facts immutable; library APIs stable)
