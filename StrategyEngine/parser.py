"""
StrategyEngine/parser.py
========================
Tier 1 — Rule-based plain-text strategy parser.

Takes a user's plain-English strategy description and converts it into
a structured JSON dict that the evaluator understands.

Two-tier design
---------------
  Tier 1 (this file) : rule-based, offline, instant, zero cost.
  Tier 2             : llm_fallback.py — called automatically for any
                       condition that Tier 1 could not resolve.

Output schema
-------------
{
    "name"            : str,
    "conditions"      : [
        {
            "indicator" : str,
            "operator"  : str,
            "value"     : float | str | None,
            "raw_text"  : str,          # original fragment, kept for Tier 2
            "status"    : "parsed" | "failed"
        },
        ...
    ],
    "condition_logic" : "AND" | "OR",
    "signal"          : "BUY" | "SELL" | None,
    "parse_notes"     : [str],          # warnings / info messages
}
"""

import re
import logging
from typing import Optional

from .keywords import (
    OPERATOR_SYNONYMS,
    INDICATOR_MAP,
    SHORTHAND_CONDITIONS,
    ZONE_KEYWORDS,
    LINE_KEYWORDS,
    AND_KEYWORDS,
    OR_KEYWORDS,
    BUY_KEYWORDS,
    SELL_KEYWORDS,
    TIME_SHORTHANDS,
    STOP_WORDS,
)

# =========================================================
# HELPERS
# =========================================================

