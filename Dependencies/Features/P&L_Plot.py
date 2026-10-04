"""
Dependencies/Features/P&L_Plot.py
===================================
FIX #12 — Code was executing at import time (no __main__ guard) and
           had a hardcoded filename with a specific date range baked in.
           Now wrapped in main() and the file path is parameterised.
"""

import pandas as pd
import matplotlib.pyplot as plt
import os


def plot_pnl(file_path: str) -> None:
    """
    Generate three P&L charts from a Groww-style Excel report.

    Parameters
    ----------
    file_path : path to the .xlsx file exported from Groww
    """
    if not os.path.exists(file_path):
        print(f"❌ File not found: {file_path}")
        return

    df = pd.read_excel(file_path)
    df.columns = df.columns.str.strip()
    df['Sell date'] = pd.to_datetime(df['Sell date'], dayfirst=True)
    df = df.sort_values('Sell date')

    # ---------- Chart 1: Bar by stock ----------
    colors = ['green' if p >= 0 else 'red' for p in df['Realised P&L']]
    plt.figure(figsize=(14, 7))
    bars = plt.bar(df['Stock name'], df['Realised P&L'], color=colors)
    plt.axhline(y=0, linestyle='--', linewidth=1)
    for bar in bars:
        h = bar.get_height()
        plt.text(bar.get_x() + bar.get_width() / 2, h, f'{h:.0f}',
                 ha='center', va='bottom' if h >= 0 else 'top', fontsize=8)
    plt.title('Realised P&L by Stock', fontsize=14)
    plt.xlabel('Stock'); plt.ylabel('Profit / Loss (₹)')
    plt.xticks(rotation=45, ha='right')
    plt.grid(axis='y', alpha=0.3)
    plt.tight_layout(); plt.show()

    # ---------- Chart 2: Cumulative curve ----------
    df['Cumulative P&L'] = df['Realised P&L'].cumsum()
    plt.figure(figsize=(12, 6))
    plt.plot(df['Sell date'], df['Cumulative P&L'],
             marker='o', color='blue', linewidth=2, label='Cumulative P&L')
    plt.fill_between(df['Sell date'], df['Cumulative P&L'], 0,
                     where=df['Cumulative P&L'] >= 0, alpha=0.3, color='green')
    plt.fill_between(df['Sell date'], df['Cumulative P&L'], 0,
                     where=df['Cumulative P&L'] < 0,  alpha=0.3, color='red')
    plt.axhline(0, color='black', linestyle='--')
    plt.title('Cumulative P&L Curve')
    plt.xlabel('Date'); plt.ylabel('Cumulative Profit (₹)')
    plt.grid(True, alpha=0.3); plt.legend(); plt.tight_layout(); plt.show()

    # ---------- Chart 3: Daily ----------
    daily = df.groupby('Sell date')['Realised P&L'].sum().reset_index()
    colors2 = ['green' if p >= 0 else 'red' for p in daily['Realised P&L']]
    net_pnl      = df['Realised P&L'].sum()
    total_trades = len(df)
    winning      = (df['Realised P&L'] > 0).sum()
    losing       = (df['Realised P&L'] < 0).sum()
    accuracy     = winning / total_trades * 100 if total_trades else 0
    capital      = 18_000
    profit_pct   = net_pnl / capital * 100 if capital else 0

    plt.figure(figsize=(12, 6))
    bars2 = plt.bar(daily['Sell date'], daily['Realised P&L'], color=colors2)
    plt.axhline(0, color='black', linestyle='--')
    for bar in bars2:
        h = bar.get_height()
        plt.text(bar.get_x() + bar.get_width() / 2, h, f'{h:.0f}',
                 ha='center', va='bottom' if h >= 0 else 'top', fontsize=8)
    plt.title(f'Daily P&L  |  Net: ₹{net_pnl:,.2f}', fontsize=14)
    plt.xlabel('Date'); plt.ylabel('P&L (₹)')
    plt.grid(axis='y', alpha=0.3); plt.tight_layout(); plt.show()

    print("\n===== Trading Statistics =====")
    print(f"Total Trades    : {total_trades}")
    print(f"Winning Trades  : {winning}")
    print(f"Losing Trades   : {losing}")
    print(f"Accuracy        : {accuracy:.2f}%")
    print(f"Net Profit      : ₹{net_pnl:,.2f}")
    print(f"Capital Deployed: ₹{capital:,.2f}")
    print(f"Profit %        : {profit_pct:.2f}%")


# =========================================================
# TRAIL RUN
# =========================================================

if __name__ == "__main__":
    import glob
    # Find the most recently modified Groww export in the project root
    _ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    candidates = sorted(glob.glob(os.path.join(_ROOT, "*.xlsx")), key=os.path.getmtime)
    if candidates:
        plot_pnl(candidates[-1])
    else:
        print("No .xlsx file found. Pass the file path directly: plot_pnl('path/to/report.xlsx')")