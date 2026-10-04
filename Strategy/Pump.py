import logging
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from Data_Manager.data import get_data, MARKET_DATA
from Dependencies.Utils.Write import write
from Dependencies.Utils.Unique import state
from Dimension.confluence import validate_signal
from Dimension.snapshot import capture as snap

# =========================================================
# CONSTANTS
# =========================================================

_CONSOLIDATION_RANGE_PCT = 0.025   # 2.5 % — max (high-low)/open per prior day
_BREAKOUT_PCT            = 0.02    # 2.0 % — close must be this far above range high
_VOL_RATIO_MIN           = 2.0     # trigger candle volume / avg-of-prior-2-days


# =========================================================
# HELPERS
# =========================================================

def _day_range_pct(df_day) -> float:
    """
    Returns (high - low) / open for a single day's slice of 15m data.
    Uses the first candle's open as the reference open for the day.
    Returns a large number (999) on bad data so the caller rejects it.
    """
    if df_day.empty:
        return 999.0
    day_open = float(df_day.iloc[0]["Open"])
    if day_open == 0:
        return 999.0
    day_high = float(df_day["High"].max())
    day_low  = float(df_day["Low"].min())
    return (day_high - day_low) / day_open


def _day_avg_volume(df_day) -> float:
    """Average volume across all 15m candles in a single day's slice."""
    if df_day.empty or "Volume" not in df_day.columns:
        return 0.0
    return float(df_day["Volume"].mean())


def _day_high(df_day) -> float:
    """Highest high of a single day's slice."""
    if df_day.empty:
        return 0.0
    return float(df_day["High"].max())


# =========================================================
# CORE LOGIC
# =========================================================

def _find_pump_candle(df_today, consolidation_high: float, avg_vol_prior: float):
    """
    Scans today's 15m candles (oldest → newest) for the first candle
    where both pump conditions are met:

        1. close > consolidation_high * (1 + _BREAKOUT_PCT)
           — price has broken out above the prior range by ≥ 2 %

        2. candle volume / avg_vol_prior > _VOL_RATIO_MIN
           — volume is at least 2× the prior two-day average

    Parameters
    ----------
    df_today             : today's 15m slice (date-filtered)
    consolidation_high   : highest high across the two prior days
    avg_vol_prior        : average 15m volume across the two prior days

    Returns
    -------
    (candle, vol_ratio, candle_time)  on success
    (None,   None,     None)          if no trigger found
    """
    breakout_level = consolidation_high * (1 + _BREAKOUT_PCT)

    for ts, row in df_today.iterrows():
        close  = float(row["Close"])
        volume = float(row["Volume"]) if "Volume" in df_today.columns else 0.0

        price_ok = close > breakout_level

        if avg_vol_prior > 0:
            vol_ratio = round(volume / avg_vol_prior, 2)
        else:
            vol_ratio = 0.0

        vol_ok = vol_ratio >= _VOL_RATIO_MIN

        if price_ok and vol_ok:
            return row, vol_ratio, ts.strftime("%H:%M")

    return None, None, None


# =========================================================
# PUBLIC API
# =========================================================

