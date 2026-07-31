# Phase 10: Setup menu — remappable button keys - Research

**Researched:** 2026-07-31
**Domain:** Raspberry Pi appliance UI extension (gpiozero button remapping, JSON runtime
persistence, polkit/sudoers privilege plumbing for non-root shutdown)
**Confidence:** HIGH (privilege mechanism, shutdown invocation, XDG persistence — verified
against current official docs/changelogs) / MEDIUM (exact Raspberry Pi OS package state,
since it can't be probed live from this research pass — flagged explicitly below)

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

#### Roles & button pool
- **D-01:** Only two logical roles are remappable — **Confirm** and **Back/Cancel**
  (the two actions that exist in the appliance today). No new roles are introduced.
  The Home-menu "select" action stays equal to Confirm (not split out).
- **D-02:** The assignable pool is **all six action buttons** — A(21), B(20), X(15),
  Y(12), Start(19), Select(26). The four spare keys become eligible to be Confirm or
  Cancel. This requires adding the four confirmed spare pins to `pi_config.py` and
  constructing all six action buttons in `PiButtons`.
- **D-03:** **One role per button.** Each role maps to exactly one physical button;
  a button holds at most one role. Unassigned action keys simply do nothing.

#### Remap capture UX
- **D-04:** **Learn mode (press-to-assign).** The screen prompts "Press the button
  for CONFIRM", captures whichever action-button pin fires next, then prompts for
  CANCEL. No requirement for the appliance to know printed button labels — it works
  off captured pins (mirrors Phase 9's discovery approach).
- **D-05:** During capture, **D-pad presses are ignored** — only the six action
  buttons are captured. The D-pad remains permanently navigation-only.
- **D-06:** **Apply + persist immediately.** Each captured assignment takes effect
  and is written to disk right away; no staging / "unsaved changes" / explicit-save
  step. The Setup screen reflects the current live mapping.

#### Persistence & defaults
- **D-07:** The mapping persists to **`~/.config/spr-tool/button_map.json`** (XDG
  user-config dir for the service user). This lives outside the repo tree, so it
  survives both reboots and `deploy.sh` redeploys (which overwrite the checked-out
  code). Create the directory on first save if absent.
- **D-08:** The file stores roles **keyed by BCM pin**, e.g.
  `{"confirm": 21, "cancel": 20}`. Learn-mode captures a pin directly, and
  `gpiozero.Button` consumes a pin, so no label to pin indirection is needed.
  `pi_config.py` still names which pins are valid action buttons (the allowed pool).
- **D-09:** If the file is **missing or corrupt/invalid at startup, silently fall
  back to `pi_config` defaults** (A=Confirm, B=Cancel) — the appliance always boots
  usable. A corrupt file is ignored and overwritten on the next successful save. No
  on-screen error notice required. `pi_config.py` remains the source of the DEFAULT
  mapping; the JSON is a runtime OVERRIDE only.

#### Safety & recovery
- **D-10:** **Confirm and Cancel must be distinct physical buttons.** Learn-mode must
  not let Cancel be the same button just captured for Confirm (and vice versa) — it
  re-prompts. This prevents an unusable state where the tech cannot back out of the
  D-05 upload-confirm gate. Loading a persisted mapping that (somehow) violates this
  should be treated as invalid, falling back to defaults (D-09).
- **D-11:** The Setup screen includes a **"Reset to Defaults"** action that restores
  A=Confirm / B=Cancel and deletes/rewrites the mapping file — an on-device escape
  hatch so a badly-mapped unit can recover without SSH.
- **D-12:** The **D-05 confirm gate follows the active mapping.** `PiButtons.
  wait_for_confirm()` (and the other Confirm/Cancel call sites in `pi_ui.py`) resolve
  Confirm/Cancel from the current mapping instead of hardcoding `button_a`/`button_b`
  — still **physical buttons only, never touch** (D-05 from Phase 8 preserved).
  Remapping Confirm to, e.g., Start means Start then confirms uploads.

#### Setup screen entry (assumed default, user-approved)
- **D-13:** Add **"Setup"** as a fourth Home Menu item
  (`pi_display.HOME_MENU_ITEMS`). The Setup screen offers **Remap Confirm** /
  **Remap Cancel** / **Reset to Defaults**. Exact wording, layout, and whether Setup
  is later grown into a general settings container are at Claude's discretion within
  this structure.

#### Power off (folded into this phase)
- **D-14:** Add a **"Power Off"** Home Menu item (listed **last**) that triggers a
  clean OS shutdown of the Pi. It exists because the appliance runs off an SD card
  with no keyboard/SSH in normal field use — pulling power without a clean shutdown
  risks filesystem corruption, so an on-device safe-shutdown path is required.
- **D-15:** Shutdown is gated by a **physical-button confirm screen** ("Power off?
  Press Confirm to shut down") — reusing the same mapping-aware physical Confirm
  gate (D-12), consistent with D-05's anti-accidental-touch rationale. Touch can
  never trigger shutdown; Cancel/Back returns to Home.
- **D-16:** On confirm, the appliance **triggers a real OS-level shutdown**
  (`systemctl poweroff` or the logind D-Bus `PowerOff`) — never merely exits the UI
  process — so the filesystem syncs. **Recommended privilege mechanism:** a **polkit
  rule** granting the service user (`peter`) the `org.freedesktop.login1.power-off`
  action (no password, no sudo, service stays non-root), installed by
  `deploy/deploy.sh` alongside the systemd unit. A scoped `sudoers` NOPASSWD line for
  `systemctl poweroff` is an acceptable fallback. Running the service as root is
  rejected. Exact mechanism is a research/planning decision within these bounds.
- **D-17:** Before issuing the shutdown command, show a brief **"Shutting down — wait
  ~10s, then unplug"** screen so the tech knows when it is safe to pull power (the
  SPI display freezes once the app halts).

### Claude's Discretion
- Exact Setup / learn-mode / power-off screen layout, copy, and footer hints (follow
  08-UI-SPEC.md tokens and `pi_display.py` render-function conventions).
- Power-off privilege mechanism specifics (polkit rule file contents vs. sudoers
  drop-in) and how `deploy/deploy.sh` installs it idempotently.
- Whether power-off shells out to `systemctl poweroff` or calls logind over D-Bus.
- New `PiApp` state name(s) for the Setup + learn-mode screens and their dispatch
  wiring in `_render()` / `_step()`.
- Internal shape of the mapping module (new `pi_button_map.py` vs. helpers in
  `pi_config`/`pi_buttons`) and its load/save/validate API.
- How learn-mode capture is implemented (poll loop over the six action buttons vs.
  gpiozero callbacks), consistent with the existing polling style in `pi_ui.py`.
- Whether `PiButtons` constructs all six action buttons eagerly or lazily.
- JSON schema details beyond the `{"confirm": <pin>, "cancel": <pin>}` core.

### Deferred Ideas (OUT OF SCOPE)
- **New assignable shortcut actions** for the spare keys (e.g. "jump to Upload",
  "back to Home from anywhere") — considered under Area 1; deferred as its own future
  phase since it introduces new appliance behaviors rather than remapping existing
  roles.
- **Duplicate / multi-role bindings** (one role on several buttons, or one button
  triggering several roles) — rejected in favor of one-role-per-button (D-03).
- **Remapping the D-pad** or repurposing D-pad Left/Right (currently reserved) —
  explicitly out of scope; D-pad stays fixed navigation.
- **On-screen 'saved mapping failed to load' notice** — considered under Area 3;
  chose silent fallback (D-09) instead.
- **Explicit review/confirm-save step** before persisting — considered under Area 2;
  chose apply-immediately (D-06).
- **"Reboot" menu option** alongside Power Off — not requested; only clean shutdown
  (D-14) is in scope. Could be added later with the same privilege plumbing
  (`systemctl reboot`).
</user_constraints>

## Summary

This phase is 90% "extend the established Phase 8/9 code shape" (new screens in
`pi_display.py`, new states in `pi_ui.py`, more `gpiozero.Button` instances in
`pi_buttons.py`) and 10% genuinely new ground: **non-root OS shutdown from a systemd
service**. The five research questions in scope all resolve cleanly with HIGH confidence
once one critical fact is established: **Raspberry Pi OS has moved to Debian Trixie**,
whose `polkitd` **deprecated the old `.pkla` local-authority files in favor of
JavaScript `.rules` files** in `/etc/polkit-1/rules.d/`. This is a hard version-currency
trap — most tutorials found by training data (and even many current web results) still
document the old `pkla` format, which silently does nothing on this project's actual
target OS. The recommended polkit rule is a `subject.user == "peter"` match on the
`org.freedesktop.login1.power-off*` action IDs, which works correctly for a **non-session,
non-interactive systemd service** (this project's exact situation) because polkit resolves
`subject.user` from the calling process's UID, not from an active logind session — so the
default "active local session may power off" policy (which would NOT apply to a headless
service) is irrelevant; the custom rule grants authorization directly by UID regardless of
session state.

`systemctl poweroff` (run as the unprivileged `peter` user) is confirmed to go through
exactly this same `org.freedesktop.login1` D-Bus path internally (it is not a
`org.freedesktop.systemd1` action) — so shelling out to `systemctl poweroff` and calling
logind's `PowerOff()` over D-Bus directly are authorization-equivalent; shelling out is
simpler to implement and trivially mockable via `subprocess.run` injection, matching this
project's existing `monkeypatch.setattr(module, "some_call", mock)` test pattern used
throughout `tests/test_pi_ui.py`.

For persistence, `~/.config/spr-tool/button_map.json` resolves correctly under the
existing `spr-tool-pi.service` (`User=peter`, no `Environment=HOME=...` needed) because
systemd auto-populates `$HOME` from the passwd database whenever `User=` is set (default
`SetLoginEnvironment=yes` since systemd ≥235) — no change to the systemd unit is required
for path resolution, only for the new privilege grant. The one **load-bearing pitfall**
worth flagging up front: this feature exists BECAUSE SD-card power can be pulled abruptly
in the field, so `button_map.json` writes must be atomic (`write to tmp file, then
`os.replace()`) or a save interrupted by exactly the failure mode this phase exists to
prevent will corrupt the mapping file — which D-09's silent-fallback already tolerates
gracefully, but atomic writes avoid the corruption in the first place and are cheap to add.

**Primary recommendation:** Use a polkit `.rules` file (JS syntax, NOT `.pkla`) granting
`subject.user == "peter"` the `org.freedesktop.login1.power-off` + `power-off-multiple-sessions`
actions, installed idempotently by `deploy.sh`; shell out to `systemctl poweroff` via an
injectable function; centralize Confirm/Cancel pin resolution inside `PiButtons` (not
scattered through `pi_ui.py`) so both the blocking D-05/D-12 gate and the non-blocking
dismiss/nav helpers consult one in-memory mapping; persist the mapping with an
atomic tmp-file-then-rename write.

## Standard Stack

### Core (already locked by Phase 8/9 — this phase adds no new runtime dependencies)
| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| `gpiozero` | ≥2.0 (pyproject `pi` extra) | Button GPIO wrapper | Already the project's chosen GPIO library (08-RESEARCH.md); extending to 6 action-button pins is additive, no new package |
| `luma.lcd` | ≥2.13 (pyproject `pi` extra) | SPI LCD rendering | Unchanged — new screens reuse `pi_display.py`'s existing draw primitives |
| stdlib `json` | 3.10+ (project's `requires-python`) | `button_map.json` read/write | No 3rd-party JSON/schema library needed — the schema is 2 integer fields |
| stdlib `pathlib` | 3.10+ | `~/.config/spr-tool/` path handling, atomic `Path.replace()` | `Path.home()` already used identically in `pi_config.py` (`FIRMWARE_DIR = Path.home() / "spr-firmware"`) |
| stdlib `subprocess` | 3.10+ | `systemctl poweroff` shell-out | No D-Bus client library needed — see Architecture Patterns |

### Supporting (new OS-level components, not Python packages)
| Component | Where | Purpose | When to Use |
|-----------|-------|---------|-------------|
| `polkitd` (apt package) | Pi, installed by `deploy.sh` | Authorizes the non-root `peter` user to call logind's `PowerOff` | Recommended primary mechanism (D-16) |
| `/etc/polkit-1/rules.d/*.rules` | Pi, installed by `deploy.sh` | The actual authorization rule (JS syntax) | Must be `.rules`, NOT the older `.pkla` format — see Pitfall 1 |
| `/etc/sudoers.d/*` drop-in | Pi, installed by `deploy.sh` | Fallback mechanism per D-16 if polkit proves unavailable/unreliable | Only if polkit checkpoint fails during hardware bring-up |

### Alternatives Considered
| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| polkit `.rules` (JS) | polkit `.pkla` (legacy local-authority) | **Rejected — non-functional on Trixie.** `.pkla` files are silently ignored by current `polkitd`; this is the single highest-risk mistake this phase could make (see Pitfall 1) |
| `systemctl poweroff` shell-out | `python-dbus`/`pydbus`/`dbus-next` calling `org.freedesktop.login1.Manager.PowerOff()` directly | D-Bus library adds a new runtime dependency (not currently in `pyproject.toml`'s `pi` extra) for zero authorization or behavior difference — `systemctl poweroff` already goes through the identical logind D-Bus call and polkit check. Shell-out is simpler, matches project's existing `subprocess`-free-but-shell-out-averse... actually project has no precedent either way; `systemctl poweroff` is recommended for minimal new surface area |
| polkit rule (D-16 primary) | sudoers NOPASSWD drop-in (D-16 fallback) | sudoers is simpler and needs no extra apt package, but re-introduces a `sudo` codepath (weaker isolation posture than a scoped polkit grant) and requires an absolute-path, tightly-scoped `NOPASSWD:` line to avoid over-granting — acceptable *only* as the documented fallback, not first choice |

**Installation (Pi-side, added to `deploy.sh` step 3's existing `apt install` line):**
```bash
sudo apt install -y polkitd
```
No new Python package — `polkitd` is a system service, not a pip/apt Python dependency.

**Version verification:** `polkitd` version on current Raspberry Pi OS (Trixie-based, per
this repo's own `deploy/spr-tool-pi.service` comment: "this Trixie kernel") was not
directly queryable from this research pass (no live Pi access). Confidence in the
`.rules`-not-`.pkla` finding is HIGH (multiple 2026-dated sources describing the Trixie
polkit transition explicitly, including a source specifically about Raspberry Pi's Trixie
release). **Recommend the plan's Wave 0 or hardware-checkpoint step run
`polkitd --version` and `ls /etc/polkit-1/rules.d/` on the real Pi to confirm** before
relying on this mechanism in the field — flagged as an Open Question below.

## Architecture Patterns

### Recommended Project Structure (additions only)
```
spr_tool/
├── pi_config.py          # + 4 spare-key pin constants, BUTTON_PIN_LABELS lookup
├── pi_button_map.py       # NEW — load/save/validate button_map.json (D-07/08/09/10)
├── pi_buttons.py          # EXTENDED — 6 action buttons, mapping-aware confirm/cancel resolution
├── pi_power.py             # NEW — injectable poweroff() shell-out (D-16)
├── pi_ui.py                # EXTENDED — Setup/learn-mode/power-off states
└── pi_display.py           # EXTENDED — 5 new render_* functions (10-UI-SPEC.md)
deploy/
├── deploy.sh                # EXTENDED — apt install polkitd + idempotent rules-file install
└── polkit/
    └── 10-spr-tool-poweroff.rules   # NEW — the actual policy file, deployed by deploy.sh
```

`pi_button_map.py` as a new sibling module (vs. folding into `pi_config.py` or
`pi_buttons.py`) is recommended because it has a distinct responsibility shape from both:
`pi_config.py` is static constants (no I/O), `pi_buttons.py` is a hardware wrapper class.
The mapping module needs file I/O + validation + a testable pure-function API
(`load_mapping(path=...)`, `save_mapping(confirm_pin, cancel_pin, path=...)`) — this
mirrors `pi_firmware_pointer.py`'s existing shape almost exactly (a small, independently
testable module with a path-override parameter for hermetic `tmp_path` tests), which is
precedent already established in this codebase for "runtime state outside the repo."

### Pattern 1: Mapping module — path-override + tmp_path test seam
**What:** A path parameter defaulting to the real XDG location, overridable in tests —
identical shape to `pi_firmware_pointer.get_active_firmware_path(pointer: Path = ...)`.
**When to use:** Any read/write of `button_map.json`.
**Example:**
```python
# Source: pattern established in spr_tool/pi_firmware_pointer.py (Phase 8)
from pathlib import Path

DEFAULT_MAPPING_PATH = Path.home() / ".config" / "spr-tool" / "button_map.json"

def load_mapping(path: Path = DEFAULT_MAPPING_PATH) -> dict[str, int]:
    """Returns {'confirm': pin, 'cancel': pin}. Falls back to pi_config
    defaults on any missing/corrupt/invalid file (D-09), including a
    confirm==cancel violation (D-10)."""
    try:
        import json
        data = json.loads(path.read_text())
        confirm, cancel = int(data["confirm"]), int(data["cancel"])
        valid_pins = {  # the six action-button pins (D-02)
            pi_config.BUTTON_A_PIN, pi_config.BUTTON_B_PIN,
            pi_config.BUTTON_X_PIN, pi_config.BUTTON_Y_PIN,
            pi_config.BUTTON_START_PIN, pi_config.BUTTON_SELECT_PIN,
        }
        if confirm not in valid_pins or cancel not in valid_pins or confirm == cancel:
            raise ValueError("invalid or duplicate mapping")
        return {"confirm": confirm, "cancel": cancel}
    except (OSError, ValueError, KeyError, TypeError):
        return {"confirm": pi_config.BUTTON_A_PIN, "cancel": pi_config.BUTTON_B_PIN}


def save_mapping(confirm_pin: int, cancel_pin: int, path: Path = DEFAULT_MAPPING_PATH) -> None:
    """Apply-and-persist-immediately (D-06). Atomic write (tmp + replace) so an
    interrupted save (e.g. abrupt power loss — the exact scenario D-14/D-17 exist
    to prevent) cannot leave a half-written file; D-09's silent fallback is the
    safety net if it ever does."""
    import json
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps({"confirm": confirm_pin, "cancel": cancel_pin}))
    tmp.replace(path)  # atomic rename on POSIX, same filesystem
```
Note `json.JSONDecodeError` is a subclass of `ValueError`, so the broad except above
already covers malformed JSON, missing keys (`KeyError`), non-numeric values (`TypeError`/
`ValueError` from `int(...)`), and a missing file (`OSError` from `.read_text()`).

### Pattern 2: Centralize mapping resolution inside `PiButtons`, not `pi_ui.py`
**What:** `PiButtons` loads the mapping once at construction into in-memory
`self._confirm_pin`/`self._cancel_pin`, keeps a `pin -> Button` dict for all six action
buttons, and exposes `confirm_pressed()` / `cancel_pressed()` / `set_mapping(role, pin)`
methods. `wait_for_confirm()` and all of `pi_ui.py`'s non-blocking poll/dismiss helpers
call these methods instead of touching `.button_a`/`.button_b` directly.
**When to use:** This is the key architectural decision the planner must make — driven
by a detail in **10-UI-SPEC.md's Screen Inventory table** (not spelled out as a numbered
decision in 10-CONTEXT.md's `<decisions>` block, but stated explicitly in the UI-SPEC's
S1/S1-empty/S2/S3/S4/S5/S-ERR row): *every* current hardcoded `button_a`/`button_b`
Confirm/Cancel/dismiss check in `pi_ui.py` — not just the D-05 `wait_for_confirm()` gate —
must become mapping-aware. That includes:
  - `_poll_nav_input()`'s `"a"` case (Home Menu select)
  - `_poll_nav_input_with_b()`'s `"b"` case (scrollable-screen back)
  - `_handle_error_input()`, `_handle_no_firmware_input()`, `_handle_upload_result_input()`
    (all three currently check `button_a.is_pressed or button_b.is_pressed` as an
    "any button dismiss" — these should become "confirm-mapped or cancel-mapped pressed")
**Why centralize in `PiButtons` rather than have `pi_ui.py` call
`pi_button_map.load_mapping()` repeatedly:** avoids a disk read on every poll iteration
(the existing poll loops run at `NAV_POLL_INTERVAL_S = 0.05` / `wait_for_confirm`'s
`poll_interval_s = 0.02` — reading a file every 20-50ms is wasteful and reintroduces a
TOCTOU-ish inconsistency if the file changes mid-poll from an unrelated process); it also
keeps `wait_for_confirm()`'s "sole gate" property (STATE.md decision 43) textually
enforceable — the mapping resolution logic lives in exactly one class, and `pi_ui.py`'s
`grep -c "wait_for_confirm"` invariant is untouched because the *destructive-confirm
authority* still flows through that one method; the S0/S4/S5 navigation helpers reading
`confirm_pressed()`/`cancel_pressed()` for non-destructive nav is a distinct concern the
UI-SPEC explicitly separates ("Confirm/Select" row vs. the D-05 hard-gate note).
**Example:**
```python
# spr_tool/pi_buttons.py — extended shape
class PiButtons:
    def __init__(self):
        self.button_a = Button(pi_config.BUTTON_A_PIN, bounce_time=...)
        self.button_b = Button(pi_config.BUTTON_B_PIN, bounce_time=...)
        self.button_x = Button(pi_config.BUTTON_X_PIN, bounce_time=...)
        self.button_y = Button(pi_config.BUTTON_Y_PIN, bounce_time=...)
        self.button_start = Button(pi_config.BUTTON_START_PIN, bounce_time=...)
        self.button_select = Button(pi_config.BUTTON_SELECT_PIN, bounce_time=...)
        self.dpad_up = Button(pi_config.DPAD_UP_PIN, bounce_time=...)
        self.dpad_down = Button(pi_config.DPAD_DOWN_PIN, bounce_time=...)
        self._action_buttons = {  # pin -> Button, for learn-mode capture + mapping resolution
            pi_config.BUTTON_A_PIN: self.button_a,
            pi_config.BUTTON_B_PIN: self.button_b,
            pi_config.BUTTON_X_PIN: self.button_x,
            pi_config.BUTTON_Y_PIN: self.button_y,
            pi_config.BUTTON_START_PIN: self.button_start,
            pi_config.BUTTON_SELECT_PIN: self.button_select,
        }
        mapping = pi_button_map.load_mapping()
        self._confirm_pin = mapping["confirm"]
        self._cancel_pin = mapping["cancel"]

    def confirm_pressed(self) -> bool:
        return self._action_buttons[self._confirm_pin].is_pressed

    def cancel_pressed(self) -> bool:
        return self._action_buttons[self._cancel_pin].is_pressed

    def set_mapping(self, role: str, pin: int) -> None:
        """Apply + persist immediately (D-06)."""
        if role == "confirm":
            self._confirm_pin = pin
        else:
            self._cancel_pin = pin
        pi_button_map.save_mapping(self._confirm_pin, self._cancel_pin)

    def wait_for_confirm(self, timeout=None) -> bool:
        # unchanged blocking shape, now via confirm_pressed()/cancel_pressed()
        ...
```

### Pattern 3: Injectable shutdown call
**What:** Isolate the OS shutdown command behind one small function so `PiApp` unit
tests can monkeypatch it exactly like the existing `diagnose()` import pattern.
**When to use:** S7a Shutting Down state.
**Example:**
```python
# spr_tool/pi_power.py — NEW
import subprocess

def poweroff() -> None:
    """Trigger a clean OS shutdown. HARDWARE ONLY in production — tests
    monkeypatch this function directly (mirrors spr_tool.pi_ui.diagnose's
    existing monkeypatch pattern in tests/test_pi_ui.py)."""
    subprocess.run(["systemctl", "poweroff"], check=True)
```
```python
# spr_tool/pi_ui.py usage
from spr_tool import pi_power
...
    def _handle_shutting_down_entry(self) -> None:
        pi_power.poweroff()
```
```python
# tests/test_pi_ui.py — test seam
def test_power_off_confirm_calls_poweroff(app, monkeypatch):
    mock = unittest.mock.MagicMock()
    monkeypatch.setattr(pi_ui_module.pi_power, "poweroff", mock)
    ...
    mock.assert_called_once()
```

### Anti-Patterns to Avoid
- **Calling `os.system("sudo systemctl poweroff")` or embedding `sudo` in the Python
  shell-out:** the whole point of D-16 is that the service user is non-root and the
  privilege grant is external (polkit/sudoers), not baked into the command string. If
  the polkit rule is correctly installed, plain `systemctl poweroff` (no `sudo` prefix)
  succeeds because logind's own D-Bus authorization succeeds — adding `sudo` in front
  only makes sense for the sudoers *fallback* path, and even then should be its own
  distinct code path/flag, not silently assumed.
- **Writing a `.pkla` file:** see Pitfall 1 — non-functional on this project's actual
  target OS version.
- **Re-reading `button_map.json` from disk on every button poll:** wasteful I/O at
  20-50ms poll intervals; load once, keep in memory, write-through on change (Pattern 2).
- **A second confirm-authorization path for Power Off** (e.g. a bespoke poll loop inside
  the new Setup/Power-Off handler instead of reusing `wait_for_confirm()`): breaks the
  single-gate invariant STATE.md decision 43 established. 10-UI-SPEC.md explicitly
  states S7 "reuses the D-05/D-12 gate... The same method is reused for S7 Power Off,
  not duplicated."

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| Non-root shutdown authorization | A custom setuid helper binary, a root-owned cron/watch script polling a flag file, or a bespoke D-Bus policy daemon | polkit `.rules` (or sudoers fallback) | This is exactly polkit's designed purpose; systemd-logind already ships the `org.freedesktop.login1.power-off*` actions and the standard authorization framework — reinventing this is a security foot-gun (setuid binaries especially) |
| JSON schema validation for a 2-field file | `jsonschema`/`pydantic` dependency | Plain `dict` key access + `int()` cast + a `set` membership check (Pattern 1) | The schema is `{"confirm": <pin>, "cancel": <pin>}` — two integers from a known 6-value pool. A validation library is overkill; the existing codebase has zero schema-validation dependencies anywhere (`pyproject.toml` confirmed) |
| D-Bus client for `PowerOff()` | `dbus-python`/`pydbus`/`dbus-next` | `subprocess.run(["systemctl", "poweroff"])` | `systemctl poweroff` already goes through the identical D-Bus call + polkit check (confirmed above) — a D-Bus library adds a new dependency, new apt/pip installation surface on the Pi, and zero behavioral benefit for this use case |

**Key insight:** every "don't hand-roll" item in this phase is really the same lesson —
the OS/systemd/polkit stack already solves the actual hard problem (safe, non-root,
audited privilege escalation for a specific action). The Python-side work is almost
entirely UI/state-machine plumbing that already has strong in-repo precedent from
Phase 8/9.

## Common Pitfalls

### Pitfall 1: `.pkla` files silently do nothing on current Raspberry Pi OS
**What goes wrong:** A polkit rule written as an old-style `.pkla` (local-authority)
file dropped into `/etc/polkit-1/localauthority/50-local.d/` is parsed by nothing —
`polkitd` on Debian Trixie (which current Raspberry Pi OS is based on — see this
project's own `deploy/spr-tool-pi.service` comment referencing "this Trixie kernel")
has **lost the ability to evaluate `.pkla` files entirely**. The shutdown will still
prompt for authentication (or fail non-interactively) exactly as if no rule existed,
with no error message pointing at the real cause.
**Why it happens:** Most existing tutorials, Stack Overflow answers, and even some of
Claude's own training data predate this transition and confidently show the `.pkla`
format as current.
**How to avoid:** Use the JavaScript `.rules` format in `/etc/polkit-1/rules.d/*.rules`
exclusively (see Code Examples below). Restart with `sudo systemctl restart polkit`
(the systemd unit is named `polkit.service`, not `polkitd.service`, despite the daemon
binary being `polkitd`).
**Warning signs:** `systemctl poweroff` (or any privileged action) still prompts for a
password or fails with "Interactive authentication required" even after installing a
rule file — check the file is `.rules` not `.pkla`, and check it's in `rules.d` not
`localauthority`.

### Pitfall 2: Confirm==Cancel not just at learn-mode time, but at load time too
**What goes wrong:** A hand-edited or corrupted `button_map.json` (e.g.
`{"confirm": 21, "cancel": 21}`, plausible from a bad manual SSH edit or a partial write)
loads "successfully" as valid JSON with valid pin numbers, but leaves the appliance with
no way to Cancel — since Confirm and Cancel now fire on the same button, the tech can
never back out of a destructive S1/S7 confirm screen.
**Why it happens:** JSON/type validation alone (Pattern 1's `int()`/pool-membership
checks) doesn't catch this — it's a *semantic* invariant (D-10), not a schema one.
**How to avoid:** `load_mapping()` must explicitly check `confirm != cancel` in addition
to per-field validity, and treat a violation as "invalid" (→ D-09 fallback), exactly like
a malformed file. This is called out explicitly in 10-CONTEXT.md D-10's last sentence and
10-UI-SPEC.md's "D-10 safety invariant" note — easy to implement, easy to accidentally
skip if validation is written as "confirm is a valid pin AND cancel is a valid pin"
without a cross-field check.
**Warning signs:** A test that only exercises "confirm invalid" and "cancel invalid"
independently, without a "confirm == cancel, both otherwise valid" case, would miss this.

### Pitfall 3: Non-atomic writes during the exact failure mode this phase defends against
**What goes wrong:** `button_map.json` is written with a plain `path.write_text(...)`
(no temp-file/rename step). If the SD card loses power mid-write — which is the precise
scenario D-14/D-17 (Power Off menu item) exists to prevent, meaning it *can* still happen
if a tech pulls power without using the new feature, or during any other Pi crash — the
file can be left truncated or with mixed old/new bytes, becoming invalid JSON.
**Why it happens:** `Path.write_text()` is not atomic; a partial write is visible to any
reader before the write completes (or after an interrupted one).
**How to avoid:** D-09's silent fallback already makes this non-fatal (a corrupt file is
just treated as invalid → defaults), so this is not a hard correctness bug — but the
tmp-file + `Path.replace()` pattern in Code Examples avoids the corruption outright,
is 3 extra lines, and prevents unnecessarily discarding a tech's custom mapping after an
unrelated crash.
**Warning signs:** N/A at test time (hard to simulate mid-write power loss in a unit
test) — this is a defense-in-depth recommendation, not something a test will catch. Note
it in the plan as a deliberate implementation choice, not something Wave-0 tests need to
prove.

### Pitfall 4: Forgetting the four spare pins need `pi_config.py` constants before anything else compiles
**What goes wrong:** `pi_buttons.py`, the mapping module, and `pi_display.py`'s
`BUTTON_PIN_LABELS` lookup all need to reference `BUTTON_X_PIN`/`BUTTON_Y_PIN`/
`BUTTON_START_PIN`/`BUTTON_SELECT_PIN` by name. If the plan's task ordering builds the
mapping module or `PiButtons` extension before adding these four constants to
`pi_config.py`, every downstream file fails at import time.
**Why it happens:** Straightforward sequencing risk — D-02 explicitly requires adding
these four pins to `pi_config.py` "first" conceptually, but a plan generated from the
UI-SPEC's screen-first framing could sequence display/UI work ahead of the config change.
**How to avoid:** First task/wave should add the four constants (values confirmed,
09-02-SUMMARY.md: X=15, Y=12, Start=19, Select=26) plus `BUTTON_PIN_LABELS` to
`pi_config.py`, mirroring the exact comment style of the existing confirmed-pin block.
**Warning signs:** `ImportError`/`AttributeError` on `pi_config.BUTTON_X_PIN` etc. in any
test file that imports the new modules before this task lands.

### Pitfall 5: SD-card OS assumption — `deploy.sh`'s apt step must add `polkitd`
**What goes wrong:** Raspberry Pi OS **Lite** (headless, no desktop environment — the
appropriate image for a field appliance with no GUI) may not have `polkitd` installed by
default, since polkit is traditionally pulled in as a desktop-environment dependency.
Confidence here is MEDIUM (could not directly probe package state on the actual
deployed Pi from this research pass) — but the existing `deploy.sh` apt-install step is
already idempotent (`sudo apt update && sudo apt install -y ...`), so adding `polkitd`
to that list costs nothing even if it turns out to already be present.
**Why it happens:** Headless server/appliance images often ship a minimal package set.
**How to avoid:** Add `polkitd` to `deploy.sh`'s step 3 apt-install line unconditionally.
**Warning signs:** `systemctl restart polkit` fails with "unit not found" on the real Pi
— surfaces immediately during the hardware bring-up checkpoint, not silently.

## Code Examples

### Polkit rule — the actual file content to install
```javascript
// Source: pattern verified against Daniel Lange's blog post on Trixie polkit
// (2026, directly addresses this exact scenario: allowing a non-session/remote
// user to power off) + freedesktop systemd org.freedesktop.login1 man page
// (confirms the action-ID list and that PowerOff() authorizes via these IDs).
// File: /etc/polkit-1/rules.d/49-spr-tool-poweroff.rules
// (numbered below 50 so it's evaluated before any distro-shipped 50+ defaults,
// though for a YES-granting rule on a dedicated appliance this is not critical)
polkit.addRule(function(action, subject) {
    if ((action.id == "org.freedesktop.login1.power-off" ||
         action.id == "org.freedesktop.login1.power-off-multiple-sessions") &&
        subject.user == "peter") {
        return polkit.Result.YES;
    }
});
```
Deployed by `deploy.sh` via `scp` + `sudo mv` into `/etc/polkit-1/rules.d/`, mirroring
the existing idempotent systemd-unit-install pattern (`scp` to `/tmp`, then `sudo mv` +
reload), followed by `sudo systemctl restart polkit` (not `polkitd` — the systemd unit
name differs from the daemon binary name).

### Sudoers fallback (only if the polkit checkpoint fails on hardware)
```
# Source: general sudoers best-practice (absolute path, narrowly scoped command,
# drop-in file, validated with visudo) — install via `EDITOR='tee' visudo -f ...`
# or write directly + `visudo -cf` to validate before use.
# File: /etc/sudoers.d/spr-tool-poweroff
peter ALL=(root) NOPASSWD: /usr/bin/systemctl poweroff
```
Validate on the Pi with `sudo visudo -c` after install (checks all sudoers files, not
just the new one) — `deploy.sh` should run this check and fail loudly if it doesn't
pass, since a malformed sudoers drop-in can break `sudo` entirely for all users.

### systemd unit — no changes needed for `$HOME` resolution
```ini
# Source: systemd.exec(5) SetLoginEnvironment= documentation (defaults to true
# whenever User= is set) — verified this is NOT something deploy/spr-tool-pi.service
# needs to add; existing `User=peter` already causes $HOME=/home/peter to be
# populated automatically for the ExecStart process, so Path.home() in
# pi_button_map.py resolves correctly with zero unit-file changes.
```

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| polkit `.pkla` local-authority files in `/etc/polkit-1/localauthority/50-local.d/` | polkit `.rules` JavaScript files in `/etc/polkit-1/rules.d/` | Debian Trixie polkit packaging transition (2025) | `.pkla` files are silently no-ops on this project's actual target OS — see Pitfall 1. This is the single most important "training data is stale" trap in this phase |
| `policykit-1` apt package | Split into `polkitd` + `pkexec` packages | Debian Trixie | `deploy.sh` should `apt install polkitd` (this project has no `pkexec` use case, so it can be omitted) |

**Deprecated/outdated:** `.pkla` authority files — not just deprecated but functionally
inert on the actual deployment target; any research or training-data suggestion to use
them for this phase should be treated as wrong, not merely old-style.

## Open Questions

1. **Exact `polkitd` presence/version on the real deployed Pi**
   - What we know: Debian Trixie's polkit uses `.rules` not `.pkla` (HIGH confidence,
     multiple independent 2026-dated sources including one specifically discussing
     Raspberry Pi's Trixie-based release). `deploy.sh`'s idempotent `apt install` can
     safely add `polkitd` regardless of current state.
   - What's unclear: Whether `polkitd` is already present on this project's specific
     Raspberry Pi OS Lite image, and whether the `polkit.service` unit name is exactly
     right on that image (vs. some Pi-specific packaging variance).
   - Recommendation: Treat "confirm polkit rule takes effect" as an explicit hardware
     checkpoint step in the plan (parallel to Phase 9's pin-confirmation checkpoint
     pattern) — attempt `systemctl poweroff` as `peter` after installing the rule, and
     have the sudoers fallback ready as Task/Wave content if it fails, per D-16's
     explicit permission to fall back.

2. **Whether `polkit.service` needs to be *enabled* (not just restarted) on a fresh Pi**
   - What we know: `systemctl restart polkit` reloads rules on an already-running
     daemon.
   - What's unclear: If `polkitd` is freshly installed by `deploy.sh`'s apt step (not
     previously present), whether it needs an explicit `enable --now` rather than
     `restart` (restarting a never-started/never-enabled unit may behave differently
     across systemd versions/socket-activation setups — polkit is commonly
     socket/D-Bus-activated rather than a plain always-running daemon).
   - Recommendation: `deploy.sh`'s install step should be defensive —
     `sudo systemctl enable --now polkit || sudo systemctl restart polkit` covers both
     the fresh-install and already-running cases; verify on the real hardware checkpoint.

## Validation Architecture

### Test Framework
| Property | Value |
|----------|-------|
| Framework | pytest 9.0.2 (installed on dev host), project's `dev` extra (`pytest>=7.0`, `pytest-cov>=4.0`) |
| Config file | `pyproject.toml` `[tool.pytest.ini_options]` — `testpaths = ["tests"]` |
| Quick run command | `python -m pytest tests/test_pi_buttons.py tests/test_pi_ui.py tests/test_pi_display.py -q` |
| Full suite command | `python -m pytest -q` (177 passed / 2 skipped as of Phase 9 completion) |

### Phase Requirements → Test Map
No numbered REQ IDs exist for this phase (v1.1 add-on, scope governed by 10-CONTEXT.md
D-01–D-17). Mapping decisions to test seams instead:

| Decision | Behavior | Test Type | Automated Command | File Exists? |
|----------|----------|-----------|-------------------|-------------|
| D-02 | 6 action buttons constructed, spare pins in `pi_config.py` | unit | `pytest tests/test_pi_buttons.py -k spare_or_six -x` | ❌ Wave 0 — extend `tests/test_pi_buttons.py`'s `FakeButtons`/`fake_buttons` fixture to 6 pins |
| D-06/D-08/D-09/D-10 | mapping load/save/validate incl. corrupt/missing/duplicate | unit | `pytest tests/test_pi_button_map.py -x` | ❌ Wave 0 — new file, mirrors `tests/test_pi_firmware_pointer.py`'s `tmp_path` pattern |
| D-04/D-05 | learn-mode capture ignores D-pad, captures action-button pin | unit | `pytest tests/test_pi_ui.py -k learn_capture -x` | ❌ Wave 0 — extend `FakeButtons` fixture with 6 action buttons |
| D-10 (re-prompt) | Confirm/Cancel distinct-button conflict re-prompt | unit | `pytest tests/test_pi_ui.py -k conflict -x` | ❌ Wave 0 |
| D-12 | `wait_for_confirm()` + nav/dismiss helpers resolve via active mapping | unit | `pytest tests/test_pi_buttons.py tests/test_pi_ui.py -k mapping -x` | ❌ Wave 0 |
| D-12 (single-gate) | no second confirm-authorization path introduced | static check | `grep -c "wait_for_confirm" spr_tool/pi_ui.py` (expect exactly the pre-phase count + new S7 call site, still one method) | N/A — precedent is a grep assertion, not a pytest file (STATE.md decision 43) |
| D-13/D-14 | 5-item Home Menu, Setup + Power Off entries | unit | `pytest tests/test_pi_display.py -k home_menu -x` | ❌ Wave 0 — extend existing home-menu render tests |
| D-15/D-16/D-17 | Power Off confirm gate (reused, not duplicated) + injectable shutdown call | unit | `pytest tests/test_pi_ui.py -k power_off -x` | ❌ Wave 0 — needs `pi_power.py` + monkeypatch seam (Pattern 3) |
| D-16 privilege plumbing | polkit rule installs idempotently, sudoers fallback validates | manual (hardware checkpoint) | `ssh peter@192.168.68.117 "systemctl poweroff"` after deploy, confirm Pi powers down | N/A — cannot be automated on Windows dev host; matches Phase 8/9's existing hardware-checkpoint precedent |

### Sampling Rate
- **Per task commit:** targeted `-k`/file-scoped pytest run shown above
- **Per wave merge:** `python -m pytest tests/test_pi_buttons.py tests/test_pi_button_map.py tests/test_pi_ui.py tests/test_pi_display.py -q`
- **Phase gate:** Full suite green (`python -m pytest -q`) before `/gsd:verify-work`, PLUS
  the D-16 hardware checkpoint (cannot be automated — no Pi/GPIO/polkit on the Windows
  dev host) before the phase is considered field-ready, matching Phase 8/9's established
  "hardware-gated checkpoint" pattern (08-07 Task 3, 09-02).

### Wave 0 Gaps
- [ ] `tests/test_pi_button_map.py` — new file, covers D-06/D-08/D-09/D-10 (load/save/
      validate/atomic-write/corrupt-fallback/duplicate-rejection), `tmp_path`-based,
      mirrors `tests/test_pi_firmware_pointer.py`'s structure
- [ ] `tests/test_pi_buttons.py`'s `FakeButton`/`fake_buttons` fixture — extend from 4
      buttons (A/B/dpad_up/dpad_down) to 8 (+X/Y/Start/Select), and add mapping-resolution
      assertions (`confirm_pressed()`/`cancel_pressed()`/`set_mapping()`)
- [ ] `tests/test_pi_ui.py`'s `FakeButtons` fixture — same 4→8 extension, plus new state
      constants for Setup/Learn-Capture/Reset-Feedback/Power-Off-Confirm/Shutting-Down
- [ ] `spr_tool/pi_power.py` — does not exist yet; needed before any Power-Off test can
      monkeypatch it
- Framework install: none — pytest already present, no new test dependency needed

*(No framework-level gaps — this phase extends an already-well-covered test suite; all
gaps are new/extended fixtures and one new source file, not new tooling.)*

## Sources

### Primary (HIGH confidence)
- https://www.freedesktop.org/software/systemd/man/latest/org.freedesktop.login1.html —
  confirmed `PowerOff()` authorizes via `org.freedesktop.login1.power-off*` polkit
  action IDs (fetch of the man page itself returned 403; corroborated via WebSearch
  excerpts of the same page plus a second independent source below)
- Existing project files (HIGH — direct inspection): `spr_tool/pi_config.py`,
  `spr_tool/pi_buttons.py`, `spr_tool/pi_ui.py`, `spr_tool/pi_display.py`,
  `spr_tool/pi_firmware_pointer.py`, `deploy/deploy.sh`, `deploy/spr-tool-pi.service`,
  `tests/test_pi_buttons.py`, `tests/test_pi_ui.py`, `tests/test_pi_firmware_pointer.py`,
  `pyproject.toml`

### Secondary (MEDIUM-HIGH confidence — WebSearch verified against multiple/official sources)
- Daniel Lange's blog, "Polkitd (Policy Kit Daemon) in Trixie ... allowing remote users
  to suspend, reboot, power off the local system" (2026) —
  https://daniel-lange.com/archives/194-Polkitd-Policy-Kit-Daemon-in-Trixie-...-allowing-remote-users-to-suspend,-reboot,-power-off-the-local-system.html
  — exact `.rules` JS syntax and file location, corroborates action IDs independently
  of the systemd man page
- Debian package search — https://packages.debian.org/trixie/s390x/polkitd and related
  Trixie package pages — confirms `policykit-1` → `polkitd` + `pkexec` split
- GitHub issue discussion, systemd `SetLoginEnvironment=` default behavior — confirms
  `$HOME` auto-population for `User=`-scoped services (systemd ≥235 default `yes`)
- systemd/systemd GitHub, `org.freedesktop.login1.policy` — corroborates action-ID
  naming convention (`-multiple-sessions`, `-ignore-inhibit` variants)

### Tertiary (LOW confidence — flagged for hardware-checkpoint validation)
- `polkitd` default-install status specifically on Raspberry Pi OS **Lite** (headless) —
  not directly confirmed; treated as Open Question 1, mitigated by idempotent
  `apt install polkitd` regardless of prior state

## Metadata

**Confidence breakdown:**
- Standard stack: HIGH — no new Python dependencies; OS-level components (polkit) are
  well-documented for the confirmed Trixie base
- Architecture: HIGH — directly extends established, already-tested patterns in this
  exact codebase (`pi_firmware_pointer.py`'s path-override shape, `PiButtons`' eager
  construction, `pi_ui.py`'s monkeypatch-import test seam)
- Pitfalls: HIGH for the polkit `.pkla`-vs-`.rules` trap (multiple corroborating
  2026-dated sources); MEDIUM for exact Raspberry Pi OS Lite package defaults (mitigated
  by idempotent apt install either way)

**Research date:** 2026-07-31
**Valid until:** ~30 days for the Python-side architecture guidance (stable); the
polkit/Trixie packaging finding should be treated as valid until Raspberry Pi OS's next
major base-OS jump, but re-verify with `polkitd --version` on the actual hardware
checkpoint regardless, since this research pass had no live Pi access.
