#!/usr/bin/env bash
# Installs the Cookiecrumbs free-carton bot as a systemd service on Debian/Ubuntu.
# Run from inside the cloned repo:   sudo bash deploy/install.sh
# Secrets are typed here on the server; nothing is stored in git.
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "Run with sudo"; exit 1; }

SRC="$(cd "$(dirname "$0")/.." && pwd)"
APP=/opt/ccb-bot
CONF=/etc/ccb-bot
USER_NAME=ccbbot

echo "== Installing system packages"
apt-get update -qq
apt-get install -y -qq python3 python3-venv poppler-utils >/dev/null

echo "== Copying bot to $APP"
id "$USER_NAME" >/dev/null 2>&1 || useradd --system --home "$APP" --shell /usr/sbin/nologin "$USER_NAME"
mkdir -p "$APP" "$CONF"
cp "$SRC"/*.py "$SRC"/requirements.txt "$APP"/
python3 -m venv "$APP/venv"
"$APP/venv/bin/pip" install -q -r "$APP/requirements.txt"

echo "== Settings (typed text for the token is hidden)"
read -rsp "Telegram bot token (from BotFather): " TOKEN; echo
read -rp  "Allowed Telegram user IDs (comma separated): " IDS
read -rp  "Google Sheet ID: " SHEET
read -rp  "Path to the Google service-account .json key file on this server: " KEY
[ -f "$KEY" ] || { echo "Key file not found: $KEY"; exit 1; }
install -m 600 -o "$USER_NAME" -g "$USER_NAME" "$KEY" "$CONF/key.json"
umask 077
cat > "$CONF/ccb-bot.env" <<ENV
TELEGRAM_BOT_TOKEN=$TOKEN
ALLOWED_USER_IDS=$IDS
SHEET_ID=$SHEET
GOOGLE_SERVICE_ACCOUNT_JSON=$CONF/key.json
ENV
chown root:"$USER_NAME" "$CONF/ccb-bot.env"; chmod 640 "$CONF/ccb-bot.env"
chown -R "$USER_NAME":"$USER_NAME" "$APP"

cat > /etc/systemd/system/ccb-bot.service <<UNIT
[Unit]
Description=Cookiecrumbs free-carton Telegram bot
After=network-online.target
Wants=network-online.target

[Service]
User=$USER_NAME
WorkingDirectory=$APP
EnvironmentFile=$CONF/ccb-bot.env
ExecStart=$APP/venv/bin/python bot.py
Restart=always
RestartSec=5
NoNewPrivileges=true

[Install]
WantedBy=multi-user.target
UNIT

systemctl daemon-reload
systemctl enable --now ccb-bot
sleep 3
systemctl --no-pager --lines=15 status ccb-bot || true
echo
echo "Done. Watch the log with:  journalctl -u ccb-bot -f"
echo "Delete your downloaded key file copy now:  shred -u $KEY  (the bot keeps its own copy in $CONF)"
