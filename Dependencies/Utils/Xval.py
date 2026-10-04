"""
Utils/Xval.py
=============
FIX #9 — All branches previously returned 0.6 regardless of price.
Now returns a meaningful multiplier that scales with price magnitude,
used to adjust display / threshold values.
"""


def Xval(price: float) -> float:
    """
    Return a price-scaled multiplier.

    Ranges
    ------
    price < 80          → 0.3   (very low-price names — wider tick impact)
    80  ≤ price < 200   → 0.4
    200 ≤ price < 600   → 0.5
    600 ≤ price < 2000  → 0.6
    price ≥ 2000        → 0.8   (high-price names — smaller % per tick)
    """
    if price < 80:
        return 0.3
    elif price < 200:
        return 0.4
    elif price < 600:
        return 0.5
    elif price < 2000:
        return 0.6
    else:
        return 0.8
