import streamlit as st
import requests
import pandas as pd
from datetime import datetime

CAL = "https://api.helious.io/v1/calendar"
COT = "https://publicreporting.cftc.gov/resource/72hh-3qpy.json"
YF = "https://query1.finance.yahoo.com/v8/finance/chart/"
H = {"User-Agent": "Mozilla/5.0 EF5X research dashboard"}

st.set_page_config(
    page_title="EF 5X Institutional Intelligence",
    page_icon="🟡",
    layout="wide"
)

st.title("🟡 EF 5X — Institutional Intelligence V2.0")
st.caption(
    "Research dashboard only. No trade execution. "
    "EF 5X S1–S5 are not modified."
)

with st.sidebar:
    st.header("Settings")

    past = st.selectbox("Past calendar days", [0, 1], 1)
    future = st.selectbox("Upcoming calendar days", [1, 3, 7], 2)

    st.caption("Economic calendar may be delayed.")
    st.divider()

    st.subheader("Manual fallback if quote feed fails")

    md = st.number_input(
        "Current DXY",
        min_value=0.0,
        value=0.0,
        format="%.3f"
    )

    mpd = st.number_input(
        "Previous DXY",
        min_value=0.0,
        value=0.0,
        format="%.3f"
    )

    my = st.number_input(
        "Current US 10Y yield (%)",
        min_value=0.0,
        value=0.0,
        format="%.3f"
    )

    mpy = st.number_input(
        "Previous US 10Y yield (%)",
        min_value=0.0,
        value=0.0,
        format="%.3f"
    )


def n(v):
    try:
        return float(
            str(v).replace(",", "").replace("%", "").strip()
        )
    except:
        return None


def event_bias(title, a, f):

    if a is None or f is None:
        return "⚪ WAITING FOR ACTUAL", 0

    diff = a - f

    if diff == 0:
        return "⚪ NEUTRAL", 0

    t = title.lower()

    higher_bull = [
        "unemployment",
        "jobless claims",
        "initial claims",
        "continuing claims"
    ]

    higher_bear = [
        "cpi",
        "inflation",
        "ppi",
        "pce price",
        "payroll",
        "employment change",
        "average hourly earnings",
        "wage",
        "retail sales",
        "gdp",
        "pmi",
        "fed funds",
        "interest rate",
        "policy rate"
    ]

    if any(k in t for k in higher_bull):
        bull = diff > 0

    elif any(k in t for k in higher_bear):
        bull = diff < 0

    else:
        return "⚪ REVIEW EVENT", 0

    return (
        ("🟢 BULLISH", 1)
        if bull
        else ("🔴 BEARISH", -1)
    )


@st.cache_data(ttl=90)
def calendar(p, f):

    r = requests.get(
        CAL,
        params={
            "days_back": p,
            "days_ahead": f,
            "country": "US"
        },
        headers=H,
        timeout=20
    )

    r.raise_for_status()

    return r.json()


@st.cache_data(ttl=300)
def quote(symbol):

    url = YF + requests.utils.quote(symbol, safe="")

    r = requests.get(
        url,
        params={
            "range": "5d",
            "interval": "1d"
        },
        headers=H,
        timeout=15
    )

    r.raise_for_status()

    res = r.json().get("chart", {}).get("result")

    if not res:
        raise ValueError("No quote data returned")

    closes = [
        x for x in
        res[0]["indicators"]["quote"][0].get("close", [])
        if x is not None
    ]

    if len(closes) < 2:
        raise ValueError("Insufficient observations")

    return float(closes[-1]), float(closes[-2])


@st.cache_data(ttl=3600)
def cot_gold():

    params = {
        "$select": (
            "report_date_as_yyyy_mm_dd,"
            "market_and_exchange_names,"
            "cftc_contract_market_code,"
            "open_interest_all,"
            "m_money_positions_long_all,"
            "m_money_positions_short_all"
        ),
        "$where": "cftc_contract_market_code='088691'",
        "$order": "report_date_as_yyyy_mm_dd DESC",
        "$limit": "2"
    }

    r = requests.get(
        COT,
        params=params,
        headers=H,
        timeout=25
    )

    r.raise_for_status()

    rows = r.json()

    if not rows:
        raise ValueError("No CFTC Gold rows")

    return rows


def inv_direction(cur, prev, inverse=False):

    delta = cur - prev

    if abs(delta) < 1e-10:
        return "FLAT", 0

    score = 1 if delta > 0 else -1

    if inverse:
        score = -score

    return (
        "RISING" if delta > 0 else "FALLING",
        score
    )


# ==================================================
# 1. ECONOMIC NEWS
# ==================================================

st.header("1. US Economic News")

try:

    payload = calendar(past, future)

    meta = payload.get("meta", {})
    events = payload.get("data", {}).get("events", [])

    st.caption(
        f"Feed: {meta.get('tier', 'unknown')} | "
        f"Approx. delay: "
        f"{int(meta.get('delay_sec', 0)) // 60} min | "
        f"Retrieved: "
        f"{datetime.now().astimezone():%d %b %Y %I:%M %p %Z}"
    )

except Exception as e:

    events = []

    st.warning(
        f"Calendar temporarily unavailable: {e}"
    )


rows = []
news_scores = []

for e in events:

    label, score = event_bias(
        e.get("title", ""),
        n(e.get("actual")),
        n(e.get("forecast"))
    )

    if e.get("status") == "printed" and score:
        news_scores.append(score)

    rows.append({
        "Time UTC": e.get("datetime_utc", ""),
        "Event": e.get("title", ""),
        "Impact": e.get("impact", "—"),
        "Previous": e.get("previous") or "—",
        "Forecast": e.get("forecast") or "—",
        "Actual": e.get("actual") or "—",
        "Provider surprise": e.get("surprise", "—"),
        "Initial gold bias": label
    })