def _normalise(text: str) -> str:
    """Lowercase, collapse whitespace, strip punctuation except . and %"""
    text = text.lower().strip()
    text = re.sub(r"[^\w\s.\-%]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text


def _extract_number(fragment: str) -> Optional[float]:
    """
    Pull the LAST numeric value (int or float) out of a text fragment.
    Using last match avoids false positives from indicator names like 'r2',
    'ema5', 'ema21' where the digit is part of the name not the threshold.
    """
    matches = re.findall(r"-?\d+\.?\d*", fragment)
    if not matches:
        return None

    # Filter out single digits that are likely part of indicator names
    # e.g. 'r2' → '2', 'ema5' → '5'  — these are not threshold values
    # A threshold is either a decimal (0.90) or a multi-digit integer (70, 150)
    value_matches = [m for m in matches if '.' in m or len(m) >= 2]
    if value_matches:
        return float(value_matches[-1])   # take the LAST valid number
    return None


def _detect_logic(text: str) -> str:
    """
    Scan the full text for OR keywords.
    Default to AND — most trading strategies are AND-based.
    """
    words = set(_normalise(text).split())
    if words & OR_KEYWORDS:
        return "OR"
    return "AND"


def _detect_signal(text: str) -> Optional[str]:
    """Return BUY, SELL, or None from signal keywords in the text."""
    norm = _normalise(text)
    words = set(norm.split())

    # exact word match
    if words & BUY_KEYWORDS:
        return "BUY"
    if words & SELL_KEYWORDS:
        return "SELL"

    # phrase match (e.g. "go long")
    for phrase in BUY_KEYWORDS:
        if phrase in norm:
            return "BUY"
    for phrase in SELL_KEYWORDS:
        if phrase in norm:
            return "SELL"

    return None


def _split_into_fragments(text: str) -> list[str]:
    """
    Split the full strategy text into individual condition fragments.

    Splits on:  'and', 'but', 'or', 'also', 'plus', ',', ';'

    Each fragment should describe one condition.
    Signal keywords (buy/sell) are excluded from fragments.
    Note: 'bearish' and 'bullish' are only removed when they appear ALONE
    at the end as a signal word, not when part of 'bearish candle' etc.
    """
    norm = _normalise(text)

    # Remove ONLY standalone signal words at end of text
    # e.g. ", buy" or ", sell" — not "bearish candle" or "bullish candle"
    norm = re.sub(r"\b(buy|sell|long|short|go long|go short|entry buy|entry sell)\s*$", "", norm).strip()

    # Split on connectors and punctuation
    separators = r"\band\b|\bbut\b|\bor\b|\balso\b|\bplus\b|,|;"
    fragments = re.split(separators, norm)

    # Clean each fragment
    cleaned = []
    for f in fragments:
        f = f.strip()
        if f and len(f) > 2:           # skip empty / noise
            cleaned.append(f)

    return cleaned


# =========================================================
# CORE CONDITION PARSER
# =========================================================

def _parse_fragment(fragment: str) -> dict:
    """
    Try to parse a single condition fragment into a structured dict.

    Resolution order
    ----------------
    1. Shorthand conditions (e.g. "trending", "volume spike")
    2. Time shorthands
    3. Zone keywords
    4. Line interaction keywords (broke above, swept, etc.)
    5. Full numeric condition: indicator + operator + number
    6. Partial match: known indicator but no operator/value → mark failed

    Returns a condition dict with status="parsed" or status="failed".
    """
    norm = fragment.strip().lower()

    # ── 1. Shorthand conditions (exact phrase match) ──────────────
    for phrase, condition in SHORTHAND_CONDITIONS.items():
        if phrase in norm:
            return {**condition, "raw_text": fragment, "status": "parsed"}

    # ── 2. Time shorthands ────────────────────────────────────────
    for phrase, condition in TIME_SHORTHANDS.items():
        if phrase in norm:
            return {**condition, "raw_text": fragment, "status": "parsed"}

    # ── 3. Zone keywords ─────────────────────────────────────────
    for phrase, zone_op in ZONE_KEYWORDS.items():
        if phrase in norm:
            # Try to find which indicator/level it refers to
            indicator = _find_indicator_in_fragment(norm)
            return {
                "indicator" : indicator or "swing_zone",
                "operator"  : zone_op,
                "value"     : None,
                "raw_text"  : fragment,
                "status"    : "parsed",   # swing_zone is a valid default
            }

    # ── 4. Line interaction keywords ──────────────────────────────
    for phrase, line_op in LINE_KEYWORDS.items():
        if phrase in norm:
            indicator = _find_indicator_in_fragment(norm)
            return {
                "indicator" : indicator or "price_level",
                "operator"  : line_op,
                "value"     : None,
                "raw_text"  : fragment,
                "status"    : "parsed" if indicator else "failed",
            }

    # ── 5. Full numeric condition ─────────────────────────────────
    indicator = _find_indicator_in_fragment(norm)
    operator  = _find_operator_in_fragment(norm)
    value     = _extract_number(norm)

    if indicator and operator and value is not None:
        return {
            "indicator" : indicator,
            "operator"  : operator,
            "value"     : value,
            "raw_text"  : fragment,
            "status"    : "parsed",
        }

    # ── 6. Partial match → mark failed for Tier 2 ─────────────────
    reason_parts = []
    if not indicator:
        reason_parts.append("unknown indicator")
    if not operator:
        reason_parts.append("no operator found")
    if value is None:
        reason_parts.append("no numeric value")

    return {
        "indicator" : indicator,
        "operator"  : operator,
        "value"     : value,
        "raw_text"  : fragment,
        "status"    : "failed",
        "reason"    : ", ".join(reason_parts) if reason_parts else "unresolved",
    }


def _find_indicator_in_fragment(norm: str) -> Optional[str]:
    """
    Scan the fragment for the longest matching indicator phrase.
    Longest-first matching avoids 'r2' matching inside 'ema r2 cross'.
    """
    # Sort by length descending so longer phrases match first
    sorted_indicators = sorted(INDICATOR_MAP.keys(), key=len, reverse=True)
    for phrase in sorted_indicators:
        if phrase in norm:
            return INDICATOR_MAP[phrase]
    return None


def _find_operator_in_fragment(norm: str) -> Optional[str]:
    """
    Scan the fragment for the longest matching operator phrase.
    """
    sorted_ops = sorted(OPERATOR_SYNONYMS.keys(), key=len, reverse=True)
    for phrase in sorted_ops:
        if phrase in norm:
            return OPERATOR_SYNONYMS[phrase]
    return None


# =========================================================
# PUBLIC API
# =========================================================

def parse_strategy(
    text        : str,
    name        : str = "Unnamed Strategy",
    auto_fallback: bool = True,
) -> dict:
    """
    Parse a plain-English strategy description into a structured dict.

    Parameters
    ----------
    text          : user's plain-text strategy, e.g.
                    "r2 above 0.90 and volume spike, buy"
    name          : display name for the strategy
    auto_fallback : if True, automatically call llm_fallback for failed
                    conditions (requires GEMINI_API_KEY in .env)

    Returns
    -------
    {
        "name"            : str,
        "conditions"      : [...],
        "condition_logic" : "AND" | "OR",
        "signal"          : "BUY" | "SELL" | None,
        "parse_notes"     : [str],
        "tier"            : "rule_based" | "llm_assisted" | "partial"
    }
    """
    notes: list[str] = []

    # ── Detect logic connector ────────────────────────────
    logic  = _detect_logic(text)
    signal = _detect_signal(text)

    if signal is None:
        notes.append("⚠️ No BUY/SELL signal found. Please include 'buy' or 'sell' in your strategy.")

    # ── Split into fragments ──────────────────────────────
    fragments = _split_into_fragments(text)

    if not fragments:
        return {
            "name"            : name,
            "conditions"      : [],
            "condition_logic" : logic,
            "signal"          : signal,
            "parse_notes"     : ["❌ No conditions found. Please describe at least one condition."],
            "tier"            : "partial",
        }

    # ── Parse each fragment ───────────────────────────────
    conditions = [_parse_fragment(f) for f in fragments]

    # ── Count results ─────────────────────────────────────
    parsed_count = sum(1 for c in conditions if c["status"] == "parsed")
    failed       = [c for c in conditions if c["status"] == "failed"]

    notes.append(f"✅ Rule-based parser resolved {parsed_count}/{len(conditions)} conditions.")

    tier = "rule_based"

    # ── Tier 2 fallback for failed conditions ─────────────
    if failed and auto_fallback:
        try:
            from .llm_fallback import fix_conditions
            conditions, llm_notes = fix_conditions(conditions)
            notes.extend(llm_notes)
            tier = "llm_assisted"
        except ImportError:
            notes.append("⚠️ LLM fallback not available (check llm_fallback.py).")
            tier = "partial"
        except Exception as e:
            notes.append(f"⚠️ LLM fallback error: {e}")
            tier = "partial"

    # ── Check for still-unresolved conditions ─────────────
    still_failed = [c for c in conditions if c["status"] in ("failed", "unresolved")]
    if still_failed:
        phrases = [c["raw_text"] for c in still_failed]
        notes.append(
            f"❌ Could not parse: {phrases}. "
            f"Try rephrasing using keywords like: 'above', 'below', 'volume spike', "
            f"'in the zone', 'broke above', 'swept the line', etc."
        )
        tier = "partial"

    logging.info(
        f"[Parser] '{name}' → {len(conditions)} conditions | "
        f"parsed={parsed_count} failed={len(still_failed)} | tier={tier}"
    )

    return {
        "name"            : name,
        "conditions"      : conditions,
        "condition_logic" : logic,
        "signal"          : signal,
        "parse_notes"     : notes,
        "tier"            : tier,
    }


# =========================================================
# TRAIL RUN
# =========================================================

if __name__ == "__main__":
    import json

    test_cases = [
        "r2 above 0.90 and volume spike, buy",
        "trending and volume ratio greater than 1.5 and rsi below 60, buy",
        "price broke above pdh and strongly trending, buy",
        "overbought and bearish candle and below vwap, sell",
        "r2 above 0.85 and price in the zone and ema cross bullish, buy",
        "price swept the line at 4h resistance and volume spike, sell",
        "at market open and r2 above 0.90 and above average volume, buy",
        "momentum is building rapidly with strong divergence, buy",   # should fail → LLM
    ]

    for text in test_cases:
        print(f"\n{'─'*60}")
        print(f"Input : {text}")
        result = parse_strategy(text, auto_fallback=False)   # skip LLM in trail run
        print(f"Signal: {result['signal']} | Logic: {result['condition_logic']} | Tier: {result['tier']}")
        for c in result["conditions"]:
            status_icon = "✅" if c["status"] == "parsed" else "❌"
            print(f"  {status_icon} {c.get('indicator','?')} {c.get('operator','?')} {c.get('value','?')}  [{c['status']}]")
        for note in result["parse_notes"]:
            print(f"  📝 {note}")
