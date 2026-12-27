#!/usr/bin/env bash
set -euo pipefail

SERVICE_NAME=securelab
INSTALL_DIR=/opt/securelab
SERVICE_USER=securelab
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

echo "→ SecureLab OS installer"
echo "  project root : $PROJECT_ROOT"
echo "  install dir  : $INSTALL_DIR"

if ! id "$SERVICE_USER" &>/dev/null; then
    sudo useradd -r -s /usr/sbin/nologin -d "$INSTALL_DIR" "$SERVICE_USER"
    echo "✓ Created service user: $SERVICE_USER"
else
    echo "· Service user already exists"
fi

sudo mkdir -p "$INSTALL_DIR"
if command -v rsync >/dev/null 2>&1; then
    sudo rsync -a \
        --exclude='venv' --exclude='*.db' --exclude='*.db-*' \
        --exclude='__pycache__' --exclude='.pytest_cache' \
        "$PROJECT_ROOT"/ "$INSTALL_DIR"/
else
    sudo cp -a "$PROJECT_ROOT"/. "$INSTALL_DIR"/
    sudo rm -rf "$INSTALL_DIR/venv" "$INSTALL_DIR"/*.db "$INSTALL_DIR"/*.db-* 2>/dev/null || true
fi
echo "✓ Copied project files"

if [ ! -d "$INSTALL_DIR/venv" ]; then
    sudo python3 -m venv "$INSTALL_DIR/venv"
    echo "✓ Created venv"
fi
sudo "$INSTALL_DIR/venv/bin/pip" install --quiet --upgrade pip
sudo "$INSTALL_DIR/venv/bin/pip" install --quiet -r "$INSTALL_DIR/requirements.txt"
echo "✓ Installed Python dependencies"

sudo chown -R "$SERVICE_USER":"$SERVICE_USER" "$INSTALL_DIR"
echo "✓ Set ownership to $SERVICE_USER"

sudo cp "$SCRIPT_DIR/securelab.service" /etc/systemd/system/
sudo systemctl daemon-reload
echo "✓ Installed systemd unit"

sudo systemctl enable "$SERVICE_NAME.service"
sudo systemctl restart "$SERVICE_NAME.service"
sleep 2
sudo systemctl --no-pager status "$SERVICE_NAME.service" || true

echo ""
echo "✅ Installation complete"
echo "   Dashboard: http://localhost:8501  (bound to 127.0.0.1)"
echo "   LAN access: edit --server.address in /etc/systemd/system/securelab.service"
echo "   Logs     : sudo journalctl -u $SERVICE_NAME -f"
echo "   Stop     : sudo systemctl stop $SERVICE_NAME"
echo "   Uninstall: $SCRIPT_DIR/uninstall.sh"
