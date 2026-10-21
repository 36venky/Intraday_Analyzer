"""
StrategyEngine
==============
User-defined strategy system for Intraday Analyzer.

Modules
-------
  keywords.py     — full keyword / synonym vocabulary
  parser.py       — Tier 1 rule-based parser
  llm_fallback.py — Tier 2 Gemini API fallback for unresolved conditions
  evaluator.py    — evaluates a parsed strategy JSON against a live ticker
  database.py     — SQLite CRUD for user_strategies table
  runner.py       — plugs into Analyzer loop; runs all active strategies
"""

from .parser      import parse_strategy
from .evaluator   import evaluate
from .database    import save_strategy, load_strategies, toggle_strategy, delete_strategy
from .runner      import run_user_strategies
