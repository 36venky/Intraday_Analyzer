import os
import logging
import numpy as np
import pandas as pd

from Data_Manager import get_data


# =========================================================
# FAIR VALUE GAP DETECTION
# =========================================================

def detect_fvg(df: pd.DataFrame, mitigated: bool = True) -> pd.DataFrame:
    """
    Detect Fair Value Gaps (FVG) from an OHLC dataframe.

    Rules
    -----
    Bullish FVG : Low[i]  > High[i-2]   (gap between candle 1 high and candle 3 low)
    Bearish FVG : High[i] < Low[i-2]    (gap between candle 1 low  and candle 3 high)

    Filters applied
    ---------------
    1. Cross-day gap exclusion  — the pattern is rejected when candle i-2 and
       candle i fall on different calendar dates.  This eliminates overnight
       gap-ups / gap-downs being misread as intraday FVGs.

    2. Per-direction per-day deduplication — when more than one FVG of the
       same direction fires on the same calendar day, only the one whose
       triggering candle (candle i) has the highest Volume is kept.
       Requires a ``Volume`` column; if the column is absent the
       deduplication step is skipped with a warning.

    Edge cases handled
    ------------------
    * NaN values in High / Low / Volume are skipped safely.
    * Zero-width gaps (Top == Bottom) are dropped.
    * Volume column missing → deduplication gracefully skipped.
    * Timezone-aware and naive DatetimeIndex both supported.

    Parameters
    ----------
    df          : DataFrame with columns Open, High, Low, Close (and ideally
                  Volume) and a DatetimeIndex.
    mitigated   : If True, add a boolean column ``Mitigated`` and the
                  timestamp ``Mitigated_At`` when price closed inside the gap.

    Returns
    -------
    DataFrame with columns:
        Timestamp    – bar index where the FVG formed (candle i)
        Direction    – "Bullish" | "Bearish"
        Top          – upper boundary of the gap
        Bottom       – lower boundary of the gap
        Volume       – volume of the triggering candle (candle i), if available
        Mitigated    – True if fully filled by later price action  (if mitigated=True)
        Mitigated_At – first timestamp the gap was fully closed    (if mitigated=True)
    """
    if df is None or len(df) < 3:
        logging.warning("FVG: dataframe too short (need ≥ 3 bars).")
        return pd.DataFrame()

    # ── Validate required columns ──────────────────────────────────
    for col in ("High", "Low", "Close"):
        if col not in df.columns:
            logging.error("FVG: missing required column '%s'.", col)
            return pd.DataFrame()

    has_volume = "Volume" in df.columns

    high  = df["High"].to_numpy(dtype=np.float64)
    low   = df["Low"].to_numpy(dtype=np.float64)
    close = df["Close"].to_numpy(dtype=np.float64)
    vol   = df["Volume"].to_numpy(dtype=np.float64) if has_volume else None
    idx   = df.index

    # ── Extract calendar dates for cross-day filter ────────────────
    # Normalize to tz-naive date for safe comparison regardless of tz
    dates = idx.normalize().date   # array of datetime.date objects

    # ── Vectorised detection (shift by 2) ──────────────────────────
    h1 = high[:-2]   # High of candle i-2
    l1 = low[:-2]    # Low  of candle i-2
    h3 = high[2:]    # High of candle i   (candle 3 / trigger)
    l3 = low[2:]     # Low  of candle i

    bull_mask = l3 > h1          # gap above candle-1 high
    bear_mask = h3 < l1          # gap below candle-1 low

    records = []

    for mask, direction in ((bull_mask, "Bullish"), (bear_mask, "Bearish")):
        positions = np.where(mask)[0] + 2          # shift back to original index

        for pos in positions:
            # ── Guard: skip NaN candles ────────────────────────────
            if np.isnan(high[pos]) or np.isnan(low[pos]) \
                    or np.isnan(high[pos - 2]) or np.isnan(low[pos - 2]):
                continue

            # ── Rule 1: cross-day exclusion ────────────────────────
            # Reject if candle i-2 and candle i are on different dates
            if dates[pos - 2] != dates[pos]:
                continue

            if direction == "Bullish":
                top    = float(low[pos])            # candle i  low
                bottom = float(high[pos - 2])       # candle i-2 high
            else:
                top    = float(low[pos - 2])        # candle i-2 low
                bottom = float(high[pos])           # candle i  high

            # ── Guard: zero-width gap ──────────────────────────────
            if top <= bottom:
                continue

            record = {
                "Timestamp": idx[pos],
                "Direction": direction,
                "Top"      : top,
                "Bottom"   : bottom,
            }

            if has_volume:
                v = vol[pos]
                record["Volume"] = float(v) if not np.isnan(v) else 0.0

            records.append(record)

    if not records:
        logging.info("FVG: no gaps detected.")
        return pd.DataFrame()

    fvg_df = (
        pd.DataFrame(records)
        .sort_values("Timestamp")
        .reset_index(drop=True)
    )

    # ── Rule 2: per-direction per-day deduplication ────────────────
    # Keep only the highest-volume FVG per (Direction, Date).
    if has_volume:
        fvg_df = _deduplicate_by_volume(fvg_df)
    else:
        logging.warning(
            "FVG: 'Volume' column not found — per-day deduplication skipped."
        )

    # ── Mitigation check ───────────────────────────────────────────
    if mitigated:
        fvg_df = _check_mitigation(fvg_df, df)

    return fvg_df.reset_index(drop=True)


