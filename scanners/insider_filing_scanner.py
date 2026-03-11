import os
import requests
import pandas as pd
import logging
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(
    filename='../data_lake/logs/insider_scanner.log',
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
console = logging.StreamHandler()
console.setLevel(logging.INFO)
logging.getLogger().addHandler(console)

API_KEY = os.getenv('FMP_API_KEY')
BASE_URL = "https://financialmodelingprep.com/api/v4/insider-trading"

def fetch_recent_insider_buys():
    if not API_KEY:
        logging.error("FMP_API_KEY not found in environment variables.")
        return None
        
    logging.info("Fetching recent insider trading activity via FMP API...")
    try:
        # Fetch latest 100 insider trades
        url = f"{BASE_URL}?transactionType=P-Purchase&limit=100&apikey={API_KEY}"
        response = requests.get(url)
        
        if response.status_code != 200:
            logging.error(f"FMP API returned status {response.status_code}")
            return None
            
        data = response.json()
        if not data:
            logging.warning("No insider data returned.")
            return None
            
        df = pd.DataFrame(data)
        
        # Filter for recent buys (last 72 hours)
        cutoff_date = (datetime.now() - timedelta(days=3)).strftime('%Y-%m-%d')
        df['transactionDate'] = pd.to_datetime(df['transactionDate']).dt.strftime('%Y-%m-%d')
        df = df[df['transactionDate'] >= cutoff_date]
        
        if df.empty:
            logging.info("No significant recent insider buys found.")
            return None
            
        # Group by symbol to find aggregate buys
        df['securitiesTransacted'] = pd.to_numeric(df['securitiesTransacted'], errors='coerce')
        agg_buys = df.groupby('symbol')['securitiesTransacted'].sum().reset_index()
        
        # Filter for significant buys (e.g., > 10,000 shares)
        sig_buys = agg_buys[agg_buys['securitiesTransacted'] > 10000]
        
        if sig_buys.empty:
            logging.info("No insider buys met the volume threshold.")
            return None
            
        # Format the output
        signals = []
        for _, row in sig_buys.iterrows():
            sym = row['symbol']
            vol = row['securitiesTransacted']
            signals.append({
                'Symbol': sym,
                'Signal': 'INSIDER_BUY',
                'Volume': vol,
                'Source': 'FMP_API',
                'Date': datetime.now().strftime('%Y-%m-%d')
            })
            
        return signals

    except Exception as e:
        logging.error(f"Error fetching insider data: {e}")
        return None

def main():
    signals = fetch_recent_insider_buys()
    if signals:
        logging.info(f"Generated {len(signals)} Insider Buy Signals.")
        df_signals = pd.DataFrame(signals)
        print("====== INSIDER BUY DETECTIONS ======")
        print(df_signals.to_string(index=False))
        
        # Save to feature store
        out_dir = '../data_lake/feature_store/signals'
        os.makedirs(out_dir, exist_ok=True)
        today_str = datetime.now().strftime('%Y%m%d')
        df_signals.to_json(os.path.join(out_dir, f'insider_buys_{today_str}.json'), orient='records', indent=2)
    else:
        print("No significant insider buys detected today.")

if __name__ == "__main__":
    main()
