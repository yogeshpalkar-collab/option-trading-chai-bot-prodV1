Quick start (production-ready zip)
Files included: options_trading_bot_angel.py, requirements.txt, README.md, .env.example, deploy.md
Environment variables required (exact names): API_KEY, CLIENT_ID, MASTER_PASSWORD, PASSWORD, TOTP
Default: PAPER_MODE=true (UI toggle with MASTER_PASSWORD required to switch to LIVE)
Only configurable via UI: MAX_LOTS (others are fixed per final bundle)
How to run:
1. unzip options_trading_bot_bundle...zip
2. create .env with the variables above
3. pip install -r requirements.txt
4. python options_trading_bot_angel.py  # or follow README.md for Streamlit deployment
