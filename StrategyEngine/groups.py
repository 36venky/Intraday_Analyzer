"""
StrategyEngine/groups.py
=========================
Stock group resolver — maps a group name to a list of NSE ticker symbols.

Groups
------
  ALL           → all active tickers from tickers.json
  NIFTY50       → hardcoded list of 50 Nifty 50 constituents
  NIFTY100      → Nifty 50 + Nifty Next 50
  MIDCAP150     → Nifty Midcap 150 constituents
  SMALLCAP      → Small cap symbols from tickers.json (price < 500 not feasible
                  without live data; use sector tag instead)
  SECTOR_IT     → IT sector tickers
  SECTOR_BANK   → Banking sector tickers
  SECTOR_PHARMA → Pharma sector tickers
  SECTOR_AUTO   → Auto sector tickers
  SECTOR_ENERGY → Energy sector tickers
  CUSTOM        → user-supplied comma-separated list (passed as extra arg)
"""

import logging
from typing import Optional

import sys, os
_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from Data_Manager.tickers import get_all_tickers

# =========================================================
# NIFTY 50 — hardcoded (constituents as of mid-2025)
# =========================================================

NIFTY50 = [
    "RELIANCE.NS", "TCS.NS", "HDFCBANK.NS", "INFY.NS", "ICICIBANK.NS",
    "HINDUNILVR.NS", "ITC.NS", "SBIN.NS", "BHARTIARTL.NS", "KOTAKBANK.NS",
    "LT.NS", "AXISBANK.NS", "ASIANPAINT.NS", "MARUTI.NS", "BAJFINANCE.NS",
    "TITAN.NS", "NESTLEIND.NS", "ULTRACEMCO.NS", "WIPRO.NS", "HCLTECH.NS",
    "SUNPHARMA.NS", "POWERGRID.NS", "NTPC.NS", "ONGC.NS", "TECHM.NS",
    "COALINDIA.NS", "INDUSINDBK.NS", "BAJAJFINSV.NS", "DIVISLAB.NS", "GRASIM.NS",
    "ADANIENT.NS", "ADANIPORTS.NS", "CIPLA.NS", "EICHERMOT.NS", "HEROMOTOCO.NS",
    "HINDALCO.NS", "DRREDDY.NS", "JSWSTEEL.NS", "TATACONSUM.NS", "TATAMOTORS.NS",
    "TATASTEEL.NS", "UPL.NS", "BPCL.NS", "APOLLOHOSP.NS", "BRITANNIA.NS",
    "SBILIFE.NS", "HDFCLIFE.NS", "SHREECEM.NS", "M&M.NS", "TATAPOWER.NS",
]

# =========================================================
# NIFTY NEXT 50 (approximate — adjust as needed)
# =========================================================

NIFTY_NEXT50 = [
    "DABUR.NS", "MARICO.NS", "PIDILITIND.NS", "BERGEPAINT.NS", "HAVELLS.NS",
    "SIEMENS.NS", "ICICIGI.NS", "GODREJCP.NS", "COLPAL.NS", "MCDOWELL-N.NS",
    "AMBUJACEM.NS", "ACC.NS", "INDUSTOWER.NS", "BANKBARODA.NS", "CANBK.NS",
    "DLF.NS", "NAUKRI.NS", "IRCTC.NS", "PIIND.NS", "TRENT.NS",
    "VEDL.NS", "SAIL.NS", "TORNTPHARM.NS", "ZYDUSLIFE.NS", "LUPIN.NS",
    "BIOCON.NS", "PEL.NS", "MUTHOOTFIN.NS", "CHOLAFIN.NS", "SBICARD.NS",
    "INDIGO.NS", "CGPOWER.NS", "ABB.NS", "CUMMINSIND.NS", "THERMAX.NS",
    "APLAPOLLO.NS", "POLYCAB.NS", "TATAELXSI.NS", "PERSISTENT.NS", "COFORGE.NS",
    "MPHASIS.NS", "LTIM.NS", "OFSS.NS", "JUBLFOOD.NS", "ZOMATO.NS",
    "NYKAA.NS", "PAYTM.NS", "POLICYBZR.NS", "DMART.NS", "LICI.NS",
]

# =========================================================
# MIDCAP 150 (subset — add more as needed)
# =========================================================

MIDCAP150 = [
    "IDFC.NS", "IDFCFIRSTB.NS", "FEDERALBNK.NS", "KARURVYSYA.NS", "SOUTHBANK.NS",
    "RBLBANK.NS", "DCBBANK.NS", "BANDHANBNK.NS", "AUBANK.NS", "EQUITASBNK.NS",
    "ABCAPITAL.NS", "ANGELONE.NS", "MOTILALOFS.NS", "5PAISA.NS", "IIFL.NS",
    "MANAPPURAM.NS", "CREDITACC.NS", "SPANDANA.NS", "UJJIVANSF.NS", "AROHA.NS",
    "INOXGREEN.NS", "SUZLON.NS", "SJVN.NS", "NHPC.NS", "IREDA.NS",
    "CESC.NS", "TORNTPOWER.NS", "JPPOWER.NS", "RPOWER.NS", "PTC.NS",
    "GLENMARK.NS", "ALKEM.NS", "AUROPHARMA.NS", "IPCALAB.NS", "NATCOPHARM.NS",
    "GRANULES.NS", "LAURUSLABS.NS", "AAVAS.NS", "CANFINHOME.NS", "HOMEFIRST.NS",
    "KPRMILL.NS", "PAGEIND.NS", "RAYMOND.NS", "ABFRL.NS", "VEDANT.NS",
    "TATATECH.NS", "TANLA.NS", "NEWGEN.NS", "MASPTOP50.NS", "RAINBOW.NS",
]