news_score = sum(news_scores)

st.metric(
    "Rule-based news bias",
    "BULLISH" if news_score > 0
    else "BEARISH" if news_score < 0
    else "NEUTRAL / NO CONFIRMED SURPRISE"
)

if rows:

    st.dataframe(
        pd.DataFrame(rows),
        use_container_width=True,
        hide_index=True
    )

else:

    st.info("No US events returned for this range.")


# ==================================================
# 2. DXY AND US TREASURY YIELD
# ==================================================

st.header("2. Dollar and US Treasury Yield")

c1, c2 = st.columns(2)

dxy_score = 0
yield_score = 0


with c1:

    st.subheader("US Dollar Index (DXY)")

    try:

        dxy, dxy_prev = quote("DX-Y.NYB")

        src = "Yahoo Finance indicative quote (unofficial)"

    except Exception as e:

        dxy, dxy_prev = (
            (md, mpd)
            if md > 0 and mpd > 0
            else (None, None)
        )

        src = (
            "Manual input"
            if dxy is not None
            else str(e)
        )

    if dxy is not None:

        direction, dxy_score = inv_direction(
            dxy,
            dxy_prev,
            True
        )

        st.metric(
            "DXY",
            f"{dxy:.3f}",
            f"{dxy - dxy_prev:+.3f}"
        )

        st.write(
            f"{direction} | Gold implication: "
            f"**{'BULLISH' if dxy_score > 0 else 'BEARISH' if dxy_score < 0 else 'NEUTRAL'}**"
        )

        st.caption(src)

    else:

        st.warning(
            f"Quote unavailable: {src}. "
            "Enter values in sidebar."
        )


with c2:

    st.subheader("US 10-Year Treasury Yield")

    try:

        yt, yp = quote("^TNX")

        src = "Yahoo Finance indicative quote (unofficial)"

    except Exception as e:

        yt, yp = (
            (my, mpy)
            if my > 0 and mpy > 0
            else (None, None)
        )

        src = (
            "Manual input"
            if yt is not None
            else str(e)
        )

    if yt is not None:

        direction, yield_score = inv_direction(
            yt,
            yp,
            True
        )

        st.metric(
            "US 10Y yield",
            f"{yt:.3f}%",
            f"{yt - yp:+.3f} pp"
        )

        st.write(
            f"{direction} | Gold implication: "
            f"**{'BULLISH' if yield_score > 0 else 'BEARISH' if yield_score < 0 else 'NEUTRAL'}**"
        )

        st.caption(src)

    else:

        st.warning(
            f"Quote unavailable: {src}. "
            "Enter values in sidebar."
        )


# ==================================================
# 3. CFTC GOLD FUTURES POSITIONING
# ==================================================

st.header("3. CFTC Gold Futures Positioning")

cot_score = 0

try:

    cr = cot_gold()

    latest = cr[0]

    long = int(
        latest.get("m_money_positions_long_all") or 0
    )

    short = int(
        latest.get("m_money_positions_short_all") or 0
    )

    net = long - short

    st.caption(
        f"Official CFTC Disaggregated Futures-Only | "
        f"Report date: "
        f"{latest.get('report_date_as_yyyy_mm_dd', '—')} | "
        f"{latest.get('market_and_exchange_names', '')}"
    )

    a, b, c = st.columns(3)

    a.metric("Managed Money Long", f"{long:,}")
    b.metric("Managed Money Short", f"{short:,}")
    c.metric("Net", f"{net:+,}")

    if len(cr) > 1:

        old = (
            int(cr[1].get("m_money_positions_long_all") or 0)
            -
            int(cr[1].get("m_money_positions_short_all") or 0)
        )

        change = net - old

        cot_score = (
            1 if change > 0
            else -1 if change < 0
            else 0
        )

        st.write(
            f"Weekly net-position change: "
            f"**{change:+,} contracts**"
        )

    st.dataframe(
        pd.DataFrame(cr),
        use_container_width=True,
        hide_index=True
    )

except Exception as e:

    st.warning(
        f"CFTC data unavailable: {e}"
    )


# ==================================================
# 4. S6 MACRO CONFLUENCE
# ==================================================

st.header("4. S6 Macro Confluence")

available = [
    v for v in [
        news_score,
        dxy_score,
        yield_score,
        cot_score
    ]
    if v != 0
]

total = sum(available)

if len(available) < 2:

    result = "🟡 INSUFFICIENT DATA — WAIT"
    confidence = "LOW"

elif total >= 2:

    result = "🟢 BULLISH GOLD BIAS"

    confidence = (
        "MODERATE"
        if len(available) < 4
        else "STRONGER AGREEMENT"
    )

elif total <= -2:

    result = "🔴 BEARISH GOLD BIAS"

    confidence = (
        "MODERATE"
        if len(available) < 4
        else "STRONGER AGREEMENT"
    )

else:

    result = "⚪ MIXED / NEUTRAL — WAIT"
    confidence = "LOW"


a, b = st.columns(2)

a.metric("Combined macro bias", result)
b.metric("Agreement", confidence)

st.write(
    f"Directional inputs: {len(available)} / 4 | "
    f"Composite score: {total:+d}"
)

st.warning(
    "Heuristic research score only, not a validated "
    "probability or trade signal. DXY/yield quotes can be "
    "delayed or unavailable. COT is weekly and backward-looking. "
    "Confirm with live XAUUSD price action. This version does "
    "not calculate entries, SL or targets."
)

st.caption(
    "Sources: Helious calendar; CFTC Public Reporting "
    "Environment, Disaggregated Futures Only, Gold contract "
    "088691; Yahoo Finance chart endpoint for indicative quotes. "
    "EF 5X S1–S5 unchanged."
)
