"""Injectable OS-shutdown seam (D-16).

Kept as its own one-function module so PiApp unit tests monkeypatch it and
never actually halt the dev host. Plain `systemctl poweroff` (NO sudo) — the
non-root service user is authorized externally by the polkit rule installed by
deploy/deploy.sh (10-RESEARCH.md: `systemctl poweroff` goes through the same
org.freedesktop.login1 D-Bus + polkit path as a direct PowerOff() call).
"""
import subprocess


def poweroff() -> None:
    """Shut down the Raspberry Pi appliance.

    Shells out to ``systemctl poweroff`` without sudo — the polkit rule
    installed by deploy/deploy.sh grants the service user shutdown rights
    through D-Bus so no elevated privilege is required at call time.
    """
    subprocess.run(["systemctl", "poweroff"], check=True)
