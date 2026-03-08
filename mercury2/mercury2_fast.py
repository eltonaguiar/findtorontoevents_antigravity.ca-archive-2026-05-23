#!/usr/bin/env python3
"""
Mercury2 Fast - High Frequency Crypto Variant
Simplified version with tighter stops and shorter holds for more frequent signals.
Pandas-free implementation.
"""

import json
import random
from datetime import datetime, timedelta
from pathlib import Path

# Fast mercury2 configuration
SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT",
    "DOGEUSDT", "ADAUSDT", "AVAXUSDT", "TRXUSDT", "DOTUSDT",
]

def get_mock_crypto_data(symbols):
    """Generate mock crypto price data for testing."""
    data = {}
    base_date = datetime.now() - timedelta(days=30)  # Shorter history for fast variant

    for symbol in symbols:
        # Generate 30 days of mock hourly data
        prices = []
        current_price = random.uniform(0.1, 50000)  # Random crypto price

        for i in range(30 * 24):  # 30 days * 24 hours
            # Add some random walk with slight upward trend
            change = random.uniform(-0.03, 0.04)  # Higher volatility for crypto
            current_price *= (1 + change)
            current_price = max(current_price, 0.01)  # Floor at $0.01

            date = base_date + timedelta(hours=i)
            prices.append({
                'timestamp': date.isoformat(),
                'close': round(current_price, 4),
                'high': round(current_price * random.uniform(1.00, 1.05), 4),
                'low': round(current_price * random.uniform(0.95, 1.00), 4),
                'volume': random.randint(100000, 10000000)
            })

        data[symbol] = prices

    return data

def compute_simple_crypto_indicators(price_data, symbol):
    """Compute basic crypto indicators without pandas."""
    prices = [p['close'] for p in price_data[symbol]][-50:]  # Last 50 hours

    if len(prices) < 20:
        return {}

    # Simple moving averages
    sma_20 = sum(prices[-20:]) / 20
    sma_50 = sum(prices) / len(prices) if len(prices) >= 50 else sma_20

    # RSI calculation (simplified)
    gains = []
    losses = []
    for i in range(1, len(prices)):
        change = prices[i] - prices[i-1]
        if change > 0:
            gains.append(change)
            losses.append(0)
        else:
            gains.append(0)
            losses.append(abs(change))

    avg_gain = sum(gains[-14:]) / 14 if gains else 0
    avg_loss = sum(losses[-14:]) / 14 if losses else 0
    rsi = 100 - (100 / (1 + (avg_gain / avg_loss))) if avg_loss > 0 else 100

    # ATR-like volatility (simplified)
    ranges = []
    for i in range(1, len(prices)):
        high = price_data[symbol][-(len(prices)-i)]['high']
        low = price_data[symbol][-(len(prices)-i)]['low']
        ranges.append(high - low)

    atr = sum(ranges[-14:]) / 14 if ranges else 0

    return {
        'sma_20': sma_20,
        'sma_50': sma_50,
        'rsi': rsi,
        'atr': atr,
        'current_price': prices[-1]
    }

def generate_fast_crypto_signal(symbol, indicators, price_data):
    """Generate fast crypto signal with tight risk management."""
    current = indicators['current_price']
    sma_20 = indicators['sma_20']
    rsi = indicators['rsi']
    atr = indicators['atr']

    score = 0
    reasons = []

    # Fast crypto conditions - focus on momentum and volatility
    if current > sma_20:
        score += 25
        reasons.append("Price above 20SMA")
    if rsi < 35:  # Oversold for quick bounce
        score += 30
        reasons.append("Oversold RSI")
    if atr > 0 and (current - indicators.get('sma_50', current)) / atr > 0.5:  # Some volatility
        score += 20
        reasons.append("High volatility setup")

    # Volume check (simplified)
    recent_volume = sum(p['volume'] for p in price_data[symbol][-5:])
    avg_volume = sum(p['volume'] for p in price_data[symbol][-20:]) / 20
    if recent_volume > avg_volume * 1.2:
        score += 15
        reasons.append("Volume increasing")

    return score, reasons

