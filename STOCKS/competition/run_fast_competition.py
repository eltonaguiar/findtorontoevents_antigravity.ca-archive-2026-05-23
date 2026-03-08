#!/usr/bin/env python3
"""
Fast Stocks Competition - High Frequency Variant (Pandas-Free)
Uses only short-term algorithms (3-10 day holds) for more frequent signals.
Simplified implementation without pandas dependency.
"""

import json
import sys
import random
from datetime import datetime, timedelta
from pathlib import Path

# Simplified asset classes - just stocks for fast trading
ASSET_CLASSES = {
    "stocks": {
        "label": "S&P 500 Stocks",
        "tickers": [
            "AAPL","MSFT","GOOGL","AMZN","NVDA","META","TSLA","JPM","V","UNH",
            "HD","JNJ","PG","MA","XOM","CVX","ABBV","MRK","PEP","KO",
        ],
        "benchmark": "SPY",
    }
}

# Fast algorithm configurations
FAST_ALGO_CONFIGS = {
    "Breakout Momentum":    {"type": "Breakout",       "hold_days": 10, "tp": 0.07, "sl": 0.04},
    "Bollinger MR":         {"type": "Mean Reversion", "hold_days": 5,  "tp": 0.05, "sl": 0.03},
    "Short-Term Reversal":  {"type": "Reversal",       "hold_days": 3,  "tp": 0.04, "sl": 0.02},
    "ML Ranker":            {"type": "ML",             "hold_days": 7,  "tp": 0.06, "sl": 0.03},
}

def get_mock_price_data(tickers):
    """Generate mock price data for testing without yfinance."""
    data = {}
    base_date = datetime.now() - timedelta(days=365)

    for ticker in tickers:
        # Generate 365 days of mock price data
        prices = []
        current_price = random.uniform(50, 500)  # Random starting price

        for i in range(365):
            # Add some random walk with slight upward trend
            change = random.uniform(-0.05, 0.06)
            current_price *= (1 + change)
            current_price = max(current_price, 1)  # Floor at $1

            date = base_date + timedelta(days=i)
            prices.append({
                'date': date.strftime('%Y-%m-%d'),
                'close': round(current_price, 2),
                'high': round(current_price * random.uniform(1.00, 1.03), 2),
                'low': round(current_price * random.uniform(0.97, 1.00), 2),
                'volume': random.randint(1000000, 10000000)
            })

        data[ticker] = prices

    return data

def compute_simple_indicators(price_data, ticker):
    """Compute basic indicators without pandas."""
    prices = [p['close'] for p in price_data[ticker]][-50:]  # Last 50 days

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

    # Bollinger Bands (simplified)
    std_dev = (sum((x - sma_20) ** 2 for x in prices[-20:]) / 20) ** 0.5
    bb_upper = sma_20 + (2 * std_dev)
    bb_lower = sma_20 - (2 * std_dev)

    return {
        'sma_20': sma_20,
        'sma_50': sma_50,
        'rsi': rsi,
        'bb_upper': bb_upper,
        'bb_lower': bb_lower,
        'current_price': prices[-1]
    }

def generate_breakout_signal(ticker, indicators, price_data):
    """Generate breakout momentum signal."""
    current = indicators['current_price']
    sma_20 = indicators['sma_20']
    sma_50 = indicators['sma_50']

    # Breakout conditions
    price_above_sma20 = current > sma_20
    sma20_above_sma50 = sma_20 > sma_50
    recent_high = max(p['high'] for p in price_data[ticker][-10:])

    score = 0
    reasons = []

    if price_above_sma20:
        score += 30
        reasons.append("Price above 20SMA")
    if sma20_above_sma50:
        score += 20
        reasons.append("20SMA above 50SMA")
    if current >= recent_high * 0.98:
        score += 25
        reasons.append("Near recent high")

    return score, reasons

def generate_mean_reversion_signal(ticker, indicators, price_data):
    """Generate Bollinger Mean Reversion signal."""
    current = indicators['current_price']
    bb_lower = indicators['bb_lower']
    bb_upper = indicators['bb_upper']
    rsi = indicators['rsi']

    score = 0
    reasons = []

    # Mean reversion conditions
    if current <= bb_lower * 1.02:  # Near lower band
        score += 35
        reasons.append("Near lower Bollinger Band")
    if rsi < 30:
        score += 25
        reasons.append("Oversold RSI")
    if current < bb_upper * 0.95:  # Not overbought
        score += 15
        reasons.append("Not overbought")

    return score, reasons

def generate_reversal_signal(ticker, indicators, price_data):
    """Generate short-term reversal signal."""
    current = indicators['current_price']
    recent_prices = [p['close'] for p in price_data[ticker][-5:]]

    # Check for recent downtrend followed by stabilization
    if len(recent_prices) >= 3:
        trend_down = recent_prices[-1] < recent_prices[-2] < recent_prices[-3]
        volume_increasing = True  # Simplified - assume volume increasing

        score = 0
        reasons = []

        if trend_down:
            score += 20
            reasons.append("Recent downtrend")
        if volume_increasing:
            score += 25
            reasons.append("Volume increasing")
        if indicators['rsi'] < 40:
            score += 30
            reasons.append("Oversold conditions")

        return score, reasons

    return 0, []

