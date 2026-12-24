from pathlib import Path
import pandas as pd
import streamlit as st
import json
from urllib.parse import urlencode
from urllib.request import urlopen

st.set_page_config(
    page_title="AIMS Trading v0.2",
    page_icon="📈",
    layout="wide",
)

CSV_PATH = Path("watchlist.candidates.csv")

PORTFOLIO_CAD = 150_000.0
DEFENSIVE_DD_PCT = 20.0
MAX_DD_PCT = 25.0
MAX_POSITION_CAD = 12_000.0
RISK_MIN_CAD = 750.0
RISK_MAX_CAD = 1_125.0
DEFAULT_USD_CAD = 1.40
@st.cache_data(ttl=900)
def fetch_finnhub_quote(symbol: str):
  """Fetch current price ('c') from Finnhub; return None on missing key/error."""
  api_key = st.secrets.get("FINNHUB_API_KEY")
  if not api_key:
    return None
  try:
    query = urlencode({"symbol": symbol, "token": api_key})
    url = f"https://finnhub.io/api/v1/quote?{query}"
    with urlopen(url, timeout=5) as resp:
      data = json.loads(resp.read().decode("utf-8"))
    px = data.get("c")
    return round(float(px), 2) if px and float(px) > 0 else None
  except Exception:
    return None

st.title("AIMS — Investment Research & Risk Console (v0.2)")
st.caption(
    "Manual / CSV-backed FX & price mode (yfinance removed) — not automated execution. "
    "CAD RRSP baseline: $150,000 | Defensive DD: 20% | Max DD: 25%."
)

tab_overview, tab_research, tab_journal, tab_risk, tab_ai = st.tabs(
    [
        "Portfolio Overview",
        "Stock Research",
        "Trade Journal",
        "Risk Monitor",
        "AI Research",
    ]
)

with tab_overview:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("RRSP Baseline", f"${PORTFOLIO_CAD:,.0f} CAD")
    c2.metric("Max Initial Position", f"${MAX_POSITION_CAD:,.0f} CAD")
    c3.metric("Risk / Trade Band", f"${RISK_MIN_CAD:,.0f}–${RISK_MAX_CAD:,.0f}")
    c4.metric("Drawdown Guardrails", f"{DEFENSIVE_DD_PCT:.0f}% / {MAX_DD_PCT:.0f}%")

    allocations = pd.DataFrame(
        [
            {"Bucket": "Core Swing (2–8 wks)", "Target %": 35, "Horizon": "2–8 weeks"},
            {"Bucket": "Aggressive Growth", "Target %": 45, "Horizon": "3–12 months"},
            {"Bucket": "Tactical Cash / Dry Powder", "Target %": 20, "Horizon": "Flexible"},
        ]
    )
    allocations["Target CAD"] = allocations["Target %"] / 100.0 * PORTFOLIO_CAD
    st.dataframe(allocations, use_container_width=True, hide_index=True)