def run_mercury2_fast():
    """Run fast mercury2 crypto scanner."""

    print(f"Mercury2 Fast - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Asset Class: crypto ({len(SYMBOLS)} symbols)")
    print("Fast variant: tight stops, short holds (2-8 hours)")
    print()

    # Get mock data (replace with real data when available)
    print("Generating mock crypto data...")
    price_data = get_mock_crypto_data(SYMBOLS)

    # Compute indicators
    print("Computing indicators...")
    indicators = {}
    for symbol in SYMBOLS:
        indicators[symbol] = compute_simple_crypto_indicators(price_data, symbol)

    # Generate signals
    today = datetime.now()
    print(f"Generating signals for {today.strftime('%Y-%m-%d %H:%M')}...")

    all_signals = []
    for symbol in SYMBOLS:
        try:
            score, reasons = generate_fast_crypto_signal(symbol, indicators[symbol], price_data)
            if score > 45:  # Higher threshold for crypto
                # Fast variant: shorter holds, tighter stops
                hold_hours = random.choice([2, 4, 6, 8])  # 2-8 hours
                expiry_date = (today + timedelta(hours=hold_hours)).strftime('%Y-%m-%d %H:%M:%S')

                # Tighter risk management for crypto
                atr = indicators[symbol]['atr']
                if atr > 0:
                    tp_pct = min(0.05, atr * 1.5 / indicators[symbol]['current_price'])  # 1.5 ATR or 5% max
                    sl_pct = min(0.03, atr * 1.0 / indicators[symbol]['current_price'])  # 1.0 ATR or 3% max
                else:
                    tp_pct = 0.04
                    sl_pct = 0.02

                signal = {
                    "id": f"mercury2_fast_{symbol}_{today.strftime('%Y%m%d_%H%M')}",
                    "algorithm": "Mercury2 Fast",
                    "algo_type": "Fast Crypto ML",
                    "asset_class": "crypto",
                    "asset_label": "Cryptocurrency Fast",
                    "ticker": symbol,
                    "action": "BUY",
                    "entry_price": round(indicators[symbol]['current_price'], 4),
                    "tp_price": round(indicators[symbol]['current_price'] * (1 + tp_pct), 4),
                    "sl_price": round(indicators[symbol]['current_price'] * (1 - sl_pct), 4),
                    "tp_pct": round(tp_pct, 4),
                    "sl_pct": round(sl_pct, 4),
                    "score": round(score, 4),
                    "reasons": reasons,
                    "generated_at": datetime.now().strftime('%Y-%m-%d %H:%M:%S EST'),
                    "generated_date": today.strftime('%Y-%m-%d'),
                    "expiry_date": expiry_date,
                    "hold_hours_max": hold_hours,
                    "status": "OPEN",
                    "resolved_at": None,
                    "resolved_price": None,
                    "resolved_reason": None,
                    "pnl_pct": None,
                    "pnl_dollar": None,
                }
                all_signals.append(signal)

        except Exception as e:
            print(f"  {symbol} error: {e}")

    # Load existing picks
    picks_file = Path(__file__).parent / "mercury2_fast_picks.json"
    if picks_file.exists():
        try:
            with open(picks_file, 'r') as f:
                data = json.load(f)
                existing_picks = data.get("picks", [])
        except:
            existing_picks = []
    else:
        existing_picks = []

    # Filter out expired picks
    active_picks = []
    for pick in existing_picks:
        if pick["status"] == "OPEN":
            try:
                expiry = datetime.strptime(pick["expiry_date"], '%Y-%m-%d %H:%M:%S')
                if expiry > today:
                    active_picks.append(pick)
            except:
                pass  # Skip invalid dates

    # Add new signals (avoid duplicates)
    existing_ids = {p["id"] for p in active_picks}
    new_signals = [s for s in all_signals if s["id"] not in existing_ids]
    active_picks.extend(new_signals)

    # Save updated picks
    output_data = {
        "generated_at": datetime.now().isoformat(),
        "asset_class": "crypto",
        "algorithms": ["Mercury2 Fast"],
        "picks": active_picks
    }

    with open(picks_file, 'w') as f:
        json.dump(output_data, f, indent=2)

    print(f"\nGenerated {len(new_signals)} new signals")
    print(f"Total active picks: {len(active_picks)}")
    print(f"Saved to: {picks_file}")

if __name__ == "__main__":
    run_mercury2_fast()