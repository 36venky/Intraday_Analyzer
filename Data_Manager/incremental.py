"""
Data_Manager/incremental.py
============================
FIX #3 — Incremental O(1) indicator updates.

Instead of recomputing EMA / VWAP over the full series every tick,
these classes maintain running state and apply the single-step formula.

Usage
-----
    from Data_Manager.incremental import IncrementalEMA, IncrementalVWAP

    ema = IncrementalEMA(span=5)
    for close in closes:
        current = ema.update(close)

    vwap_calc = IncrementalVWAP()
    vwap_calc.reset()          # call at session start
    for h, l, c, v in candles:
        current_vwap = vwap_calc.update(h, l, c, v)
"""


class IncrementalEMA:
    """
    Exponential Moving Average with O(1) per-tick update.

    alpha = 2 / (span + 1)   (standard pandas ewm formula)
    """

    def __init__(self, span: int):
        if span < 1:
            raise ValueError(f"span must be >= 1, got {span}")
        self.span   = span
        self.alpha  = 2.0 / (span + 1)
        self._value: float | None = None

    def update(self, close: float) -> float:
        """Feed one new close price; returns updated EMA."""
        if self._value is None:
            self._value = close          # seed with first close
        else:
            self._value = self.alpha * close + (1 - self.alpha) * self._value
        return self._value

    def reset(self) -> None:
        self._value = None

    @property
    def value(self) -> float | None:
        return self._value


class IncrementalVWAP:
    """
    Intraday VWAP with O(1) per-candle update.
    Reset at the start of each trading session.

    VWAP = Σ(TP × Volume) / Σ(Volume)
    Typical Price (TP) = (High + Low + Close) / 3
    """

    def __init__(self):
        self._cum_tp_vol: float = 0.0
        self._cum_vol:    float = 0.0

    def reset(self) -> None:
        """Call once at session open (09:15 IST)."""
        self._cum_tp_vol = 0.0
        self._cum_vol    = 0.0

    def update(self, high: float, low: float, close: float,
               volume: float) -> float | None:
        """Feed one candle; returns VWAP or None if no volume yet."""
        tp = (high + low + close) / 3.0
        self._cum_tp_vol += tp * volume
        self._cum_vol    += volume
        if self._cum_vol == 0:
            return None
        return self._cum_tp_vol / self._cum_vol

    @property
    def value(self) -> float | None:
        if self._cum_vol == 0:
            return None
        return self._cum_tp_vol / self._cum_vol
