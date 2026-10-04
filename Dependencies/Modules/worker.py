"""
worker.py  —  Generic batch analyzer
Usage: python worker.py <batch_num>

Replaces all mod_*.py files. Accepts a batch number as a CLI argument
and runs the analyzer loop for that batch's tickers.
"""
import sys
import logging

import Dependencies.Utils.Loggings  # noqa: F401

from Analyzer import *
from Data_Manager import *
from Dependencies.Features import Daily_Data

if len(sys.argv) < 2:
    print("Usage: python worker.py <batch_num>")
    sys.exit(1)

try:
    batch_num = int(sys.argv[1])
except ValueError:
    print(f"Invalid batch number: {sys.argv[1]}")
    sys.exit(1)

tickers = get_ticker(batch_num)

if not tickers:
    logging.warning(f"Batch {batch_num}: no active tickers found. Exiting.")
    sys.exit(0)

logging.info(f"Batch {batch_num} started — {len(tickers)} tickers.")

Daily_Data(tickers)

while True:
    Analyzer(tickers)
