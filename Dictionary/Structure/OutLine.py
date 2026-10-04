import numpy as np
import pandas as pd


# =========================================================
# OUTLINE
# Traces the skeletal shape of the close (or any price
# column) by reducing the series to only its directional
# turning points — peaks and troughs — while eliminating
# "flat" moves smaller than `min_move`.
# =========================================================


def price_outline(
    df: pd.DataFrame,
    column: str = "Close",
    min_move: float = 0.0,
) -> list[dict]:
    """
    Sketch the outline of a price/close series.

    The outline is the minimal set of points that preserves the
    *shape* of the price curve — every direction change is kept,
    every interior point within the same run is dropped.

    Algorithm
    ---------
    1. Scan `column` left-to-right.
    2. Accumulate the current directional run (up or down).
    3. When price reverses AND the reversal magnitude exceeds
       `min_move`, seal the run's extreme as an outline node.
    4. The first and last bars are always included.

    Parameters
    ----------
    df       : OHLCV DataFrame with a DatetimeIndex.
    column   : Column to outline (default ``"Close"``).
               Accepts ``"High"``, ``"Low"``, ``"Open"`` as well.
    min_move : Minimum *relative* price change (0.0 – 1.0) required
               for a reversal to be recorded.
               ``0.0`` (default) → every direction change is kept.
               ``0.002`` → only reversals ≥ 0.2 % are kept.

    Returns
    -------
    List of dicts, one per outline node::

        [
            {
                "index"    : int,            # integer position in df
                "timestamp": pd.Timestamp,   # original index label
                "price"    : float,          # rounded to 2 dp
                "type"     : "peak" | "trough" | "start" | "end",
            },
            ...
        ]

    The list is always non-empty for a df with ≥ 1 row.
    """
    if df.empty:
        return []

    series: np.ndarray = df[column].to_numpy(dtype=float)
    timestamps         = df.index
    n                  = len(series)

    if n == 1:
        return [
            {
                "index"    : 0,
                "timestamp": timestamps[0],
                "price"    : round(float(series[0]), 2),
                "type"     : "start",
            }
        ]

    # ── strip leading NaNs ───────────────────────────────
    start_i = 0
    while start_i < n and np.isnan(series[start_i]):
        start_i += 1

    if start_i >= n - 1:
        return []

    # ── direction tracking ───────────────────────────────
    # direction : +1 = rising run, -1 = falling run, 0 = not yet set
    nodes: list[dict] = []
    direction    = 0
    run_extreme_i = start_i          # index of the extreme of the current run

    def _add(i: int, label: str) -> None:
        nodes.append(
            {
                "index"    : i,
                "timestamp": timestamps[i],
                "price"    : round(float(series[i]), 2),
                "type"     : label,
            }
        )

    _add(start_i, "start")

    for i in range(start_i + 1, n):
        v = series[i]
        if np.isnan(v):
            continue

        ref = series[run_extreme_i]
        delta = v - ref
        rel   = abs(delta) / ref if ref != 0 else 0.0

        if direction == 0:
            # No run established yet — set from first move
            if delta > 0:
                direction = +1
                run_extreme_i = i
            elif delta < 0:
                direction = -1
                run_extreme_i = i
            # flat → keep waiting
            continue

        if direction == +1:
            if v >= series[run_extreme_i]:
                # Still rising — extend the peak candidate
                run_extreme_i = i
            else:
                # Potential reversal downward
                rev_rel = abs(v - series[run_extreme_i]) / series[run_extreme_i] if series[run_extreme_i] != 0 else 0.0
                if rev_rel >= min_move:
                    _add(run_extreme_i, "peak")
                    direction     = -1
                    run_extreme_i = i

        else:  # direction == -1
            if v <= series[run_extreme_i]:
                # Still falling — extend the trough candidate
                run_extreme_i = i
            else:
                # Potential reversal upward
                rev_rel = abs(v - series[run_extreme_i]) / series[run_extreme_i] if series[run_extreme_i] != 0 else 0.0
                if rev_rel >= min_move:
                    _add(run_extreme_i, "trough")
                    direction     = +1
                    run_extreme_i = i

    # ── always close with the final extreme ──────────────
    last_label = "end"
    if nodes and nodes[-1]["index"] != run_extreme_i:
        _add(run_extreme_i, last_label)
    elif nodes and nodes[-1]["index"] == run_extreme_i:
        # Update the label of the last node to "end"
        nodes[-1]["type"] = last_label

    return nodes


# =========================================================
# CONVENIENCE: outline as a DataFrame
# =========================================================

