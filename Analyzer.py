import time
import logging
from datetime import datetime, time as dtime

from dotenv import load_dotenv
load_dotenv()

from Data_Manager import *
from Dependencies.Utils import *
from Strategy import *
from StrategyEngine import run_user_strategies

# ── Set to True to bypass the market-hours check during testing ──────────
TESTING = False

_MARKET_START = dtime(9, 30)
_MARKET_END   = dtime(14, 45)


def _in_market_hours() -> bool:
    """Returns True if current time is between 09:30 and 14:45."""
    return _MARKET_START <= datetime.now().time() <= _MARKET_END


def Analyzer(tickers):

    if not TESTING and not _in_market_hours():
        logging.info(
            f"[Analyzer] Skipped — outside market hours "
            f"({_MARKET_START.strftime('%H:%M')}–{_MARKET_END.strftime('%H:%M')}). "
            f"Set TESTING=True to bypass."
        )
        wait_until_next_candle("15m")
        return

    start = time.perf_counter()
    Download(tickers)
    end = time.perf_counter()
    write("T(N).txt", f"{datetime.now().strftime('%H:%M:%S')},{end - start:.2f}\n")

    # FIX #16 — wrap each ticker individually so one crash doesn't abort the loop
    for ticker in tickers:
        try:
            Regression(ticker)
        except Exception as exc:
            logging.error(f"[Analyzer] Regression({ticker}) failed: {exc}", exc_info=True)
        try:
            ConsolidationBreakout(ticker)
        except Exception as exc:
            logging.error(f"[Analyzer] ConsolidationBreakout({ticker}) failed: {exc}", exc_info=True)
        try:
            Liquid(ticker)
        except Exception as exc:
            logging.error(f"[Analyzer] Liquid({ticker}) failed: {exc}", exc_info=True)
    #     try:
    #         FiveEMA(ticker)
    #     except Exception as exc:
    #         logging.error(f"[Analyzer] FiveEMA({ticker}) failed: {exc}", exc_info=True)
    #     try:
    #         Ranges(ticker)
    #     except Exception as exc:
    #         logging.error(f"[Analyzer] Ranges({ticker}) failed: {exc}", exc_info=True)
    #     try:
    #         Pump(ticker)
    #     except Exception as exc:
    #         logging.error(f"[Analyzer] Pump({ticker}) failed: {exc}", exc_info=True)
    #     try:
    #         HW_Confluence(ticker)
    #     except Exception as exc:
    #         logging.error(f"[Analyzer] HW_Confluence({ticker}) failed: {exc}", exc_info=True)
    #     try:
    #         OpeningSweep(ticker)
    #     except Exception as exc:
    #         logging.error(f"[Analyzer] OpeningSweep({ticker}) failed: {exc}", exc_info=True)

    # scan_breakouts(tickers)

    # ── User-defined strategies (legacy Streamlit dashboard) ──────────────
    try:
        run_user_strategies(tickers)
    except Exception as exc:
        logging.error(f"[Analyzer] run_user_strategies failed: {exc}", exc_info=True)

    # ── User-app strategies (multi-user web app) ───────────────────────────
    try:
        from UserApp.backend.runner import run_user_app_strategies
        run_user_app_strategies(tickers)
    except Exception as exc:
        logging.error(f"[Analyzer] run_user_app_strategies failed: {exc}", exc_info=True)

    wait_until_next_candle("15m")
