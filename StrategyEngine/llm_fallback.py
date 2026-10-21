"""
StrategyEngine/llm_fallback.py
===============================
Tier 2 — Gemini API fallback for conditions the rule-based parser
          could not resolve.

Only called when Tier 1 (parser.py) leaves one or more conditions
with status="failed". Sends ONLY those failed fragments to the API —
never the full text. Minimises API calls and cost.

Setup
-----
  1. Get a free Gemini API key from https://aistudio.google.com/
  2. Add to .env:   GEMINI_API_KEY=your_key_here
  3. pip install google-generativeai

Free tier limits (as of 2025):
  - gemini-1.5-flash : 15 RPM, 1 500 req/day — more than enough.
"""

import os
import json
import logging
from typing import Optional

from dotenv import load_dotenv
load_dotenv()

# =========================================================
# CONFIG
# =========================================================

_API_KEY   = os.getenv("GEMINI_API_KEY")
_MODEL     = "gemini-1.5-flash"

# The exact set of indicator names the evaluator understands.
# Gemini must only output these — prevents hallucinated indicator names.
_VALID_INDICATORS = [
    "r2", "volume_ratio", "smooth_dist", "rsi",
    "ema_5", "ema_9", "ema_21",
    "vwap", "price_vs_vwap", "ema5_vs_vwap",
    "price_vs_pdh", "price_vs_pdl",
    "price_vs_4h_resistance", "price_vs_4h_support",
    "candle_body_pct", "candle_upper_wick", "candle_lower_wick",
    "candle_direction", "ema_cross",
    "swing_zone", "price_level", "session_time", "price",
]

_VALID_OPERATORS = [
    ">", "<", ">=", "<=", "==",
    "in_zone", "above_zone", "below_zone", "near_level",
    "broke_above", "broke_below",
    "crossed_above", "crossed_below",
    "swept", "bounced", "rejected", "retested", "held",
]

_SYSTEM_PROMPT = f"""
You are a trading strategy condition parser for an Indian stock market analyzer.

Your ONLY job is to convert a plain-English trading condition fragment into
a structured JSON object.

RULES (follow strictly):
1. Only use indicator names from this list: {_VALID_INDICATORS}
2. Only use operators from this list: {_VALID_OPERATORS}
3. Return ONLY a JSON object — no explanation, no markdown, no code blocks.
4. If you cannot parse the condition, return: {{"error": "reason"}}

Output format:
{{
  "indicator": "<indicator_name>",
  "operator":  "<operator>",
  "value":     <number_or_string_or_null>
}}

Examples:
  Input: "momentum building on 15m"
  Output: {{"indicator": "r2", "operator": ">=", "value": 0.85}}

  Input: "price is in a demand zone"
  Output: {{"indicator": "swing_zone", "operator": "in_zone", "value": null}}

  Input: "strong upward pressure"
  Output: {{"indicator": "r2", "operator": ">=", "value": 0.90}}

  Input: "significant volume surge"
  Output: {{"indicator": "volume_ratio", "operator": ">=", "value": 1.5}}
"""


# =========================================================
# GEMINI CLIENT (lazy init)
# =========================================================

_client = None

def _get_client():
    """Initialise the Gemini client once."""
    global _client

    if _client is not None:
        return _client

    if not _API_KEY:
        raise EnvironmentError(
            "GEMINI_API_KEY not found in .env. "
            "Get a free key from https://aistudio.google.com/ and add it."
        )

    try:
        import google.generativeai as genai
        genai.configure(api_key=_API_KEY)
        _client = genai.GenerativeModel(
            model_name   = _MODEL,
            system_instruction = _SYSTEM_PROMPT,
        )
        logging.info("[LLM] Gemini client initialised.")
    except ImportError:
        raise ImportError(
            "google-generativeai not installed. Run: pip install google-generativeai"
        )

    return _client


# =========================================================
# SINGLE CONDITION FIX
# =========================================================

def _fix_one(raw_text: str) -> Optional[dict]:
    """
    Send one failed condition fragment to Gemini and return the
    parsed condition dict, or None on failure.
    """
    try:
        client   = _get_client()
        response = client.generate_content(raw_text)
        text     = response.text.strip()

        # Strip any accidental markdown fences
        text = text.replace("```json", "").replace("```", "").strip()

        parsed = json.loads(text)

        # Validate the returned structure
        if "error" in parsed:
            logging.warning(f"[LLM] Could not parse '{raw_text}': {parsed['error']}")
            return None

        if parsed.get("indicator") not in _VALID_INDICATORS:
            logging.warning(
                f"[LLM] Invalid indicator returned: '{parsed.get('indicator')}' "
                f"for fragment: '{raw_text}'"
            )
            return None

        if parsed.get("operator") not in _VALID_OPERATORS:
            logging.warning(
                f"[LLM] Invalid operator returned: '{parsed.get('operator')}' "
                f"for fragment: '{raw_text}'"
            )
            return None

        logging.info(f"[LLM] Fixed '{raw_text}' → {parsed}")
        return parsed

    except json.JSONDecodeError as e:
        logging.error(f"[LLM] JSON decode error for '{raw_text}': {e}")
        return None
    except Exception as e:
        logging.error(f"[LLM] API error for '{raw_text}': {e}")
        return None


# =========================================================
# PUBLIC API
# =========================================================

def fix_conditions(conditions: list[dict]) -> tuple[list[dict], list[str]]:
    """
    Take the full conditions list from the rule-based parser.
    For every condition with status="failed", attempt an LLM fix.

    Parameters
    ----------
    conditions : list of condition dicts from parser.py

    Returns
    -------
    (updated_conditions, notes)
      updated_conditions : same list with failed ones updated where possible
      notes              : human-readable log messages for the UI
    """
    notes: list[str] = []
    fixed_count   = 0
    failed_count  = 0

    for condition in conditions:
        if condition.get("status") != "failed":
            continue

        raw_text = condition.get("raw_text", "")
        logging.info(f"[LLM] Attempting to fix: '{raw_text}'")
        notes.append(f"🤖 Sending to AI: \"{raw_text}\"")

        result = _fix_one(raw_text)

        if result:
            condition["indicator"] = result["indicator"]
            condition["operator"]  = result["operator"]
            condition["value"]     = result.get("value")
            condition["status"]    = "llm_fixed"
            fixed_count += 1
            notes.append(
                f"✅ AI resolved: \"{raw_text}\" → "
                f"{result['indicator']} {result['operator']} {result.get('value')}"
            )
        else:
            condition["status"] = "unresolved"
            failed_count += 1
            notes.append(f"❌ AI could not resolve: \"{raw_text}\"")

    if fixed_count:
        notes.append(f"🤖 AI fixed {fixed_count} condition(s).")
    if failed_count:
        notes.append(f"⚠️ {failed_count} condition(s) still unresolved — please rephrase.")

    return conditions, notes


# =========================================================
# TRAIL RUN
# =========================================================

if __name__ == "__main__":
    test_fragments = [
        "momentum building strongly",
        "significant volume pressure",
        "price showing strong demand",
        "market is in squeeze mode",
    ]

    print(f"API Key: {'✅ SET' if _API_KEY else '❌ NOT SET'}")
    print()

    for frag in test_fragments:
        print(f"Fragment: '{frag}'")
        result = _fix_one(frag)
        if result:
            print(f"  → {result}")
        else:
            print(f"  → ❌ Could not resolve")
        print()
