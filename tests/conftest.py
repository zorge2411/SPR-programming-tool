"""
Test fixtures for the SPR 7800S radio programming tool test suite.
These byte fixtures are extracted verbatim from spr_prog_capture.json
frames 599, 605, and 613. The 16-byte inbound prefix is intentional,
as inbound framing differs from the 8-byte OUT header.
"""

import unittest.mock
import pytest
import usb.core
import logging
from pathlib import Path
from spr_tool.logging_config import get_audit_logger, AUDIT_LOG_PATH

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


@pytest.fixture
def extended_status_frame():
    """
    EP 0x84 IN extended status response with all D-03 category fields.
    1655 bytes total. 16-byte USB prefix + 1639-byte synthesized XML at offset 16.

    Source: Synthesized from real spr_sus_capture.json data where available,
    with representative values added for Audio and RF categories not present in capture.

    Field coverage by category:
      Firmware (2):     control_software_version, ipl_software_version
                        Values: real from frame 154 (SPR_RELEASE_B_7_06_00, 04.05)
      Network (11):     net_name, frequency, bandwidth, radio_mode, covert_mode,
                        beacon_mode, plain_text_mode, relay_net, active_relay, role_id, echelon_id
                        Values: real from frame 174 (net_change), role_id from frame 116 (mission)
      Battery (8):      battery_id, voltage, temperature, design_capacity,
                        nominal_available_capacity, last_measured_discharge,
                        compensated_available_capacity, li_ion (nested under <li_ion> element)
                        Values: real from frame 178 (battery); note: nested under <li_ion> wrapper
      GPS (3):          space_vehicle_info (child elements), gps_fix, horizontal_accuracy
                        Values: real from frame 164 (gps); gps_fix/horizontal_accuracy use
                        value="" attribute format (NOT text content); 2 satellite children
      RF (4):           signal_strength, tx_status, rx_status, power
                        Values: power=3 real from frame 174; signal_strength/tx_status/rx_status
                        synthesized (not observed in capture)
      Loaded Files (7): fill_file_details, key_file_details, role_file_details,
                        system_config_file_details, cam_vector_file_details, crypto, modem
                        Values: fill/role empty, others real from frame 116 (mission);
                        crypto/modem synthesized (not in capture)
      Audio (6):        headset, usbaudio, vol, alc, mic, sidetone
                        Values: synthesized (audio status not observed in capture)

    USB prefix (16 bytes): outer 8 B (00 00 00 00 00 02 11 00) + inner 8 B
      msg_type=0x0023, paylen=0x0667=1639, channel=00021100

    Leading zeros preserved: serial_num=046932, ipl_software_version=04.05
    """
    hex_str = (
        "00000000000211002300670600021100"  # 16-byte USB prefix
        "3c3f786d6c2076657273696f6e3d22312e302220656e636f64696e673d225554"
        "462d38223f3e3c7374617475733e3c7265717565737420747970653d22726164"
        "696f222f3e3c73657269616c5f6e756d3e3034363933323c2f73657269616c5f"
        "6e756d3e3c636f6e74726f6c5f736f6674776172655f76657273696f6e3e5350"
        "525f52454c454153455f425f375f30365f30303c2f636f6e74726f6c5f736f66"
        "74776172655f76657273696f6e3e3c69706c5f736f6674776172655f76657273"
        "696f6e3e30342e30353c2f69706c5f736f6674776172655f76657273696f6e3e"
        "3c6e65745f6e616d653e47463144454c3c2f6e65745f6e616d653e3c66726571"
        "75656e63793e3336373430303030303c2f6672657175656e63793e3c62616e64"
        "77696474683e776964653530303c2f62616e6477696474683e3c726164696f5f"
        "6d6f64653e7878787835783c2f726164696f5f6d6f64653e3c636f766572745f"
        "6d6f64653e66616c73653c2f636f766572745f6d6f64653e3c626561636f6e5f"
        "6d6f64653e66616c73653c2f626561636f6e5f6d6f64653e3c706c61696e5f74"
        "6578745f6d6f64653e66616c73653c2f706c61696e5f746578745f6d6f64653e"
        "3c72656c61795f6e65743e747275653c2f72656c61795f6e65743e3c61637469"
        "76655f72656c61793e66616c73653c2f6163746976655f72656c61793e3c726f"
        "6c655f69643e34363933323c2f726f6c655f69643e3c656368656c6f6e5f6964"
        "3e3c2f656368656c6f6e5f69643e3c7369676e616c5f737472656e6774683e2d"
        "38353c2f7369676e616c5f737472656e6774683e3c74785f7374617475733e69"
        "646c653c2f74785f7374617475733e3c72785f7374617475733e616374697665"
        "3c2f72785f7374617475733e3c706f7765723e333c2f706f7765723e3c6c695f"
        "696f6e3e3c7374617475733e6f6b3c2f7374617475733e3c74656d7065726174"
        "7572653e323939343c2f74656d70657261747572653e3c626174746572795f69"
        "643e353830324646344346464646464646463c2f626174746572795f69643e3c"
        "6e6f6d696e616c5f617661696c61626c655f63617061636974793e36323c2f6e"
        "6f6d696e616c5f617661696c61626c655f63617061636974793e3c6c6173745f"
        "6d656173757265645f6469736368617267653e373332353c2f6c6173745f6d65"
        "6173757265645f6469736368617267653e3c636f6d70656e73617465645f6176"
        "61696c61626c655f63617061636974793e343534393c2f636f6d70656e736174"
        "65645f617661696c61626c655f63617061636974793e3c64657369676e5f6361"
        "7061636974793e373735303c2f64657369676e5f63617061636974793e3c766f"
        "6c746167653e333732303c2f766f6c746167653e3c2f6c695f696f6e3e3c7370"
        "6163655f76656869636c655f696e666f3e3c736174656c6c6974652073766964"
        "3d22342220636e6f3d223232222f3e3c736174656c6c69746520737669643d22"
        "392220636e6f3d223237222f3e3c2f73706163655f76656869636c655f696e66"
        "6f3e3c6770735f6669782076616c75653d2230222f3e3c686f72697a6f6e7461"
        "6c5f61636375726163792076616c75653d2230222f3e3c66696c6c5f66696c65"
        "5f64657461696c733e3c2f66696c6c5f66696c655f64657461696c733e3c6b65"
        "795f66696c655f64657461696c733e44656661756c74206b6579732066696c65"
        "3c2f6b65795f66696c655f64657461696c733e3c726f6c655f66696c655f6465"
        "7461696c733e3c2f726f6c655f66696c655f64657461696c733e3c7379737465"
        "6d5f636f6e6669675f66696c655f64657461696c733e63616c69627261746564"
        "2073797374656d2066696c653c2f73797374656d5f636f6e6669675f66696c65"
        "5f64657461696c733e3c63616d5f766563746f725f66696c655f64657461696c"
        "733e64656661756c742043414d20766563746f722066696c653c2f63616d5f76"
        "6563746f725f66696c655f64657461696c733e3c63727970746f3e6c6f616465"
        "643c2f63727970746f3e3c6d6f64656d3e6c6f616465643c2f6d6f64656d3e3c"
        "686561647365743e656e61626c65643c2f686561647365743e3c757362617564"
        "696f3e64697361626c65643c2f757362617564696f3e3c766f6c3e37353c2f76"
        "6f6c3e3c616c633e656e61626c65643c2f616c633e3c6d69633e656e61626c65"
        "643c2f6d69633e3c73696465746f6e653e35303c2f73696465746f6e653e3c2f"
        "7374617475733e"
    )
    return bytes.fromhex(hex_str)