def outline_dataframe(
    df: pd.DataFrame,
    column: str = "Close",
    min_move: float = 0.0,
) -> pd.DataFrame:
    """
    Same as :func:`price_outline` but returns a tidy DataFrame
    with columns ``["index", "timestamp", "price", "type"]``
    indexed by the original integer position.
    """
    nodes = price_outline(df, column=column, min_move=min_move)
    if not nodes:
        return pd.DataFrame(columns=["index", "timestamp", "price", "type"])
    return pd.DataFrame(nodes).set_index("index")


# =========================================================
# PLOT
# =========================================================

def plot_outline(
    df: pd.DataFrame,
    column: str = "Close",
    min_move: float = 0.0,
    ticker: str = "",
) -> None:
    """
    Overlay the price outline on a raw close-price line chart.

    Dark theme consistent with the rest of the project.

    Parameters
    ----------
    df       : OHLCV DataFrame.
    column   : Price column to outline.
    min_move : Passed through to :func:`price_outline`.
    ticker   : Label for the chart title.
    """
    import matplotlib.pyplot as plt

    nodes = price_outline(df, column=column, min_move=min_move)
    if not nodes:
        print("No outline nodes — empty or all-NaN data.")
        return

    x_all   = np.arange(len(df))
    y_all   = df[column].to_numpy(dtype=float)

    out_x   = [n["index"] for n in nodes]
    out_y   = [n["price"] for n in nodes]
    types   = [n["type"]  for n in nodes]

    # colour per node type
    type_colours = {
        "peak"  : "#ef5350",
        "trough": "#26a69a",
        "start" : "#ffffff",
        "end"   : "#ffffff",
    }

    fig, ax = plt.subplots(figsize=(16, 6))
    fig.patch.set_facecolor("#0f0f0f")
    ax.set_facecolor("#141414")
    fig.suptitle(
        f"{ticker}  —  Price Outline  ({column})" + (f"  min_move={min_move:.3%}" if min_move else ""),
        fontsize=13, color="#e0e0e0", fontweight="bold",
    )

    # Raw price — faint background
    ax.plot(x_all, y_all, color="#555555", lw=0.8, alpha=0.6, label=f"{column} (raw)", zorder=2)

    # Outline skeleton
    ax.plot(out_x, out_y, color="#b0bec5", lw=1.6, alpha=0.9,
            label="Outline", zorder=3)

    # Node markers
    for n in nodes:
        clr = type_colours.get(n["type"], "#ffffff")
        ax.scatter(n["index"], n["price"], color=clr, s=55, zorder=5)
        va  = "bottom" if n["type"] == "peak"   else "top"
        pad = 6        if n["type"] == "peak"   else -6
        ax.annotate(
            f"{n['price']:.2f}",
            xy=(n["index"], n["price"]),
            xytext=(0, pad), textcoords="offset points",
            ha="center", fontsize=6.5, color=clr, alpha=0.85, zorder=6,
        )

    # X-axis timestamps
    n_ticks  = min(12, len(df))
    tick_pos = np.linspace(0, len(df) - 1, n_ticks, dtype=int)
    tick_lbl = [df.index[i].strftime("%d %b\n%H:%M") for i in tick_pos]
    ax.set_xticks(tick_pos)
    ax.set_xticklabels(tick_lbl, fontsize=7, color="#aaaaaa")
    ax.set_xlim(-1, len(df) + 1)

    ax.tick_params(axis="y", colors="#aaaaaa", labelsize=8)
    ax.set_ylabel(column, color="#aaaaaa", fontsize=9)
    ax.grid(True, alpha=0.10, color="#444444", linewidth=0.5)
    for spine in ax.spines.values():
        spine.set_edgecolor("#333333")

    import matplotlib.patches as mpatches
    legend_handles = [
        mpatches.Patch(color="#555555", alpha=0.6, label=f"{column} (raw)"),
        mpatches.Patch(color="#b0bec5", alpha=0.9, label="Outline"),
        mpatches.Patch(color="#ef5350", label="Peak"),
        mpatches.Patch(color="#26a69a", label="Trough"),
    ]
    ax.legend(handles=legend_handles, fontsize=8,
              facecolor="#1e1e1e", edgecolor="#444444",
              labelcolor="#e0e0e0", loc="upper left")

    plt.tight_layout()
    plt.show()


# =========================================================
# TRAIL RUN
# =========================================================

if __name__ == "__main__":
    from Data_Manager import Download
    from Data_Manager.data import get_data

    tickers = ["PURVA.NS"]
    Download(tickers, "3d")

    for ticker in tickers:
        df = get_data(ticker, "15m")
        if df is None or df.empty:
            print(f"{ticker} — no data.")
            continue

        nodes = price_outline(df, column="Close", min_move=0.002)

        plot_outline(df, column="Close", min_move=0.002, ticker=ticker)
