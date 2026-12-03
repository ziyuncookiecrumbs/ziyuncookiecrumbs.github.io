"""Free-carton maths, copied from the DO - DOUGH sheet.

Per outlet, per month (the sheet resets every month):
  Normal / Premium / Pistachio = ROUNDDOWN(total pieces / 100)  -> whole cartons
  SUM  = Normal + Premium + Pistachio
  Free = INT(SUM / 11)          ("B10 F1": every 11 delivered = 10 paid + 1 free)
  Normal billed = Normal - Free (the free carton comes off the Normal tier)
"""
import math
from dataclasses import dataclass

GROUP = 11


@dataclass
class Standing:
    normal: int
    premium: int
    pistachio: int
    total: int
    free: int
    normal_billed: int
    to_next_free: int   # more cartons until the next free one
    half_carry: float   # un-rounded cartons not yet counted (e.g. 0.5s)


def standing(normal: float, premium: float, pistachio: float) -> Standing:
    n, p, k = (math.floor(round(x, 6)) for x in (normal, premium, pistachio))
    total = n + p + k
    free = total // GROUP
    return Standing(
        normal=n, premium=p, pistachio=k, total=total, free=free,
        normal_billed=max(n - free, 0),
        to_next_free=GROUP - (total - free * GROUP),
        half_carry=round((normal - n) + (premium - p) + (pistachio - k), 2),
    )
