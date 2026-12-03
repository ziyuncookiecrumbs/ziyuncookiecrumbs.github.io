"""Cookiecrumbs free-carton bot (Telegram).

Send an invoice PDF -> the bot reads it, adds the cookie cartons to the right outlet's
month, and tells you how many free cartons that outlet has earned.

Commands: /today  /month [2026-12 | Dec | Dec 2026] [outlet]  /undo INVOICE_NO  /outlets  /help
"""
import logging
import os
import re
import tempfile
from datetime import datetime

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (Application, CallbackQueryHandler, CommandHandler,
                          ContextTypes, MessageHandler, filters)

import invoice as inv_mod
import outlets
import service
from store import MemoryStore, SheetStore

log = logging.getLogger("ccb")
ALLOWED = {int(x) for x in re.split(r"[,;\s]+", os.environ.get("ALLOWED_USER_IDS", "")) if x}


def make_store():
    if os.environ.get("SHEET_ID"):
        return SheetStore(os.environ["SHEET_ID"], os.environ["GOOGLE_SERVICE_ACCOUNT_JSON"])
    log.warning("SHEET_ID not set - using in-memory store (data is lost on restart)")
    return MemoryStore()


STORE = make_store()


def allowed(update: Update) -> bool:
    u = update.effective_user
    return bool(u) and (not ALLOWED or u.id in ALLOWED)


async def guard(update: Update) -> bool:
    if allowed(update):
        return True
    await update.effective_message.reply_text(f"Sorry, this is a private bot. (your id: {update.effective_user.id})")
    return False


async def on_document(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not await guard(update):
        return
    doc = update.message.document
    if not (doc.file_name or "").lower().endswith(".pdf"):
        await update.message.reply_text("Please send the invoice as a PDF.")
        return
    f = await doc.get_file()
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "inv.pdf")
        await f.download_to_drive(path)
        try:
            inv = inv_mod.parse_pdf(path)
        except Exception as e:
            await update.message.reply_text(f"❌ Couldn't read {doc.file_name}: {e}")
            return
    if STORE.has(inv.number):
        await update.message.reply_text(f"⚠️ {inv.number} is already recorded - skipped.")
        return
    if inv.total == 0:
        await update.message.reply_text(f"{inv.number}: no cookie cartons on this invoice, nothing to record.")
        return
    outlet = outlets.resolve(inv.reference, STORE.get_aliases())
    if outlet is None:
        ctx.bot_data.setdefault("pending", {})[inv.number] = inv
        rows = [[InlineKeyboardButton(o, callback_data=f"o|{inv.number}|{i}")] for i, o in enumerate(outlets.OUTLETS)]
        await update.message.reply_text(
            f"I don't know which outlet \"{inv.reference}\" is ({inv.number}). Which one?",
            reply_markup=InlineKeyboardMarkup(rows))
        return
    await save(update.message, inv, outlet)


async def save(message, inv, outlet):
    text = service.record(STORE, inv, outlet)
    undo = InlineKeyboardMarkup([[InlineKeyboardButton("↩️ Undo", callback_data=f"u|{inv.number}")]])
    await message.reply_text(text, reply_markup=undo)


async def on_button(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    if not allowed(update):
        await q.answer("Private bot", show_alert=True)
        return
    await q.answer()
    kind, number, *rest = q.data.split("|")
    if kind == "o":  # outlet picked for an unknown reference
        inv = ctx.bot_data.get("pending", {}).pop(number, None)
        if not inv or STORE.has(number):
            await q.edit_message_text("Already handled.")
            return
        outlet = outlets.OUTLETS[int(rest[0])]
        STORE.set_alias(outlets.key_of(inv.reference), outlet)
        await q.edit_message_text(f"Got it - \"{outlets.key_of(inv.reference)}\" = {outlet} from now on.")
        await save(q.message, inv, outlet)
    elif kind == "u":
        ok = STORE.remove(number)
        await q.edit_message_text(f"↩️ {number} removed." if ok else f"{number} was already removed.")


async def cmd_today(update: Update, ctx):
    if await guard(update):
        await update.message.reply_text(service.today_report(STORE, datetime.now().strftime("%Y-%m-%d")))


async def cmd_month(update: Update, ctx):
    if not await guard(update):
        return
    args = list(ctx.args)
    # optional outlet at the end: /month dec pavilion
    outlet = None
    for n in (3, 2, 1):
        guess = outlets.ALIASES.get(" ".join(args[-n:]).upper()) if len(args) >= n else None
        if guess:
            outlet, args = guess, args[:-n]
            break
    month = service.parse_month_arg(" ".join(args), datetime.now())
    if not month:
        await update.message.reply_text("Try /month, /month 2026-11, /month Nov or /month Nov pavilion")
        return
    await update.message.reply_text(service.month_report(STORE, month, outlet))


async def cmd_undo(update: Update, ctx):
    if not await guard(update):
        return
    if not ctx.args:
        await update.message.reply_text("Usage: /undo CCB20261201-005")
        return
    ok = STORE.remove(ctx.args[0].upper())
    await update.message.reply_text("Removed." if ok else "Not found.")


async def cmd_outlets(update: Update, ctx):
    if await guard(update):
        await update.message.reply_text("Outlets:\n" + "\n".join(f"• {o}" for o in outlets.OUTLETS))


async def cmd_help(update: Update, ctx):
    if await guard(update):
        await update.message.reply_text(
            "Send me an invoice PDF and I'll record the cookie cartons.\n\n"
            "/today - today's invoices + free cartons so far\n"
            "/month [Nov | 2026-11] [outlet] - month report\n"
            "/undo INVOICE_NO - remove an invoice\n"
            "/outlets - outlet list\n\n"
            "Rule: per outlet, per month, every 11 cartons delivered = 10 paid + 1 free.")


def main():
    logging.basicConfig(level=logging.INFO)
    app = Application.builder().token(os.environ["TELEGRAM_BOT_TOKEN"]).build()
    app.add_handler(MessageHandler(filters.Document.ALL, on_document))
    app.add_handler(CallbackQueryHandler(on_button))
    for name, fn in [("today", cmd_today), ("month", cmd_month), ("undo", cmd_undo),
                     ("outlets", cmd_outlets), ("help", cmd_help), ("start", cmd_help)]:
        app.add_handler(CommandHandler(name, fn))
    app.run_polling()


if __name__ == "__main__":
    main()
