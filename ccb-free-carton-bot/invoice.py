"""Read a Cookiecrumbs packing-slip / invoice PDF and count the dough cartons."""
import re
import subprocess
from dataclasses import dataclass, field
from datetime import datetime

# Tiers copied from the DO - DOUGH sheet formulas (Nov 2026):
#   Normal  = OG, Walnut, Milk&White, Triple Choc, Campfire, Red Velvet, Matcha, Tiramisu
#   Premium = White Choc Macadamia, Hazelnut, Seasonal specials (Molten Lava, Mint Choc Chip)
#   Pistachio Kunafa on its own
TIERS = {
    "C001": "normal", "C002": "normal", "C003": "normal", "C004": "normal",
    "C005": "normal", "C006": "normal", "C007": "normal", "C008": "normal",
    "C009": "premium", "C010": "premium", "C013": "premium", "C014": "premium",
    "C012": "pistachio",
}
CODE_START = re.compile(r"^(C0\d{2}),")
QTY_END = re.compile(r"\s(\d+(?:\.\d+)?)$")


@dataclass
class Invoice:
    number: str
    date: datetime
    reference: str          # raw text e.g. "PS ORDER 12PM"
    lines: dict = field(default_factory=dict)   # code -> cartons

    @property
    def month(self) -> str:
        return self.date.strftime("%Y-%m")

    def tier_cartons(self) -> dict:
        t = {"normal": 0.0, "premium": 0.0, "pistachio": 0.0}
        for code, qty in self.lines.items():
            if code in TIERS:
                t[TIERS[code]] += qty
        return t

    @property
    def total(self) -> float:
        return sum(self.tier_cartons().values())


def pdf_text(path: str) -> str:
    return subprocess.run(
        ["pdftotext", path, "-"], capture_output=True, text=True, check=True
    ).stdout


def parse(text: str) -> Invoice:
    number = re.search(r"\b(CCB\d{8}-\d{3})\b", text)
    date = re.search(r"Invoice Date\s+(\d{1,2} [A-Za-z]{3} \d{4})", text)
    ref = re.search(r"Reference\s+(.+?)\s+SALES TAX", text, re.S)
    if not (number and date and ref):
        raise ValueError("Couldn't find invoice number / date / reference - is this a Cookiecrumbs invoice?")
    lines, buf = {}, ""
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if not buf and not CODE_START.match(line):
            continue
        buf = f"{buf} {line}".strip()
        q = QTY_END.search(buf)
        if q:
            code = CODE_START.match(buf).group(1)
            lines[code] = lines.get(code, 0.0) + float(q.group(1))
            buf = ""
    return Invoice(
        number=number.group(1),
        date=datetime.strptime(date.group(1), "%d %b %Y"),
        reference=" ".join(ref.group(1).split()),
        lines=lines,
    )


def parse_pdf(path: str) -> Invoice:
    return parse(pdf_text(path))
