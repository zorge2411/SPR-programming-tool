"""Tests for upload UI confirmation dialogs."""

import pytest
from unittest.mock import MagicMock, patch
from spr_tool import upload_ui


def test_confirm_upload_default_no():
    """Task 3: confirm_upload() has default=False."""
    with patch("spr_tool.upload_ui.questionary.confirm") as mock_confirm:
        mock_confirm.return_value.ask.return_value = False

        result = upload_ui.confirm_upload("046932")

        # Verify questionary.confirm was called with default=False
        call_args = mock_confirm.call_args
        assert call_args is not None
        assert call_args[1]["default"] is False
        assert result is False


def test_confirm_upload_returns_true_on_yes():
    """Task 3: confirm_upload() returns True when user answers yes."""
    with patch("spr_tool.upload_ui.questionary.confirm") as mock_confirm:
        mock_confirm.return_value.ask.return_value = True

        result = upload_ui.confirm_upload("046932")

        assert result is True


def test_confirm_upload_returns_false_on_no():
    """Task 3: confirm_upload() returns False when user answers no."""
    with patch("spr_tool.upload_ui.questionary.confirm") as mock_confirm:
        mock_confirm.return_value.ask.return_value = False

        result = upload_ui.confirm_upload("046932")

        assert result is False


def test_confirm_upload_includes_serial_in_prompt():
    """Task 3: confirm_upload() includes serial number in the prompt."""
    with patch("spr_tool.upload_ui.questionary.confirm") as mock_confirm:
        mock_confirm.return_value.ask.return_value = False

        upload_ui.confirm_upload("046932")

        # Verify the serial is in the prompt message
        call_args = mock_confirm.call_args
        prompt = call_args[0][0]
        assert "046932" in prompt
        assert "firmware" in prompt.lower()


def test_confirm_reconnect_default_no():
    """Task 3: confirm_reconnect() has default=False."""
    with patch("spr_tool.upload_ui.questionary.confirm") as mock_confirm:
        mock_confirm.return_value.ask.return_value = False

        result = upload_ui.confirm_reconnect()

        # Verify questionary.confirm was called with default=False
        call_args = mock_confirm.call_args
        assert call_args is not None
        assert call_args[1]["default"] is False
        assert result is False


def test_confirm_reconnect_auto_enter_false():
    """Task 3: confirm_reconnect() has auto_enter=False."""
    with patch("spr_tool.upload_ui.questionary.confirm") as mock_confirm:
        mock_confirm.return_value.ask.return_value = False

        upload_ui.confirm_reconnect()

        # Verify questionary.confirm was called with auto_enter=False
        call_args = mock_confirm.call_args
        assert call_args is not None
        assert call_args[1]["auto_enter"] is False


def test_confirm_reconnect_returns_true_on_yes():
    """Task 3: confirm_reconnect() returns True when user answers yes."""
    with patch("spr_tool.upload_ui.questionary.confirm") as mock_confirm:
        mock_confirm.return_value.ask.return_value = True

        result = upload_ui.confirm_reconnect()

        assert result is True


def test_confirm_reconnect_returns_false_on_no():
    """Task 3: confirm_reconnect() returns False when user answers no."""
    with patch("spr_tool.upload_ui.questionary.confirm") as mock_confirm:
        mock_confirm.return_value.ask.return_value = False

        result = upload_ui.confirm_reconnect()

        assert result is False


def test_confirm_reconnect_includes_guidance_in_prompt():
    """Task 3: confirm_reconnect() includes recovery guidance in prompt."""
    with patch("spr_tool.upload_ui.questionary.confirm") as mock_confirm:
        mock_confirm.return_value.ask.return_value = False

        upload_ui.confirm_reconnect()

        # Verify the prompt includes guidance
        call_args = mock_confirm.call_args
        prompt = call_args[0][0]
        assert "disconnected" in prompt.lower()
        assert "reconnect" in prompt.lower()
        assert "usb" in prompt.lower() or "cable" in prompt.lower()