with tab_research:
    st.subheader("Candidate Scorecard (Simulated)")
    ticker = st.text_input("Ticker", value="SHOP.TO")
    horizon = st.selectbox("Primary Horizon", ["2–8 weeks (Swing)", "3–12 months (Growth)"])
    s1, s2, s3 = st.columns(3)
    fund = s1.slider("Fundamentals (1–10)", 1, 10, 7)
    tech = s2.slider("Momentum / Technicals (1–10)", 1, 10, 7)
    cat = s3.slider("Catalyst & Valuation (1–10)", 1, 10, 6)
    score = round((fund * 0.35 + tech * 0.35 + cat * 0.30) * 10, 1)
    st.write(f"**Composite Opportunity Score for {ticker} ({horizon}):** {score} / 100")

    bull = st.number_input("Bull Case Return (%)", value=28.0, step=1.0)
    base = st.number_input("Base Case Return (%)", value=11.0, step=1.0)
    bear = st.number_input("Bear Case Return (%)", value=-14.0, step=1.0)
    p_bull = st.slider("Bull Probability (%)", 0, 100, 25)
    p_bear = st.slider("Bear Probability (%)", 0, 100, 25)
    p_base = max(0, 100 - p_bull - p_bear)
    ev = (bull * p_bull + base * p_base + bear * p_bear) / 100.0
    st.info(f"Implied Base Prob: {p_base}% | Probability-Weighted Expected Return: {ev:.2f}%")

    st.divider()
    st.subheader("CSV Watchlist Screener (Ranked)")

    fx_rate = st.number_input(
        "USD/CAD FX Rate (manual override)",
        min_value=0.5000,
        max_value=2.5000,
        value=DEFAULT_USD_CAD,
        step=0.0050,
        format="%.4f",
    )

    uploaded = st.file_uploader(
        "Upload a new watchlist CSV from Files/Safari (optional — overrides repo CSV for this session)",
        type=["csv"],
    )

    df = None
    if uploaded is not None:
        df = pd.read_csv(uploaded)
        st.success(f"Loaded uploaded file: {uploaded.name}")
    elif CSV_PATH.exists():
        df = pd.read_csv(CSV_PATH)
    else:
        st.caption("Add `data/watchlist_candidates.csv` or upload a CSV above.")

    if df is not None:
        required_cols = [
            "ticker",
            "market",
            "horizon",
            "fund_1_10",
            "tech_1_10",
            "cat_1_10",
            "bull_pct",
            "base_pct",
            "bear_pct",
            "p_bull",
            "p_base",
            "p_bear",
            "catalyst",
        ]
        missing = [c for c in required_cols if c not in df.columns]
        if missing:
            st.error(f"CSV is missing required columns: {', '.join(missing)}")
        else:
            num_cols = [
                "fund_1_10",
                "tech_1_10",
                "cat_1_10",
                "bull_pct",
                "base_pct",
                "bear_pct",
                "p_bull",
                "p_base",
                "p_bear",
            ]
            for col in num_cols:
                df[col] = pd.to_numeric(df[col], errors="coerce")
            df = df.dropna(subset=num_cols)

            if df.empty:
                st.warning("No valid numeric rows remained after cleaning the CSV.")
            else:
                df["score_100"] = (
                    (df["fund_1_10"] * 0.35 + df["tech_1_10"] * 0.35 + df["cat_1_10"] * 0.30) * 10
                ).round(1)
                df["ev_pct"] = (
                    df["bull_pct"] * df["p_bull"]
                    + df["base_pct"] * df["p_base"]
                    + df["bear_pct"] * df["p_bear"]
                ).round(2)

                ranked = df.sort_values(["score_100", "ev_pct"], ascending=False)

                def get_row_price_usd(r):
                    mkt_row = str(r.get("market", "")).upper()
                    if mkt_row == "US":
                        live = fetch_finnhub_quote(r["ticker"])
                        if live is not None:
                            return live
                    val = pd.to_numeric(r.get("last_price"), errors="coerce")
                    return float(val) if pd.notna(val) else None

                ranked["price_usd"] = ranked.apply(get_row_price_usd, axis=1)
                ranked["price_cad"] = ranked.apply(
                    lambda r: round(r["price_usd"] * fx_rate, 2)
                    if pd.notna(r["price_usd"]) and str(r["market"]).upper() == "US"
                    else r["price_usd"],
                    axis=1,
                )

                st.dataframe(
                    ranked[
                        [
                            "ticker",
                            "market",
                            "price_usd",
                            "price_cad",
                            "horizon",
                            "score_100",
                            "ev_pct",
                            "bear_pct",
                            "catalyst",
                        ]
                    ],
                    use_container_width=True,
                    hide_index=True,
                )

                st.markdown("**Manual / CSV Price Check (CAD-converted if US)**")
                tickers = ranked["ticker"].dropna().astype(str).tolist()
                if tickers:
                    pick = st.selectbox("Select ticker for price check:", tickers)
                    row = ranked.loc[ranked["ticker"] == pick].iloc[0]
                    mkt = str(row["market"]).upper()

                default_px = 0.0
                live_px = fetch_finnhub_quote(pick) if mkt == "US" else None
                if live_px is not None:
                    default_px = live_px
                    st.caption(f"Auto-loaded from Finnhub (cached 15m): ${live_px:.2f} USD")
                elif "last_price" in ranked.columns:
                    parsed_px = pd.to_numeric(row["last_price"], errors="coerce")
                    if pd.notna(parsed_px):
                        default_px = float(parsed_px)
                    px_label = "Price (USD)" if mkt == "US" else "Price (CAD)"
                    last_px = st.number_input(
                        px_label,
                        min_value=0.0,
                        value=default_px,
                        step=0.50,
                        key=f"px_{pick}",
                    )

                    if last_px > 0:
                        if mkt == "US":
                            st.metric(
                                f"{pick} (USD → CAD)",
                                f"${last_px:.2f} USD",
                                f"≈ ${last_px * fx_rate:.2f} CAD",
                            )
                        else:
                            st.metric(f"{pick} (TSX)", f"${last_px:.2f} CAD")
                    else:
                        st.caption(f"Enter a price for {pick} or add a `last_price` column to your CSV.")