@pytest.fixture
def audit_log_path(tmp_path):
    """
    Provide a temporary path for audit trail logging.

    Tests use this fixture to redirect the audit log to a temporary file,
    avoiding pollution of the user's ~/.config directory.

    Args:
        tmp_path: pytest temporary directory

    Returns:
        Path: A path to a temporary JSONL file
    """
    return tmp_path / "upload_history.jsonl"


@pytest.fixture
def audit_logger(audit_log_path, monkeypatch):
    """
    Provide a configured audit logger using a temporary file.

    This fixture:
    1. Redirects AUDIT_LOG_PATH to the temporary file
    2. Clears any existing handlers on the audit logger
    3. Returns a fresh audit logger ready for testing

    Args:
        audit_log_path: Temporary path from audit_log_path fixture
        monkeypatch: pytest monkeypatch fixture

    Returns:
        logging.Logger: The configured audit logger
    """
    # Monkeypatch AUDIT_LOG_PATH to use the temporary file
    monkeypatch.setattr(
        "spr_tool.logging_config.AUDIT_LOG_PATH",
        audit_log_path
    )

    # Get the logger and clear any existing handlers
    logger = logging.getLogger("spr_tool.audit")
    logger.handlers.clear()

    # Return a fresh logger via get_audit_logger()
    return get_audit_logger()