# =========================================================
# SECTOR GROUPS
# =========================================================

SECTOR_IT = [
    "TCS.NS", "INFY.NS", "WIPRO.NS", "HCLTECH.NS", "TECHM.NS",
    "LTIM.NS", "MPHASIS.NS", "COFORGE.NS", "PERSISTENT.NS", "OFSS.NS",
    "TATAELXSI.NS", "NIIT.NS", "TANLA.NS", "NEWGEN.NS", "MASPTOP50.NS",
]

SECTOR_BANK = [
    "HDFCBANK.NS", "ICICIBANK.NS", "SBIN.NS", "KOTAKBANK.NS", "AXISBANK.NS",
    "INDUSINDBK.NS", "BANKBARODA.NS", "CANBK.NS", "FEDERALBNK.NS", "IDFCFIRSTB.NS",
    "BANDHANBNK.NS", "AUBANK.NS", "RBLBANK.NS", "KARURVYSYA.NS",
]

SECTOR_PHARMA = [
    "SUNPHARMA.NS", "CIPLA.NS", "DRREDDY.NS", "DIVISLAB.NS", "BIOCON.NS",
    "LUPIN.NS", "TORNTPHARM.NS", "ALKEM.NS", "AUROPHARMA.NS", "GLENMARK.NS",
    "IPCALAB.NS", "NATCOPHARM.NS", "GRANULES.NS", "LAURUSLABS.NS", "ZYDUSLIFE.NS",
]

SECTOR_AUTO = [
    "MARUTI.NS", "TATAMOTORS.NS", "M&M.NS", "HEROMOTOCO.NS", "EICHERMOT.NS",
    "BAJAJ-AUTO.NS", "TVSMOTORS.NS", "ASHOKLEY.NS", "TVSMOTOR.NS", "ESCORTS.NS",
]

SECTOR_ENERGY = [
    "RELIANCE.NS", "ONGC.NS", "BPCL.NS", "NTPC.NS", "POWERGRID.NS",
    "TATAPOWER.NS", "COALINDIA.NS", "ADANIGREEN.NS", "INOXGREEN.NS", "SJVN.NS",
    "NHPC.NS", "IREDA.NS", "SUZLON.NS", "TORNTPOWER.NS", "CESC.NS",
]

# =========================================================
# GROUP REGISTRY
# =========================================================

_GROUP_REGISTRY: dict[str, list[str]] = {
    "ALL"            : [],       # populated at runtime from tickers.json
    "NIFTY50"        : NIFTY50,
    "NIFTY100"       : NIFTY50 + NIFTY_NEXT50,
    "MIDCAP150"      : MIDCAP150,
    "SECTOR_IT"      : SECTOR_IT,
    "SECTOR_BANK"    : SECTOR_BANK,
    "SECTOR_PHARMA"  : SECTOR_PHARMA,
    "SECTOR_AUTO"    : SECTOR_AUTO,
    "SECTOR_ENERGY"  : SECTOR_ENERGY,
}

# Human-readable labels for the UI dropdown
GROUP_LABELS: dict[str, str] = {
    "ALL"           : "All Tickers",
    "NIFTY50"       : "Nifty 50",
    "NIFTY100"      : "Nifty 100",
    "MIDCAP150"     : "Midcap 150",
    "SECTOR_IT"     : "IT Sector",
    "SECTOR_BANK"   : "Banking Sector",
    "SECTOR_PHARMA" : "Pharma Sector",
    "SECTOR_AUTO"   : "Auto Sector",
    "SECTOR_ENERGY" : "Energy Sector",
    "CUSTOM"        : "Custom List",
}


# =========================================================
# PUBLIC API
# =========================================================

def get_tickers_for_group(
    group      : str,
    custom_list: Optional[str] = None,
) -> list[str]:
    """
    Resolve a group name to a list of NSE ticker symbols.

    Parameters
    ----------
    group       : one of the keys in GROUP_LABELS
    custom_list : comma-separated symbols (only used when group == "CUSTOM")

    Returns
    -------
    list of ".NS" suffixed ticker symbols
    """
    if group == "ALL":
        return get_all_tickers()

    if group == "CUSTOM":
        if not custom_list:
            logging.warning("[Groups] CUSTOM group selected but no custom_list provided.")
            return []
        tickers = [
            t.strip().upper() + (".NS" if not t.strip().upper().endswith(".NS") else "")
            for t in custom_list.split(",")
            if t.strip()
        ]
        logging.info(f"[Groups] CUSTOM → {len(tickers)} tickers.")
        return tickers

    tickers = _GROUP_REGISTRY.get(group, [])
    if not tickers:
        logging.warning(f"[Groups] Unknown group '{group}' — falling back to ALL.")
        return get_all_tickers()

    logging.info(f"[Groups] '{group}' → {len(tickers)} tickers.")
    return tickers


def available_groups() -> list[str]:
    """Return list of all available group keys."""
    return list(GROUP_LABELS.keys())


# =========================================================
# TRAIL RUN
# =========================================================

if __name__ == "__main__":
    for group in available_groups():
        tickers = get_tickers_for_group(group)
        print(f"{GROUP_LABELS[group]:<25} → {len(tickers)} tickers")

    print("\nCustom list test:")
    custom = get_tickers_for_group("CUSTOM", "IRCTC, TCS, RELIANCE")
    print(custom)