with tab_journal:
    st.subheader("Position Sizing Calculator")
    entry = st.number_input("Entry Price (CAD)", min_value=0.01, value=120.0, step=1.0)
    stop = st.number_input("Stop Loss (CAD)", min_value=0.01, value=111.0, step=1.0)
    target_risk = st.slider(
        "Risk Budget (CAD)",
        min_value=int(RISK_MIN_CAD),
        max_value=int(RISK_MAX_CAD),
        value=950,
        step=25,
    )
    if entry > stop:
        risk_per_share = entry - stop
        shares_by_risk = int(target_risk // risk_per_share)
        shares_by_cap = int(MAX_POSITION_CAD // entry)
        shares = min(shares_by_risk, shares_by_cap)
        if shares <= 0:
            st.warning(
                "Stop is too wide for this risk budget or entry exceeds position cap — 0 shares recommended."
            )
        else:
            pos_value = shares * entry
            actual_risk = shares * risk_per_share
            st.success(
                f"Recommended Shares: **{shares}** | Position Value: **${pos_value:,.2f} CAD** "
                f"(capped at ${MAX_POSITION_CAD:,.0f}) | Dollar Risk: **${actual_risk:,.2f} CAD**"
            )
    else:
        st.warning("Entry price must be above stop loss for a long setup.")

with tab_risk:
    st.subheader("Drawdown & Intervention Check")
    peak = st.number_input("Peak RRSP Equity (CAD)", min_value=1.0, value=150_000.0, step=1_000.0)
    current = st.number_input("Current RRSP Equity (CAD)", min_value=0.0, value=126_000.0, step=1_000.0)
    dd_pct = ((peak - current) / peak) * 100.0
    st.metric("Current Drawdown", f"{dd_pct:.2f}%")
    if dd_pct >= MAX_DD_PCT:
        st.error("Breached 25% maximum drawdown boundary — halt new risk and review.")
    elif dd_pct >= DEFENSIVE_DD_PCT:
        st.warning("Entered 20% defensive zone — trim beta and raise cash.")
    elif dd_pct < 0:
        st.success("Equity is above peak — new high-water mark.")
    else:
        st.success("Within normal operating drawdown bounds.")

with tab_ai:
    st.subheader("AI Research Handoff")
    st.write(
        "Phase 1 placeholder: export your candidate notes and paste them into your AI workspace "
        "for thesis critiques. Wire market-data APIs and Questrade MCP workflows only after "
        "backtesting and paper-trading checks pass."
    )
