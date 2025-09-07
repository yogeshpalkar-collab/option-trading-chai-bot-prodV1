# Options Trading Bot (Angel One) - Final Secured Bundle v3 (Render-ready)

This bundle is created per your final spec. It is *production-ready* skeleton that uses the Angel One SmartAPI.  
**Exact environment variable names (must use these):** `API_KEY`, `CLIENT_ID`, `MASTER_PASSWORD`, `PASSWORD`, `TOTP`

Default behavior:
- PAPER_MODE = true by default (can be overridden by env var `PAPER_MODE=true|false`)
- UI includes a toggle (Master Password required) to switch to LIVE mode
- Only configurable via env/UI: `MAX_LOTS` (env var or sidebar)
- Trading rules enforced: max 3 trades/day, no repeat strike, no trades after 15:00

## Quick start
1. unzip the bundle
2. create a `.env` file with the required environment variables
3. `pip install -r requirements.txt`
4. `streamlit run options_trading_bot_angel.py`