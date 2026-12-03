"""Where the records live.

SheetStore  - two tabs in a Google Sheet you own:
                FC_Log      one row per invoice (what the bot recorded)
                FC_Summary  month x outlet, with live formulas that follow your DO sheet rules
MemoryStore - same interface, in RAM, used by the tests.
"""
from __future__ import annotations
import tally

LOG_HEAD = ["Date", "Month", "Invoice No", "Outlet", "Normal ctn", "Premium ctn",
            "Pistachio ctn", "Total ctn", "Detail (code:ctn)", "Recorded at"]
SUM_HEAD = ["Month", "Outlet", "Normal", "Premium", "Pistachio", "SUM",
            "FREE ctn", "Normal to bill", "More ctn to next free", "Half-ctn carry"]


class MemoryStore:
    def __init__(self):
        self.rows: list[dict] = []
        self.aliases: dict[str, str] = {}

    def has(self, invoice_no): return any(r["invoice"] == invoice_no for r in self.rows)
    def add(self, row): self.rows.append(row)
    def remove(self, invoice_no):
        n = len(self.rows)
        self.rows = [r for r in self.rows if r["invoice"] != invoice_no]
        return n != len(self.rows)
    def all(self): return list(self.rows)
    def get_aliases(self): return dict(self.aliases)
    def set_alias(self, key, outlet): self.aliases[key] = outlet


def aggregate(rows):
    """{(month, outlet): [normal, premium, pistachio]} from log rows."""
    agg: dict = {}
    for r in rows:
        a = agg.setdefault((r["month"], r["outlet"]), [0.0, 0.0, 0.0])
        a[0] += r["normal"]; a[1] += r["premium"]; a[2] += r["pistachio"]
    return agg


def standing_for(rows, month, outlet):
    a = aggregate(rows).get((month, outlet), [0.0, 0.0, 0.0])
    return tally.standing(*a)


class SheetStore:
    def __init__(self, sheet_id: str, service_account_json: str):
        import gspread
        # accepts either a path to the key file, or the key's JSON text pasted into an env var
        if service_account_json.strip().startswith("{"):
            import json
            gc = gspread.service_account_from_dict(json.loads(service_account_json))
        else:
            gc = gspread.service_account(filename=service_account_json)
        self.sh = gc.open_by_key(sheet_id)
        self.log = self._tab("FC_Log", LOG_HEAD)
        self.summary = self._tab("FC_Summary", SUM_HEAD)
        self.alias_ws = self._tab("FC_Aliases", ["Invoice reference keyword", "Outlet"])

    def _tab(self, name, head):
        try:
            ws = self.sh.worksheet(name)
        except Exception:
            ws = self.sh.add_worksheet(title=name, rows=1000, cols=len(head) + 2)
            ws.update(range_name="A1", values=[head])
            ws.freeze(rows=1)
        return ws

    def all(self):
        out = []
        for r in self.log.get_all_records(numericise_ignore=["all"]):
            if not r["Invoice No"]:
                continue
            out.append({"date": r["Date"], "month": r["Month"], "invoice": r["Invoice No"],
                        "outlet": r["Outlet"], "normal": float(r["Normal ctn"] or 0),
                        "premium": float(r["Premium ctn"] or 0), "pistachio": float(r["Pistachio ctn"] or 0),
                        "detail": r["Detail (code:ctn)"]})
        return out

    def has(self, invoice_no): return any(r["invoice"] == invoice_no for r in self.all())

    def add(self, row):
        total = row["normal"] + row["premium"] + row["pistachio"]
        self.log.append_row([row["date"], row["month"], row["invoice"], row["outlet"], row["normal"],
                             row["premium"], row["pistachio"], total, row.get("detail", ""),
                             row.get("recorded_at", "")], value_input_option="USER_ENTERED")
        self._rebuild_summary()

    def remove(self, invoice_no):
        cell = self.log.find(invoice_no, in_column=3)
        if not cell:
            return False
        self.log.delete_rows(cell.row)
        self._rebuild_summary()
        return True

    def get_aliases(self):
        return {k: v for k, v in self.alias_ws.get_all_values()[1:] if k}

    def set_alias(self, key, outlet): self.alias_ws.append_row([key, outlet])

    def _rebuild_summary(self):
        keys = sorted(aggregate(self.all()), key=lambda k: (k[0], k[1]))
        rows = []
        for i, (month, outlet) in enumerate(keys, start=2):
            def tier(col):  # live formula over the log tab
                return (f'=ROUNDDOWN(SUMIFS(FC_Log!${col}:${col},FC_Log!$B:$B,$A{i},FC_Log!$D:$D,$B{i}),0)')
            rows.append([month, outlet, tier("E"), tier("F"), tier("G"),
                         f"=SUM(C{i}:E{i})", f"=INT(F{i}/{tally.GROUP})", f"=MAX(C{i}-G{i},0)",
                         f"={tally.GROUP}-(F{i}-G{i}*{tally.GROUP})",
                         f'=ROUND(SUMIFS(FC_Log!$H:$H,FC_Log!$B:$B,$A{i},FC_Log!$D:$D,$B{i})-F{i},2)'])
        self.summary.batch_clear(["A2:J2000"])
        if rows:
            self.summary.update(range_name="A2", values=rows, value_input_option="USER_ENTERED")