def Pump(ticker: str) -> None:
    """
    Pump strategy — detects a price pump after multi-day consolidation.

    Phase 1 — Consolidation check (prior 2 days, 15m data)
    -------------------------------------------------------
    For each of the two days immediately before today:
        (day_high - day_low) / day_open  <=  2.5 %

    If either day fails this check the ticker is skipped — it was not
    consolidating.

    Phase 2 — Pump detection (today's 15m candles)
    -----------------------------------------------
    Scan today's 15m candles oldest → newest.  The FIRST candle that
    satisfies BOTH of the following fires a BUY signal:

        1. close  >  consolidation_high × 1.02   (2 % above prior range high)
        2. volume >  avg_prior_volume   × 2.0     (volume surge ≥ 2×)

    where:
        consolidation_high  = highest high across the two prior days
        avg_prior_volume    = mean of all 15m candle volumes across the
                              two prior days

    Deduplication
    -------------
    One BUY signal per ticker per session via state.has_fired / state.record.

    Live vs trail-run behaviour
    ---------------------------
    Live  — get_data() returns only closed candles up to now; the scan
            grows one candle per 15m cycle.  state guard prevents re-fire.

    Trail — get_data() returns the full day after market close; the scan
            finds the first historically-triggered candle in one pass,
            identical to what the live run would have caught when that
            candle closed.
    """

    # ── Deduplication early exit ──────────────────────────
    if state.has_fired("Pump", ticker, "BUY"):
        return

    # ── Fetch 15m data ────────────────────────────────────
    df = get_data(ticker, "15m")
    if df is None or df.empty:
        return

    # ── Identify the three most recent distinct trading dates ──
    dates = sorted(df.index.date[-1::-1])          # newest → oldest
    unique_dates = []
    seen = set()
    for d in dates:
        if d not in seen:
            unique_dates.append(d)
            seen.add(d)
        if len(unique_dates) == 3:
            break

    if len(unique_dates) < 3:
        logging.debug(f"[Pump] {ticker}: fewer than 3 trading days in 15m data — skip.")
        return

    # unique_dates[0] = today, [1] = prior day 1, [2] = prior day 2
    date_today  = unique_dates[0]
    date_prior1 = unique_dates[1]
    date_prior2 = unique_dates[2]

    df_today  = df[df.index.date == date_today]
    df_prior1 = df[df.index.date == date_prior1]
    df_prior2 = df[df.index.date == date_prior2]

    if df_today.empty or df_prior1.empty or df_prior2.empty:
        logging.debug(f"[Pump] {ticker}: missing data for one of the required days — skip.")
        return

    # ── Phase 1: consolidation check ─────────────────────
    range1 = _day_range_pct(df_prior1)
    range2 = _day_range_pct(df_prior2)

    if range1 > _CONSOLIDATION_RANGE_PCT:
        logging.debug(
            f"[Pump] {ticker}: prior day 1 range {range1:.3%} > "
            f"{_CONSOLIDATION_RANGE_PCT:.1%} — not consolidating."
        )
        return

    if range2 > _CONSOLIDATION_RANGE_PCT:
        logging.debug(
            f"[Pump] {ticker}: prior day 2 range {range2:.3%} > "
            f"{_CONSOLIDATION_RANGE_PCT:.1%} — not consolidating."
        )
        return

    # ── Consolidation metrics used for Phase 2 ───────────
    consolidation_high = max(_day_high(df_prior1), _day_high(df_prior2))
    avg_vol_prior      = (_day_avg_volume(df_prior1) + _day_avg_volume(df_prior2)) / 2

    # ── Phase 2: scan today for the pump candle ───────────
    candle, vol_ratio, candle_time = _find_pump_candle(
        df_today, consolidation_high, avg_vol_prior
    )

    if candle is None:
        logging.debug(f"[Pump] {ticker}: no pump candle found today.")
        return

    # ── Signal confirmed ──────────────────────────────────
    state.record("Pump", ticker, "BUY")

    close = float(candle["Close"])
    open_ = float(candle["Open"])
    high  = float(candle["High"])
    low   = float(candle["Low"])
    ts    = datetime.now().strftime("%H:%M:%S")

    # ── HTF confluence check ──────────────────────────────
    cf     = validate_signal(ticker, "BUY", close)
    final  = cf["final_signal"]
    cf_tag = f"{cf['action']}:{cf['timeframe'] or 'raw'}"
    # ─────────────────────────────────────────────────────

    line = (
        f"{candle_time},{ts},{ticker},"
        f"BUY,{final},"
        f"{consolidation_high:.2f},{close:.2f},"
        f"{open_:.2f},{high:.2f},{low:.2f},"
        f"{vol_ratio:.2f},{range1:.4f},{range2:.4f},"
        f"{cf_tag}\n"
    )
    write("pump.txt", line)
    snap(ticker, strategy="pump", signal=final, price=close)

    logging.info(
        f"[Pump] {ticker} | BUY → {final} | candle={candle_time} "
        f"close={close:.2f} | breakout_above={consolidation_high:.2f} "
        f"| vol_ratio={vol_ratio:.2f} | r1={range1:.3%} r2={range2:.3%} "
        f"| cf={cf_tag}"
    )


# =========================================================
# TRAIL RUN
# =========================================================

if __name__ == "__main__":
    from Data_Manager import Download, get_all_tickers
    from Dependencies.Utils.Write import _write_queue

    tickers = get_all_tickers()
    print(f"Downloading 15m data for {len(tickers)} tickers...")
    Download(tickers)

    print("Scanning for pump setups...\n")
    hits = 0
    for ticker in tickers:
        Pump(ticker)
        if state.has_fired("Pump", ticker, "BUY"):
            hits += 1

    _write_queue.join()   # flush async writer before exit
    print(f"\n✅ Done — {hits} pump signal(s) found. Check Signals/pump.txt")
