"""
Dashboard/pages/3_Strategy_Builder.py
======================================
Streamlit page — User-Defined Strategy Builder.

Sections
--------
  A. Build a Strategy  — type plain English, parse it, preview, save
  B. Active Strategies — view, enable/disable, delete saved strategies
  C. Test Strategy     — run a saved strategy immediately against live data
"""

import sys
import os
import streamlit as st

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from StrategyEngine.parser   import parse_strategy
from StrategyEngine.database import (
    save_strategy, load_strategies, list_strategy_names,
    toggle_strategy, delete_strategy, get_strategy,
)
from StrategyEngine.evaluator import evaluate
from StrategyEngine.groups    import available_groups, GROUP_LABELS, get_tickers_for_group

# =========================================================
# PAGE CONFIG
# =========================================================

st.title("⚙️ Strategy Builder")
st.markdown(
    "Define your own trading strategy in plain English. "
    "The system will parse it, preview what it understood, "
    "and alert you on WhatsApp when conditions are met."
)

tab_build, tab_active, tab_test = st.tabs([
    "🛠️ Build Strategy",
    "📋 Active Strategies",
    "🔬 Test Now",
])


# =========================================================
# TAB A — BUILD STRATEGY
# =========================================================

with tab_build:

    st.subheader("Describe your strategy in plain English")

    col_left, col_right = st.columns([3, 1])

    with col_left:
        strategy_name = st.text_input(
            "Strategy Name",
            placeholder="e.g. High R² Volume Surge",
        )

        raw_text = st.text_area(
            "Strategy Description",
            height=120,
            placeholder=(
                "Examples:\n"
                "  r2 above 0.90 and volume spike, buy\n"
                "  trending and overbought and bearish candle, sell\n"
                "  price broke above pdh and above average volume, buy\n"
                "  price in the zone and strongly trending, buy"
            ),
        )

    with col_right:
        st.markdown("**Stock Group**")
        group_options = available_groups()
        group_labels  = [GROUP_LABELS.get(g, g) for g in group_options]
        group_index   = st.selectbox(
            "Select group",
            options=range(len(group_options)),
            format_func=lambda i: group_labels[i],
            label_visibility="collapsed",
        )
        selected_group = group_options[group_index]

        custom_tickers = ""
        if selected_group == "CUSTOM":
            custom_tickers = st.text_input(
                "Custom tickers (comma separated)",
                placeholder="IRCTC, TCS, RELIANCE",
            )

        alert_ws = st.toggle("WhatsApp Alert", value=True)

    st.markdown("---")

    # ── Keyword reference ─────────────────────────────────
    with st.expander("📖 Keyword Reference", expanded=False):
        st.markdown("""
**Numeric comparisons**
`above`, `below`, `greater than`, `less than`, `at least`, `at most`

**Indicators (use these exact words)**
| What you type | What it means |
|---|---|
| `r2` / `trending` / `strongly trending` / `flat` | Linear regression R² |
| `volume spike` / `high volume` / `above average volume` | Volume ratio |
| `rsi` / `overbought` / `oversold` | RSI (14) |
| `above vwap` / `below vwap` | Price vs VWAP |
| `ema cross bullish` / `ema cross bearish` | EMA5 × EMA21 crossover |
| `smooth` / `dtw` | DTW pattern distance |
| `candle body` / `strong bullish candle` / `doji` | Candle anatomy |
| `pdh` / `pdl` | Previous day high / low |
| `4h resistance` / `4h support` | 4h swing levels |

**Zone & level keywords**
`in the zone`, `above the zone`, `near the level`, `near`

**Line interaction keywords**
`broke above`, `broke below`, `crossed above`, `swept the line`,
`bounced from`, `rejected from`, `held the level`, `retested`

**Signal**
End your strategy with `buy` or `sell`

**Logic**
Use `and` (default) or `or` to combine conditions
        """)

    # ── Parse button ──────────────────────────────────────
    parse_clicked = st.button("🔍 Parse Strategy", type="primary", use_container_width=True)

    if parse_clicked:
        if not raw_text.strip():
            st.warning("Please describe your strategy first.")
        else:
            with st.spinner("Parsing..."):
                result = parse_strategy(
                    text          = raw_text,
                    name          = strategy_name or "Unnamed Strategy",
                    auto_fallback = True,
                )
                st.session_state["parsed_result"] = result
                st.session_state["raw_text"]      = raw_text
                st.session_state["strategy_name"] = strategy_name
                st.session_state["selected_group"]= selected_group
                st.session_state["custom_tickers"]= custom_tickers
                st.session_state["alert_ws"]      = alert_ws

    # ── Preview ───────────────────────────────────────────
    if "parsed_result" in st.session_state:
        result = st.session_state["parsed_result"]
        conditions = result.get("conditions", [])

        st.markdown("---")
        st.subheader("📋 Parsed Strategy Preview")

        # Signal and logic summary
        sig_col, logic_col, tier_col = st.columns(3)
        with sig_col:
            sig = result.get("signal")
            if sig == "BUY":
                st.success(f"Signal: 📈 BUY")
            elif sig == "SELL":
                st.error(f"Signal: 📉 SELL")
            else:
                st.warning("Signal: ⚠️ Not detected")
        with logic_col:
            st.info(f"Logic: **{result.get('condition_logic', 'AND')}**")
        with tier_col:
            tier = result.get("tier", "?")
            tier_label = {
                "rule_based"   : "⚡ Rule-based",
                "llm_assisted" : "🤖 AI-assisted",
                "partial"      : "⚠️ Partial",
            }.get(tier, tier)
            st.info(f"Parser: {tier_label}")

        # Conditions table
        if conditions:
            st.markdown("**Conditions:**")
            for c in conditions:
                status = c.get("status", "?")
                if status == "parsed":
                    icon = "✅"
                    desc = f"`{c.get('indicator')}` **{c.get('operator')}** `{c.get('value')}`"
                elif status == "llm_fixed":
                    icon = "🤖"
                    desc = f"`{c.get('indicator')}` **{c.get('operator')}** `{c.get('value')}` *(AI fixed)*"
                else:
                    icon = "❌"
                    desc = f"Could not parse: *\"{c.get('raw_text', '')}\"* — {c.get('reason', '')}"
                st.markdown(f"{icon} {desc}")
        else:
            st.warning("No conditions were parsed.")

        # Notes
        for note in result.get("parse_notes", []):
            if note.startswith("✅"):
                st.success(note)
            elif note.startswith("❌"):
                st.error(note)
            elif note.startswith("⚠️"):
                st.warning(note)
            else:
                st.info(note)

        # Save button (only if at least one condition parsed)
        parsed_ok = any(
            c.get("status") in ("parsed", "llm_fixed")
            for c in conditions
        )
        if parsed_ok and result.get("signal"):
            st.markdown("---")
            if st.button("💾 Save Strategy", type="primary", use_container_width=True):
                sid = save_strategy(
                    name          = st.session_state.get("strategy_name") or "Unnamed Strategy",
                    raw_text      = st.session_state.get("raw_text", ""),
                    strategy_json = result,
                    stock_group   = st.session_state.get("selected_group", "ALL"),
                    alert_whatsapp= st.session_state.get("alert_ws", True),
                )
                st.success(f"✅ Strategy saved! (id={sid})")
                # Clear preview after save
                del st.session_state["parsed_result"]
        elif not result.get("signal"):
            st.warning("Add 'buy' or 'sell' to your strategy before saving.")
        elif not parsed_ok:
            st.error("Fix the unresolved conditions before saving.")


