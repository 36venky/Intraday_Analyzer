import logging
import numpy as np
import pandas as pd

from Data_Manager import *

# =========================================================
# CONSTANTS
# =========================================================

_IST          = "Asia/Kolkata"
_ZONE_LOOKBACK = 7        # candles to search for the 50%-cross candle


# =========================================================
# INTERNAL HELPERS
# =========================================================

def _to_ist(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Normalise any DatetimeIndex to IST, handling both tz-naive and tz-aware inputs."""
    if index.tz is None:
        return index.tz_localize("UTC").tz_convert(_IST)
    return index.tz_convert(_IST)


def _now_ist() -> pd.Timestamp:
    return pd.Timestamp.now(tz=_IST)


def _ref_day_index(prev_df: pd.DataFrame, ticker: str) -> int | None:
    """
    Return the iloc index of the reference trading day inside *prev_df*.

    prev_df already contains ONLY completed trading days whose IST date is
    strictly before today (the ``daily_ist_dates < today`` filter upstream
    handles this).  Therefore:

      • iloc[-1] is always the most-recent completed trading day — whether
        that is yesterday, last Friday before a weekend, or the last trading
        day before a multi-day holiday.

    There is no need for an iloc[-2] path: the ``< today`` date filter
    already excludes any in-progress candle that yfinance may return for
    the current session.
    """
    if prev_df.empty:
        logging.warning(f"{ticker}: no completed daily candles for PDH/PDL.")
        return None
    return -1


# =========================================================
# PREVIOUS DAY LEVELS
# =========================================================

def previous_day_levels(ticker: str) -> tuple[float | None, float | None]:
    """
    Return (PDH, PDL) for the last completed trading day.

    'Last completed trading day' = the most-recent row in the 1d data
    whose IST date is strictly before today.  yfinance only returns rows
    for actual trading days, so weekends and holidays are naturally absent —
    iloc[-1] of the filtered frame is always the correct reference day
    regardless of whether today is a Monday, a post-holiday, or mid-session.

    The ``daily_ist_dates < today`` filter also excludes any in-progress
    daily candle that yfinance may emit for the current session, so there is
    no need to probe intraday data or apply different logic pre/post market.
    """
    from Data_Manager.data import MARKET_DATA

    raw = MARKET_DATA.get(ticker, {}).get("1d")
    if raw is None or raw.empty:
        logging.warning(f"{ticker}: daily data unavailable.")
        return None, None

    today = _now_ist().date()

    # Normalise 1d index to IST, then compare as ISO strings to avoid
    # silent numpy date-object equality issues.
    try:
        d1_ist = _to_ist(raw.index)
    except Exception:
        d1_ist = raw.index

    today_str      = today.isoformat()
    daily_ist_strs = d1_ist.strftime("%Y-%m-%d")
    prev_df        = raw[daily_ist_strs < today_str]

    iloc_idx = _ref_day_index(prev_df, ticker)
    if iloc_idx is None:
        return None, None

    ref       = prev_df.iloc[iloc_idx]
    prev_high = float(ref["High"])
    prev_low  = float(ref["Low"])

    logging.info(
        f"{ticker}: PDH/PDL ref={ref.name.date() if hasattr(ref.name, 'date') else ref.name} "
        f"| PDH={prev_high:.2f}  PDL={prev_low:.2f}"
    )
    return prev_high, prev_low


# =========================================================
# RAW SWING DETECTION  (vectorised)
# =========================================================

def swing_points(
    highs: np.ndarray,
    lows:  np.ndarray,
    window: int = 3,
) -> tuple[list[int], list[int]]:
    """
    Detect local swing high/low indices using a vectorised rolling-window approach.

    Returns (swing_lows_idx, swing_highs_idx).
    """
    n = len(highs)
    if n < 2 * window + 1:
        return [], []

    # rolling max of highs and rolling min of lows — O(n) with pandas
    h_series      = pd.Series(highs)
    l_series      = pd.Series(lows)
    roll_max_high = h_series.rolling(2 * window + 1, center=True).max()
    roll_min_low  = l_series.rolling(2 * window + 1, center=True).min()

    valid = np.arange(window, n - window)
    swing_highs = valid[highs[valid] == roll_max_high.values[valid]].tolist()
    swing_lows  = valid[lows[valid]  == roll_min_low.values[valid]].tolist()

    return swing_lows, swing_highs


# =========================================================
# HELPERS
# =========================================================

def _keep_extreme(result: list[dict], p: dict) -> None:
    """Replace last point in-place if same type and `p` is more extreme."""
    last = result[-1]
    if p["type"] != last["type"]:
        result.append(p)
        return
    if p["type"] == "high" and p["price"] > last["price"]:
        result[-1] = p
    elif p["type"] == "low" and p["price"] < last["price"]:
        result[-1] = p


def _tag_points(
    highs:      np.ndarray,
    lows:       np.ndarray,
    highs_idx:  list[int],
    lows_idx:   list[int],
) -> list[dict]:
    """Tag raw indices and return a single list sorted by bar index."""
    points = [{"index": i, "price": round(float(lows[i]),  2), "type": "low"}  for i in lows_idx]
    points += [{"index": i, "price": round(float(highs[i]), 2), "type": "high"} for i in highs_idx]
    points.sort(key=lambda p: p["index"])
    return points


# =========================================================
# SIGNIFICANT SWINGS  (0.5 % consecutive dedup)
# =========================================================

def get_significant_swings(
    df:           pd.DataFrame,
    window:       int   = 3,
    significance: float = 0.005,
) -> list[dict]:
    """
    Return swing points after merging consecutive same-type clusters:
      - price diff > significance  → keep both
      - price diff ≤ significance  → keep only the extreme
    """
    highs = df["High"].to_numpy()
    lows  = df["Low"].to_numpy()

    raw_lows_idx, raw_highs_idx = swing_points(highs, lows, window)
    points = _tag_points(highs, lows, raw_highs_idx, raw_lows_idx)

    if not points:
        return []

    result: list[dict] = [points[0]]

    for curr in points[1:]:
        last = result[-1]
        if curr["type"] != last["type"]:
            result.append(curr)
            continue
        # same type — check significance
        diff = abs(curr["price"] - last["price"]) / last["price"]
        if diff > significance:
            result.append(curr)
        else:
            _keep_extreme(result, curr)

    return result


# =========================================================
# CONFIRMED SWINGS  (1 % follow-through + extreme dedup + weights)
# =========================================================

def get_confirmed_swings(
    df:           pd.DataFrame,
    window:       int   = 3,
    significance: float = 0.005,
    confirm_pct:  float = 0.01,
) -> list[dict]:
    """
    Pipeline:
      1. get_significant_swings  — 0.5 % consecutive dedup
      2. O(n) forward scan: confirm each point by the *immediately following*
         opposing swing moving > confirm_pct
      3. Dedup remaining consecutive same-type → keep extreme
      4. Calculate weight = % diff to next opposite peak

    Returns list of { 'index', 'price', 'type', 'weight' }.
    """
    sig = get_significant_swings(df, window=window, significance=significance)
    if not sig:
        return []

    # ── Step 2: O(n) confirmation pass ──
    # For each point find its first opposing neighbour in one forward pass.
    confirmed: list[dict] = []
    n = len(sig)

    for i in range(n - 1):
        point = sig[i]
        # Walk forward to find the nearest point of the opposite type
        for j in range(i + 1, n):
            nxt = sig[j]
            if nxt["type"] == point["type"]:
                continue
            diff = abs(nxt["price"] - point["price"]) / point["price"]
            if point["type"] == "high" and nxt["price"] < point["price"] and diff > confirm_pct:
                confirmed.append(point)
            elif point["type"] == "low" and nxt["price"] > point["price"] and diff > confirm_pct:
                confirmed.append(point)
            break   # only first opposing neighbour counts

    # ── Step 3: dedup consecutive same-type ──
    result: list[dict] = []
    for p in confirmed:
        if not result:
            result.append(p)
        else:
            _keep_extreme(result, p)

    # ── Step 4: Calculate weights (% diff to next opposite peak) ──
    for i in range(len(result)):
        point = result[i]
        weight = 0.0
        
        # Find next opposite peak
        for j in range(i + 1, len(result)):
            nxt = result[j]
            if nxt["type"] != point["type"]:
                weight = abs(nxt["price"] - point["price"]) / point["price"] * 100
                break
        
        point["weight"] = round(weight, 2)

    return result


# =========================================================
# SWING ZONES  (rectangle from swing candle → breakout)
# =========================================================

def build_swing_zones(df: pd.DataFrame, swings: list[dict]) -> list[dict]:
    """
    For each confirmed swing build a rectangle zone.

    SWING HIGH zone:
      top    = swing candle High
      bottom = close of the first bearish candle (within ZONE_LOOKBACK bars)
               whose close is below the 50% midpoint; fallback = swing close
      right  = first bar (from swing+1) where close > top  (breakout above)

    SWING LOW zone:
      bottom = swing candle Low
      top    = close of the first bullish candle (within ZONE_LOOKBACK bars)
               whose close is above the 50% midpoint; fallback = swing close
      right  = first bar (from swing+1) where close < bottom (breakout below)

    Breakout is confirmed by a candle CLOSE, not just a wick.

    Returns list of dicts:
        { 'type', 'left', 'right', 'top', 'bottom', 'broken' }
    """
    if not swings:
        return []

    opens  = df["Open"].values
    closes = df["Close"].values
    highs  = df["High"].values
    lows   = df["Low"].values
    n      = len(df)

    zones: list[dict] = []

    for s in swings:
        idx      = s["index"]
        sw_high  = float(highs[idx])
        sw_low   = float(lows[idx])
        midpoint = (sw_high + sw_low) * 0.5
        right    = n - 1
        broken   = False

        if s["type"] == "high":
            top    = round(sw_high, 2)
            bottom = round(float(closes[idx]), 2)   # fallback

            end = min(idx + 1 + _ZONE_LOOKBACK, n)
            for j in range(idx + 1, end):
                if closes[j] < opens[j] and closes[j] < midpoint:
                    bottom = round(float(closes[j]), 2)
                    break

            # Vectorised breakout search
            future_closes = closes[idx + 1:]
            brk = np.argmax(future_closes > top)   # 0 if not found OR first hit
            if brk > 0 or (len(future_closes) > 0 and future_closes[0] > top):
                right  = idx + 1 + int(brk)
                broken = True

        else:   # low
            bottom = round(sw_low, 2)
            top    = round(float(closes[idx]), 2)   # fallback

            end = min(idx + 1 + _ZONE_LOOKBACK, n)
            for j in range(idx + 1, end):
                if closes[j] > opens[j] and closes[j] > midpoint:
                    top = round(float(closes[j]), 2)
                    break

            future_closes = closes[idx + 1:]
            brk = np.argmax(future_closes < bottom)
            if brk > 0 or (len(future_closes) > 0 and future_closes[0] < bottom):
                right  = idx + 1 + int(brk)
                broken = True

        zones.append({
            "type"  : s["type"],
            "left"  : idx,
            "right" : right,
            "top"   : round(top, 2),
            "bottom": round(bottom, 2),
            "broken": broken,
        })

    return zones


# =========================================================
# HIGH-WEIGHT CONFLUENCE LEVELS (horizontal lines)
# =========================================================

def get_high_weight_confluence(
    swings:    list[dict],
    min_weight: float = 5.0,
    tolerance: float = 0.005,
) -> dict[str, list[float]]:
    """
    Find confluence zones where 2+ highs/lows with weight > min_weight
    are within tolerance of each other.
    
    Parameters
    ----------
    swings      : output of get_confirmed_swings()
    min_weight  : minimum weight threshold (default 5.0%)
    tolerance   : max relative price difference (default 0.005 = 0.5%)
    
    Returns
    -------
    {
        "highs": [245.42, 251.80, ...],   # confluent high levels
        "lows" : [238.10, 230.55, ...],   # confluent low levels
    }
    """
    # Filter swings by weight
    highs = sorted(
        [s for s in swings if s["type"] == "high" and s.get("weight", 0) > min_weight],
        key=lambda s: s["price"],
    )
    lows = sorted(
        [s for s in swings if s["type"] == "low" and s.get("weight", 0) > min_weight],
        key=lambda s: s["price"],
    )
    
    def _cluster(points: list[dict]) -> list[float]:
        if not points:
            return []
        
        clusters: list[list[dict]] = []
        current:  list[dict]       = [points[0]]
        
        for pt in points[1:]:
            ref  = current[0]["price"]           # anchor = lowest member
            diff = abs(pt["price"] - ref) / ref
            if diff <= tolerance:
                current.append(pt)
            else:
                clusters.append(current)
                current = [pt]
        clusters.append(current)
        
        result: list[float] = []
        for group in clusters:
            if len(group) < 2:
                continue                          # need 2+ for confluence
            prices = [g["price"] for g in group]
            result.append(round(sum(prices) / len(prices), 2))
        
        return result
    
    return {
        "highs": _cluster(highs),
        "lows" : _cluster(lows),
    }


# =========================================================
# COMMON PRICE RANGES  (clustered swing highs / lows)
# =========================================================

def get_common_ranges(
    swings:    list[dict],
    tolerance: float = 0.003,
) -> dict[str, list[float]]:
    """
    Group swing highs (and swing lows) whose prices lie within `tolerance`
    of each other and return the mean (mid) price of each confluence cluster.

    Two points are in the same cluster when:
        |price_a - price_b| / price_a  <=  tolerance

    Clusters with only one member are dropped — a single swing is not a
    common range.

    Parameters
    ----------
    swings    : output of get_confirmed_swings() or get_significant_swings()
    tolerance : max relative price difference to be considered the same level
                (default 0.0015 = 0.15 %)

    Returns
    -------
    {
        "highs": [245.42, 251.80, ...],   # mid price of each confluent high cluster
        "lows" : [238.10, 230.55, ...],   # mid price of each confluent low  cluster
    }
    """
    highs = sorted(
        [s for s in swings if s["type"] == "high"],
        key=lambda s: s["price"],
    )
    lows = sorted(
        [s for s in swings if s["type"] == "low"],
        key=lambda s: s["price"],
    )

    def _cluster(points: list[dict]) -> list[float]:
        if not points:
            return []

        clusters: list[list[dict]] = []
        current:  list[dict]       = [points[0]]

        for pt in points[1:]:
            ref  = current[0]["price"]           # anchor = lowest member
            diff = abs(pt["price"] - ref) / ref
            if diff <= tolerance:
                current.append(pt)
            else:
                clusters.append(current)
                current = [pt]
        clusters.append(current)

        result: list[float] = []
        for group in clusters:
            if len(group) < 2:
                continue                          # not a confluence
            prices = [g["price"] for g in group]
            result.append(round(sum(prices) / len(prices), 2))

        return result

    return {
        "highs": _cluster(highs),
        "lows" : _cluster(lows),
    }


# =========================================================
# UNBROKEN ZONES
# =========================================================

def get_unbroken_zones(df: pd.DataFrame, swings: list[dict] | None = None) -> list[dict]:
    """
    Return only the zones whose structure has NOT been broken by a closing price.

    Parameters
    ----------
    df     : OHLCV DataFrame (same one passed to build_swing_zones)
    swings : pre-computed confirmed swings; if None they are computed internally

    Returns
    -------
    List of zone dicts (same schema as build_swing_zones) with broken=False.
    """
    if swings is None:
        swings = get_confirmed_swings(df)
    zones = build_swing_zones(df, swings)
    return [z for z in zones if not z["broken"]]


# =========================================================
# PLOT
# =========================================================

def plot_swing_zones(
    df:          pd.DataFrame,
    ticker:      str = "",
    swings:      list[dict] | None = None,
    zones:       list[dict] | None = None,
    ranges:      dict | None = None,
    show_ranges: bool = True,
    show_high_weight_confluence: bool = True,
) -> None:
    """
    Render a dark-theme candlestick chart with swing-high/low zone overlays,
    swing diamond markers, PDH / PDL reference lines, common-range
    confluence dotted horizontal lines, and high-weight confluence lines.

    Parameters
    ----------
    df          : OHLCV DataFrame for the ticker
    ticker      : label string used in the chart title and PDH/PDL fetch
    swings      : pre-computed swings (optional; derived from df if not supplied)
    zones       : pre-computed zones  (optional; derived from swings if not supplied)
    ranges      : output of get_common_ranges() (optional; computed if not supplied)
    show_ranges : if False, confluent high/low dotted lines are hidden (default True)
    show_high_weight_confluence : if True, show solid lines for high-weight confluence (default True)
    """
    import matplotlib.pyplot as plt
    import matplotlib.patches as mpatches
    from matplotlib.collections import LineCollection, PatchCollection
    from matplotlib.patches import Rectangle

    # ── colour palette ──
    BULL_C      = "#26a69a"
    BEAR_C      = "#ef5350"
    HIGH_CLR    = "#ef5350"
    LOW_CLR     = "#26a69a"
    FILL_A      = 0.18
    FILL_A_BRK  = 0.07
    EDGE_A      = 0.75
    PDH_CLR     = "#ffb74d"
    PDL_CLR     = "#81d4fa"
    VLINE_CLR   = "#ffffff"
    CR_HIGH_CLR = "#ff6b6b"   # common range — highs (dotted)
    CR_LOW_CLR  = "#69f0ae"   # common range — lows  (dotted)
    HW_HIGH_CLR = "#ff1744"   # high-weight confluence — highs (solid)
    HW_LOW_CLR  = "#00e676"   # high-weight confluence — lows  (solid)

    if swings is None:
        swings = get_confirmed_swings(df, window=3, significance=0.005, confirm_pct=0.01)
    if zones is None:
        zones = build_swing_zones(df, swings)
    if ranges is None:
        ranges = get_common_ranges(swings)
    
    # Compute high-weight confluence levels
    hw_confluence = get_high_weight_confluence(swings, min_weight=5.0, tolerance=0.005)

    opens  = df["Open"].to_numpy()
    highs  = df["High"].to_numpy()
    lows   = df["Low"].to_numpy()
    closes = df["Close"].to_numpy()
    x_vals = np.arange(len(df))
    last_x = len(df) - 1

    fig, ax = plt.subplots(figsize=(16, 7))
    fig.patch.set_facecolor("#0f0f0f")
    ax.set_facecolor("#141414")
    fig.suptitle(
        f"{ticker}  —  Swing High / Low Zones",
        fontsize=13, color="#e0e0e0", fontweight="bold",
    )

    # ── vectorised candlestick rendering ──
    bull_mask = closes >= opens
    body_lo   = np.where(bull_mask, opens,  closes)
    body_hi   = np.where(bull_mask, closes, opens)
    body_h    = np.where(body_hi - body_lo > 0,
                         body_hi - body_lo,
                         (highs - lows) * 0.001)   # doji guard

    bull_idx = x_vals[bull_mask]
    bear_idx = x_vals[~bull_mask]

    # Wicks via LineCollection (one draw call per colour)
    wick_segs = [[(i, lows[i]), (i, highs[i])] for i in x_vals]
    wick_cols = [BULL_C if bull_mask[i] else BEAR_C for i in x_vals]
    ax.add_collection(LineCollection(wick_segs, colors=wick_cols, linewidths=0.8, zorder=2))

    # Bodies via PatchCollection
    bull_patches = [Rectangle((i - 0.35, body_lo[i]), 0.70, body_h[i]) for i in bull_idx]
    bear_patches = [Rectangle((i - 0.35, body_lo[i]), 0.70, body_h[i]) for i in bear_idx]

    if bull_patches:
        ax.add_collection(PatchCollection(bull_patches, facecolor=BULL_C,
                                          edgecolor=BULL_C, linewidth=0.4, zorder=3))
    if bear_patches:
        ax.add_collection(PatchCollection(bear_patches, facecolor=BEAR_C,
                                          edgecolor=BEAR_C, linewidth=0.4, zorder=3))

    # ── reference-day vertical boundary lines + PDH/PDL ──
    # Derive both from the same source so vertical lines and horizontal
    # levels always reference the identical trading day.
    now_ist   = _now_ist()
    today_ist = now_ist.date()

    try:
        bar_ist_dates = _to_ist(df.index).date
    except Exception:
        bar_ist_dates = df.index.date

    # Last completed trading day visible in the intraday df
    prev_dates = sorted({d for d in bar_ist_dates if d < today_ist})

    pdh: float | None = None
    pdl: float | None = None

    # ISO strings for robust date comparison throughout this block
    try:
        bar_ist_strs = _to_ist(df.index).strftime("%Y-%m-%d")
    except Exception:
        bar_ist_strs = df.index.strftime("%Y-%m-%d")

    if prev_dates:
        ref_day     = prev_dates[-1]
        ref_day_str = ref_day.isoformat()

        # ── vertical day-boundary lines ──
        ref_mask    = bar_ist_strs == ref_day_str
        ref_indices = np.where(ref_mask)[0]
        if len(ref_indices) > 0:
            pd_start = int(ref_indices[0])
            pd_end   = int(ref_indices[-1])
            ax.axvline(pd_start - 0.5, color=VLINE_CLR, lw=1.0,
                       ls="--", alpha=0.55, zorder=6)
            ax.axvline(pd_end   + 0.5, color=VLINE_CLR, lw=1.0,
                       ls="--", alpha=0.55, zorder=6)
            ax.text(
                (pd_start + pd_end) / 2, highs.max(),
                f"Prev Day  {ref_day.strftime('%d %b')}",
                color=VLINE_CLR, fontsize=7, alpha=0.6,
                ha="center", va="top", zorder=7,
            )

        # ── PDH / PDL from the same ref_day using the 1d store ──
        from Data_Manager.data import MARKET_DATA as _MD
        raw_1d = _MD.get(ticker, {}).get("1d")
        if raw_1d is not None and not raw_1d.empty:
            try:
                d1_ist   = _to_ist(raw_1d.index)
                d1_strs  = d1_ist.strftime("%Y-%m-%d")
                ref_rows = raw_1d[d1_strs == ref_day_str]

                if not ref_rows.empty:
                    pdh = float(ref_rows["High"].iloc[-1])
                    pdl = float(ref_rows["Low"].iloc[-1])
                else:
                    all_strs = raw_1d.index.strftime("%Y-%m-%d") if hasattr(raw_1d.index, 'strftime') else d1_strs
                    mask     = all_strs == ref_day_str
                    if mask.any():
                        row = raw_1d[mask].iloc[-1]
                        pdh = float(row["High"])
                        pdl = float(row["Low"])

            except Exception as e:
                logging.warning(f"{ticker}: PDH/PDL lookup error — {e}")

        # Last-resort: read directly from intraday df on ref_day
        if pdh is None:
            ref_intra = df[bar_ist_strs == ref_day_str]
            if not ref_intra.empty:
                pdh = float(ref_intra["High"].max())
                pdl = float(ref_intra["Low"].min())
                logging.info(
                    f"{ticker}: PDH/PDL fallback from intraday ref_day={ref_day} "
                    f"| PDH={pdh:.2f}  PDL={pdl:.2f}"
                )
        else:
            logging.info(
                f"{ticker}: PDH/PDL ref_day={ref_day} "
                f"| PDH={pdh:.2f}  PDL={pdl:.2f}"
            )

    # ── zone rectangles ──
    for z in zones:
        clr   = HIGH_CLR if z["type"] == "high" else LOW_CLR
        fa    = FILL_A_BRK if z["broken"] else FILL_A
        ea    = EDGE_A * (0.35 if z["broken"] else 1.0)
        width = z["right"] - z["left"]
        height = z["top"] - z["bottom"]

        ax.add_patch(mpatches.Rectangle(
            (z["left"], z["bottom"]), width, height,
            linewidth=0, facecolor=clr, alpha=fa, zorder=4,
        ))
        ax.plot([z["left"], z["right"]], [z["top"],    z["top"]],
                color=clr, lw=0.9, alpha=ea, zorder=5)
        ax.plot([z["left"], z["right"]], [z["bottom"], z["bottom"]],
                color=clr, lw=0.9, alpha=ea, zorder=5)

    # ── swing diamond markers with weight info (vectorised scatter) ──
    if swings:
        hi_swings  = [s for s in swings if s["type"] == "high"]
        lo_swings  = [s for s in swings if s["type"] == "low"]
        if hi_swings:
            hx = [s["index"] for s in hi_swings]
            hy = [s["price"] for s in hi_swings]
            ax.scatter(hx, hy, color=HIGH_CLR, marker="D", s=70, zorder=8)
            for s in hi_swings:
                x, y = s["index"], s["price"]
                weight = s.get("weight", 0.0)
                label = f"{y:.2f}\n({weight:.1f}%)"
                ax.annotate(label, xy=(x, y),
                            xytext=(0, 9), textcoords="offset points",
                            ha="center", fontsize=6.5, color=HIGH_CLR)
        if lo_swings:
            lx = [s["index"] for s in lo_swings]
            ly = [s["price"] for s in lo_swings]
            ax.scatter(lx, ly, color=LOW_CLR, marker="D", s=70, zorder=8)
            for s in lo_swings:
                x, y = s["index"], s["price"]
                weight = s.get("weight", 0.0)
                label = f"{y:.2f}\n({weight:.1f}%)"
                ax.annotate(label, xy=(x, y),
                            xytext=(0, -17), textcoords="offset points",
                            ha="center", fontsize=6.5, color=LOW_CLR)

    # ── PDH / PDL horizontal lines ──
    if pdh is not None and pdl is not None:
        ax.axhline(pdh, color=PDH_CLR, lw=1.2, ls="--", alpha=0.85, zorder=9)
        ax.text(last_x, pdh, f" PDH {pdh:.2f}",
                color=PDH_CLR, fontsize=8, va="bottom", ha="right", zorder=10)
        ax.axhline(pdl, color=PDL_CLR, lw=1.2, ls="--", alpha=0.85, zorder=9)
        ax.text(last_x, pdl, f" PDL {pdl:.2f}",
                color=PDL_CLR, fontsize=8, va="top", ha="right", zorder=10)

    # ── common range confluence lines (dotted) ──
    if show_ranges:
        for mid in ranges.get("highs", []):
            ax.axhline(mid, color=CR_HIGH_CLR, lw=1.1, ls=":",
                       alpha=0.90, zorder=9)
            ax.text(
                last_x, mid,
                f"  R·H  {mid:.2f}",
                color=CR_HIGH_CLR, fontsize=7, va="bottom", ha="right", zorder=10,
            )

        for mid in ranges.get("lows", []):
            ax.axhline(mid, color=CR_LOW_CLR, lw=1.1, ls=":",
                       alpha=0.90, zorder=9)
            ax.text(
                last_x, mid,
                f"  R·L  {mid:.2f}",
                color=CR_LOW_CLR, fontsize=7, va="top", ha="right", zorder=10,
            )

    # ── high-weight confluence lines (solid, weight > 5%) ──
    if show_high_weight_confluence:
        for mid in hw_confluence.get("highs", []):
            ax.axhline(mid, color=HW_HIGH_CLR, lw=1.5, ls="-",
                       alpha=0.85, zorder=11)
            ax.text(
                2, mid,
                f"HW·H {mid:.2f}",
                color=HW_HIGH_CLR, fontsize=7, va="center", ha="left", 
                fontweight="normal", zorder=12,
                bbox=dict(boxstyle="round,pad=0.2", facecolor="#1e1e1e", 
                         edgecolor=HW_HIGH_CLR, alpha=0.7, linewidth=0.8)
            )

        for mid in hw_confluence.get("lows", []):
            ax.axhline(mid, color=HW_LOW_CLR, lw=1.5, ls="-",
                       alpha=0.85, zorder=11)
            ax.text(
                2, mid,
                f"HW·L {mid:.2f}",
                color=HW_LOW_CLR, fontsize=7, va="center", ha="left",
                fontweight="normal", zorder=12,
                bbox=dict(boxstyle="round,pad=0.2", facecolor="#1e1e1e", 
                         edgecolor=HW_LOW_CLR, alpha=0.7, linewidth=0.8)
            )

    # ── X-axis timestamps ──
    n_ticks  = min(12, len(df))
    tick_pos = np.linspace(0, last_x, n_ticks, dtype=int)
    tick_lbl = [df.index[i].strftime("%d %b\n%H:%M") for i in tick_pos]
    ax.set_xticks(tick_pos)
    ax.set_xticklabels(tick_lbl, fontsize=7, color="#aaaaaa")
    ax.set_xlim(-1, last_x + 2)
    ax.autoscale_view()

    # ── legend ──
    legend_handles = [
        mpatches.Patch(color=HIGH_CLR, alpha=0.6, label="Swing High Zone"),
        mpatches.Patch(color=LOW_CLR,  alpha=0.6, label="Swing Low Zone"),
    ]
    if pdh is not None:
        legend_handles += [
            mpatches.Patch(color=PDH_CLR, alpha=0.85, label=f"PDH  {pdh:.2f}"),
            mpatches.Patch(color=PDL_CLR, alpha=0.85, label=f"PDL  {pdl:.2f}"),
        ]
    if show_ranges and ranges.get("highs"):
        legend_handles.append(
            mpatches.Patch(color=CR_HIGH_CLR, alpha=0.9,
                           label=f"Confluent High  ({len(ranges['highs'])} level{'s' if len(ranges['highs']) > 1 else ''})"),
        )
    if show_ranges and ranges.get("lows"):
        legend_handles.append(
            mpatches.Patch(color=CR_LOW_CLR, alpha=0.9,
                           label=f"Confluent Low   ({len(ranges['lows'])} level{'s' if len(ranges['lows']) > 1 else ''})"),
        )
    if show_high_weight_confluence and hw_confluence.get("highs"):
        legend_handles.append(
            mpatches.Patch(color=HW_HIGH_CLR, alpha=0.95,
                           label=f"HW High (>5%, {len(hw_confluence['highs'])} level{'s' if len(hw_confluence['highs']) > 1 else ''})"),
        )
    if show_high_weight_confluence and hw_confluence.get("lows"):
        legend_handles.append(
            mpatches.Patch(color=HW_LOW_CLR, alpha=0.95,
                           label=f"HW Low (>5%, {len(hw_confluence['lows'])} level{'s' if len(hw_confluence['lows']) > 1 else ''})"),
        )
    ax.legend(handles=legend_handles, fontsize=8,
              facecolor="#1e1e1e", edgecolor="#444444",
              labelcolor="#e0e0e0", loc="upper left")

    # ── axes styling ──
    ax.tick_params(axis="y", colors="#aaaaaa", labelsize=8)
    ax.set_ylabel("Price", color="#aaaaaa", fontsize=9)
    ax.grid(True, alpha=0.12, color="#444444", linewidth=0.5)
    for spine in ax.spines.values():
        spine.set_edgecolor("#333333")

    plt.tight_layout()
    plt.show()


# =========================================================
# TRAIL RUN
# =========================================================

if __name__ == "__main__":
    from Data_Manager import Download, download_daily_all, get_data

    tickers = ["DCXINDIA.NS"]
    Download(tickers, "7d")
    download_daily_all(tickers)

    for ticker in tickers:
        df = get_data(ticker, "1d")
        if df is None or df.empty:
            print(f"{ticker} — no data.")
            continue

        swings   = get_confirmed_swings(df, window=3, significance=0.005, confirm_pct=0.01)
        zones    = build_swing_zones(df, swings)
        unbroken = get_unbroken_zones(df, swings)
        ranges   = get_common_ranges(swings)

        # print(ranges["highs"])
        # print(ranges["lows"])

        plot_swing_zones(df, ticker=ticker, swings=swings, zones=unbroken, ranges=ranges,show_ranges=False)