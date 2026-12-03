import sys, os, glob
from datetime import datetime
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import invoice, outlets, service, tally
from store import MemoryStore

PDFS = os.environ.get("INVOICE_DIR", "")


def test_tally_matches_sheet():
    # Nov 2026 PS block in the sheet: Normal 397, Premium 126, Pistachio 63 -> SUM 586, free 53, normal billed 344
    s = tally.standing(397, 126, 63)
    assert (s.total, s.free, s.normal_billed) == (586, 53, 344)


def test_half_cartons_round_down_per_tier():
    s = tally.standing(6.5, 1.5, 0.5)  # 6+1+0 = 7 whole, 0.5+0.5+0.5 carried
    assert s.total == 7 and s.half_carry == 1.5


def test_free_after_11():
    assert tally.standing(10, 0, 0).free == 0
    assert tally.standing(11, 0, 0).free == 1 and tally.standing(11, 0, 0).to_next_free == 11


def test_aliases():
    assert outlets.resolve("PS ORDER 12PM") == "PETALING STREET"
    assert outlets.resolve("118 ORDER 11AM") == "118 MALL"
    assert outlets.resolve("PAVILION ORDER 9:30AM") == "PAVILION"
    assert outlets.resolve("MYSTERY ORDER 1PM") is None
    assert outlets.resolve("MYSTERY ORDER 1PM", {"MYSTERY": "SS15"}) == "SS15"


def test_month_arg():
    now = datetime(2026, 12, 3)
    assert service.parse_month_arg("", now) == "2026-12"
    assert service.parse_month_arg("Nov", now) == "2026-11"
    assert service.parse_month_arg("2026-10", now) == "2026-10"


def test_real_invoices():
    if not PDFS:
        return
    store = MemoryStore()
    for f in sorted(glob.glob(os.path.join(PDFS, "*.pdf"))):
        inv = invoice.parse_pdf(f)
        service.record(store, inv, outlets.resolve(inv.reference))
    nov = service.month_report(store, "2026-11")
    assert "PETALING STREET: 19 ctn" in nov  # 8.5 + 10.5 cartons -> 19 whole
    dec = service.month_report(store, "2026-12")
    assert "PAVILION: 28 ctn → 🎁 2 free" in dec
    assert "118 MALL: 10 ctn → 🎁 0 free" in dec
