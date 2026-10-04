"""
Dashboard/Utils/signals.py
==========================
FIX #19 — This file was an exact duplicate of pages/2_Signals.py and
           contained a rogue top-level st.set_page_config() call that
           would crash Streamlit if ever imported.

This module now provides the shared parse_line() helper used by the
Signals page — keeping the logic in one place.
"""


def parse_line(file: str, parts: list[str]) -> dict | None:
    """
    Parse a comma-split signal line based on the source filename.
    Returns a dict of labeled fields or None if the line is malformed.
    """
    if "Buy" in file or "Sell" in file:
        if len(parts) != 8:
            return None
        keys = ["Ticker", "Price", "DateTime", "Time",
                "Score", "Metric1", "Array", "FinalScore"]

    elif "Invalid" in file:
        if len(parts) != 5:
            return None
        keys = ["Time", "Ticker", "Value1", "Value2", "Array"]

    elif "Smooth" in file:
        if len(parts) != 5:
            return None
        keys = ["Time", "Ticker", "Value", "Score", "SignalType"]

    elif "Reg" in file or "Valid" in file or "Count" in file:
        if len(parts) > 9:
            return None
        keys = ["Time", "Ticker", "Value", "Score", "SignalType",
                "Metric1", "Metric2", "Metric3", "Array"]

    else:
        return None

    return dict(zip(keys, parts))