# =========================================================
# TAB B — ACTIVE STRATEGIES
# =========================================================

with tab_active:
    st.subheader("Saved Strategies")

    strategies = list_strategy_names()

    if not strategies:
        st.info("No strategies saved yet. Build one in the '🛠️ Build Strategy' tab.")
    else:
        for s in strategies:
            with st.container():
                col_name, col_group, col_last, col_toggle, col_del = st.columns(
                    [3, 2, 2, 1, 1]
                )
                with col_name:
                    st.markdown(f"**{s['name']}**")
                    st.caption(f"id={s['id']}")
                with col_group:
                    st.caption(GROUP_LABELS.get(s["stock_group"], s["stock_group"]))
                with col_last:
                    st.caption(f"Last fired: {s['last_triggered'] or 'Never'}")
                with col_toggle:
                    is_active = bool(s["active"])
                    new_state = st.toggle(
                        "Active",
                        value=is_active,
                        key=f"toggle_{s['id']}",
                        label_visibility="collapsed",
                    )
                    if new_state != is_active:
                        toggle_strategy(s["id"], new_state)
                        st.rerun()
                with col_del:
                    if st.button("🗑️", key=f"del_{s['id']}", help="Delete"):
                        delete_strategy(s["id"])
                        st.rerun()

                # Show parsed conditions inline
                full = get_strategy(s["id"])
                if full:
                    sj = full.get("strategy_json", {})
                    conditions = sj.get("conditions", [])
                    logic      = sj.get("condition_logic", "AND")
                    signal     = sj.get("signal", "?")
                    cond_strs  = []
                    for c in conditions:
                        if c.get("status") in ("parsed", "llm_fixed"):
                            cond_strs.append(
                                f"{c.get('indicator')} {c.get('operator')} {c.get('value')}"
                            )
                    if cond_strs:
                        st.caption(
                            f"{'📈' if signal == 'BUY' else '📉'} {signal}  |  "
                            + f"  {logic}  ".join(cond_strs)
                        )
                    st.caption(f"Raw: *{full.get('raw_text', '')}*")

                st.divider()


