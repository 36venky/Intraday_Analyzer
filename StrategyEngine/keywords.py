"""
StrategyEngine/keywords.py
==========================
Complete vocabulary map for the rule-based strategy parser.

Every entry maps one or more plain-English phrases to a structured
condition dict that the evaluator understands.

Structure of a resolved condition
----------------------------------
{
    "indicator" : str,   # internal name — maps to an evaluator function
    "operator"  : str,   # ">", "<", ">=", "<=", "==", "zone", "sweep",
                         #  "broke_above", "broke_below", "crossed_above",
                         #  "crossed_below", "bounced", "rejected", "near"
    "value"     : any,   # numeric threshold OR None (operator carries meaning)
    "status"    : str,   # "parsed" | "failed" | "llm_fixed" | "unresolved"
}
"""

# =========================================================
# NUMERIC COMPARISON OPERATORS
# Maps plain-english phrase → operator symbol
# =========================================================

OPERATOR_SYNONYMS: dict[str, str] = {
    # greater-than family
    "greater than"          : ">",
    "more than"             : ">",
    "above"                 : ">",
    "over"                  : ">",
    "exceeds"               : ">",
    "higher than"           : ">",

    # greater-than-or-equal family
    "greater than or equal" : ">=",
    "at least"              : ">=",
    "minimum"               : ">=",
    "not less than"         : ">=",

    # less-than family
    "less than"             : "<",
    "below"                 : "<",
    "under"                 : "<",
    "lower than"            : "<",
    "drops below"           : "<",

    # less-than-or-equal family
    "less than or equal"    : "<=",
    "at most"               : "<=",
    "maximum"               : "<=",
    "not more than"         : "<=",

    # equal family
    "equals"                : "==",
    "equal to"              : "==",
    "is exactly"            : "==",
    "exactly"               : "==",
}

# =========================================================
# INDICATOR NAME MAP
# Maps plain-english phrase → internal indicator key
# =========================================================

INDICATOR_MAP: dict[str, str] = {
    # R² / trend quality
    "r2"                    : "r2",
    "r squared"             : "r2",
    "r-squared"             : "r2",
    "regression"            : "r2",
    "trend quality"         : "r2",
    "trending"              : "r2",          # shorthand → r2 >= 0.85
    "strongly trending"     : "r2",          # shorthand → r2 >= 0.93
    "flat"                  : "r2",          # shorthand → r2 < 0.50
    "sideways"              : "r2",          # shorthand → r2 < 0.50

    # Volume
    "volume ratio"          : "volume_ratio",
    "vol ratio"             : "volume_ratio",
    "volume spike"          : "volume_ratio",  # shorthand → >= 1.7
    "high volume"           : "volume_ratio",  # shorthand → >= 1.5
    "low volume"            : "volume_ratio",  # shorthand → < 0.8
    "above average volume"  : "volume_ratio",  # shorthand → > 1.0
    "volume"                : "volume_ratio",

    # DTW smooth distance
    "smooth"                : "smooth_dist",
    "smooth distance"       : "smooth_dist",
    "dtw"                   : "smooth_dist",
    "pattern match"         : "smooth_dist",

    # RSI
    "rsi"                   : "rsi",
    "relative strength"     : "rsi",
    "overbought"            : "rsi",           # shorthand → rsi >= 70
    "oversold"              : "rsi",           # shorthand → rsi <= 30

    # EMA
    "ema5"                  : "ema_5",
    "ema 5"                 : "ema_5",
    "5 ema"                 : "ema_5",
    "five ema"              : "ema_5",
    "ema9"                  : "ema_9",
    "ema 9"                 : "ema_9",
    "ema21"                 : "ema_21",
    "ema 21"                : "ema_21",

    # VWAP
    "vwap"                  : "vwap",
    "volume weighted"       : "vwap",

    # Price vs VWAP
    "above vwap"            : "price_vs_vwap",   # shorthand
    "below vwap"            : "price_vs_vwap",   # shorthand

    # Price vs PDH/PDL
    "previous day high"     : "price_vs_pdh",
    "pdh"                   : "price_vs_pdh",
    "previous day low"      : "price_vs_pdl",
    "pdl"                   : "price_vs_pdl",

    # Price vs 4h levels
    "4h resistance"         : "price_vs_4h_resistance",
    "4h support"            : "price_vs_4h_support",
    "four hour resistance"  : "price_vs_4h_resistance",
    "four hour support"     : "price_vs_4h_support",

    # Candle anatomy
    "body"                  : "candle_body_pct",
    "candle body"           : "candle_body_pct",
    "body percent"          : "candle_body_pct",
    "upper wick"            : "candle_upper_wick",
    "lower wick"            : "candle_lower_wick",

    # Price (raw)
    "price"                 : "price",
    "close"                 : "price",
    "current price"         : "price",
    "last price"            : "price",
}

