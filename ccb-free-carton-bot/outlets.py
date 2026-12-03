"""Map the invoice 'Reference' text (e.g. 'PS ORDER 12PM') to the outlet names used in the sheet."""
import re

OUTLETS = [
    "BANGSAR", "PETALING STREET", "SS15", "JOHOR BAHRU", "PAVILION",
    "SUNWAY PYRAMID", "118 MALL", "SUNWAY CARNIVAL", "IOI EVENT", "KUANTAN SHOP LOT",
]

# keyword found at the start of the reference -> outlet. Add more as you meet them
# (the bot also asks you once for any new one and remembers the answer).
ALIASES = {
    "PS": "PETALING STREET", "PETALING STREET": "PETALING STREET",
    "118": "118 MALL", "118 MALL": "118 MALL",
    "PAVILION": "PAVILION", "PAV": "PAVILION",
    "BANGSAR": "BANGSAR", "BGS": "BANGSAR",
    "SS15": "SS15", "SS 15": "SS15",
    "JB": "JOHOR BAHRU", "JOHOR BAHRU": "JOHOR BAHRU",
    "SUNWAY PYRAMID": "SUNWAY PYRAMID", "PYRAMID": "SUNWAY PYRAMID",
    "SUNWAY CARNIVAL": "SUNWAY CARNIVAL", "CARNIVAL": "SUNWAY CARNIVAL",
    "IOI": "IOI EVENT", "IOI EVENT": "IOI EVENT",
    "KUANTAN": "KUANTAN SHOP LOT",
}


def key_of(reference: str) -> str:
    """'PS ORDER 12PM' -> 'PS'; 'PAVILION ORDER 9:30AM' -> 'PAVILION'."""
    return re.split(r"\s+ORDER\b", reference.upper().strip(), maxsplit=1)[0].strip()


def resolve(reference: str, extra: dict | None = None) -> str | None:
    k = key_of(reference)
    return (extra or {}).get(k) or ALIASES.get(k)
