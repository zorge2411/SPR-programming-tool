"""Tests for spr_tool/pi_power.py — injectable shutdown seam (D-16).

The test monkeypatches subprocess.run so the host is never actually shut down.
Mirrors the MagicMock pattern from tests/test_pi_ui.py.
"""
import unittest.mock

import pytest

from spr_tool import pi_power


def test_poweroff_calls_systemctl(monkeypatch):
    """poweroff() shells out to ['systemctl', 'poweroff'] with check=True,
    never actually halting the dev host."""
    mock_run = unittest.mock.MagicMock()
    monkeypatch.setattr(pi_power.subprocess, "run", mock_run)

    pi_power.poweroff()

    mock_run.assert_called_once_with(["systemctl", "poweroff"], check=True)
