"""
Dependencies/Features/Plot_HW_Levels.py
========================================
Plot 7-day 15-minute candlestick chart with HW Confluence levels from 1h, 4h, and 1d timeframes.

Usage:
    from Dependencies.Features.Plot_HW_Levels import plot_hw_confluence_chart
    plot_hw_confluence_chart("OMNI.NS")
"""

import logging
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.collections import LineCollection, PatchCollection
from matplotlib.patches import Rectangle

from Data_Manager import Download, get_data, download_daily_all
from Data_Manager.hw_confluence import (
    get_hw_confluence,
    compute_hw_confluence_levels,
    store_hw_confluence
)


# =========================================================
# CONSTANTS
# =========================================================

_IST = "Asia/Kolkata"


# =========================================================
# MAIN PLOT FUNCTION
# =========================================================

def plot_hw_confluence_chart(
    ticker: str,
    days: int = 7,
    show_volume: bool = True,
) -> None:
    """
    Display an interactive candlestick chart with HW confluence levels.
    
    Parameters
    ----------
    ticker      : Ticker symbol (e.g., "OMNI.NS")
    days        : Number of days of 15min data to plot (default 7)
    show_volume : Whether to display volume subplot (default True)
    
    Features
    --------
    - Fetches fresh 15-minute data for specified days
    - Displays candlestick chart with volume
    - Overlays HW confluence levels from 1h, 4h, 1d timeframes
    - **Auto-computes HW levels if not found in storage**
    - Different colors/styles for each timeframe:
        * 1h  - Blue dashed lines
        * 4h  - Orange solid lines  
        * 1d  - Red thick solid lines
    - Interactive window with zoom/pan capabilities
    
    Notes
    -----
    - If HW levels are not in storage (HW_CONFLUENCE_DATA), they will be
      automatically computed:
        1. Downloads daily data (1d, 1h, 4h) via download_daily_all()
        2. Computes HW confluence levels via compute_hw_confluence_levels()
        3. Stores in global dictionary for future use
    - If computation fails, chart displays without HW levels
    - Stored levels are reused on subsequent calls for the same ticker
    """
    
    logging.info(f"[Plot HW] Plotting {ticker} - {days}d 15min with HW levels")
    
    # ── 1. Fetch fresh 15-minute data ──
    interval_str = f"{days}d"
    Download([ticker], interval_str)
    df = get_data(ticker, "15m")
    
    if df is None or df.empty:
        logging.error(f"[Plot HW] {ticker} - No 15min data available")
        #print(f"Error: No 15-minute data available for {ticker}")
        return
    
    # Ensure timezone-aware index in IST
    if df.index.tz is None:
        df.index = df.index.tz_localize("UTC").tz_convert(_IST)
    else:
        df.index = df.index.tz_convert(_IST)
    
    logging.info(f"[Plot HW] {ticker} - Loaded {len(df)} candles")
    
    # ── 2. Retrieve or compute HW confluence levels ──
    hw_levels = get_hw_confluence(ticker)
    
    if not hw_levels:
        logging.warning(
            f"[Plot HW] {ticker} - No HW confluence data found in storage. "
            "Computing levels now..."
        )
        #print(f"⚠ No HW confluence levels found for {ticker}. Computing now...")
        
        # Ensure daily data is available
        try:
            logging.info(f"[Plot HW] {ticker} - Downloading daily data (1d, 1h, 4h)...")
            download_daily_all([ticker])
            logging.info(f"[Plot HW] {ticker} - Daily data downloaded")
        except Exception as e:
            logging.error(f"[Plot HW] {ticker} - Failed to download daily data: {e}")
            # print(f"✗ Error downloading daily data for {ticker}: {e}")
            # print("Displaying chart without HW levels.")
            hw_levels = {}
        
        # Compute HW confluence levels
        if not hw_levels:  # Only if download succeeded
            try:
                logging.info(f"[Plot HW] {ticker} - Computing HW confluence levels...")
                hw_levels = compute_hw_confluence_levels(ticker)
                store_hw_confluence(ticker, hw_levels)
                logging.info(f"[Plot HW] {ticker} - HW confluence levels computed and stored")
                #print(f"✓ HW confluence levels computed for {ticker}")
            except Exception as e:
                logging.error(f"[Plot HW] {ticker} - Failed to compute HW levels: {e}", exc_info=True)
                # print(f"✗ Error computing HW levels for {ticker}: {e}")
                # print("Displaying chart without HW levels.")
                hw_levels = {}
    else:
        logging.info(f"[Plot HW] {ticker} - HW confluence data loaded from storage")
    
    # Extract levels for each timeframe
    levels_1h = hw_levels.get("1h", {"highs": [], "lows": []})
    levels_4h = hw_levels.get("4h", {"highs": [], "lows": []})
    levels_1d = hw_levels.get("1d", {"highs": [], "lows": []})
    
    logging.info(
        f"[Plot HW] {ticker} - 1h: {len(levels_1h['highs'])} highs, {len(levels_1h['lows'])} lows | "
        f"4h: {len(levels_4h['highs'])} highs, {len(levels_4h['lows'])} lows | "
        f"1d: {len(levels_1d['highs'])} highs, {len(levels_1d['lows'])} lows"
    )
    
    # ── 3. Setup figure and axes ──
    if show_volume:
        fig, (ax_price, ax_vol) = plt.subplots(
            2, 1, 
            figsize=(16, 9),
            gridspec_kw={'height_ratios': [3, 1]},
            sharex=True
        )
    else:
        fig, ax_price = plt.subplots(figsize=(16, 7))
        ax_vol = None
    
    fig.patch.set_facecolor("#0f0f0f")
    ax_price.set_facecolor("#141414")
    
    last_updated = hw_levels.get("last_updated", "N/A")
    fig.suptitle(
        f"{ticker}  —  7-Day 15min Chart with HW Confluence Levels\n"
        f"Levels updated: {last_updated}",
        fontsize=13, 
        color="#e0e0e0", 
        fontweight="bold"
    )
    
    # ── 4. Plot candlesticks ──
    _plot_candlesticks(ax_price, df)
    
    # ── 5. Plot HW confluence levels ──
    _plot_hw_levels(ax_price, levels_1h, "1h", "#2196F3", "--", 1.0)  # Blue dashed
    _plot_hw_levels(ax_price, levels_4h, "4h", "#FF9800", "-", 1.3)   # Orange solid
    _plot_hw_levels(ax_price, levels_1d, "1d", "#F44336", "-", 1.8)   # Red thick
    
    # ── 6. Plot volume ──
    if show_volume and ax_vol is not None:
        _plot_volume(ax_vol, df)
    
    # ── 7. Format axes ──
    _format_axes(ax_price, ax_vol, df)
    
    # ── 8. Add legend ──
    _add_legend(ax_price)
    
    plt.tight_layout()
    plt.show()
    
    logging.info(f"[Plot HW] {ticker} - Chart displayed")


