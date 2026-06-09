# MVP Requirements: SPR 7800S Radio Programming Tool

## Functional Requirements

### F1: Device Detection & Connection
**Goal**: User connects radio, tool detects it
- Read radio serial number via USB descriptor (string index 0x06)
- Display device info in TUI (product name, serial number)
- Handle device not found gracefully
- Detect USB disconnection mid-operation

### F2: File Selection
**Goal**: User picks a .hcpa file to upload
- Browse mounted USB drives / filesystem
- Filter/display .hcpa files only
- Show file size and path
- Support directories with multiple .hcpa files

### F3: Upload Programming File
**Goal**: Send .hcpa file to radio
- Implement USB protocol from PCAP analysis:
  - Send vendor control commands (setup phase)
  - Send file in chunks via bulk endpoint 0x02
  - Handle chunk sizing (256-512 byte chunks typical)
  - Manage timing/delays between commands
- Show real-time progress (bytes sent, %)
- Validate file integrity (size matches, no corruption)

### F4: Status & Verification
**Goal**: Confirm upload succeeded
- Read acknowledgments from endpoint 0x81 (1-byte status)
- Parse responses from endpoint 0x80 (16-byte data)
- Detect errors (invalid response, timeout, mismatch)
- Initiate readback from endpoint 0x82 to verify
- Compare uploaded vs. readback data (CRC or sample check)

### F5: Logging
**Goal**: Maintain audit trail
- Log each upload: timestamp, serial number, filename, status
- Store in JSON or CSV
- Show upload history in TUI
- Include error details if failed

## Non-Functional Requirements

### NF1: User Experience
- Real-time feedback (progress bar, status messages)
- Clear error messages ("Device disconnected", "File not found", "Upload failed at X%")
- Responsive TUI (no freezing during transfers)
- Confirmation before destructive actions (e.g., "Upload will replace firmware. Continue?")

### NF2: Reliability
- Timeout handling (30-60s per upload)
- Graceful recovery from disconnection
- No data corruption on partial uploads
- Retry logic for transient errors (e.g., USB glitches)

### NF3: Performance
- Upload should complete in <5 min (target, depends on file size)
- TUI responsive even during large readback transfers
- Minimal USB bandwidth waste (bundle commands where possible)

### NF4: Compatibility
- Work on Linux (Ubuntu 20.04+, Debian, etc.)
- Support multiple USB COM ports (in case multiple radios)
- Handle different .hcpa file sizes (tested range: TBD)

## Success Acceptance Criteria
1. ✓ Tool connects to SPR 7800S and reads serial number
2. ✓ User can select and upload a .hcpa file
3. ✓ Upload completes without corruption
4. ✓ Tool verifies upload (reads back and validates)
5. ✓ Serial number and upload timestamp logged
6. ✓ TUI shows real-time progress and clear status
7. ✓ Error recovery works (disconnect/reconnect handled)

## Scope Exclusions (Phase 2+)
- Multiple simultaneous radio programming
- Firmware backup/restore
- Radio parameter editing (file pre-creation only)
- Network/cloud logging
- Windows support (Linux MVP only)
- GUI version (TUI MVP only)
