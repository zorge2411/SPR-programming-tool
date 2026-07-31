"""Runtime button-role mapping persistence (D-06/D-07/D-08/D-09/D-10).

pi_config.py stays the DEFAULT source of the Confirm/Cancel mapping; this JSON
file at ~/.config/spr-tool/button_map.json is a runtime OVERRIDE only. Any
missing / corrupt / invalid / duplicate mapping silently falls back to defaults
(D-09) so the appliance always boots usable. Writes are atomic (tmp + replace)
so an abrupt SD-card power loss cannot leave a half-written file (Pitfall 3).
"""
import json
from pathlib import Path

from spr_tool import pi_config

DEFAULT_MAPPING_PATH = Path.home() / ".config" / "spr-tool" / "button_map.json"


def _valid_pins() -> set:
    return {
        pi_config.BUTTON_A_PIN, pi_config.BUTTON_B_PIN,
        pi_config.BUTTON_X_PIN, pi_config.BUTTON_Y_PIN,
        pi_config.BUTTON_START_PIN, pi_config.BUTTON_SELECT_PIN,
    }


def default_mapping() -> dict:
    return {"confirm": pi_config.BUTTON_A_PIN, "cancel": pi_config.BUTTON_B_PIN}


def load_mapping(path: Path = DEFAULT_MAPPING_PATH) -> dict:
    """Load the saved button mapping from *path*, falling back to defaults on any
    problem (missing file, malformed JSON, out-of-pool pin, duplicate confirm==cancel).

    Args:
        path: path to the button_map.json override file.  Defaults to
              DEFAULT_MAPPING_PATH; tests pass a tmp_path-based override.

    Returns:
        dict with keys ``confirm`` and ``cancel`` mapped to BCM pin ints.
    """
    try:
        data = json.loads(path.read_text())
        confirm, cancel = int(data["confirm"]), int(data["cancel"])
        pool = _valid_pins()
        if confirm not in pool or cancel not in pool or confirm == cancel:
            raise ValueError("invalid or duplicate mapping")
        return {"confirm": confirm, "cancel": cancel}
    except (OSError, ValueError, KeyError, TypeError):
        return default_mapping()


def save_mapping(confirm_pin: int, cancel_pin: int,
                 path: Path = DEFAULT_MAPPING_PATH) -> None:
    """Persist *confirm_pin* / *cancel_pin* to *path* atomically.

    Creates the parent directory if absent (D-07).  Writes to a ``.tmp``
    sibling first, then atomically renames it into place so a mid-write
    power loss cannot corrupt the stored mapping (Pitfall 3).

    Args:
        confirm_pin: BCM pin number for the Confirm button role.
        cancel_pin:  BCM pin number for the Cancel button role.
        path:        destination file path (default: DEFAULT_MAPPING_PATH).
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"confirm": confirm_pin, "cancel": cancel_pin}))
    tmp.replace(path)