# =========================================================
# HELPER FUNCTIONS
# =========================================================

def _plot_candlesticks(ax: plt.Axes, df: pd.DataFrame) -> None:
    """Plot candlesticks using vectorized rendering."""
    
    BULL_C = "#26a69a"
    BEAR_C = "#ef5350"
    
    opens = df["Open"].to_numpy()
    highs = df["High"].to_numpy()
    lows = df["Low"].to_numpy()
    closes = df["Close"].to_numpy()
    x_vals = np.arange(len(df))
    
    # Determine bull/bear candles
    bull_mask = closes >= opens
    body_lo = np.where(bull_mask, opens, closes)
    body_hi = np.where(bull_mask, closes, opens)
    body_h = np.where(
        body_hi - body_lo > 0,
        body_hi - body_lo,
        (highs - lows) * 0.001  # Doji guard
    )
    
    bull_idx = x_vals[bull_mask]
    bear_idx = x_vals[~bull_mask]
    
    # ── Wicks via LineCollection ──
    wick_segs = [[(i, lows[i]), (i, highs[i])] for i in x_vals]
    wick_cols = [BULL_C if bull_mask[i] else BEAR_C for i in x_vals]
    ax.add_collection(
        LineCollection(wick_segs, colors=wick_cols, linewidths=0.8, zorder=2)
    )
    
    # ── Bodies via PatchCollection ──
    bull_patches = [
        Rectangle((i - 0.35, body_lo[i]), 0.70, body_h[i]) 
        for i in bull_idx
    ]
    bear_patches = [
        Rectangle((i - 0.35, body_lo[i]), 0.70, body_h[i]) 
        for i in bear_idx
    ]
    
    if bull_patches:
        ax.add_collection(
            PatchCollection(
                bull_patches, 
                facecolor=BULL_C,
                edgecolor=BULL_C, 
                linewidth=0.4, 
                zorder=3
            )
        )
    if bear_patches:
        ax.add_collection(
            PatchCollection(
                bear_patches, 
                facecolor=BEAR_C,
                edgecolor=BEAR_C, 
                linewidth=0.4, 
                zorder=3
            )
        )


