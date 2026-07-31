"""Tests for spr_tool/pi_button_map.py — load/save/validate with D-09 fallback
and D-10 distinct-button invariant.

Mirrors tests/test_pi_firmware_pointer.py's tmp_path style: every case overrides
the default path so the real ~/.config is never touched.
"""
import json

import pytest

from spr_tool.pi_button_map import (
    DEFAULT_MAPPING_PATH,
    load_mapping,
    save_mapping,
)
from spr_tool import pi_config


# ---------------------------------------------------------------------------
# load_mapping: happy path
# ---------------------------------------------------------------------------

def test_load_valid_mapping(tmp_path):
    """Valid saved mapping is returned as-is."""
    path = tmp_path / "button_map.json"
    path.write_text(json.dumps({"confirm": 15, "cancel": 26}))

    result = load_mapping(path=path)

    assert result == {"confirm": 15, "cancel": 26}


def test_load_mapping_round_trips_after_save(tmp_path):
    """save_mapping then load_mapping returns the saved pins."""
    path = tmp_path / "button_map.json"

    save_mapping(15, 26, path=path)
    result = load_mapping(path=path)

    assert result == {"confirm": 15, "cancel": 26}


# ---------------------------------------------------------------------------
# load_mapping: D-09 fallback cases
# ---------------------------------------------------------------------------

def test_load_mapping_missing_file_returns_defaults(tmp_path):
    """A missing file silently falls back to A=Confirm / B=Cancel (D-09)."""
    path = tmp_path / "nonexistent.json"

    result = load_mapping(path=path)

    assert result == {"confirm": pi_config.BUTTON_A_PIN, "cancel": pi_config.BUTTON_B_PIN}


def test_load_mapping_malformed_json_returns_defaults(tmp_path):
    """Malformed JSON silently falls back to defaults (D-09)."""
    path = tmp_path / "button_map.json"
    path.write_text("not valid json {{{{")

    result = load_mapping(path=path)

    assert result == {"confirm": pi_config.BUTTON_A_PIN, "cancel": pi_config.BUTTON_B_PIN}


def test_load_mapping_out_of_pool_pin_returns_defaults(tmp_path):
    """A pin not in the six-pin pool falls back to defaults (D-09, Pitfall 2)."""
    path = tmp_path / "button_map.json"
    path.write_text(json.dumps({"confirm": 99, "cancel": 20}))

    result = load_mapping(path=path)

    assert result == {"confirm": pi_config.BUTTON_A_PIN, "cancel": pi_config.BUTTON_B_PIN}


def test_load_mapping_duplicate_pins_returns_defaults(tmp_path):
    """Duplicate confirm==cancel falls back to defaults (D-10 invariant, Pitfall 2)."""
    path = tmp_path / "button_map.json"
    path.write_text(json.dumps({"confirm": 21, "cancel": 21}))

    result = load_mapping(path=path)

    assert result == {"confirm": pi_config.BUTTON_A_PIN, "cancel": pi_config.BUTTON_B_PIN}


# ---------------------------------------------------------------------------
# save_mapping: structural guarantees
# ---------------------------------------------------------------------------

def test_save_mapping_creates_parent_dir(tmp_path):
    """save_mapping creates missing parent directories (D-07)."""
    path = tmp_path / "nested" / "subdir" / "button_map.json"

    save_mapping(15, 26, path=path)

    assert path.exists()


def test_save_mapping_atomic_write_leaves_no_tmp_file(tmp_path):
    """After save_mapping completes the .tmp sibling must be gone (Pitfall 3)."""
    path = tmp_path / "button_map.json"

    save_mapping(15, 26, path=path)

    tmp_sibling = path.with_suffix(".tmp")
    assert not tmp_sibling.exists()


def test_save_mapping_overwrites_existing_file(tmp_path):
    """save_mapping replaces a previously saved mapping with the new one."""
    path = tmp_path / "button_map.json"
    save_mapping(15, 26, path=path)

    save_mapping(12, 19, path=path)
    result = load_mapping(path=path)

    assert result == {"confirm": 12, "cancel": 19}


# ---------------------------------------------------------------------------
# Module-level exports
# ---------------------------------------------------------------------------

def test_default_mapping_path_is_exported():
    """DEFAULT_MAPPING_PATH is exported as a module-level attribute."""
    from spr_tool import pi_button_map
    assert hasattr(pi_button_map, "DEFAULT_MAPPING_PATH")