# =========================================================
# DEDUPLICATION HELPER  (Rule 2)
# =========================================================

def _deduplicate_by_volume(fvg_df: pd.DataFrame) -> pd.DataFrame:
    """
    Within each (Direction, calendar-date) group keep only the row
    with the highest Volume (triggering candle), then the highest
    gap size (Top - Bottom), then the latest Timestamp.

    Priority: Volume DESC → Gap Size DESC → Timestamp DESC
    """
    if fvg_df.empty:
        return fvg_df

    # Extract date from Timestamp (tz-safe)
    fvg_df = fvg_df.copy()
    fvg_df["_date"] = pd.to_datetime(fvg_df["Timestamp"]).dt.normalize().dt.date
    fvg_df["_gap_size"] = fvg_df["Top"] - fvg_df["Bottom"]

    # Sort: Volume DESC → Gap Size DESC → Timestamp DESC
    fvg_df = fvg_df.sort_values(
        ["Direction", "_date", "Volume", "_gap_size", "Timestamp"],
        ascending=[True, True, False, False, False],
    )

    # Keep the first per group
    fvg_df = (
        fvg_df
        .drop_duplicates(subset=["Direction", "_date"], keep="first")
        .drop(columns=["_date", "_gap_size"])
        .sort_values("Timestamp")
        .reset_index(drop=True)
    )

    return fvg_df


# =========================================================
# MITIGATION HELPER
# =========================================================

def _check_mitigation(fvg_df: pd.DataFrame, price_df: pd.DataFrame) -> pd.DataFrame:
    """
    For each FVG, scan subsequent candles to find the first bar
    where price fully closes inside the gap (i.e. the gap is filled).

    Mitigation condition
    --------------------
    Bullish : a later Close ≤ Bottom  (price retraced into the up-gap)
    Bearish : a later Close ≥ Top     (price rallied into the down-gap)

    Vectorised per FVG using searchsorted for the start index,
    then numpy argmax on a boolean slice.
    """
    if fvg_df.empty:
        return fvg_df

    close      = price_df["Close"].to_numpy(dtype=np.float64)
    timestamps = price_df.index.to_numpy()          # numpy datetime64

    mit_flag = np.zeros(len(fvg_df), dtype=bool)
    #  create the series with a tz-aware dtype matching the price_df index
    _tz    = price_df.index.tz
    _dtype = pd.DatetimeTZDtype(tz=_tz) if _tz is not None else "datetime64[ns]"
    mit_at = pd.Series(pd.NaT, index=fvg_df.index, dtype=_dtype)

    ts_numeric = price_df.index.view(np.int64)      # for searchsorted

    for i, row in fvg_df.iterrows():
        fvg_ts = row["Timestamp"]
        start  = ts_numeric.searchsorted(
            np.int64(fvg_ts.value), side="right"
        )

        if start >= len(close):
            continue

        future_close = close[start:]

        # skip if future prices are all NaN
        if np.all(np.isnan(future_close)):
            continue

        if row["Direction"] == "Bullish":
            filled = future_close <= row["Bottom"]
        else:
            filled = future_close >= row["Top"]

        if filled.any():
            hit_offset  = int(np.argmax(filled))
            mit_flag[i] = True
            mit_at[i]   = timestamps[start + hit_offset]

    fvg_df = fvg_df.copy()
    fvg_df["Mitigated"]    = mit_flag
    fvg_df["Mitigated_At"] = pd.to_datetime(mit_at)
    return fvg_df


# =========================================================
# ACTIVE FVGs  (convenience filter)
# =========================================================

