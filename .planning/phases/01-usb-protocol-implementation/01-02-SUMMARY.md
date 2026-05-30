# Wave 1 Summary: Pure Protocol Layer

## Public Surface of `spr_tool/protocol.py`

### Named Constants
- `VENDOR_ID` (int): `0x19a5` - Radio USB Vendor ID.
- `PRODUCT_ID` (int): `0x0012` - Radio USB Product ID.
- `PROGRAMMING_CTRL_IFACE` (int): `2` - CDC Control Interface (retains SET_LINE_CODING / SET_CONTROL_LINE_STATE).
- `PROGRAMMING_DATA_IFACE` (int): `3` - CDC Data Interface (hosts EP 0x04 OUT and EP 0x84 IN).
- `EP_SPR_OUT` (int): `0x04` - Bulk OUT Endpoint (host -> radio).
- `EP_SPR_IN` (int): `0x84` - Bulk IN Endpoint (radio -> host).
- `MSG_AUTH` (int): `0x0020` - Little-endian message type code for auth query.
- `MSG_STATUS` (int): `0x0021` - Little-endian message type code for status query.
- `CHANNEL_AUTH` (bytes): `b"\x10\x00\x00\x02"` - Byte routing header for auth query.
- `CHANNEL_STATUS` (bytes): `b"\x11\x00\x00\x02"` - Byte routing header for status query.
- `AUTH_QUERY_XML` (bytes): `79` bytes login XML payload.
- `STATUS_QUERY_XML` (bytes): `94` bytes status request XML payload.

### API Functions
- `pack_out_frame(msg_type: int, payload: bytes, channel: bytes) -> bytes`
  - Validates `channel` has length 4 (raises `ValueError` otherwise).
  - Packs little-endian 8-byte header (`msg_type`, `payload_len`, `channel`) and appends payload.
- `build_auth_frame() -> bytes`
  - Convenience wrapper returning a fully-built 87-byte outbound auth frame.
- `build_status_frame() -> bytes`
  - Convenience wrapper returning a fully-built 102-byte outbound status query frame.
- `extract_xml_documents(buf: bytes) -> list[str]`
  - Scans a raw byte stream for all occurrences of the `b"<?xml"` signature.
  - Returns a list of decoded, BOM-stripped (`\ufeff` removed), and whitespace-trimmed XML document strings.
  - Multi-frame buffer safe.
- `parse_status(xml_text: str) -> dict`
  - Parses status XML document and extracts `"serial_num"` (preserves leading zero as string, e.g. `"046932"`) and `"control_software_version"`.
  - Raises `ValueError` if `<serial_num>` is missing or empty (fail-fast).

## Offline Testing Results
- Verified with `python -m pytest tests/test_protocol.py -v`.
- All 8 unit tests passed successfully.
