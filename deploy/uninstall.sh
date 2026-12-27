#!/usr/bin/env bash
set -euo pipefail

SERVICE_NAME=securelab
INSTALL_DIR=/opt/securelab
SERVICE_USER=securelab

echo "→ Uninstalling SecureLab OS"

sudo systemctl stop "$SERVICE_NAME.service" 2>/dev/null || true
sudo systemctl disable "$SERVICE_NAME.service" 2>/dev/null || true
sudo rm -f /etc/systemd/system/securelab.service
sudo systemctl daemon-reload

[ -d "$INSTALL_DIR" ] && sudo rm -rf "$INSTALL_DIR"

if id "$SERVICE_USER" &>/dev/null; then
    sudo userdel "$SERVICE_USER" 2>/dev/null || true
fi

echo "✅ Uninstall complete"