def _plot_hw_levels(
    ax: plt.Axes,
    levels: dict,
    timeframe: str,
    color: str,
    linestyle: str,
    linewidth: float,
) -> None:
    """Plot HW confluence levels for a specific timeframe."""
    
    if not levels:
        return
    
    highs = levels.get("highs", [])
    lows = levels.get("lows", [])
    
    # Plot resistance levels (highs)
    for price in highs:
        ax.axhline(
            price,
            color=color,
            linestyle=linestyle,
            linewidth=linewidth,
            alpha=0.75,
            zorder=10,
            label=f"{timeframe} Resistance" if price == highs[0] else ""
        )
        ax.text(
            0, price,
            f" {timeframe}R {price:.2f}",
            color=color,
            fontsize=7,
            va="bottom",
            ha="left",
            zorder=11,
            bbox=dict(
                boxstyle="round,pad=0.3",
                facecolor="#1e1e1e",
                edgecolor=color,
                alpha=0.7,
                linewidth=0.6
            )
        )
    
    # Plot support levels (lows)
    for price in lows:
        ax.axhline(
            price,
            color=color,
            linestyle=linestyle,
            linewidth=linewidth,
            alpha=0.75,
            zorder=10,
            label=f"{timeframe} Support" if price == lows[0] else ""
        )
        ax.text(
            0, price,
            f" {timeframe}S {price:.2f}",
            color=color,
            fontsize=7,
            va="top",
            ha="left",
            zorder=11,
            bbox=dict(
                boxstyle="round,pad=0.3",
                facecolor="#1e1e1e",
                edgecolor=color,
                alpha=0.7,
                linewidth=0.6
            )
        )


def _plot_volume(ax: plt.Axes, df: pd.DataFrame) -> None:
    """Plot volume bars."""
    
    BULL_C = "#26a69a"
    BEAR_C = "#ef5350"
    
    volumes = df["Volume"].to_numpy()
    closes = df["Close"].to_numpy()
    opens = df["Open"].to_numpy()
    x_vals = np.arange(len(df))
    
    colors = [BULL_C if closes[i] >= opens[i] else BEAR_C for i in x_vals]
    
    ax.bar(
        x_vals,
        volumes,
        width=0.7,
        color=colors,
        alpha=0.6,
        zorder=2
    )
    
    ax.set_facecolor("#141414")
    ax.set_ylabel("Volume", color="#e0e0e0", fontsize=9)
    ax.tick_params(axis="y", colors="#e0e0e0", labelsize=8)
    ax.grid(True, alpha=0.15, color="#555555", linestyle="--", linewidth=0.5)
    
    # Format volume numbers
    ax.yaxis.set_major_formatter(
        plt.FuncFormatter(lambda x, p: f"{x/1e6:.1f}M" if x >= 1e6 else f"{x/1e3:.0f}K")
    )


def _format_axes(ax_price: plt.Axes, ax_vol: plt.Axes | None, df: pd.DataFrame) -> None:
    """Format axes with labels, grids, and ticks."""
    
    # Price axis
    ax_price.set_ylabel("Price (₹)", color="#e0e0e0", fontsize=10, fontweight="bold")
    ax_price.tick_params(axis="both", colors="#e0e0e0", labelsize=8)
    ax_price.grid(True, alpha=0.20, color="#555555", linestyle="--", linewidth=0.5)
    
    for spine in ax_price.spines.values():
        spine.set_edgecolor("#333333")
    
    # X-axis with datetime labels
    target_ax = ax_vol if ax_vol is not None else ax_price
    
    n_ticks = min(12, len(df))
    tick_pos = np.linspace(0, len(df) - 1, n_ticks, dtype=int)
    tick_labels = [
        df.index[i].strftime("%d %b\n%H:%M") 
        for i in tick_pos
    ]
    
    target_ax.set_xticks(tick_pos)
    target_ax.set_xticklabels(tick_labels, fontsize=7, color="#e0e0e0")
    target_ax.set_xlabel("Date & Time (IST)", color="#e0e0e0", fontsize=9)
    
    if ax_vol is not None:
        for spine in ax_vol.spines.values():
            spine.set_edgecolor("#333333")


def _add_legend(ax: plt.Axes) -> None:
    """Add legend explaining the HW confluence levels."""
    
    legend_elements = [
        mpatches.Patch(
            facecolor="none",
            edgecolor="#2196F3",
            linestyle="--",
            linewidth=1.0,
            label="1h HW Levels"
        ),
        mpatches.Patch(
            facecolor="none",
            edgecolor="#FF9800",
            linestyle="-",
            linewidth=1.3,
            label="4h HW Levels"
        ),
        mpatches.Patch(
            facecolor="none",
            edgecolor="#F44336",
            linestyle="-",
            linewidth=1.8,
            label="1d HW Levels"
        ),
    ]
    
    ax.legend(
        handles=legend_elements,
        loc="upper right",
        fontsize=8,
        framealpha=0.8,
        facecolor="#1e1e1e",
        edgecolor="#555555"
    )


# =========================================================
# TRAIL RUN
# =========================================================

if __name__ == "__main__":
    import sys
    
    # Setup basic logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s"
    )
    
    # Test with a ticker
    if len(sys.argv) > 1:
        ticker = sys.argv[1]
    else:
        ticker = "GREAVESCOT.NS"
        # print(f"Usage: python Plot_HW_Levels.py <TICKER>")
        # print(f"Using default ticker: {ticker}\n")
    
    #print(f"Plotting {ticker}...")
    plot_hw_confluence_chart(ticker, days=7, show_volume=True)
