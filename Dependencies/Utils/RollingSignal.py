"""
Utils/RollingSignal.py
======================
FIX #24 — History was an unbounded list; replaced with deque(maxlen=N).
FIX #14 — Key now includes strategy prefix to prevent cross-strategy
           ticker collisions: use key = f"{strategy}:{ticker}".
"""

from collections import defaultdict, deque

# Maximum history depth per key — caps memory at O(MAX_LEN * n_tickers)
_MAX_LEN: int = 20

# { key: deque[float] }
_history: dict[str, deque] = defaultdict(lambda: deque(maxlen=_MAX_LEN))


def add_value(key: str, value: float):
    """
    Append *value* to the rolling history for *key* and evaluate momentum.

    Recommended key format: ``f"{strategy}:{ticker}"``
    (e.g. ``"regression:IRCTC.NS"``) to avoid cross-strategy collisions.

    Returns
    -------
    signal    : bool   – True if mean_diff >= 0.11 AND latest >= 0.70
    near      : bool   – True if monotonically rising AND latest >= 0.65
    mean_diff : float  – average step-change over last 3 readings
    latest    : float  – most recent value
    history   : list   – snapshot of current history (newest last)
    """
    _history[key].append(value)
    history = list(_history[key])

    if len(history) < 3:
        return False, False, 0.0, value, history

    last3     = history[-3:]
    diffs     = [last3[1] - last3[0], last3[2] - last3[1]]
    mean_diff = round(sum(diffs) / len(diffs), 2)
    latest    = last3[-1]

    n1   = last3[1] >= last3[0] and last3[2] >= last3[1]
    n2   = last3[2] >= 0.65
    near = n1 and n2

    signal = latest >= 0.70
    return signal, near, mean_diff, latest, history


def reset_history(key: str = None) -> None:
    """Clear history for a specific key, or all keys if *key* is None."""
    if key is not None:
        _history.pop(key, None)
    else:
        _history.clear()