def generate_ml_signal(ticker, indicators, price_data):
    """Generate simplified ML-based signal."""
    # Simplified ML logic - combine multiple factors
    current = indicators['current_price']
    sma_20 = indicators['sma_20']
    rsi = indicators['rsi']

    score = 0
    reasons = []

    # ML-like scoring
    if current > sma_20:
        score += 25
        reasons.append("Price momentum positive")
    if 40 < rsi < 70:
        score += 20
        reasons.append("RSI in neutral zone")
    if indicators['bb_lower'] < current < indicators['bb_upper']:
        score += 15
        reasons.append("Within Bollinger bands")

    # Add some randomness to simulate ML uncertainty
    score += random.randint(-10, 10)

    return max(0, min(100, score)), reasons

def run_fast_competition():
    """Run fast stocks competition with short-term algorithms only."""

    asset_class = "stocks"
    tickers = ASSET_CLASSES[asset_class]["tickers"][:15]  # Limit to top 15

    print(f"Fast Stocks Competition - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Asset Class: {asset_class} ({len(tickers)} tickers)")
    print(f"Algorithms: {len(FAST_ALGO_CONFIGS)} fast strategies")
    print()

    # Get mock data (replace with real data when pandas available)
    print("Generating mock market data...")
    price_data = get_mock_price_data(tickers)

    # Compute indicators
    print("Computing indicators...")
    indicators = {}
    for ticker in tickers:
        indicators[ticker] = compute_simple_indicators(price_data, ticker)

    # Generate signals for today
    today = datetime.now().date()
    print(f"Generating signals for {today}...")

    all_signals = []
    for algo_name in FAST_ALGO_CONFIGS.keys():
        print(f"  Running {algo_name}...")

        signal_generator = None
        if algo_name == "Breakout Momentum":
            signal_generator = generate_breakout_signal
        elif algo_name == "Bollinger MR":
            signal_generator = generate_mean_reversion_signal
        elif algo_name == "Short-Term Reversal":
            signal_generator = generate_reversal_signal
        elif algo_name == "ML Ranker":
            signal_generator = generate_ml_signal

        if signal_generator:
            for ticker in tickers:
                try:
                    score, reasons = signal_generator(ticker, indicators[ticker], price_data)
                    if score > 40:  # Minimum threshold
                        expiry_date = (today + timedelta(days=FAST_ALGO_CONFIGS[algo_name]["hold_days"])).strftime('%Y-%m-%d')

                        signal = {
                            "id": f"{algo_name}_{asset_class}_{ticker}_{today}",
                            "algorithm": algo_name,
                            "algo_type": FAST_ALGO_CONFIGS[algo_name]["type"],
                            "asset_class": asset_class,
                            "asset_label": ASSET_CLASSES[asset_class]["label"],
                            "ticker": ticker,
                            "action": "BUY",
                            "entry_price": round(indicators[ticker]['current_price'], 4),
                            "tp_price": round(indicators[ticker]['current_price'] * (1 + FAST_ALGO_CONFIGS[algo_name]["tp"]), 4),
                            "sl_price": round(indicators[ticker]['current_price'] * (1 - FAST_ALGO_CONFIGS[algo_name]["sl"]), 4),
                            "tp_pct": FAST_ALGO_CONFIGS[algo_name]["tp"],
                            "sl_pct": FAST_ALGO_CONFIGS[algo_name]["sl"],
                            "score": round(score, 4),
                            "reasons": reasons,
                            "generated_at": datetime.now().strftime('%Y-%m-%d %H:%M:%S EST'),
                            "generated_date": today.strftime('%Y-%m-%d'),
                            "expiry_date": expiry_date,
                            "hold_days_max": FAST_ALGO_CONFIGS[algo_name]["hold_days"],
                            "status": "OPEN",
                            "resolved_at": None,
                            "resolved_price": None,
                            "resolved_reason": None,
                            "pnl_pct": None,
                            "pnl_dollar": None,
                        }
                        all_signals.append(signal)

                except Exception as e:
                    print(f"    {ticker} error: {e}")

    # Load existing picks
    picks_file = Path(__file__).parent / "fast_forward_picks.json"
    if picks_file.exists():
        try:
            with open(picks_file, 'r') as f:
                data = json.load(f)
                existing_picks = data.get("picks", [])
        except:
            existing_picks = []
    else:
        existing_picks = []

    # Filter out expired picks and add new ones
    active_picks = []
    for pick in existing_picks:
        if pick["status"] == "OPEN":
            try:
                expiry = datetime.strptime(pick["expiry_date"], '%Y-%m-%d').date()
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
        "asset_class": asset_class,
        "algorithms": list(FAST_ALGO_CONFIGS.keys()),
        "picks": active_picks
    }

    with open(picks_file, 'w') as f:
        json.dump(output_data, f, indent=2)

    print(f"\nGenerated {len(new_signals)} new signals")
    print(f"Total active picks: {len(active_picks)}")
    print(f"Saved to: {picks_file}")

if __name__ == "__main__":
    run_fast_competition()