#!/usr/bin/env python3
"""
Resolution Engine: Checks outcomes of manual strategy signals
Updates win/loss records and recalculates AI genius scores
"""

import json
import os
import sys
from datetime import datetime, timedelta
import mysql.connector
import requests

sys.path.insert(0, '/mnt/c/findtorontoevents_antigravity.ca')


class SignalResolutionEngine:
    """
    Fetches current prices and resolves active signals to win/loss.
    Updates AI genius tracking database.
    """
    
    def __init__(self, db_config: dict = None):
        self.db_config = db_config or {
            'host': 'mysql.50webs.com',
            'user': os.getenv('DB_USER', 'ejaguiar1_stocks'),
            'password': os.getenv('DB_PASS', ''),
            'database': 'ejaguiar1_stocks',
        }
    
    def _calculate_final_pnl(self, direction: str, outcome: str, entry: float, 
                             target: float, stop: float) -> float:
        """Calculate final P&L when TP or SL is hit."""
        if direction == 'long':
            if outcome == 'win':
                return (target - entry) / entry * 100
            else:  # loss
                return (stop - entry) / entry * 100
        else:  # short
            if outcome == 'win':
                return (entry - target) / entry * 100
            else:  # loss
                return (entry - stop) / entry * 100
    
    def fetch_crypto_price(self, ticker: str) -> float:
        """Fetch current price from CoinGecko (free tier)."""
        try:
            coin_map = {
                'BTC': 'bitcoin', 'ETH': 'ethereum', 'SOL': 'solana',
                'FET': 'fetch-ai', 'DOGE': 'dogecoin', 'SHIB': 'shiba-inu'
            }
            coin_id = coin_map.get(ticker, ticker.lower())
            
            response = requests.get(
                f'https://api.coingecko.com/api/v3/simple/price',
                params={
                    'ids': coin_id,
                    'vs_currencies': 'usd',
                    'include_24hr_change': 'true'
                },
                timeout=10
            )
            data = response.json()
            return data[coin_id]['usd']
        except Exception as e:
            print(f"Error fetching {ticker}: {e}")
            return None
    
    def fetch_stock_price(self, ticker: str) -> float:
        """Fetch current price from Yahoo Finance (via yfinance in production)."""
        # In production, use yfinance
        # yf.Ticker(ticker).history(period='1d')['Close'].iloc[-1]
        try:
            import yfinance as yf
            ticker_obj = yf.Ticker(ticker)
            hist = ticker_obj.history(period='1d')
            return hist['Close'].iloc[-1] if not hist.empty else None
        except:
            return None
    
    def resolve_signal(self, signal: dict) -> dict:
        """
        Determine if signal hit TP, SL, or is still active.
        
        Returns:
            dict with outcome, exit_price, pnl_percent, etc.
        """
        ticker = signal['ticker']
        asset_class = signal['asset_class']
        direction = signal['direction']
        entry = signal['entry_price']
        target = signal['target_price']
        stop = signal['stop_loss']
        created = signal['created_at']
        expected_resolution = signal['expected_resolution']
        
        # Get current price
        if asset_class == 'crypto':
            current = self.fetch_crypto_price(ticker)
        else:
            current = self.fetch_stock_price(ticker)
        
        if not current:
            return {'status': 'error', 'message': 'Price fetch failed'}
        
        # Calculate P&L
        if direction == 'long':
            pnl_pct = (current - entry) / entry * 100
            
            # Check if TP or SL hit
            if current >= target:
                outcome = 'win'
                exit_price = target
            elif current <= stop:
                outcome = 'loss'
                exit_price = stop
            else:
                outcome = None  # Still active
                exit_price = current
                
        else:  # short
            pnl_pct = (entry - current) / entry * 100
            
            if current <= target:  # For short, target is lower
                outcome = 'win'
                exit_price = target
            elif current >= stop:  # Stop is higher
                outcome = 'loss'
                exit_price = stop
            else:
                outcome = None
                exit_price = current
        
        holding_days = (datetime.now() - created).days
        
        # Check expiration (10 days max hold)
        expired = holding_days > 10 and not outcome
        if expired:
            outcome = 'expired'
        
        return {
            'outcome': outcome,
            'current_price': current,
            'exit_price': exit_price if outcome else current,
            'pnl_percent': pnl_pct if not outcome else self._calculate_final_pnl(direction, outcome, entry, target, stop),
            'holding_days': holding_days,
            'max_drawdown': None,  # Would need intraday data
            'status': 'resolved' if outcome else 'active'
        }
    
    def update_ai_genius_scores(self, signal: dict, outcome: str):
        """
        Update AI genius tracking based on individual model votes vs outcome.
        """
        try:
            conn = mysql.connector.connect(**self.db_config)
            cursor = conn.cursor()
            
            ai_models = json.loads(signal['ai_models_used'])
            asset_class = signal['asset_class']
            direction = signal['direction']  # The actual signal direction
            
            # For each AI that voted, check if correct
            ai_accuracy = {}
            
            for model in ai_models:
                # Fetch prediction details from stored json (in production, store per-model votes)
                # For now, assume all AIs that contributed were in consensus direction
                was_correct = outcome == 'win'
                ai_accuracy[model] = 'correct' if was_correct else 'wrong'
                
                # Update genius tracker
                cursor.execute("""
                    INSERT INTO ai_genius_tracker 
                    (model_name, asset_class, total_predictions, correct_predictions)
                    VALUES (%s, %s, 1, %s)
                    ON DUPLICATE KEY UPDATE
                    total_predictions = total_predictions + 1,
                    correct_predictions = correct_predictions + VALUES(correct_predictions)
                """, (model, asset_class, 1 if was_correct else 0))
            
            conn.commit()
            cursor.close()
            conn.close()
            
            return ai_accuracy
            
        except Exception as e:
            print(f"Error updating genius scores: {e}")
            return {}
    
    def update_consensus_performance(self, signal: dict, outcome: str):
        """Update performance tracking for this consensus type."""
        try:
            conn = mysql.connector.connect(**self.db_config)
            cursor = conn.cursor()
            
            consensus_type = signal['ai_consensus_vote']
            asset_class = signal['asset_class']
            is_win = outcome == 'win'
            
            cursor.execute("""
                INSERT INTO consensus_performance
                (consensus_type, asset_class, total_signals, wins, losses)
                VALUES (%s, %s, 1, %s, %s)
                ON DUPLICATE KEY UPDATE
                total_signals = total_signals + 1,
                wins = wins + VALUES(wins),
                losses = losses + VALUES(losses),
                win_rate = (wins + VALUES(wins)) / (total_signals + 1) * 100
            """, (consensus_type, asset_class, 1 if is_win else 0, 0 if is_win else 1))
            
            conn.commit()
            cursor.close()
            conn.close()
            
        except Exception as e:
            print(f"Error updating consensus performance: {e}")
    
    def run_resolution(self):
        """
        Main loop: Check all active signals and resolve if TP/SL hit or expired.
        """
        print(f"{'='*60}")
        print(f"SIGNAL RESOLUTION ENGINE")
        print(f"Started: {datetime.now()}")
        print(f"{'='*60}\n")
        
        try:
            conn = mysql.connector.connect(**self.db_config)
            cursor = conn.cursor(dictionary=True)
            
            # Get signals ready for resolution (past expected date or older than 1 day)
            cursor.execute("""
                SELECT * FROM manual_signals
                WHERE status = 'active'
                AND (expected_resolution <= CURDATE() 
                     OR created_at <= DATE_SUB(NOW(), INTERVAL 1 DAY))
                ORDER BY created_at ASC
                LIMIT 100
            """)
            
            signals = cursor.fetchall()
            print(f"Found {len(signals)} signals ready for resolution\n")
            
            resolved = 0
            wins = 0
            losses = 0
            
            for signal in signals:
                print(f"Resolving {signal['signal_id']} ({signal['ticker']})...")
                
                result = self.resolve_signal(signal)
                
                if result['status'] == 'error':
                    print(f"  ERROR: {result['message']}")
                    continue
                
                if result['status'] == 'active':
                    print(f"  Still active: Current P&L {result['pnl_percent']:.2f}%")
                    continue
                
                # Update signal record
                outcome = result['outcome']
                cursor.execute("""
                    UPDATE manual_signals
                    SET status = 'resolved',
                        resolved_at = NOW(),
                        outcome = %s,
                        exit_price = %s,
                        pnl_percent = %s,
                        holding_days = %s,
                        ai_accuracy_post_fact = %s
                    WHERE id = %s
                """, (
                    outcome,
                    result['exit_price'],
                    result['pnl_percent'],
                    result['holding_days'],
                    json.dumps({}),  # Would populate with actual model predictions
                    signal['id']
                ))
                
                # Update tracking tables
                self.update_ai_genius_scores(signal, outcome)
                self.update_consensus_performance(signal, outcome)
                
                resolved += 1
                if outcome == 'win':
                    wins += 1
                elif outcome == 'loss':
                    losses += 1
                
                print(f"  RESOLVED: {outcome.upper()} | P&L: {result['pnl_percent']:.2f}%")
            
            conn.commit()
            cursor.close()
            conn.close()
            
            print(f"\n{'='*60}")
            print(f"RESOLUTION COMPLETE")
            print(f"Resolved: {resolved} | Wins: {wins} | Losses: {losses}")
            print(f"Win Rate: {wins/(wins+losses)*100:.1f}%" if (wins+losses) > 0 else "N/A")
            print(f"{'='*60}")
            
        except Exception as e:
            print(f"Fatal error: {e}")
            return False
        
        return True


if __name__ == '__main__':
    engine = SignalResolutionEngine()
    
    # Can also run on-demand for specific signals
    if len(sys.argv) > 1:
        # Single signal resolution mode
        signal_id = sys.argv[1]
        print(f"Single signal resolution: {signal_id}")
    else:
        # Batch resolution mode
        engine.run_resolution()
