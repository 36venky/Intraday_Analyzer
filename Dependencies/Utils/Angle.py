"""
Utils/Angle.py
==============
FIX #10 — Replaced 32-branch if/elif chain with numpy.interp lookup table.
Also fixed typo: function was named `gat_angle`, now `get_angle`.
`gat_angle` kept as a deprecated alias so existing callers don't break.
"""

import numpy as np

# Piecewise linear breakpoints  (price → angle degree)
_PRICES = [
    0, 5, 10, 20, 30, 40, 50, 75, 100, 125, 150,
    175, 200, 225, 250, 300, 350, 400, 450, 500,
    550, 600, 650, 700, 750, 800, 850, 900, 950, 1000,
]

_ANGLES = [
    0, 5, 7.5, 10, 15, 17.5, 20, 22.5, 25, 27.5, 30,
    32.5, 35, 37.5, 40, 50, 52.5, 55, 57.5, 60,
    62.5, 65, 67.5, 70, 72.5, 75, 77.5, 80, 82.5, 85,
]

_PRICES_ARR = np.array(_PRICES, dtype=float)
_ANGLES_ARR = np.array(_ANGLES, dtype=float)


def get_angle(price: float) -> float:
    """Return interpolated slope-angle for a given price level."""
    if price >= 1000:
        return 90.0
    return float(np.interp(price, _PRICES_ARR, _ANGLES_ARR))


# Backward-compatible alias (old name had a typo)
def gat_angle(price: float) -> float:  # noqa: N802
    """Deprecated alias for get_angle — use get_angle() instead."""
    return get_angle(price)
