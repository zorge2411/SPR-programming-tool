---
gsd_state_version: 1.0
milestone: v1.0
milestone_name: Completion Summary
status: Executing Phase 10
last_updated: "2026-07-31T12:16:16.999Z"
progress:
  total_phases: 10
  completed_phases: 9
  total_plans: 40
  completed_plans: 33
---

# Project State: SPR 7800S Radio Programming Tool

## Accumulated Context

### Roadmap Evolution

- Phase 5 added (originally added as Phase 7 via /gsd:add-phase, then moved into Milestone 1 / MVP and renumbered): Extended `--info` Radio Details — parse expanded EP 0x84 status XML from `spr_sus_capture.json` (IPL version, frequency, battery, GPS, loaded files, audio, RF status). Depends on Phase 1 only.
- Milestone 2 phases renumbered to make room: Testing & Documentation (Phase 5 → Phase 6); Operations & Monitoring (Phase 6 → Phase 7).
- ROADMAP timeline + Go/No-Go updated: MVP now Phase 1-5 (+3 days), Milestone 2 now Phase 6-7.
- v1.0 shipped 2026-06-09 (Phases 1-6, tagged, archived to .planning/milestones/).
- Phase 7 added and completed (v1.1): Upload Success Details — frequency shown in upload success message.
- Phase 8 added via /gsd:add-phase (2026-06-09): Raspberry Pi Zero Deployment — deploy spr-tool to a Pi Zero at 192.168.68.117 with LCD + physical buttons, via SSH/SCP. Scope is draft-only; many open questions (LCD driver, GPIO pinout, single USB-OTG port contention with radio, headless service story) — needs `/gsd:discuss-phase 8` before planning.
- Phase 8 discussed 2026-07-30: confirmed original Pi Zero v1.3 (not Zero 2W) with a 1.54" resistive touchscreen + physical D-pad/action-button HAT (product link in 08-CONTEXT.md). Locked as a **standalone appliance** — touchscreen/buttons drive Upload + Info/Diagnostics, physical-button confirm (not touch, to avoid accidental taps), small fixed firmware-file set with a config pointer (no on-device browsing), SSH/SCP-only delivery, repeatable deploy script, systemd autostart on boot. Flagged risk: `libusb` PyPI wheel may not ship an armv6l/armhf build — may need system `apt` libusb instead (research item, see 08-CONTEXT.md canonical_refs).
- Phase 9 added via /gsd:add-phase (2026-07-30): RPI button and LCD test script — not yet planned; depends on Phase 8 (which is mid-execution, paused at the 08-07 Task 3 hardware bring-up checkpoint).
- Phase 10 added via /gsd:add-phase (2026-07-31): Setup menu — remappable button keys. Add a Setup menu to the Pi appliance UI to remap the physical action buttons (A, B, and spare X/Y/Start/Select) to logical roles at runtime and persist the mapping; D-pad keys stay fixed for navigation. Depends on Phase 8 (`pi_ui.py`, `pi_config.py`) + Phase 9 (confirmed button pins). NOTE: `gsd-tools phase add` mis-numbered this as "Phase 1" (its numbering didn't recognize phases 7-9 in the Milestone 2 section); manually corrected to Phase 10 with slug `setup-menu-key-remapping`.
- Phase 9 discussed 2026-07-31: locked as one combined `scripts/test_pi_hw.py` (dev-only, not installed as a package entry point) that scans candidate GPIO pins and shows a live pin-scan readout on the LCD (reusing `pi_display.py`'s driver/drawing code) to discover the button HAT's real BCM pins — directly unblocking Phase 8's paused 08-07 Task 3 checkpoint. Phase 9 includes actually running the script against the real Pi and updating `spr_tool/pi_config.py`'s placeholder pins with confirmed values. Script is kept permanently afterward as a field diagnostic tool (see 09-CONTEXT.md).
- Phase 9 researched 2026-07-31 (09-RESEARCH.md): recovered a concrete 13-pin BUTTON candidate list from a vendor (Spotpear) `key_test_gpiozero.py` demo script (`3, 5, 6, 16, 13, 26, 19, 21, 20, 15, 12, 14, 23`), 6 of which already match `pi_config.py`'s placeholders. Flagged a real conflict: placeholder `DISPLAY_GPIO_DC=23` collides with candidate button pin 23 — the hardware checkpoint must verify display first, then scan buttons, sequentially. DC/RST display pins remain LOW-confidence/unresolved (no vendor doc found) — must be found empirically on hardware.
- Phase 9 UI-SPEC approved 2026-07-31 (09-UI-SPEC.md): routed through `/gsd:ui-phase` after a roadmap-keyword false-positive (matched "ui" inside "Requirements"); scope is intentionally small — one diagnostic screen reusing 100% of `pi_display.py`'s existing color/typography/spacing tokens, showing a live last-press readout + status line + up to 5 rows of confirmed button→pin history + footer. UI checker approved with one non-blocking prose fix applied (row-count text corrected from "6" to "5" to match the actual row-budget math and the `confirmed[-5:]` instruction).
- Phase 9 executed and completed 2026-07-31 (09-01/09-02/09-03): `scripts/test_pi_hw.py` built and Wave-0-tested (09-01), run against the real Pi Zero + button HAT + LCD (09-02, hardware-verified), and its confirmed pin values written into `spr_tool/pi_config.py` with placeholder/TBD language fully removed and pin-collision guard tests added (09-03, D-08). Phase 8's 08-07 Task 3 step 1 (pin confirmation) is now satisfied — that paused checkpoint can resume.

## Current Status

- **Phase**: 09-rpi-button-and-lcd-test-script — **COMPLETE** (3/3 plans: 09-01 script, 09-02 hardware bring-up, 09-03 pin write-back + guard tests). 08-raspberry-pi-deployment remains paused at 08-07 Task 3 checkpoint, now unblocked for its step-1 pin-confirmation requirement.
- **Milestone**: v1.0 shipped (2026-06-09); v1.1 in progress (Phase 7 done, Phase 8 mid-execution/paused, Phase 9 complete)
- **Progress**: Phases 1-7 complete; Phase 8 has 7 plans (08-01 through 08-07); 08-01 through 08-06 complete (6/7); 08-07 still paused at Task 3 (checkpoint:human-verify — physical hardware bring-up), Task 3 step 1 (pin confirmation) now satisfied by Phase 9; Phase 9 has 3 plans (09-01 through 09-03), all complete
- **Created**: 2026-05-29
- **Last Updated**: 2026-07-31 (09-03 complete: hardware-confirmed BCM pins BUTTON_A_PIN=21/BUTTON_B_PIN=20/DPAD_UP_PIN=5/DPAD_DOWN_PIN=16/DPAD_LEFT_PIN=13/DPAD_RIGHT_PIN=6/DISPLAY_GPIO_DC=22/DISPLAY_GPIO_RST=27 written into `spr_tool/pi_config.py`; all placeholder/TBD/Open-Q1 language removed from `spr_tool/`; 3 D-08 guard tests added to `tests/test_pi_hw.py`; full suite green (177 passed, 2 skipped))

## Key Decisions

1. **Protocol Approach**: Implement based on PCAP reverse-engineering, not from Harris documentation (since assumed unavailable)
2. **TUI Framework**: ~~textual~~ → **`questionary` + `rich`** (superseded by D-08 in Phase 2 UI-SPEC; textual dropped)
3. **Offline-first**: No cloud/network requirements for MVP
4. **Single-radio MVP**: Support one radio connection at a time to minimize scope
5. **questionary+rich stack (D-08)**: Declared in requirements.txt and pyproject.toml; textual absent
6. **CHANNEL_EOF_ACK separate constant (02-02)**: EOF-ACK frame uses `b"\x02\x00\x00\x02"`, distinct from upload channel `b"\x03\x00\x00\x02"` — byte-confirmed frame 1143
7. **is_succeeded_response dual-check (02-02)**: Checks both `b"Succeeded"` and `b'code="0"'` for robustness
8. **ValidationResult caller-owns-error pattern (02-03)**: validate_hcpa_file returns dataclass, never raises; CLI owns ERROR: copy and exit codes per UI-SPEC
9. **DRIFT_LOWER_RATIO/DRIFT_UPPER_RATIO float constants (02-03)**: Integer DRIFT_FACTOR=4 too coarse (146 KB lower bound misses 300 KB drift case); replaced with 0.60/2.00 ratios
10. **is_compound_ack as module-level function (02-04)**: Not an instance method — matches test import pattern, enables direct byte-level testing without SPRRadio instance
11. **_check_eof_response as instance method (02-04)**: Independently testable D-06 gate without running full send_file() sequence
12. **eof_timeout = max(self.timeout_ms, 10000) (02-04)**: Pitfall 5 mitigation — radio takes ~1.45s post-EOF; 10s minimum budget for EOF Succeeded and terminal ack reads
13. **ProgressState dataclass (02-05)**: Mutable progress state shared between on_progress callback and CLI error formatter; enables exact byte-offset failure copy without exception message parsing
14. **run_upload_with_progress returns ProgressState (02-05)**: State captured before RuntimeError propagates so CLI always has last known sent/total for the failure copy line
15. **monkeypatch run_upload_with_progress in happy-path test (02-05)**: Avoids rich Console / sys.stdout capsys interaction by bypassing the progress layer in unit tests; CLI success-copy rendering still exercised
16. **is_failed_response detects code!=0 not absence of Succeeded (03-01)**: Bare code="0" without string attr must not flag failure (RESEARCH Fact 6); symmetric to is_succeeded_response but independent
17. **VerificationError.mode attribute (03-01)**: VERIFY_FAILURE_* string constants in protocol.py per D-08; .mode drives CLI named-failure-mode error copy
18. **Drain uses raw channel-byte check not classifier (03-02)**: `_drain_post_verify_window()` uses `raw[4:8] == BROADCAST_CHANNEL` directly instead of `_classify_ep84_frame() == "broadcast"` because the Phase 2 classifier's fallback returns "broadcast" for ANY unknown channel, which would wrongly suppress Failed XML on non-NMEA channels
19. **Exit code 2 for mid-upload RuntimeError (03-03)**: Per D-04 exit-code map; was exit 1 in Phase 2 (only validation/not-found paths remain exit 1). `radio.verify(info)` call placed inside existing `try/finally` so radio stays open for verify before `radio.close()` runs.
20. **Hardware UAT on radio 047507 (03-03)**: Plan specified 046932; unit available was 047507 (same model SPR 7800S). Leading-zero preservation validated on 047507. File was 586733 bytes (not 601112 — same filename, different version). Both F4-r and F4-s PASS.
21. **Audit-prefixed LogRecord fields (04-01)**: LogRecord has reserved attributes like `filename`, `pathname`, `lineno`. To avoid KeyError when passing extra dict to logger.info(), use audit_* prefix (audit_filename, audit_serial_num, etc.). Handler renames them back in JSON (timestamp, serial_num, etc.) for storage.
22. **Custom AuditTrailHandler over python-json-logger library (04-01)**: Direct control over JSON structure, simpler debugging, avoids library complexity. Custom handler is 90 lines vs ~500 lines of library code; tests remain consistent.
23. **errno 19 detection in USB helpers (04-02)**: Detect disconnection (LIBUSB_ERROR_NOT_FOUND) in _ep_write/_ep_read, not just send_file(). Ensures consistent error messaging for both upload and verification phases. RuntimeError message must include "disconnected" for CLI error mapping.
24. **7 outcome paths in CLI audit trail (04-02)**: Record ALL upload attempts, not just successes. Exit codes match D-04: 0 (success/decline), 1 (validation/connect fail), 2 (upload error), 3 (verify error), 4 (skip-verify). Enables monitoring and error recovery.
25. **Battery fields nested under li_ion XML wrapper (05-01)**: parse_extended_status must use `root.find('li_ion').find('voltage')` not `root.find('voltage')`. All 8 battery fields are children of the `<li_ion>` container element in the real radio status XML.
26. **gps_fix and horizontal_accuracy use XML value attribute not text (05-01)**: `<gps_fix value="0"/>` — parser must use `.get("value")` not `.text`. This is the real capture format from spr_sus_capture.json frame 164.
27. **Extended status fixture synthesized from real+representative values (05-01)**: Radio sends separate typed status responses (radio/net_change/battery/gps/mission). Fixture combines real values from frames 154/174/178/164/116+132 with synthesized Audio fields (not in capture).
28. **_safe_attr() helper for XML value-attribute fields (05-05)**: GPS fields gps_fix and horizontal_accuracy use self-closing attribute-only XML elements; added _safe_attr() alongside _safe_text() to read .get("value"). Gap 2 from 05-VERIFICATION.md closed.
29. **_select_libusb_backend(system=None) helper (08-01)**: Windows branch keeps the `libusb` PyPI wheel's bundled DLL (find_library override, imported only inside that branch); Linux/default branch calls `usb.backend.libusb1.get_backend()` with no override, letting pyusb's own `ctypes.util.find_library("usb-1.0")` discover the apt-installed system `libusb-1.0-0` — fixes the armv6l ImportError on Pi Zero (08-RESEARCH.md Pitfall 1) without touching Windows behavior.
30. **usb_diagnostics.py imports _LIBUSB1_BACKEND from usb_driver.py (08-01)**: Removes a previously duplicated, independently-drifting copy of Windows-only backend construction — single source of truth.
31. **pi extra scoped to gpiozero + luma.lcd only (08-01)**: spidev/Pillow/numpy deliberately excluded from pyproject.toml's `pi` optional-dependency group — those must be installed via apt on the Pi per 08-RESEARCH.md Pitfall 3 (piwheels/PyPI risk on armv6l), not pulled from PyPI.
32. **pi_config.py as single shared constants module (08-02)**: GPIO/SPI pin numbers, debounce time, and ACTIVE_FIRMWARE_POINTER path centralized in one module so pi_buttons.py (08-03), pi_display.py (08-04), and pi_ui.py (08-05/06) all import from one place; placeholder pin values documented as pending hardware-gated confirmation in 08-07.
33. **get_active_firmware_path() read-only, no write path (08-02)**: D-07 (SSH-only firmware switching) enforced by omission — pi_firmware_pointer.py contains no function capable of writing the pointer, not a runtime guard. NoActiveFirmwareError raised for both missing pointer and broken-symlink/non-file target.
34. **Windows-symlink-skip test accommodation (08-02)**: tests/test_pi_firmware_pointer.py wraps pointer.symlink_to() in a helper that pytest.skip()s on OSError (WinError 1314 confirmed on this dev host); missing-pointer and plain-file tests always run unconditionally. Pi/Linux target is unaffected (symlinks always work unprivileged there).
35. **PiButtons.wait_for_confirm() as sole D-05 gate (08-03)**: D-pad Left/Right pins are never constructed by PiButtons (not just unused) — enforces 08-UI-SPEC.md's "reserved, unused this phase" contract at the code level. wait_for_confirm() returns True only on button_a.is_pressed, False on button_b.is_pressed or timeout elapsed; no touch-derived signal can produce True from this class.
36. **gpiozero.Button monkeypatch pattern (08-03)**: Tests patch `spr_tool.pi_buttons.Button` with a lightweight FakeButton before instantiating PiButtons, so the suite runs on Windows dev machines with no real GPIO/SPI hardware and no gpiozero pin-factory fallback needed at test time.
37. **Shared _draw_heading_bar/_draw_footer_hint/_draw_body_lines helpers (08-04)**: Internal implementation detail factoring out title-bar/footer/body-copy layout math repeated across 8 render_* functions; not part of the plan's fixed public export list.
38. **render_field_list row count computed from layout constants (08-04)**: `(DISPLAY_HEIGHT - CONTENT_TOP - SAFE_MARGIN) // row_height` instead of a hardcoded max-rows value, so it stays correct if typography constants change.
39. **Lazy luma import only inside create_device() (08-04)**: pi_display.py has no top-level `import luma` — grep-confirmed and test-guarded via `sys.modules` inspection, so the module imports cleanly on hosts without SPI/luma.lcd hardware (this Windows dev machine included).
40. **_build_info_fields surfaces only the 42 curated _DETAIL_CATEGORIES fields (08-05)**: serial_num deliberately excluded from Radio Info screen data — not part of CLI `--info --detailed`'s 7-category/42-field mapping, so `pi_ui.py` reuses that exact mapping unmodified rather than adding new fields.
41. **_enter_radio_info() always closes radio connection in finally (08-05)**: Radio Info screen only needs a snapshot of connect()'s return dict, not a held-open connection, while the technician reads the scrollable field list.
42. **PiApp run()/_render()/_step() dispatch skeleton as 08-06 contract (08-05)**: S1/S1-empty/S2/S3 left as explicit NotImplementedError stubs; 08-06-PLAN.md extends this same class rather than inventing new wiring.
43. **wait_for_confirm() single call site enforced textually (08-06)**: `_handle_upload_confirm_input()` is the only method that calls `PiButtons.wait_for_confirm()`; `grep -c "wait_for_confirm" spr_tool/pi_ui.py` returns exactly 1, proving the D-05 gate has no alternate path — comment wording was deliberately trimmed to avoid a second literal match.
44. **radio.close() called in every _run_upload() outcome branch (08-06)**: mid-stream failure, verify failure, and success all close the radio connection before transitioning to STATE_UPLOAD_RESULT, so the S3 result screen is never shown with a connection left open.
45. **S2 _step() is a no-op (08-06)**: _run_upload() already executes synchronously inside _handle_upload_confirm_input() and transitions state before _step() is next called for STATE_UPLOAD_PROGRESS, matching the CLI's own blocking send_file() behavior (no threading introduced).
46. **.gitattributes forcing LF for *.sh and the systemd unit (08-07)**: This repo has `core.autocrlf=true` with no prior `.gitattributes`; without an override, `deploy/deploy.sh` would check out with CRLF line endings on this Windows dev host, corrupting its shebang and breaking local execution. Added `*.sh text eol=lf` and an explicit rule for `deploy/spr-tool-pi.service`.
47. **Remote user is `peter`, not `pi` (08-07)**: The plan's research assumed the Pi Zero's default username (`pi`); the actual deployed unit uses a custom account `peter` (uid/gid 1000, already a member of `spi`/`gpio`, home `/home/peter`). Updated `deploy/deploy.sh`'s `PI_HOST`/`REMOTE_DIR`/`VENV_DIR` defaults and `deploy/spr-tool-pi.service`'s `User=`/`Group=`/`ExecStart=` to match; the groups-idempotency step now uses `$(whoami)` on the remote side instead of hardcoding a username, so the script isn't tied to either assumption going forward.
48. **DC/RST confirmed as 22/27, not the old 23/24 placeholders (09-03)**: Hardware bring-up (09-02) found the default `DC=23/RST=24` rendered backlight-on-but-blank; `--dc 22 --rst 27` was the working alternate pair (Display Check screen rendered legibly). `spr_tool/pi_config.py` was updated with the confirmed pair using the plan's "DC/RST confirmed" comment branch verbatim. D-pad Left/Right both have physical keys on this HAT (pins 13 and 6) — neither constant was set to `None`.

## Critical Path

1. Phase 1 (USB Protocol) - **COMPLETE**
2. Phase 2 (File Upload) - **COMPLETE** (hardware verified 2026-05-30)
3. Phase 3 (Verification) - **COMPLETE** (all plans 03-01, 03-02, 03-03 done; hardware UAT F4-r/F4-s PASS on radio 047507)
4. Phase 4 (Polish) - final hardening

## Risks & Mitigations

| Risk | Impact | Probability | Mitigation |
|------|--------|-------------|-----------|
| Device not responding as PCAP shows | Blocks all development | Medium | Early hardware testing, iterate protocol |
| String descriptor parsing fails | Can't read serial # | Low | USB descriptor standard, straightforward |
| Command codes incomplete in PCAP | Upload doesn't work | Medium | Trial-and-error with hardware |
| Readback verification complex | Verification phase delayed | Medium | Simple sample-based validation first |
| Multi-segment protocol for 587 KB .hcpa file | Upload stalls mid-file | Medium | Wave 0 task: analyze .hcpa binary; test Option A first |

## Assumptions

1. .hcpa files are already created by users (tool doesn't create them)
2. USB cable/connection is pre-established when tool starts
3. Radio is in a mode that accepts programming (user responsibility)
4. No authentication/pairing required with radio
5. Linux pyserial/libusb access sufficient (no custom kernel drivers needed)

## Technical Debt Tracked

- *None yet* (MVP focused on MVP scope)

## Test Artifacts

- `spr_prog_capture.json` - Packet capture from real programming session (1732 packets, ~1.5 MB programmed)
- `tests/fixtures.py` - Byte-exact upload frame constants from frames 1085-1145
- Protocol analysis documented in PROJECT.md

## Performance Metrics

| Phase | Plan | Duration (s) | Tasks | Files Changed |
|-------|------|-------------|-------|---------------|
| 02 | 01 | 226 | 3/3 | 7 |
| 02 | 02 | 210 | 1/1 | 1 |
| 02 | 03 | 90  | 1/1 | 2 |
| 02 | 04 | 480 | 1/1 | 2 |
| 02 | 05 | 360 | 2/3 | 3 (hardware checkpoint pending) |
| 03 | 01 | 395 | 3/3 | 5 |
| 03 | 02 | 480 | 1/1 | 4 |
| 03 | 03 | 480 | 2/2 | 2 |
| 04 | 01 | 120 | 3/3 | 5 |
| 04 | 02 | 300 | 4/4 | 3 |
| 04 | 03 | 180 | 4/4 | 4 |
| 05 | 01 | 528 | 1/1 | 2 |
| 05 | 02 | 301 | 2/2 | 2 |
| 05 | 03 | 344 | 4/4 | 3 |
| 05 | 04 (gap) | 420 | 2/2 | 2 |
| 05 | 05 (gap) | 420 | 2/2 | 2 |
| 08 | 01 | 480 | 2/2 | 4 |
| 08 | 02 | 540 | 2/2 | 3 |
| 08 | 03 | 180 | 2/2 | 2 |
| 08 | 04 | 300 | 3/3 | 2 |
| 08 | 05 | 900 | 3/3 | 3 |
| 08 | 06 | 1500 | 3/3 | 2 |
| 09 | 03 | 1320 | 2/2 | 4 |

## Session Info

- **Stopped at**: Phase 10 (Setup menu — remappable button keys) context gathered (10-CONTEXT.md, D-01–D-17). Discussion locked: remap Confirm/Cancel across all 6 action buttons via learn-mode, persist to `~/.config/spr-tool/button_map.json` (BCM-pin-keyed, silent fallback to pi_config defaults), enforce distinct Confirm/Cancel + on-screen Reset, D-05 gate follows the mapping. Also **folded in** a physical-confirm-gated "Power Off" Home Menu item (clean SD-card shutdown via polkit-authorized `systemctl poweroff`, installed by deploy.sh). Phase 8's 08-07 Task 3 checkpoint (steps 2-6) remains separately paused.
- **UI-SPEC**: `10-UI-SPEC.md` approved 2026-07-31 (`/gsd:ui-phase 10`) — checker PASS 6/6 on first pass, no revision loop. Reuses `pi_display.py`'s existing tokens verbatim (zero new colors/fonts/spacing); defines render contracts for the new Setup Menu, Learn Capture (normal + distinct-button conflict variant), Reset Feedback, Power Off Confirm, and Shutting Down screens, plus a 5-item Home Menu (Power Off last) and a dynamic mapping-aware S1 footer. Introduces a `BUTTON_PIN_LABELS` pin→label lookup so screens show "Confirm: A" not pin 21.
- **Resume file**: `.planning/phases/10-setup-menu-key-remapping/10-UI-SPEC.md` — next: `/gsd:plan-phase 10`
- **Also pending**: `.planning/phases/08-raspberry-pi-deployment/08-07-PLAN.md` (Task 3, step 2 onward — idempotent redeploy, D-pad/display re-check with confirmed pins, radio USB smoke test, D-05 confirm-gate check, boot-to-UI test)
- **Test status**: 177 tests passing, 2 skipped (Windows symlink-privilege accommodation)
- **Last session**: 2026-07-31

## Next Steps

1. ~~Execute 02-02 through 04-03 (Phases 2-4)~~ DONE
2. ~~Plan + execute Phase 5 (Extended --info)~~ DONE
3. ~~Plan + execute Phase 6 (Testing & Documentation)~~ DONE
4. ~~Ship v1.0 milestone (tagged, archived, pushed to GitHub)~~ DONE
5. ~~Add + execute Phase 7 (Upload Success Details — frequency in success message)~~ DONE
6. ~~Discuss + plan Phase 8 (Raspberry Pi Zero Deployment) — 7 plans created~~ DONE
7. ~~Execute 08-01-PLAN.md (platform-conditional libusb backend fix + pi extra)~~ DONE
8. ~~Execute 08-02-PLAN.md (Shared pi_config.py constants + active-firmware pointer resolution)~~ DONE
9. ~~Execute 08-03-PLAN.md (PiButtons GPIO wrapper + D-05 physical-confirm gate)~~ DONE
10. ~~Execute 08-04-PLAN.md (pi_display.py screen rendering per 08-UI-SPEC.md, all 8 screens)~~ DONE
11. ~~Execute 08-05-PLAN.md (PiApp state machine core: Home Menu, Radio Info, Diagnostics, Error Overlay + entry point)~~ DONE
12. ~~Execute 08-06-PLAN.md (Upload flow: Confirm/No-Firmware/Progress/Result screens, D-05 gate wired end-to-end)~~ DONE
13. ~~Execute 08-07-PLAN.md Task 1 (deploy/deploy.sh + deploy/spr-tool-pi.service)~~ DONE
14. ~~08-07 Task 2 checkpoint (human-action) — SSH key-based auth to the Pi~~ DONE (confirmed `peter@192.168.68.117`, batch-mode SSH verified working; deploy.sh/systemd unit corrected for the real username)
15. 08-07 Task 3 checkpoint (human-verify) — physical hardware bring-up: confirm real GPIO pin numbers in `spr_tool/pi_config.py`, run `./deploy/deploy.sh` twice (idempotency), confirm display/D-pad, radio USB smoke test, D-05 confirm-gate check, boot-to-UI test — step 1 (pin confirmation) now satisfied by Phase 9; remaining steps still **paused**, awaiting the next hardware session
16. ~~Discuss Phase 9 (RPI button and LCD test script) — 09-CONTEXT.md created~~ DONE
17. ~~Research Phase 9 (09-RESEARCH.md) + Validation strategy (09-VALIDATION.md)~~ DONE
18. ~~Generate + approve Phase 9 UI-SPEC (09-UI-SPEC.md)~~ DONE
19. ~~Plan Phase 9 (09-01/09-02/09-03-PLAN.md created)~~ DONE
20. ~~Execute 09-01-PLAN.md (scripts/test_pi_hw.py: candidate-pin scan, LCD readout, CLI entry point)~~ DONE
21. ~~Execute 09-02-PLAN.md (hardware bring-up checkpoint — deploy, run probe on real Pi, confirm pins/DC-RST)~~ DONE
22. ~~Execute 09-03-PLAN.md (write confirmed pins into `spr_tool/pi_config.py`, strip placeholder language, add D-08 guard tests)~~ DONE
23. ~~Discuss Phase 10 (Setup menu — remappable button keys) — 10-CONTEXT.md created (D-01–D-17), Power Off menu item folded in~~ DONE (2026-07-31)
24. ~~Generate + approve Phase 10 UI-SPEC (`/gsd:ui-phase 10`) — 10-UI-SPEC.md, checker PASS 6/6~~ DONE (2026-07-31)
25. **NEXT**: Plan Phase 10 — `/gsd:plan-phase 10`
26. **Also pending**: Resume `08-07-PLAN.md` Task 3 (physical hardware bring-up) from step 2 — redeploy `spr_tool/pi_config.py`'s corrected pins to the Pi, restart `spr-tool-pi` systemd service, and complete the remaining bring-up steps (idempotent redeploy check, display/D-pad re-verify, radio USB smoke test, D-05 confirm-gate check, boot-to-UI test)
