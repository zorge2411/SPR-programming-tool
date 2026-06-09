"""
Upload UI helpers for the SPR 7800S CLI.

Provides the questionary file browser, rich/non-TTY progress display,
confirmation prompt, and result rendering. All user-facing strings are
verbatim from 02-UI-SPEC.md Copywriting Contract.
"""

import os
import sys
from dataclasses import dataclass, field

import questionary
from rich.console import Console
from rich.progress import BarColumn, Progress, TextColumn, TimeElapsedColumn


# ---------------------------------------------------------------------------
# Progress state — exposed so the CLI can build the byte-offset failure copy
# ---------------------------------------------------------------------------

@dataclass
class ProgressState:
    """Mutable progress snapshot updated by on_progress callbacks."""
    sent: int = 0
    total: int = 0

    @property
    def pct(self) -> int:
        if self.total == 0:
            return 100
        return int(self.sent / self.total * 100)


# ---------------------------------------------------------------------------
# Console factory
# ---------------------------------------------------------------------------

def make_console() -> Console:
    """Return a rich Console honoring NO_COLOR and TTY state.

    Passes no_color=True when NO_COLOR is present in the environment
    (per the no-color.org informal standard — presence of the variable,
    any value). force_terminal=False on non-TTY / NO_COLOR contexts so
    rich does not emit ANSI escape codes to a redirected stream.
    """
    no_color = "NO_COLOR" in os.environ
    is_tty = sys.stdout.isatty()
    return Console(no_color=no_color, force_terminal=False if no_color else is_tty)


# ---------------------------------------------------------------------------
# questionary file browser
# ---------------------------------------------------------------------------

def select_hcpa_file() -> str | None:
    """Launch the interactive .hcpa file browser starting in CWD.

    Returns the selected path string, or None if the user aborts (Ctrl-C /
    questionary returns None).

    UI-SPEC prompt: "Select firmware file to upload:"
    Requires a TTY — callers must check sys.stdout.isatty() before calling.
    """
    return questionary.path(
        "Select firmware file to upload:",
        only_directories=False,
        validate=lambda p: True if p.lower().endswith(".hcpa") else "Not a .hcpa file",
    ).ask()


# ---------------------------------------------------------------------------
# Confirmation prompt
# ---------------------------------------------------------------------------

def confirm_upload(serial: str) -> bool:
    """Prompt the user to confirm overwriting firmware on the named radio.

    UI-SPEC copy: "Upload to radio {serial} will replace firmware. Continue? [y/N]"
    Default is No; only y/Y proceeds. questionary renders the [y/N] affordance.
    Returns True if the user confirmed, False if they declined or aborted.
    """
    result = questionary.confirm(
        f"Upload to radio {serial} will replace firmware. Continue?",
        default=False,
    ).ask()
    return result is True


def confirm_reconnect() -> bool:
    """Prompt user to reconnect radio and retry after disconnection.

    UI-SPEC: "Radio disconnected. Reconnect the USB cable and re-run the upload?"
    Default is No; requires explicit y/Y to proceed.
    Returns True if the user confirmed, False otherwise.
    """
    result = questionary.confirm(
        "Radio disconnected. Reconnect the USB cable and re-run the upload?",
        default=False,
        auto_enter=False  # Require explicit key press
    ).ask()
    return result is True


# ---------------------------------------------------------------------------
# Progress runner — TTY rich bar vs non-TTY incremental lines
# ---------------------------------------------------------------------------

def run_upload_with_progress(
    radio,
    file_path: str,
    serial: str,
    console: Console,
    state: "ProgressState | None" = None,
) -> ProgressState:
    """Run radio.send_file with progress display appropriate to the terminal type.

    TTY: renders an animated rich progress bar labelled with filename and serial.
    Non-TTY: emits periodic plain-text lines at each ~25% milestone.

    If `state` is provided, it is mutated in-place as upload progresses; the
    same object is also returned. This lets the caller observe the last known
    sent/total even when send_file raises mid-upload — required for the
    byte-offset failure copy. If `state` is None, a fresh one is created.

    Raises RuntimeError (from send_file) on upload failure — callers should
    catch it and use the (mutated) state object for the error message.
    """
    total = os.path.getsize(file_path)
    filename = os.path.basename(file_path)
    if state is None:
        state = ProgressState(sent=0, total=total)
    else:
        state.total = total

    if console.is_terminal:
        # TTY path: animated rich progress bar
        with Progress(
            TextColumn(
                f"Uploading [bold]{filename}[/bold] → radio [bold]{serial}[/bold]"
            ),
            BarColumn(style="cyan"),
            "[progress.percentage]{task.percentage:>3.0f}%",
            TimeElapsedColumn(),
            console=console,
        ) as progress:
            task = progress.add_task("upload", total=total)

            def on_progress(sent: int, t: int) -> None:
                state.sent = sent
                state.total = t
                progress.update(task, completed=sent)

            radio.send_file(file_path, on_progress=on_progress)
    else:
        # Non-TTY path: periodic plain-text lines (UI-SPEC Non-TTY Fallback)
        last_pct = -1

        # Emit the 0% line before transfer starts
        console.print(f"Uploaded 0% (0/{total} bytes)")

        def on_progress(sent: int, t: int) -> None:
            nonlocal last_pct
            state.sent = sent
            state.total = t
            pct = int(sent / t * 100) if t else 100
            if pct >= last_pct + 25 or sent == t:
                console.print(f"Uploaded {pct}% ({sent}/{t} bytes)")
                last_pct = pct

        radio.send_file(file_path, on_progress=on_progress)

    # Ensure state reflects the full total on a clean completion
    state.sent = total
    state.total = total
    return state