def active_fvg(fvg_df: pd.DataFrame) -> pd.DataFrame:
    """Return only unmitigated FVGs."""
    if fvg_df.empty:
        return fvg_df
    if "Mitigated" in fvg_df.columns:
        return fvg_df[~fvg_df["Mitigated"]].reset_index(drop=True)
    return fvg_df


# =========================================================
# VISUALISATION
# =========================================================

def plot_fvg(df: pd.DataFrame, fvg_df: pd.DataFrame,
             ticker: str = "", only_active: bool = False,
             max_fvgs: int = 50) -> None:
    """
    Plot a 2-panel chart: candlestick with FVG zones (top) + volume bars (bottom).

    Parameters
    ----------
    df          : OHLC dataframe (DatetimeIndex) with Volume column.
    fvg_df      : Output of detect_fvg().
    ticker      : Label used in the chart title.
    only_active : If True, only unmitigated FVGs are drawn.
    max_fvgs    : Cap the number of FVG boxes drawn (newest N kept).
    """
    import matplotlib.pyplot as plt
    import matplotlib.patches as mpatches
    from matplotlib.patches import Rectangle

    if fvg_df is None or fvg_df.empty:
        logging.warning("plot_fvg: no FVGs to plot.")
        return

    draw_df = active_fvg(fvg_df) if only_active else fvg_df.copy()
    if draw_df.empty:
        logging.info("plot_fvg: nothing to draw after filter.")
        return

    if len(draw_df) > max_fvgs:
        draw_df = draw_df.tail(max_fvgs).reset_index(drop=True)

    # ── Data arrays ───────────────────────────────────────────────
    ts_to_idx = {ts: i for i, ts in enumerate(df.index)}
    x_vals    = np.arange(len(df))
    last_x    = len(df) - 1

    opens  = df["Open"].to_numpy()
    highs  = df["High"].to_numpy()
    lows   = df["Low"].to_numpy()
    closes = df["Close"].to_numpy()

    has_volume = "Volume" in df.columns
    volumes    = df["Volume"].to_numpy() if has_volume else np.zeros(len(df))

    # ── Figure with 2 subplots (price + volume) ───────────────────
    # height_ratios: price panel gets 75%, volume gets 25%
    fig, (ax_price, ax_vol) = plt.subplots(
        2, 1, figsize=(16, 9),
        gridspec_kw={"height_ratios": [3, 1], "hspace": 0.05},
        sharex=True,
    )
    fig.patch.set_facecolor("#0f0f0f")
    ax_price.set_facecolor("#141414")
    ax_vol.set_facecolor("#141414")
    fig.suptitle(f"{ticker} — Fair Value Gaps", fontsize=13, color="#e0e0e0")

    BULL_C = "#26a69a"
    BEAR_C = "#ef5350"

    # ──────────────────────────────────────────────────────────────
    # PRICE PANEL — candlesticks + FVG boxes
    # ──────────────────────────────────────────────────────────────
    for i in x_vals:
        is_bull = closes[i] >= opens[i]
        color   = BULL_C if is_bull else BEAR_C
        body_lo = min(opens[i], closes[i])
        body_hi = max(opens[i], closes[i])
        body_h  = body_hi - body_lo or (highs[i] - lows[i]) * 0.001

        ax_price.plot([i, i], [lows[i], highs[i]],
                      color=color, linewidth=0.8, zorder=2)
        ax_price.add_patch(Rectangle(
            (i - 0.35, body_lo), 0.70, body_h,
            facecolor=color, edgecolor=color, linewidth=0.5, zorder=3
        ))

    # FVG rectangles
    for _, row in draw_df.iterrows():
        is_bull     = row["Direction"] == "Bullish"
        face_color  = (0.149, 0.651, 0.604, 0.18) if is_bull else (0.937, 0.325, 0.314, 0.18)
        edge_color  = (0.149, 0.651, 0.604, 0.70) if is_bull else (0.937, 0.325, 0.314, 0.70)
        label_color = BULL_C if is_bull else BEAR_C

        x_start = ts_to_idx.get(row["Timestamp"], 0)

        mitigated = "Mitigated" in row and row["Mitigated"] and pd.notna(row.get("Mitigated_At"))
        if mitigated:
            x_end = ts_to_idx.get(row["Mitigated_At"], last_x)
        else:
            x_end = last_x

        width  = max(x_end - x_start, 1)
        height = row["Top"] - row["Bottom"]

        ax_price.add_patch(Rectangle(
            (x_start, row["Bottom"]), width, height,
            facecolor=face_color, edgecolor=edge_color,
            linewidth=0.8, zorder=1
        ))

        ax_price.text(
            x_start + 0.3,
            row["Bottom"] + height / 2,
            "▲ FVG" if is_bull else "▼ FVG",
            color=label_color, fontsize=7,
            va="center", ha="left", zorder=4
        )

    ax_price.tick_params(axis="y", colors="#aaaaaa", labelsize=8)
    ax_price.set_ylabel("Price", color="#aaaaaa", fontsize=9)
    ax_price.grid(True, alpha=0.12, color="#444444", linewidth=0.5)
    for spine in ax_price.spines.values():
        spine.set_edgecolor("#333333")

    # Legend
    legend_handles = [
        mpatches.Patch(facecolor=BULL_C, alpha=0.5, label="Bullish FVG"),
        mpatches.Patch(facecolor=BEAR_C, alpha=0.5, label="Bearish FVG"),
    ]
    if "Mitigated" in fvg_df.columns:
        n_mit = fvg_df["Mitigated"].sum()
        n_act = (~fvg_df["Mitigated"]).sum()
        legend_handles += [
            mpatches.Patch(color="none", label=f"Active : {n_act}"),
            mpatches.Patch(color="none", label=f"Mitigated : {n_mit}"),
        ]
    ax_price.legend(
        handles=legend_handles, fontsize=8,
        facecolor="#1e1e1e", edgecolor="#444444", labelcolor="#e0e0e0",
        loc="upper left"
    )

    # ──────────────────────────────────────────────────────────────
    # VOLUME PANEL — bar chart at bottom
    # ──────────────────────────────────────────────────────────────
    if has_volume:
        vol_colors = [BULL_C if closes[i] >= opens[i] else BEAR_C for i in x_vals]
        ax_vol.bar(x_vals, volumes, color=vol_colors, width=0.7, alpha=0.6, zorder=3)

        ax_vol.tick_params(axis="y", colors="#aaaaaa", labelsize=7)
        ax_vol.set_ylabel("Volume", color="#aaaaaa", fontsize=8)
        ax_vol.grid(True, alpha=0.10, color="#444444", linewidth=0.5, axis="y")
        for spine in ax_vol.spines.values():
            spine.set_edgecolor("#333333")

        # Format y-axis: K/M for readability
        max_vol = volumes.max() if len(volumes) > 0 else 1
        if max_vol >= 1_000_000:
            ax_vol.yaxis.set_major_formatter(
                plt.FuncFormatter(lambda v, _: f"{v / 1e6:.1f}M")
            )
        elif max_vol >= 1_000:
            ax_vol.yaxis.set_major_formatter(
                plt.FuncFormatter(lambda v, _: f"{v / 1e3:.0f}K")
            )
    else:
        ax_vol.text(
            0.5, 0.5, "No Volume Data",
            ha="center", va="center", fontsize=10, color="#888888",
            transform=ax_vol.transAxes,
        )
        ax_vol.set_yticks([])

    # ── Shared X-axis (timestamps) ────────────────────────────────
    n_ticks  = min(12, len(df))
    tick_pos = np.linspace(0, last_x, n_ticks, dtype=int)
    tick_lbl = [df.index[i].strftime("%d %b\n%H:%M") for i in tick_pos]
    ax_vol.set_xticks(tick_pos)
    ax_vol.set_xticklabels(tick_lbl, fontsize=7, color="#aaaaaa")
    ax_vol.set_xlim(-1, last_x + 2)

    ax_vol.tick_params(axis="x", colors="#aaaaaa")
    for spine in ax_vol.spines.values():
        spine.set_edgecolor("#333333")

    plt.tight_layout()
    plt.show()


# =========================================================
# TRAIL RUN
# =========================================================

if __name__ == "__main__":
    from Data_Manager import Download, download_daily_all

    tickers = ["ETERNAL.NS"]
    Download(tickers)
    download_daily_all(tickers)

    for ticker in tickers:
        df = get_data(ticker, "1h")
        if df is None or df.empty:
            print(f"{ticker} — no data.")
            continue

        fvg_df = detect_fvg(df, mitigated=True)

        if fvg_df.empty:
            print(f"{ticker} — no FVGs found.")
            continue

        active = active_fvg(fvg_df)
        print(f"\n{'='*50}")
        print(f"  {ticker}  |  Total FVGs: {len(fvg_df)}  |  Active: {len(active)}")
        print(f"{'='*50}")
        print(active.to_string(index=False))

        plot_fvg(df, fvg_df, ticker=ticker, only_active=True)
