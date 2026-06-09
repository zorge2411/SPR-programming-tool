"""
SPR 7800S Developer CLI Harness.
A thin wrapper over the SPRRadio driver that parses arguments,
formats successful outputs, and maps common USB exceptions to
actionable, user-friendly error messages.
"""

import argparse
import logging
import os
import sys
import usb.core
from spr_tool.usb_driver import SPRRadio
from spr_tool import validation
from spr_tool import protocol
from spr_tool import audit_trail
import spr_tool.upload_ui as upload_ui

# Initialize root logger
logging.basicConfig(format="%(levelname)s: %(message)s")
logger = logging.getLogger("spr_tool.cli")


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line argument parser."""
    parser = argparse.ArgumentParser(
        description="Harris SPR 7800S Radio USB Programming Tool CLI."
    )
    # Global flags preserved from Phase 1
    parser.add_argument(
        "--info",
        action="store_true",
        help="Connect to the radio, read its serial number and software version, and print them (default)."
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=3000,
        help="Timeout in milliseconds for USB transactions (default: 3000)."
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable debug logging and show full tracebacks on exceptions."
    )

    # Subcommands
    subparsers = parser.add_subparsers(dest="command")

    upload_parser = subparsers.add_parser(
        "upload",
        help="Upload a .hcpa firmware file to the connected radio."
    )
    upload_parser.add_argument(
        "--upload",
        metavar="PATH",
        help="Path to the .hcpa firmware file. If omitted, an interactive file browser is launched (requires a TTY)."
    )
    upload_parser.add_argument(
        "--skip-verify",
        action="store_true",
        help=(
            "Skip the post-upload verification step (advanced escape hatch). "
            "Produces exit code 4 (distinct from verify failure = exit 3) and a "
            "stderr WARNING — the upload is not silent about being unverified."
        ),
    )

    return parser


def _handle_usb_error(e: Exception, debug: bool) -> int:
    """Map common USB/runtime errors to user-friendly stderr messages. Returns exit code 1."""
    if debug:
        raise

    err_msg = str(e)

    if isinstance(e, RuntimeError) and "not found" in err_msg.lower():
        print("ERROR: Radio not detected. Check USB cable and power.", file=sys.stderr)

    elif isinstance(e, usb.core.USBError):
        # Permission Denied (Errno 13)
        if e.errno == 13:
            print("ERROR: Permission denied opening USB device.", file=sys.stderr)
            print(
                "On Linux, ensure the udev rule is installed:\n"
                "Create /etc/udev/rules.d/99-spr.rules with:\n"
                '  SUBSYSTEM=="usb", ATTR{idVendor}=="19a5", ATTR{idProduct}=="0012", MODE="0666"\n'
                "then run: sudo udevadm control --reload && sudo udevadm trigger",
                file=sys.stderr
            )
        # Interface Busy (Errno 16)
        elif e.errno == 16:
            print(
                "ERROR: Interface busy: cdc_acm may still be bound (Linux).\n"
                "The tool attempts auto-detaching; if this persists, unload the cdc_acm module "
                "or check Zadig configurations (Windows).",
                file=sys.stderr
            )
        else:
            print(f"ERROR: USB Connection failure: {e}", file=sys.stderr)

    elif isinstance(e, usb.core.USBTimeoutError):
        print(
            "ERROR: Radio did not respond on EP 0x84 within timeout.\n"
            "The CDC handshake may need the full repeated sequence (see RESEARCH note).",
            file=sys.stderr
        )

    else:
        # Fallback for all other runtime or connection issues
        print(f"ERROR: {e}", file=sys.stderr)

    return 1


def _run_info(radio: SPRRadio, args: argparse.Namespace) -> int:
    """Run the --info / default path: connect and print serial + version."""
    try:
        logger.debug("Connecting to target SPR radio...")
        info = radio.connect()
        print(f"Serial number: {info['serial_num']}")
        print(f"Control software version: {info['control_software_version']}")
        return 0

    except Exception as e:
        return _handle_usb_error(e, args.debug)
    finally:
        radio.close()


def _run_upload(radio: SPRRadio, args: argparse.Namespace) -> int:
    """Run the upload subcommand path.

    Flow:
      1. Resolve file path (--upload flag or interactive browser)
      2. Validate via validate_hcpa_file()
      3. Connect to radio to get serial
      4. Confirm with the user
      5. Upload with progress display
      6. Print success or failure copy (verbatim UI-SPEC)
    """
    # ------------------------------------------------------------------
    # Step 1: Resolve the file path
    # ------------------------------------------------------------------
    file_path = args.upload  # may be None if bare `upload` was used

    if file_path is None:
        # Interactive browser requires a TTY
        if not sys.stdout.isatty():
            print(
                "ERROR: Interactive file browser requires a terminal. Re-run with --upload <path>.",
                file=sys.stderr
            )
            return 1
        # Launch questionary browser
        selected = upload_ui.select_hcpa_file()
        if selected is None:
            print("Upload cancelled.")
            return 0
        file_path = selected

    # ------------------------------------------------------------------
    # Step 2: Validate the file before connecting to the radio
    # ------------------------------------------------------------------
    result = validation.validate_hcpa_file(file_path)
    if not result.ok:
        reason = result.reason
        if reason == "not_hcpa":
            print(f"ERROR: Not a .hcpa file: {file_path}", file=sys.stderr)
        elif reason == "not_found":
            print(f"ERROR: File not found: {file_path}", file=sys.stderr)
        elif reason == "empty":
            print(f"ERROR: File is empty: {file_path}", file=sys.stderr)
        elif reason == "too_large":
            print(f"ERROR: File is too large: {file_path}", file=sys.stderr)
        else:
            print(f"ERROR: File unreadable: {file_path}", file=sys.stderr)

        # Record skipped upload (validation failed before connecting)
        audit_trail.record_upload_attempt(
            serial_num="unknown",
            filename=os.path.basename(file_path),
            filesize_bytes=0,
            status="skipped",
            exit_code=1,
            error_message=f"Validation failed: {reason}"
        )
        return 1

    if result.warning:
        print(f"WARNING: {result.warning}", file=sys.stderr)

    # ------------------------------------------------------------------
    # Step 3: Connect to the radio to read the serial number
    # ------------------------------------------------------------------
    try:
        info = radio.connect()
    except Exception as e:
        try:
            radio.close()
        except Exception:
            pass

        # Record skipped upload (couldn't connect to get serial)
        audit_trail.record_upload_attempt(
            serial_num="unknown",
            filename=os.path.basename(file_path),
            filesize_bytes=result.size or 0,
            status="skipped",
            exit_code=1,
            error_message=f"Failed to connect: {str(e)}"
        )
        return _handle_usb_error(e, args.debug)

    serial = info["serial_num"]

    # Get file size and name for confirmation and progress tracking
    filename = os.path.basename(file_path)
    total = os.path.getsize(file_path)

    # ------------------------------------------------------------------
    # Step 4: Confirmation prompt (default No, leading zeros preserved)
    # ------------------------------------------------------------------
    try:
        confirmed = upload_ui.confirm_upload(serial)
    except Exception:
        radio.close()
        raise

    if not confirmed:
        print("Upload cancelled.")

        # Record skipped upload (user declined)
        audit_trail.record_upload_attempt(
            serial_num=serial,
            filename=filename,
            filesize_bytes=total,
            status="skipped",
            exit_code=0,
            error_message="User declined confirmation"
        )
        radio.close()
        return 0

    # ------------------------------------------------------------------
    # Step 5: Upload with progress display
    # ------------------------------------------------------------------
    console = upload_ui.make_console()
    state = upload_ui.ProgressState(sent=0, total=total)

    try:
        try:
            # Pass `state` in so the callback mutates the caller-visible object —
            # otherwise on RuntimeError the local would never be rebound and the
            # failure copy would always report 0%.
            state = upload_ui.run_upload_with_progress(
                radio, file_path, serial, console, state=state
            )
        except RuntimeError as e:
            err_msg = str(e)
            pct = state.pct
            sent = state.sent
            # Classify the error to choose the right UI-SPEC copy line
            if "disconnected" in err_msg.lower() or "disconnect" in err_msg.lower():
                print(
                    "ERROR: Radio disconnected during upload. Reconnect the USB cable and re-run.",
                    file=sys.stderr,
                )
            elif "timeout" in err_msg.lower() or "stopped responding" in err_msg.lower():
                print(
                    "ERROR: Radio stopped responding (timeout). Check the connection and re-run.",
                    file=sys.stderr,
                )
            else:
                print(
                    f"ERROR: Upload failed at {pct}% ({sent}/{total} bytes). "
                    "Radio firmware may be incomplete — do not power-cycle the radio; "
                    "reconnect and re-run the upload.",
                    file=sys.stderr,
                )

            # Record failed upload (mid-stream error)
            audit_trail.record_upload_attempt(
                serial_num=serial,
                filename=os.path.basename(file_path),
                filesize_bytes=total,
                status="failed",
                exit_code=2,
                error_message=str(e)
            )

            # With --debug, surface the underlying RuntimeError text + traceback
            # so the multi-segment / mid-upload behavior can be diagnosed.
            if args.debug:
                print(f"DEBUG underlying error: {err_msg}", file=sys.stderr)
                logger.debug("Upload failed mid-stream", exc_info=True)
            return 2  # D-04: upload-failed exit code

        # ------------------------------------------------------------------
        # Step 6: Verify (D-02) — unless --skip-verify (D-03)
        # ------------------------------------------------------------------
        if args.skip_verify:
            # D-03 / Pitfall 6: NOT silent. WARNING + distinct exit code 4.
            print(
                "WARNING: --skip-verify set; the upload was NOT verified against the radio.",
                file=sys.stderr,
            )
            print(
                f"Upload complete (unverified): {filename} ({total} bytes) → radio {serial}."
            )

            # Record skipped upload (--skip-verify)
            audit_trail.record_upload_attempt(
                serial_num=serial,
                filename=os.path.basename(file_path),
                filesize_bytes=total,
                status="skipped",
                exit_code=4,
                error_message="Verification skipped (--skip-verify flag)"
            )
            return 4

        try:
            radio.verify(info)
        except protocol.VerificationError as ve:
            mode = ve.mode
            if mode == protocol.VERIFY_FAILURE_SERIAL_MISMATCH:
                print(
                    f"ERROR: Verification failed ({mode}). The radio's serial number "
                    "changed between upload start and verification — the radio may not "
                    "be the unit just programmed. Do not power-cycle the radio; "
                    "reconnect and re-run the upload.",
                    file=sys.stderr,
                )
            elif mode in (
                protocol.VERIFY_FAILURE_STATUS_TIMEOUT,
                protocol.VERIFY_FAILURE_POST_EOF_TIMEOUT,
            ):
                print(
                    f"ERROR: Verification failed ({mode}). The radio did not respond "
                    "to the post-upload status query. Radio firmware state is uncertain "
                    "— do not power-cycle the radio; reconnect and re-run the upload.",
                    file=sys.stderr,
                )
            elif mode == protocol.VERIFY_FAILURE_ANOMALOUS_RESPONSE:
                print(
                    f"ERROR: Verification failed ({mode}). The radio reported a "
                    "non-success status after the upload. Radio firmware state is "
                    "uncertain — do not power-cycle the radio; reconnect and re-run "
                    "the upload.",
                    file=sys.stderr,
                )
            elif mode == protocol.VERIFY_FAILURE_MALFORMED_XML:
                print(
                    f"ERROR: Verification failed ({mode}). The radio's post-upload "
                    "status response could not be parsed. Radio firmware state is "
                    "uncertain — do not power-cycle the radio; reconnect and re-run "
                    "the upload.",
                    file=sys.stderr,
                )
            else:
                print(
                    f"ERROR: Verification failed ({mode}). {ve}. "
                    "Do not power-cycle the radio; reconnect and re-run the upload.",
                    file=sys.stderr,
                )

            # Record failed upload (verification error)
            audit_trail.record_upload_attempt(
                serial_num=serial,
                filename=os.path.basename(file_path),
                filesize_bytes=total,
                status="failed",
                exit_code=3,
                error_message=f"Verification failed: {mode}"
            )

            if args.debug:
                logger.debug("Verification failed", exc_info=True)
            return 3  # D-04: verify-failure exit code

        # Verified success path.
        print(
            f"✓ Uploaded and verified: {filename} ({total} bytes) → radio {serial}."
        )

        # Record successful upload
        audit_trail.record_upload_attempt(
            serial_num=serial,
            filename=os.path.basename(file_path),
            filesize_bytes=total,
            status="success",
            exit_code=0,
            error_message=None
        )
        return 0
    finally:
        radio.close()


def main(argv=None) -> int:
    """CLI entrypoint."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)
        logger.setLevel(logging.DEBUG)
    else:
        logging.getLogger().setLevel(logging.INFO)
        logger.setLevel(logging.INFO)

    radio = SPRRadio(timeout_ms=args.timeout)

    if args.command == "upload":
        return _run_upload(radio, args)
    else:
        # Default / --info path (Phase 1 behavior preserved)
        return _run_info(radio, args)


if __name__ == "__main__":
    sys.exit(main())
