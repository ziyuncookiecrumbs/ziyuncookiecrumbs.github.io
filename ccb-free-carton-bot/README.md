# Cookiecrumbs free-carton bot

Send an invoice PDF to the Telegram bot → it reads the invoice number, date, outlet and
dough cartons, records it in your Google Sheet and tells you how many free cartons that outlet has earned.
Invoices are **not** saved anywhere; only the carton counts are.

## The rule (copied from `DO - DOUGH (NOVEMBER 2026)`)
Per outlet, per month (resets every month):
- Normal / Premium / Pistachio cartons = whole cartons (half-cartons add up, then round down per tier)
- SUM = Normal + Premium + Pistachio
- **Free = INT(SUM / 11)** ("B10 F1": every 11 delivered = 10 paid + 1 free)
- Normal to bill = Normal − Free (the free carton comes off the Normal tier)

Tiers: Normal = C001–C008 · Premium = C009, C010, C013, C014 · Pistachio = C012.
Only C0xx cookie cartons count. Cookie bites, Andes, packaging etc. are ignored.
Edit `invoice.py` (`TIERS`) / `tally.py` (`GROUP`) if the rule changes.

## Commands
`/today` · `/month [Nov | 2026-11] [outlet]` · `/undo CCB20261201-005` · `/outlets` · `/help`
New invoice reference the bot doesn't know → it asks once with buttons and remembers.

## Setup
1. Telegram: talk to @BotFather → `/newbot` → copy the token.
2. Google: create a service account (Google Cloud → IAM → Service Accounts, enable the Sheets API),
   download its JSON key, and **share your Google Sheet with the service account's e-mail as Editor**.
   The bot adds three tabs (`FC_Log`, `FC_Summary`, `FC_Aliases`) and never touches your DO tabs.
3. Run anywhere that stays on (small VPS, Railway, Render, Fly…):
```bash
sudo apt-get install -y poppler-utils   # pdftotext
pip install -r requirements.txt
export TELEGRAM_BOT_TOKEN=...            # from BotFather
export ALLOWED_USER_IDS=123456789        # your Telegram id (message the bot once to see it)
export SHEET_ID=YOUR_SHEET_ID
export GOOGLE_SERVICE_ACCOUNT_JSON=/path/key.json
python bot.py
```
Tests: `INVOICE_DIR=/folder/with/sample/pdfs python -m pytest tests`

## Deploy with Docker (Railway / Render / Fly / any VPS)
Bot: @Parker_Logistics_CCbot
```bash
docker build -t ccb-bot .
docker run -d --restart always \
  -e TELEGRAM_BOT_TOKEN=... -e ALLOWED_USER_IDS=... -e SHEET_ID=... \
  -e GOOGLE_SERVICE_ACCOUNT_JSON=/secrets/key.json \
  -v /path/to/key.json:/secrets/key.json:ro ccb-bot
```
On Railway/Render, set the same four values as environment variables / a secret file in the dashboard.
Never commit the token or the Google key (`*.json` is git-ignored).

`GOOGLE_SERVICE_ACCOUNT_JSON` can be either a file path or the **whole key JSON pasted as the value** (easiest on Railway/Render).

## Deploy on your own VPS (Debian/Ubuntu, systemd)
```bash
git clone -b claude/charming-curie-glfkxy https://github.com/ziyuncookiecrumbs/ziyuncookiecrumbs.github.io.git
cd ziyuncookiecrumbs.github.io/ccb-free-carton-bot
sudo bash deploy/install.sh        # asks for token, user IDs, sheet ID, key-file path
```
Logs: `journalctl -u ccb-bot -f` · Restart: `sudo systemctl restart ccb-bot`
Update later: `git pull && sudo bash deploy/install.sh`
