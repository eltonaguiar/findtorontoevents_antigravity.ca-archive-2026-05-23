#!/usr/bin/env python3
"""
Fetch Meme Winners — bridges the PHP Meme Scanner API to the local data pipeline.
Fetches active winners from the server and saves them to data/meme_scanner_active.json.
"""
import json
import os
import requests
import datetime
from pathlib import Path

# Configuration
API_URL = "https://findtorontoevents.ca/findcryptopairs/api/meme_scanner.php?action=scan&key=memescan2026"
OUTPUT_FILE = Path("data/meme_scanner_active.json")

def fetch_meme_winners():
    print(f"Fetching meme winners from: {API_URL}")
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    try:
        resp = requests.get(API_URL, headers=headers, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        
        if not data.get('ok'):
            print(f"❌ API error: {data.get('error', 'Unknown error')}")
            return False
            
        raw_winners = data.get('winners', [])
        print(f"✅ Found {len(raw_winners)} winners from API")
        
        active_picks = []
        for w in raw_winners:
            # Map PHP fields to aggregator-compatible format
            pair = w.get('pair', '').upper().replace('_', '')
            if not pair:
                continue
                
            # If pair is just the asset (e.g., 'POPCAT'), append USDT
            if not pair.endswith('USDT') and not pair.endswith('BUSD'):
                pair += 'USDT'
                
            prediction = {
                'symbol': pair,
                'direction': 'LONG', # Meme scanner is primarily a gainer/buy scanner
                'confidence': float(w.get('score', 50)) / 100.0,
                'entry_price': float(w.get('price_at_signal', 0) or w.get('current_price', 0)),
                'take_profit': float(w.get('tp_price', 0)),
                'stop_loss': float(w.get('sl_price', 0)),
                'strategy': 'meme_scanner_v2',
                'source_system': 'meme_scanner',
                'timestamp': w.get('created_at', datetime.datetime.utcnow().isoformat()),
                'verdict': w.get('verdict', 'BUY'),
                'score': w.get('score', 0)
            }
            
            # Safe defaults if TP/SL are missing
            if prediction['entry_price'] > 0:
                if not prediction['take_profit']:
                    prediction['take_profit'] = prediction['entry_price'] * 1.10 # 10% target for memes
                if not prediction['stop_loss']:
                    prediction['stop_loss'] = prediction['entry_price'] * 0.90 # 10% stop
                    
            active_picks.append(prediction)
            
        # Save to file
        OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
        output_payload = {
            'picks': active_picks,
            'updated_at': datetime.datetime.utcnow().isoformat(),
            'source': 'meme_scanner_api'
        }
        
        with open(OUTPUT_FILE, 'w') as f:
            json.dump(output_payload, f, indent=2)
            
        print(f"✅ Successfully saved {len(active_picks)} picks to {OUTPUT_FILE}")
        return True
        
    except Exception as e:
        print(f"❌ Error fetching winners: {e}")
        return False

if __name__ == "__main__":
    fetch_meme_winners()
