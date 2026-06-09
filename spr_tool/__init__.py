"""
SPR 7800S Radio Programming Tool.

Public API:
- SPRRadio: USB driver for radio communication
- record_upload_attempt: Record upload history
- read_history: Read previous uploads

Example:
    from spr_tool import SPRRadio, record_upload_attempt

    radio = SPRRadio()
    radio.connect()
    radio.send_file("firmware.hcpa")
    record_upload_attempt("046932", "firmware.hcpa", 586733, "success", 0)
"""

from spr_tool.usb_driver import SPRRadio
from spr_tool.audit_trail import record_upload_attempt, read_history

__version__ = "1.0.0"
__all__ = [
    "SPRRadio",
    "record_upload_attempt",
    "read_history",
]