# =========================================================
# SHORTHAND CONDITIONS
# Phrases that expand directly into a full condition dict
# without needing a separate operator/value token.
# =========================================================

SHORTHAND_CONDITIONS: dict[str, dict] = {
    # R² shorthands
    "trending"              : {"indicator": "r2", "operator": ">=", "value": 0.85},
    "strongly trending"     : {"indicator": "r2", "operator": ">=", "value": 0.93},
    "flat"                  : {"indicator": "r2", "operator": "<",  "value": 0.50},
    "sideways"              : {"indicator": "r2", "operator": "<",  "value": 0.50},

    # Volume shorthands
    "volume spike"          : {"indicator": "volume_ratio", "operator": ">=", "value": 1.7},
    "high volume"           : {"indicator": "volume_ratio", "operator": ">=", "value": 1.5},
    "above average volume"  : {"indicator": "volume_ratio", "operator": ">",  "value": 1.0},
    "low volume"            : {"indicator": "volume_ratio", "operator": "<",  "value": 0.8},

    # RSI shorthands
    "overbought"            : {"indicator": "rsi", "operator": ">=", "value": 70},
    "oversold"              : {"indicator": "rsi", "operator": "<=", "value": 30},

    # VWAP position shorthands
    "above vwap"            : {"indicator": "price_vs_vwap", "operator": ">", "value": 0},
    "below vwap"            : {"indicator": "price_vs_vwap", "operator": "<", "value": 0},

    # EMA vs VWAP
    "ema above vwap"        : {"indicator": "ema5_vs_vwap",  "operator": ">", "value": 0},
    "ema below vwap"        : {"indicator": "ema5_vs_vwap",  "operator": "<", "value": 0},

    # EMA cross
    "ema cross bullish"     : {"indicator": "ema_cross", "operator": "==", "value": "bullish"},
    "ema crossover bullish" : {"indicator": "ema_cross", "operator": "==", "value": "bullish"},
    "ema cross bearish"     : {"indicator": "ema_cross", "operator": "==", "value": "bearish"},
    "ema crossover bearish" : {"indicator": "ema_cross", "operator": "==", "value": "bearish"},

    # Candle pattern shorthands
    "bullish candle"        : {"indicator": "candle_direction", "operator": "==", "value": "bullish"},
    "bearish candle"        : {"indicator": "candle_direction", "operator": "==", "value": "bearish"},
    "strong bullish candle" : {"indicator": "candle_body_pct",  "operator": ">=", "value": 70},
    "strong bearish candle" : {"indicator": "candle_body_pct",  "operator": ">=", "value": 70},
    "doji"                  : {"indicator": "candle_body_pct",  "operator": "<=", "value": 10},
}

# =========================================================
# ZONE / LEVEL INTERACTION OPERATORS
# These map to special operators in the evaluator
# =========================================================