# =========================================================
# TAB C — TEST NOW
# =========================================================

with tab_test:
    st.subheader("Test a Strategy Against Live Data")
    st.caption("Runs evaluation immediately using current MARKET_DATA.")

    strategies = list_strategy_names()

    if not strategies:
        st.info("No saved strategies to test.")
    else:
        options    = {s["name"]: s["id"] for s in strategies}
        chosen     = st.selectbox("Select strategy", list(options.keys()))
        chosen_id  = options[chosen]

        # Ticker input
        test_group = st.selectbox(
            "Stock group to test",
            options=available_groups(),
            format_func=lambda g: GROUP_LABELS.get(g, g),
            key="test_group",
        )
        custom_test = ""
        if test_group == "CUSTOM":
            custom_test = st.text_input("Custom tickers", key="custom_test_input")

        if st.button("▶️ Run Test", type="primary"):
            full = get_strategy(chosen_id)
            if not full:
                st.error("Strategy not found.")
            else:
                strategy_json = full["strategy_json"]
                tickers = get_tickers_for_group(test_group, custom_test or None)

                if not tickers:
                    st.warning("No tickers resolved for the selected group.")
                else:
                    st.markdown(f"Testing against **{len(tickers)}** tickers...")
                    fired_list = []
                    no_data    = []

                    progress = st.progress(0)
                    for i, ticker in enumerate(tickers):
                        try:
                            result = evaluate(strategy_json, ticker)
                        except Exception as e:
                            no_data.append(ticker)
                            continue

                        if result["triggered"] and result["signal"]:
                            fired_list.append(result)

                        progress.progress((i + 1) / len(tickers))

                    progress.empty()

                    if fired_list:
                        st.success(f"🎯 {len(fired_list)} ticker(s) matched!")
                        for r in fired_list:
                            sig_icon = "📈" if r["signal"] == "BUY" else "📉"
                            with st.expander(f"{sig_icon} {r['ticker']} → {r['signal']}"):
                                for cond in r["results"]:
                                    if cond["passed"] is None:
                                        continue
                                    icon = "✅" if cond["passed"] else "❌"
                                    st.markdown(
                                        f"{icon} `{cond['indicator']}` "
                                        f"**{cond['operator']}** `{cond['value']}`  "
                                        f"→ computed: `{cond['computed']}`"
                                    )
                                st.caption(r["reason"])
                    else:
                        st.warning("No tickers matched the strategy conditions right now.")

                    if no_data:
                        st.caption(f"⚠️ No data available for: {', '.join(no_data[:10])}")
