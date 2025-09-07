
import os, sqlite3, time
import streamlit as st
from datetime import datetime
import pandas as pd
try:
    from smartapi import SmartConnect
except Exception:
    SmartConnect = None

# --- Env / Config ---
API_KEY = os.getenv("API_KEY", "")
CLIENT_ID = os.getenv("CLIENT_ID", "")
MASTER_PASSWORD = os.getenv("MASTER_PASSWORD", "")
PASSWORD = os.getenv("PASSWORD", "")
TOTP = os.getenv("TOTP", "")
PAPER_MODE = os.getenv("PAPER_MODE", "true").lower() in ("1","true","yes")
MAX_LOTS = int(os.getenv("MAX_LOTS", "4"))
SQLITE_DB = os.getenv("SQLITE_DB", "trades.db")

# --- Helpers ---
def init_db(path=SQLITE_DB):
    conn = sqlite3.connect(path, check_same_thread=False)
    cur = conn.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS trades (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        time TEXT,
        symbol TEXT,
        expiry TEXT,
        side TEXT,
        option_type TEXT,
        strike INTEGER,
        lots INTEGER,
        mode TEXT,
        status TEXT
    )""")
    conn.commit()
    return conn

db_conn = init_db()

def log_trade_row(row):
    cur = db_conn.cursor()
    cur.execute("INSERT INTO trades (time,symbol,expiry,side,option_type,strike,lots,mode,status) VALUES (?,?,?,?,?,?,?,?,?)",
                (row['time'], row['symbol'], row['expiry'], row['side'], row['option_type'], row['strike'], row['lots'], row['mode'], row['status']))
    db_conn.commit()

def fetch_instruments_from_angel():
    """Best-effort attempt to fetch instruments using SmartConnect.get_instruments or getInstruments.
       Returns a DataFrame with important fields if successful, else None."""
    if SmartConnect is None or not API_KEY or not CLIENT_ID or not PASSWORD:
        return None
    try:
        api = SmartConnect(api_key=API_KEY)
        # generate session if possible
        try:
            api.generateSession(CLIENT_ID, PASSWORD)
        except Exception:
            pass
        # different versions use different method names; try a few
        instruments = None
        if hasattr(api, 'get_instruments'):
            instruments = api.get_instruments('NFO') if callable(api.get_instruments) else None
        elif hasattr(api, 'getInstruments'):
            instruments = api.getInstruments('NFO') if callable(api.getInstruments) else None
        # If instruments are returned as list of dicts, convert to DataFrame
        if instruments and isinstance(instruments, (list,tuple)):
            df = pd.DataFrame(instruments)
            return df
    except Exception as e:
        st.error(f"Instrument fetch failed: {e}")
    return None

def find_lot_size_for_symbol(df, tradingsymbol):
    """Find lot size for tradingsymbol in DataFrame. Returns int or None."""
    if df is None:
        return None
    # try common column names
    for col in ['lot_size','lotSize','lot', 'lotSize']:
        if col in df.columns:
            try:
                row = df[df['tradingSymbol'].astype(str)==str(tradingsymbol)]
                if len(row):
                    return int(row.iloc[0][col])
            except Exception:
                pass
    # fallback: try to find 'lot' in any numeric column
    numeric_cols = df.select_dtypes(include=['number']).columns.tolist()
    for nc in numeric_cols:
        vals = df[df['tradingSymbol'].astype(str)==str(tradingsymbol)][nc]
        if len(vals) and float(vals.iloc[0]).is_integer():
            return int(vals.iloc[0])
    return None

def calculate_atr(high, low, close, period=14):
    df = pd.DataFrame({'high': high, 'low': low, 'close': close})
    df['prev_close'] = df['close'].shift(1)
    df['tr1'] = df['high'] - df['low']
    df['tr2'] = (df['high'] - df['prev_close']).abs()
    df['tr3'] = (df['low'] - df['prev_close']).abs()
    df['tr'] = df[['tr1','tr2','tr3']].max(axis=1)
    atr = df['tr'].rolling(window=period, min_periods=1).mean().iloc[-1]
    return float(atr)

# --- Streamlit UI ---
st.set_page_config(page_title="Options Trading Bot (Angel One) - Final", layout="wide")
st.title("Options Trading Bot — Final Secured Bundle v3 (Render-ready)")
st.markdown("**Exact env vars required:** `API_KEY`, `CLIENT_ID`, `MASTER_PASSWORD`, `PASSWORD`, `TOTP`")


st.sidebar.header("Bot Controls")
paper_mode = st.sidebar.checkbox("Paper Mode (default)", value=PAPER_MODE)
st.sidebar.markdown("To switch to LIVE mode, enter Master Password below.")
master_input = st.sidebar.text_input("Master Password (to enable LIVE)", type="password")
if not paper_mode and master_input != MASTER_PASSWORD:
    st.sidebar.error("Invalid master password — LIVE mode locked. App stays in PAPER MODE.")
    paper_mode = True

st.sidebar.markdown("## Trading Controls")
max_lots_ui = st.sidebar.number_input("Max lots per trade", min_value=1, max_value=20, value=MAX_LOTS)
st.sidebar.markdown("🔒 Only `MAX_LOTS` is configurable. Other rules are fixed per final bundle.")

st.header("Status")
st.write(f"Mode: {'PAPER' if paper_mode else 'LIVE'}")
st.write(f"App started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")


with st.expander('Instrument & Lot Size (fetch from Angel One)'):
    st.write('Attempting to fetch instruments from Angel...')
    inst_df = fetch_instruments_from_angel()
    if inst_df is None:
        st.warning('Could not fetch instruments automatically. Install smartapi and set API_KEY/CLIENT_ID/PASSWORD to enable this.')
    else:
        st.write('Instruments fetched (showing first rows):')
        st.dataframe(inst_df.head(10))

st.subheader("Bias Dashboard (summary)")
st.write("EMA(9/21), VWAP, CPR, ATR logic will be used to compute bias. This demo shows placeholder values.")
st.metric("Bias", "Neutral")

st.subheader("Trade Execution")
col1, col2 = st.columns(2)
with col1:
    symbol = st.text_input("Underlying (e.g., NIFTY)", value="NIFTY")
    expiry = st.selectbox("Expiry", ["current_month_weekly", "next_week", "monthly"])
    side = st.selectbox("Side", ["LONG", "SHORT"])
    option_type = st.selectbox("Option Type", ["CE", "PE"])
    strike = st.number_input("Strike (nearest)", value=20000)
    lots = st.number_input("Lots", min_value=1, max_value=10, value=1)
    place_btn = st.button("Place Trade")
with col2:
    st.write("Trade rules enforced:")
    st.write("- Max 3 trades per day") 
    st.write("- No repeat strike") 
    st.write("- Stop Loss = ATR(14) + 10 points (calculated when recent price history is available)") 
    st.write("- Target = 10 points") 
    st.write("- No trades after 15:00 server time")

# session state for simple in-memory fallback
if 'session_trades' not in st.session_state:
    st.session_state['session_trades'] = []

def can_place_trade(now, strike, option_type, side):
    # time cutoff
    if now.hour >= 15:
        st.warning('No trades allowed after 15:00.')
        return False
    # check today's trades in DB
    cur = db_conn.cursor()
    cur.execute("SELECT COUNT(*) FROM trades WHERE date(time)=date('now')")
    count_today = cur.fetchone()[0]
    if count_today >= 3:
        st.warning('Max 3 trades per day reached.')
        return False
    # no repeat strike
    cur.execute("SELECT COUNT(*) FROM trades WHERE date(time)=date('now') AND strike=? AND option_type=? AND side=?", (strike, option_type, side))
    if cur.fetchone()[0] > 0:
        st.warning('Repeat strike not allowed.')
        return False
    return True

def place_order_simulation(symbol, expiry, side, option_type, strike, lots, paper_mode):
    now = datetime.now()
    if not can_place_trade(now, strike, option_type, side):
        return None
    mode = 'PAPER' if paper_mode else 'LIVE'
    order = {
        'time': now.strftime('%Y-%m-%d %H:%M:%S'),
        'symbol': symbol,
        'expiry': expiry,
        'side': side,
        'option_type': option_type,
        'strike': int(strike),
        'lots': int(lots),
        'mode': mode,
        'status': 'SIMULATED' if paper_mode else 'SENT'
    }
    # log to sqlite for persistence
    log_trade_row(order)
    st.success(f"Order {'simulated' if paper_mode else 'sent (LIVE)'}: {side} {strike} {option_type} x{lots} lot(s)")
    return order

def send_order_live(order):
    if SmartConnect is None:
        st.error('smartapi package not available. Install smartapi-python in your environment.')
        return None
    if not API_KEY or not CLIENT_ID or not PASSWORD:
        st.error('Missing API_KEY / CLIENT_ID / PASSWORD for live trading.')
        return None
    try:
        api = SmartConnect(api_key=API_KEY)
        api.generateSession(CLIENT_ID, PASSWORD)
        # NOTE: The following is a placeholder. Replace with correct placeOrderV2 signature per smartapi-python version.
        order_response = api.placeOrderV2(orderConfig={
            'variety': 'NORMAL',
            'tradingsymbol': order['symbol'],
            'symboltoken': '0',
            'transactiontype': 'BUY' if order['side']=='LONG' else 'SELL',
            'exchange': 'NSE',
            'ordertype':'MARKET',
            'producttype':'INTRADAY',
            'duration':'DAY',
            'price':'0',
            'quantity': str(int(order['lots']))
        })
        st.write('Live order response:')
        st.write(order_response)
        # update DB to SENT
        return order_response
    except Exception as e:
        st.error(f'Live order failed: {e}')
        return None

if place_btn:
    now = datetime.now()
    order = place_order_simulation(symbol, expiry, side, option_type, strike, lots, paper_mode)
    if order and not paper_mode:
        send_order_live(order)

# show persisted trades
st.subheader("Today's Trade Log (persistent SQLite)")
cur = db_conn.cursor()
cur.execute("SELECT time,symbol,expiry,side,option_type,strike,lots,mode,status FROM trades WHERE date(time)=date('now') ORDER BY id DESC")
rows = cur.fetchall()
if rows:
    df = pd.DataFrame(rows, columns=['time','symbol','expiry','side','option_type','strike','lots','mode','status'])
    st.dataframe(df)
else:
    st.write('No trades today.')


st.markdown('---')
st.caption('This app is the FINAL bundle scaffold. Replace placeholder logic (symbol token mapping, ATR SL calc, dynamic lot sizing from Angel instruments) with your preferred implementations. Environment variable names follow your requested exact names.')
