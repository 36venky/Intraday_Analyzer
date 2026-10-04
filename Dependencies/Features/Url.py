"""
Features/Url.py
===============
FIX #17 — yf.Ticker(symbol).info was called on-demand (live HTTP
           every time). Company names don't change intraday; they are
           now cached in a JSON file so the HTTP call happens at most
           once per symbol across all sessions.
"""

import json
import logging
import os
import re
import yfinance as yf

_HERE       = os.path.dirname(os.path.abspath(__file__))
_ROOT       = os.path.abspath(os.path.join(_HERE, "..", ".."))
_CACHE_PATH = os.path.join(_ROOT, "Data_Sets", "company_names.json")


# =========================================================
# CACHE HELPERS
# =========================================================

def _load_cache() -> dict[str, str]:
    if os.path.exists(_CACHE_PATH):
        try:
            with open(_CACHE_PATH, encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            pass
    return {}


def _save_cache(cache: dict[str, str]) -> None:
    os.makedirs(os.path.dirname(_CACHE_PATH), exist_ok=True)
    with open(_CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(cache, f, indent=2)


# =========================================================
# PUBLIC API
# =========================================================

def get_company_name(symbol: str) -> str:
    """
    Return company name for *symbol*.
    Uses a persistent JSON cache — makes a live yfinance call only
    when the symbol has never been looked up before.
    """
    cache = _load_cache()
    if symbol in cache:
        return cache[symbol]

    try:
        info = yf.Ticker(symbol).info
        name = info.get("longName") or info.get("shortName")
        if not name:
            return f"❌ Company name not found for {symbol}"
        cache[symbol] = name
        _save_cache(cache)
        logging.info(f"[Url] Cached company name for {symbol}: {name}")
        return name
    except Exception as e:
        return f"⚠️ Error fetching company name for {symbol}: {e}"


def clean_company_name(name: str) -> str:
    name = name.strip()
    if name.lower().startswith("the "):
        name = name[4:]
    name = re.sub(r'\s+', ' ', name)
    name = name.replace("Limited", "Ltd").replace("limited", "Ltd")
    name = name.replace("Private", "").replace("Pvt", "").strip()
    return name


def get_groww_stock_link(company_name: str) -> str:
    base_url   = "https://groww.in/stocks/"
    clean_name = clean_company_name(company_name)
    slug       = re.sub(r'[^a-zA-Z0-9]+', '-', clean_name.lower()).strip('-')
    return f"{base_url}{slug}"


def get_groww_link_from_symbol(symbol: str) -> str:
    name = get_company_name(symbol)
    if name.startswith(("❌", "⚠️")):
        return name
    return get_groww_stock_link(name)
