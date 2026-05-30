"""
Test fixtures for the SPR 7800S radio programming tool test suite.
These byte fixtures are extracted verbatim from spr_prog_capture.json
frames 599, 605, and 613. The 16-byte inbound prefix is intentional,
as inbound framing differs from the 8-byte OUT header.
"""

import unittest.mock
import pytest
import usb.core

@pytest.fixture
def frame_599_response():
    """
    EP 0x84 IN frame 599 (response 'Succeeded', 112 bytes total).
    16-byte prefix, then XML at offset 16.
    """
    hex_str = (
        "00000000000210000100600000021000"
        "3c3f786d6c2076657273696f6e3d22312e302220656e636f64696e673d225554"
        "462d38223f3e3c726573706f6e73653e3c726573756c7420636f64653d223022"
        "20737472696e673d22537563636565656564222f3e3c2f726573706f6e73653e"
    )
    return bytes.fromhex(hex_str)

@pytest.fixture
def frame_605_status():
    """
    EP 0x84 IN frame 605 (status response with serial_num, 249 bytes total).
    16-byte prefix, then XML at offset 16.
    Contains <serial_num>046932</serial_num>.
    """
    hex_str = (
        "00000000000211002300e90000021100"
        "3c3f786d6c2076657273696f6e3d22312e302220656e636f64696e673d225554"
        "462d38223f3e3c7374617475733e3c7265717565737420747970653d22726164"
        "696f222f3e3c73657269616c5f6e756d3e3034363933323c2f73657269616c5f"
        "6e756d3e3c636f6e74726f6c5f736f6674776172655f76657273696f6e3e5350"
        "525f52454c454153455f425f375f30365f30303c2f636f6e74726f6c5f736f66"
        "74776172655f76657273696f6e3e3c69706c5f736f6674776172655f76657273"
        "696f6e3e30342e30353c2f69706c5f736f6674776172655f76657273696f6e3e"
        "3c2f7374617475733e"
    )
    return bytes.fromhex(hex_str)

@pytest.fixture
def frame_613_role():
    """
    EP 0x84 IN frame 613 (role doc with <id>, 205 bytes total).
    XML at offset 21; bytes 18-20 are a UTF-8 BOM ef:bb:bf.
    """
    hex_str = (
        "00000000000203001500bd00000203000100efbbbf3c3f786d6c207665727369"
        "6f6e3d22312e302220656e636f64696e673d227574662d38223f3e0d0a3c726f"
        "6c653e0d0a20203c6465736372697074696f6e20746578743d2222202f3e0d0a"
        "20203c656368656c6f6e2069643d2222202f3e0d0a20203c6964206e616d653d"
        "22343639333222202f3e0d0a20203c636f6e6669672d6964206e616d653d2248"
        "4a5622202f3e0d0a20203c73612d6672616d65207375622d6672616d653d2239"
        "22202f3e0d0a3c2f726f6c653e"
    )
    return bytes.fromhex(hex_str)

@pytest.fixture
def mock_radio(frame_599_response, frame_605_status):
    """
    Reusable mock usb.core.Device configured to behave like the real radio.
    Defers to an internal read queue to simulate responses from EP 0x84.
    """
    device = unittest.mock.MagicMock(spec=usb.core.Device)
    device.idVendor = 0x19a5
    device.idProduct = 0x0012
    device.bus = 1
    device.address = 4
    
    device.is_kernel_driver_active.return_value = False
    device.ctrl_transfer.side_effect = lambda bmRequestType, bRequest, wValue, wIndex, data_or_wLength, timeout=None: (
        len(data_or_wLength) if data_or_wLength is not None else 0
    )
    device.write.side_effect = lambda endpoint, data, timeout=None: len(data)
    
    # We maintain a list of responses to return on consecutive read calls.
    # A None sentinel in the queue causes the mock to raise USBTimeoutError,
    # which lets tests simulate a drain read that finds no waiting frame.
    read_queue = [frame_599_response, frame_605_status]

    def mock_read(endpoint, size, timeout=None):
        if not read_queue:
            raise usb.core.USBTimeoutError("[Errno 110] Operation timed out")
        item = read_queue.pop(0)
        if item is None:
            raise usb.core.USBTimeoutError("[Errno 110] Operation timed out")
        return item

    device.read.side_effect = mock_read
    device._read_queue = read_queue  # Expose to individual tests to let them override/seed
    
    return device
