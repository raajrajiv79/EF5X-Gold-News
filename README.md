# EF 5X Gold News Intelligence V1.0

## Run
1. Install Python 3.10+.
2. Extract this ZIP and open a terminal in the folder.
3. Run: `pip install -r requirements.txt`
4. Run: `streamlit run app.py`
5. Open the local URL printed by Streamlit (usually http://localhost:8501).

## Included
- US economic calendar: Previous, Forecast, Actual, event impact and provider surprise.
- Basic rule-based first-pass gold bias: bullish, bearish, neutral, waiting or review event.
- Separate dashboard; no changes to EF 5X and no trade execution.

## Data limitation
The Helious no-key tier is delayed by approximately one hour and has limited history. It is a prototype feed, not suitable for time-critical live news execution. Confirm important releases independently.

## Not included yet
DXY, US 10-year yield and XAUUSD price confirmation; live headline sentiment; Pine Script integration.

API documentation: https://helious.io/developers/economic-calendar-api/
Endpoint: https://api.helious.io/v1/calendar
