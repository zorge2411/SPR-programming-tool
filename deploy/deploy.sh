#!/usr/bin/env bash
# deploy/deploy.sh — repeatable deploy of spr_tool to the Pi Zero appliance (D-09).
# Safe to re-run: apt/venv/group steps are idempotent, code is always re-synced,
# the package is always reinstalled editable, and the service is always restarted.
#
# Usage: ./deploy/deploy.sh
# Override target with: SPR_PI_HOST=peter@192.168.68.117 ./deploy/deploy.sh
set -euo pipefail

PI_HOST="${SPR_PI_HOST:-peter@192.168.68.117}"
REMOTE_DIR="${SPR_PI_REMOTE_DIR:-/home/peter/spr-tool}"
VENV_DIR="${SPR_PI_VENV_DIR:-/home/peter/spr-tool-venv}"
SERVICE_NAME="spr-tool-pi"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

echo "==> [1/7] Packing repo (scp+tar — rsync not assumed present on dev host) ..."
TARBALL="$(mktemp -t spr-tool-deploy-XXXXXX).tar.gz"
tar --exclude='.git' --exclude='.planning' --exclude='__pycache__' \
    --exclude='*.pcapng' --exclude='spr_prog_capture.json' \
    --exclude='spr_sus_capture.json' --exclude='.pytest_cache' \
    -czf "$TARBALL" -C "$REPO_ROOT" .

echo "==> [2/7] Copying to $PI_HOST:$REMOTE_DIR ..."
ssh "$PI_HOST" "mkdir -p $REMOTE_DIR"
scp "$TARBALL" "$PI_HOST:/tmp/spr-tool-deploy.tar.gz"
ssh "$PI_HOST" "tar -xzf /tmp/spr-tool-deploy.tar.gz -C $REMOTE_DIR && rm -f /tmp/spr-tool-deploy.tar.gz"
rm -f "$TARBALL"

echo "==> [3/7] Installing apt prerequisites (idempotent) ..."
ssh "$PI_HOST" "sudo apt update && sudo apt install -y \
    python3-venv python3-pip python3-spidev python3-numpy python3-pil \
    python3-gpiozero libusb-1.0-0 libusb-1.0-0-dev fonts-dejavu-core polkitd"

echo "==> [4/7] Ensuring remote user is in spi/gpio groups (idempotent) ..."
ssh "$PI_HOST" 'sudo usermod -aG spi,gpio "$(whoami)"'

echo "==> [5/7] Creating venv (idempotent, --system-site-packages) and installing spr_tool[pi] ..."
ssh "$PI_HOST" "python3 -m venv --system-site-packages $VENV_DIR && \
    $VENV_DIR/bin/pip install --upgrade pip && \
    $VENV_DIR/bin/pip install -e '$REMOTE_DIR[pi]'"

echo "==> [6/7] Installing polkit power-off rule (D-16) ..."
scp "$SCRIPT_DIR/polkit/49-spr-tool-poweroff.rules" "$PI_HOST:/tmp/49-spr-tool-poweroff.rules"
ssh "$PI_HOST" "sudo mv /tmp/49-spr-tool-poweroff.rules /etc/polkit-1/rules.d/49-spr-tool-poweroff.rules && \
    sudo chown root:root /etc/polkit-1/rules.d/49-spr-tool-poweroff.rules && \
    sudo chmod 644 /etc/polkit-1/rules.d/49-spr-tool-poweroff.rules && \
    (sudo systemctl enable --now polkit || sudo systemctl restart polkit)"
# Fallback (only if the 10-07 hardware checkpoint shows polkit not authorizing):
#   echo 'peter ALL=(root) NOPASSWD: /usr/bin/systemctl poweroff' | \
#     sudo tee /etc/sudoers.d/spr-tool-poweroff && sudo visudo -cf /etc/sudoers.d/spr-tool-poweroff

echo "==> [7/7] Installing systemd unit and restarting the service ..."
scp "$SCRIPT_DIR/spr-tool-pi.service" "$PI_HOST:/tmp/spr-tool-pi.service"
ssh "$PI_HOST" "sudo mv /tmp/spr-tool-pi.service /etc/systemd/system/spr-tool-pi.service && \
    sudo systemctl daemon-reload && \
    sudo systemctl enable $SERVICE_NAME && \
    sudo systemctl restart $SERVICE_NAME"

echo "==> Deploy complete. Service status:"
ssh "$PI_HOST" "sudo systemctl status $SERVICE_NAME --no-pager -l" || true
