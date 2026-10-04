"""
pages/2_Signals.py
==================
FIX #19 — parse_line() moved to Dashboard/Utils/signals.py (single source).
           Rogue top-level st.set_page_config() in the old Utils copy removed.
"""

import os
import streamlit as st
from streamlit_autorefresh import st_autorefresh

# Import shared parser — single source of truth
from Dashboard.Utils.signals import parse_line

st_autorefresh(interval=3000, key="refresh")

BASE_DIR     = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(BASE_DIR, "..", ".."))
LOG_DIR      = os.path.join(PROJECT_ROOT, "Signals")

st.title("📋 Stock Signals Dashboard")

col1, col2, col3, col4 = st.columns(4)
with col1:
    search = st.text_input("Search")
with col2:
    signal_filter = st.selectbox("Signal", ["", "BUY", "SELL"])
with col3:
    files = [f for f in os.listdir(LOG_DIR) if f.endswith(".txt")] \
            if os.path.exists(LOG_DIR) else []
    file_filter = st.selectbox("File", [""] + files)
with col4:
    limit = st.number_input("Rows per file", value=200)

data: list[dict] = []

if not os.path.exists(LOG_DIR):
    st.warning(f"Signals folder not found at: {LOG_DIR}")
else:
    for file in os.listdir(LOG_DIR):
        if not file.endswith(".txt"):
            continue
        if file_filter and file != file_filter:
            continue

        path = os.path.join(LOG_DIR, file)
        try:
            with open(path, "r") as f:
                lines = f.readlines()[-int(limit):]

            for line in reversed(lines):
                parts  = line.strip().split(",")
                parsed = parse_line(file, parts)
                if not parsed:
                    continue
                if search and search.lower() not in line.lower():
                    continue
                if signal_filter:
                    if (parsed.get("SignalType") != signal_filter
                            and parsed.get("Score") != signal_filter):
                        continue
                parsed["Source"] = file
                data.append(parsed)

        except Exception as e:
            st.error(f"Error reading {file}: {e}")

data = sorted(data, key=lambda x: x.get("Time", ""), reverse=True)
st.dataframe(data, use_container_width=True)
