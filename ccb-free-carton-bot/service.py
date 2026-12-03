"""Bot logic with no Telegram in it, so it can be tested."""
from datetime import datetime
import outlets
import store as st
import tally
from invoice import Invoice


def row_from(inv: Invoice, outlet: str) -> dict:
    t = inv.tier_cartons()
    return {"date": inv.date.strftime("%Y-%m-%d"), "month": inv.month, "invoice": inv.number,
            "outlet": outlet, "normal": t["normal"], "premium": t["premium"], "pistachio": t["pistachio"],
            "detail": ", ".join(f"{k}:{v:g}" for k, v in sorted(inv.lines.items()) if v),
            "recorded_at": datetime.now().strftime("%Y-%m-%d %H:%M")}


def fmt_standing(outlet, month, s: tally.Standing) -> str:
    out = (f"{outlet} · {month}\n"
           f"  Cartons counted: {s.total}  (Normal {s.normal} · Premium {s.premium} · Pistachio {s.pistachio})\n"
           f"  🎁 FREE earned: {s.free}   |   Normal to bill: {s.normal_billed}\n"
           f"  {s.to_next_free} more ctn to the next free")
    if s.half_carry:
        out += f"\n  (+{s.half_carry:g} ctn of half-cartons not yet rounded up)"
    return out


def record(store, inv: Invoice, outlet: str) -> str:
    """Save one invoice, return the reply text."""
    before = st.standing_for(store.all(), inv.month, outlet)
    store.add(row_from(inv, outlet))
    after = st.standing_for(store.all(), inv.month, outlet)
    new_free = after.free - before.free
    head = f"✅ {inv.number} → {outlet}\n  This invoice: {inv.total:g} ctn"
    if new_free:
        head += f"  🎉 +{new_free} free ctn unlocked!"
    return head + "\n\n" + fmt_standing(outlet, inv.month, after)


def month_report(store, month: str, outlet: str | None = None) -> str:
    rows = [r for r in store.all() if r["month"] == month and (outlet is None or r["outlet"] == outlet)]
    if not rows:
        return f"No invoices recorded for {month}" + (f" ({outlet})" if outlet else "") + "."
    agg = st.aggregate(rows)
    parts, tot_free = [], 0
    for (m, o), a in sorted(agg.items()):
        s = tally.standing(*a)
        tot_free += s.free
        n = sum(1 for r in rows if r["outlet"] == o)
        parts.append(f"{o}: {s.total} ctn → 🎁 {s.free} free  ({n} invoices, {s.to_next_free} to next)")
    return f"📅 {month}\n" + "\n".join(parts) + f"\n\nTotal free cartons: {tot_free}"


def today_report(store, today: str) -> str:
    """End-of-day check: today's invoices, plus where each outlet stands this month."""
    rows = store.all()
    mine = [r for r in rows if r["date"] == today]
    if not mine:
        return f"Nothing recorded for {today} yet."
    month = today[:7]
    lines = [f"🧾 {today}: {len(mine)} invoices"]
    for o in sorted({r["outlet"] for r in mine}):
        day = sum(r["normal"] + r["premium"] + r["pistachio"] for r in mine if r["outlet"] == o)
        s = st.standing_for(rows, month, o)
        lines.append(f"• {o}: +{day:g} ctn today → month {s.total} ctn, 🎁 {s.free} free, {s.to_next_free} to next")
    return "\n".join(lines)


def parse_month_arg(arg: str, now: datetime) -> str | None:
    arg = arg.strip()
    if not arg:
        return now.strftime("%Y-%m")
    for f in ("%Y-%m", "%b %Y", "%B %Y", "%m/%Y"):
        try:
            return datetime.strptime(arg, f).strftime("%Y-%m")
        except ValueError:
            pass
    for f in ("%b", "%B"):
        try:
            return now.replace(month=datetime.strptime(arg, f).month).strftime("%Y-%m")
        except ValueError:
            pass
    return None
