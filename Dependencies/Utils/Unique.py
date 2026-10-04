"""
Utils/Unique.py
===============
FIX #8 — SignalState was defined identically in both Unique.py and
Initializer.py, giving each process two diverging singleton instances.

The canonical implementation now lives in Dependencies.Features.Initializer.
This module re-exports `state` from there so all existing imports
``from Dependencies.Utils.Unique import state`` continue to work without
any call-site changes.
"""

# Re-export the single canonical state instance
from Dependencies.Features.Initializer import state  # noqa: F401
