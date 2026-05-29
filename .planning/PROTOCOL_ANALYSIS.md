# Harris SPR 7800S USB Protocol Analysis

## Overview
The radio uses USB CDC (Communications Device Class) with vendor-specific control transfers for commands and bulk endpoints for data.

## USB Device Info (from Enumeration)
- **Bus**: USB 1.3
- **Device Address**: 3
- **Endpoints**: 0x00 (control), 0x02 (bulk out), 0x80/0x81/0x82 (bulk in), 0x83/0x84

## Protocol Phases

### Phase 1: Enumeration (Frames 1-10)
```
1. GET_DESCRIPTOR (Device)
   - Length: 18 bytes
   - Get device ID, vendor ID, serial number reference

2. GET_DESCRIPTOR (Config)
   - Length: 405 bytes
   - Get endpoint and interface info

3. SET_CONFIGURATION
   - Activate default configuration
```

**Serial Number Location**:
- String Descriptor at index 0x06
- Requested in Frames 175-177 (4 byte header + 72 bytes content)
- Format: Standard USB string descriptor (UTF-16 LE with length prefix)

### Phase 2: Command/Setup (Frames 19-72)
Repeating pattern with vendor-specific control transfers:

```
Command Sequence:
  1. CONTROL OUT (0x21) - Send command
     bmRequestType: 0x21 (class, recipient=interface)
     wLength: 12 bytes
     Payload: 12-byte command structure
     
     Format (little-endian):
     Bytes 0-3:  0x00000008 (fixed header value)
     Bytes 4-7:  0x0000000C (fixed length value)
     Bytes 8-11: Command code (varies, see below)
  
  2. Status Read (0x81)
     - 1 byte ACK response
  
  3. CONTROL IN (0xa1) - Read command response
     wLength: 4096 bytes max
  
  4. Data Read (0x80)
     - Variable length response (typically 16 bytes)
     - Contains command-specific data
```

**Command Codes Observed**:
```
0x02-0x0F, 0x1F, 0x2A, 0x2D, 0x33, 0x38, 0x3E, 0x44, 0x4F, 0x53,
0x5E, 0x77, 0x81, 0xA2, 0xA6, 0xAC, 0xB9, 0xBB, 0xBD, 0xC0-0xC9,
0xCC-0xCE, 0xD1, 0xD4, 0xD7-0xD8, 0xDA-0xDB, 0xDE-0xE5, 0xE8-0xEC

Sample pattern from PCAP:
- 0xE2, 0xE3, 0xE5, 0xE8, 0xE9, 0xEA, 0xEB, 0xEC (incrementing)
```

**Likely Command Categories**:
- Device interrogation (read serial, firmware version, status)
- Setup/initialization commands
- File transfer protocol setup
- Verification/completion handshake

### Phase 3: File Upload (Frames 31-75)
```
BULK OUT (Endpoint 0x02):
  - Direction: Host → Radio
  - Data size: Variable chunks (observed: 180-386 bytes per packet)
  - Total: ~330 packets in sample
  - Total size: ~71 KB (likely programming file)
  
  - Chunking strategy: Need to determine
    * Fixed chunk size? (256-512 typical)
    * Or variable based on protocol?
    * Timing between chunks?
```

**Implementation Notes**:
- File is already in .hcpa (binary) format
- No protocol wrapper observed (raw binary transfer)
- May need to send header commands before file data
- Timing/delays critical (USB bulk scheduling)

### Phase 4: Verification/Readback (Frames 77+)
```
BULK IN (Endpoint 0x82):
  - Direction: Radio → Host
  - Data blocks: 16,384 bytes each (ring buffered)
  - Total transfers: ~93 packets
  - Total data: ~1,523,712 bytes (1.5 MB)
  
  Purpose (uncertain):
  a) Readback of uploaded firmware (for CRC verification)
  b) Full memory dump for validation
  c) Firmware image reload
```

**Verification Strategy**:
- Compare uploaded bytes vs. readback bytes
- Perform CRC/checksum if format known
- Flag any mismatches as failure
- May need to sample-check rather than full compare (1.5 MB large)

## Endpoint Summary

| Endpoint | Direction | Type | Purpose |
|----------|-----------|------|---------|
| 0x00 | Bidirectional | Control | USB standard control/device info |
| 0x02 | Out | Bulk | Upload programming file |
| 0x80 | In | Bulk | Command response data |
| 0x81 | In | Interrupt | Status ACKs (1 byte) |
| 0x82 | In | Bulk | Readback/verification data |
| 0x83 | In | Interrupt | Unknown (no data) |
| 0x84 | In | Bulk | Unknown (3456 bytes total) |

## Reverse-Engineering Gaps
The following require hardware testing to determine:
1. **Exact command semantics**: What does each 0xXX command do?
2. **Setup sequence timing**: Are delays required between commands?
3. **File chunk boundary requirements**: Does file upload have constraints?
4. **Readback data format**: How is verification data structured?
5. **Error responses**: How does radio signal errors?
6. **Timeout values**: What's the max wait for each operation?
7. **Retry behavior**: Can operations be retried, or is state lost?

## Testing Checklist
- [ ] Device detection (enumerate USB, read serial)
- [ ] Command handshake (send/receive vendor control)
- [ ] Small file upload (< 1 KB)
- [ ] Large file upload (full .hcpa)
- [ ] Readback verify (compare uploaded vs. read)
- [ ] Error scenarios (disconnect, timeout, bad chunk)
- [ ] Repeated uploads (state/reset handling)

## References
- USB spec: USB CDC class spec (bClassCode 0x02)
- Vendor command format: Custom, derived from PCAP analysis
- Packet capture source: `spr_prog_capture.json` (1732 packets)