ZONE_KEYWORDS: dict[str, str] = {
    "in the zone"           : "in_zone",
    "inside the zone"       : "in_zone",
    "within the zone"       : "in_zone",
    "inside zone"           : "in_zone",

    "above the zone"        : "above_zone",
    "outside zone above"    : "above_zone",

    "below the zone"        : "below_zone",
    "outside zone below"    : "below_zone",

    "near the level"        : "near_level",
    "close to the level"    : "near_level",
    "approaching"           : "near_level",
    "at the level"          : "near_level",
    "near level"            : "near_level",
    "near"                  : "near_level",
}

# =========================================================
# LINE INTERACTION KEYWORDS
# Price vs a key level — different from numeric comparison
# =========================================================

LINE_KEYWORDS: dict[str, str] = {
    # Breakout / breakdown (CLOSE crossed the level)
    "broke above"           : "broke_above",
    "breaks above"          : "broke_above",
    "broken above"          : "broke_above",
    "breakout above"        : "broke_above",
    "broke out"             : "broke_above",
    "breaks out"            : "broke_above",

    "broke below"           : "broke_below",
    "breaks below"          : "broke_below",
    "broken below"          : "broke_below",
    "breakdown below"       : "broke_below",
    "broke down"            : "broke_below",

    # Cross (close crossed from one side to the other)
    "crossed above"         : "crossed_above",
    "crosses above"         : "crossed_above",
    "cross above"           : "crossed_above",

    "crossed below"         : "crossed_below",
    "crosses below"         : "crossed_below",
    "cross below"           : "crossed_below",

    # Sweep (WICK crossed but close stayed on same side)
    "swept the line"        : "swept",
    "sweeps the line"       : "swept",
    "swept"                 : "swept",
    "wick swept"            : "swept",
    "liquidity sweep"       : "swept",

    # Bounce / Rejection (touched level, reversed)
    "bounced from"          : "bounced",
    "bounced off"           : "bounced",
    "bounce from"           : "bounced",

    "rejected from"         : "rejected",
    "rejected at"           : "rejected",
    "rejection at"          : "rejected",

    # Retest
    "retested"              : "retested",
    "retesting"             : "retested",
    "retest of"             : "retested",

    # Held
    "held the level"        : "held",
    "holding the level"     : "held",
    "tested and held"       : "held",
}

# =========================================================
# LOGIC CONNECTORS
# =========================================================

AND_KEYWORDS = {"and", "but", "also", "plus", "with", "while"}
OR_KEYWORDS  = {"or", "either", "alternatively"}
NOT_KEYWORDS = {"not", "except when", "unless", "without"}

# =========================================================
# SIGNAL KEYWORDS
# =========================================================

BUY_KEYWORDS  = {"buy", "long", "bullish", "go long", "entry buy"}
SELL_KEYWORDS = {"sell", "short", "bearish", "go short", "entry sell"}

# =========================================================
# TIME / SESSION KEYWORDS (expand to time range conditions)
# =========================================================

TIME_SHORTHANDS: dict[str, dict] = {
    "at market open"     : {"indicator": "session_time", "operator": "<=", "value": "09:45"},
    "first 30 minutes"   : {"indicator": "session_time", "operator": "<=", "value": "09:45"},
    "first 15 minutes"   : {"indicator": "session_time", "operator": "<=", "value": "09:30"},
    "morning session"    : {"indicator": "session_time", "operator": "<=", "value": "12:00"},
    "afternoon session"  : {"indicator": "session_time", "operator": ">=", "value": "12:00"},
    "near market close"  : {"indicator": "session_time", "operator": ">=", "value": "15:00"},
}

# =========================================================
# STOP WORDS (skip these tokens during parsing)
# =========================================================

STOP_WORDS = {
    "when", "if", "the", "is", "are", "has", "have",
    "a", "an", "of", "for", "on", "at", "to", "in",
    "my", "our", "signal", "strategy", "condition",
    "stock", "price", "candle", "ticker",
}
