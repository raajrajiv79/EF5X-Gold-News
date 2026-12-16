import streamlit as st
import requests
import pandas as pd
from datetime import datetime

API = "https://api.helious.io/v1/calendar"
st.set_page_config(page_title="EF 5X Gold News Intelligence", page_icon="🟡", layout="wide")
st.title("🟡 EF 5X — Gold News Intelligence V1.0")
st.caption("News dashboard only. It does not place trades or modify EF 5X signals.")

with st.sidebar:
    st.header("Settings")
    back = st.selectbox("Past days", [0, 1], index=1)
    ahead = st.selectbox("Upcoming days", [1, 3, 7], index=2)
    st.caption("The no-key data tier is delayed by about one hour. Not suitable as a real-time release trigger.")

def num(v):
    try:
        return float(str(v).replace(",", "").replace("%", "").strip())
    except (ValueError, TypeError):
        return None

def bias(title, actual, forecast):
    if actual is None or forecast is None:
        return "⚪ WAITING FOR ACTUAL", 0
    d = actual - forecast
    if d == 0:
        return "⚪ NEUTRAL", 0
    t = title.lower()
    higher_bull = ["unemployment", "jobless claims", "initial claims", "continuing claims"]
    higher_bear = ["cpi", "inflation", "ppi", "pce price", "payroll", "employment change",
                   "average hourly earnings", "wage", "retail sales", "gdp", "pmi",
                   "fed funds", "interest rate", "policy rate"]
    if any(x in t for x in higher_bull):
        is_bull = d > 0
    elif any(x in t for x in higher_bear):
        is_bull = d < 0
    else:
        return "⚪ REVIEW EVENT", 0
    return ("🟢 BULLISH", 1) if is_bull else ("🔴 BEARISH", -1)

@st.cache_data(ttl=60)
def get_events(past, future):
    r = requests.get(API, params={"days_back": past, "days_ahead": future, "country": "US"}, timeout=20)
    r.raise_for_status()
    return r.json()

try:
    payload = get_events(back, ahead)
except Exception as e:
    st.error(f"Calendar feed unavailable: {e}")
    st.stop()

meta = payload.get("meta", {})
events = payload.get("data", {}).get("events", [])
st.caption(f"Feed tier: {meta.get('tier','unknown')} | Delay: {int(meta.get('delay_sec',0))//60} min | Retrieved: {datetime.now().astimezone():%d %b %Y %I:%M:%S %p %Z}")

rows = []
for e in events:
    label, score = bias(e.get("title",""), num(e.get("actual")), num(e.get("forecast")))
    rows.append({
        "Time (UTC)": e.get("datetime_utc",""),
        "Event": e.get("title",""),
        "Impact": e.get("impact","—"),
        "Previous": e.get("previous") if e.get("previous") is not None else "—",
        "Forecast": e.get("forecast") if e.get("forecast") is not None else "—",
        "Actual": e.get("actual") if e.get("actual") is not None else "—",
        "Provider surprise": e.get("surprise","—"),
        "Gold news bias": label,
        "_score": score,
        "_status": e.get("status","")
    })

if not rows:
    st.info("No US economic events returned for this date range.")
else:
    printed = [x for x in rows if x["_status"] == "printed" and x["_score"] != 0]
    total = sum(x["_score"] for x in printed)
    overall = "🟢 BULLISH" if total > 0 else "🔴 BEARISH" if total < 0 else "⚪ NEUTRAL / MIXED"
    a, b, c = st.columns(3)
    a.metric("Rule-based news bias", overall)
    b.metric("Events loaded", len(rows))
    c.metric("Events with actual + forecast", sum(x["Actual"] != "—" and x["Forecast"] != "—" for x in rows))
    st.subheader("US economic releases")
    df = pd.DataFrame(rows)
    st.dataframe(df[["Time (UTC)","Event","Impact","Previous","Forecast","Actual","Provider surprise","Gold news bias"]], use_container_width=True, hide_index=True)

st.subheader("How to interpret")
st.write("The prototype compares Actual with Forecast and applies a basic event-specific rule. Lower-than-forecast inflation is initially gold-positive; stronger-than-forecast payrolls are initially gold-negative; higher unemployment/jobless claims are initially gold-positive. Unknown event types are marked REVIEW EVENT.")
st.warning("This is only an initial macro bias. It does not yet confirm DXY, US 10-year yields or XAUUSD price reaction. Revisions, Fed guidance and market expectations can change the reaction. Verify important releases with an authoritative source.")
st.caption("Source: Helious Economic Calendar API. No-key tier is delayed by about one hour. No trade recommendations or automated orders.")
