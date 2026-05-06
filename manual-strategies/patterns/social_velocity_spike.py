#!/usr/bin/env python3
"""
Pattern: Social Velocity Spike

Detects when social mentions spike before price movement.
Uses Reddit API (free tier) + CoinGecko trending.

Manual Strategy ID: manual-social-velocity-spike
"""

import json
import os
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import requests
import mysql.connector
from praw import Reddit  # Reddit API


class SocialVelocitySpike:
    """
    Detects social velocity spikes that may precede price movements.
    Free tier: Reddit mentions, CoinGecko trending
    """
    
    PATTERN_NAME = 'social-velocity-spike'
    
    # Pattern parameters
    SPIKE_THRESHOLD = 3.0  # 3x average mentions = spike
    LOOKBACK_DAYS = 7
    MIN_MENTIONS = 10  # Minimum absolute mentions
    
    def __init__(self):
        self.db_config = {
            'host': 'mysql.50webs.com',
            'user': os.getenv('DB_USER'),
            'password': os.getenv('DB_PASS'),
            'database': 'ejaguiar1_stocks',
        }
        
        # Reddit API setup (free tier: 100 calls/10min)
        self.reddit = Reddit(
            client_id=os.getenv('REDDIT_CLIENT_ID'),
            client_secret=os.getenv('REDDIT_SECRET'),
            user_agent='trading-research-bot/1.0',
            check_for_async=False
        ) if os.getenv('REDDIT_CLIENT_ID') else None
        
    def fetch_reddit_mentions(self, ticker: str, subreddits: List[str] = None) -> Dict:
        """Fetch mention count from crypto subreddits."""
        if not self.reddit:
            return {'count': 0, 'error': 'Reddit API not configured'}
        
        subreddits = subreddits or ['CryptoCurrency', 'CryptoMarkets', 'SatoshiStreetBets', 'altcoin']
        
        try:
            total_mentions = 0
            recent_mentions = 0
            cutoff = datetime.now() - timedelta(days=self.LOOKBACK_DAYS)
            
            for sub in subreddits:
                try:
                    # Search for mentions
                    for post in self.reddit.subreddit(sub).search(
                        ticker, 
                        sort='new', 
                        time_filter='week',
                        limit=100
                    ):
                        total_mentions += 1
                        if datetime.fromtimestamp(post.created_utc) > cutoff:
                            recent_mentions += 1
                    
                    # Rate limit protection
                    time.sleep(0.6)  # 100 req / 10min = 1 req / 6sec
                    
                except Exception as e:
                    continue
            
            return {
                'count': total_mentions,
                'recent_7d': recent_mentions,
                'subreddits': subreddits
            }
            
        except Exception as e:
            return {'count': 0, 'error': str(e)}
    
    def fetch_coingecko_trending(self) -> List[Dict]:
        """Fetch trending searches from CoinGecko (free tier)."""
        try:
            response = requests.get(
                'https://api.coingecko.com/api/v3/search/trending',
                timeout=10
            )
            data = response.json()
            
            trending = []
            for item in data.get('coins', []):
                coin = item.get('item', {})
                trending.append({
                    'id': coin.get('id'),
                    'symbol': coin.get('symbol', '').upper(),
                    'name': coin.get('name'),
                    'market_cap_rank': coin.get('market_cap_rank'),
                    'score': item.get('score')  # Position in trending (1-7)
                })
            
            return trending
            
        except Exception as e:
            print(f"CoinGecko trending error: {e}")
            return []
    
    def calculate_velocity(self, ticker: str, mentions: int) -> Dict:
        """
        Calculate if current mentions represent a velocity spike.
        Compares to historical baseline from database.
        """
        # In production: fetch last 30 days average from database
        # For now, use fixed thresholds
        
        baseline = 5  # Would be historical avg
        
        if baseline == 0:
            spike_ratio = mentions if mentions > 0 else 0
        else:
            spike_ratio = mentions / baseline
        
        is_spike = spike_ratio >= self.SPIKE_THRESHOLD and mentions >= self.MIN_MENTIONS
        
        return {
            'current': mentions,
            'baseline': baseline,
            'ratio': spike_ratio,
            'is_spike': is_spike,
            'signal_strength': min(spike_ratio / 5, 1.0)  # Cap at 5x
        }
    
    def check_price_correlation(self, ticker: str, asset_class: str = 'crypto') -> Dict:
        """
        Check if social spike precedes price movement.
        If mentions spike but price hasn't moved yet = signal.
        """
        try:
            coin_id = self._ticker_to_coingecko_id(ticker)
            
            response = requests.get(
                f'https://api.coingecko.com/api/v3/coins/{coin_id}/market_chart',
                params={'vs_currency': 'usd', 'days': '1'},
                timeout=10
            )
            data = response.json()
            
            prices = data.get('prices', [])
            if len(prices) < 2:
                return {'error': 'No price data'}
            
            # Calculate 24h change
            current = prices[-1][1]
            prev_24h = prices[0][1]
            change_24h = (current - prev_24h) / prev_24h * 100
            
            # Calculate 7d change if available
            change_7d = 0  # Would need 7-day fetch
            
            # Signal: High social + Low/Negative price movement = early discovery
            undervalued_buzz = change_24h < 5  # Price hasn't pumped yet
            
            return {
                'current_price': current,
                'change_24h': change_24h,
                'change_7d': change_7d,
                'undervalued_buzz': undervalued_buzz,
                'volume_spike': False  # Would calculate
            }
            
        except Exception as e:
            return {'error': str(e)}
    
    def _ticker_to_coingecko_id(self, ticker: str) -> str:
        """Map ticker to CoinGecko ID."""
        mapping = {
            'BTC': 'bitcoin',
            'ETH': 'ethereum',
            'SOL': 'solana',
            'FET': 'fetch-ai',
            'DOGE': 'dogecoin',
            'SHIB': 'shiba-inu',
            'AVAX': 'avalanche-2',
            'LINK': 'chainlink',
        }
        return mapping.get(ticker, ticker.lower())
    
    def run(self, tickers: List[str], asset_class: str = 'crypto') -> List[Dict]:
        """Run social velocity spike detection."""
        print(f"\n{'='*60}")
        print(f"PATTERN: Social Velocity Spike")
        print(f"TICKERS: {len(tickers)}")
        print(f"{'='*60}\n")
        
        signals = []
        
        # Get trending from CoinGecko
        trending = self.fetch_coingecko_trending()
        trending_symbols = {t['symbol'] for t in trending}
        
        for ticker in tickers:
            print(f"\nAnalyzing {ticker}...")
            
            # Check if trending on CoinGecko
            is_trending = ticker in trending_symbols
            trend_rank = next((t['score'] for t in trending if t['symbol'] == ticker), None)
            
            # Fetch Reddit mentions
            reddit_data = self.fetch_reddit_mentions(ticker)
            reddit_mentions = reddit_data.get('count', 0)
            
            # Calculate velocity
            velocity = self.calculate_velocity(ticker, reddit_mentions)
            
            # Check price correlation
            price_data = self.check_price_correlation(ticker, asset_class)
            
            # Signal logic:
            # 1. Strong velocity spike AND
            # 2. (Is trending OR high mention count) AND
            # 3. Price hasn't fully pumped yet
            
            if velocity['is_spike'] and (is_trending or reddit_mentions > 50):
                if price_data.get('undervalued_buzz', False):
                    
                    confidence = min(
                        velocity['signal_strength'] * 0.4 +
                        (0.3 if is_trending else 0) +
                        (0.3 if price_data.get('undervalued_buzz') else 0),
                        1.0
                    )
                    
                    signal = {
                        'pattern': self.PATTERN_NAME,
                        'ticker': ticker,
                        'asset_class': asset_class,
                        'direction': 'long',
                        'confidence': confidence,
                        'consensus_type': 'social_velocity',
                        'metadata': {
                            'reddit_mentions': reddit_mentions,
                            'velocity_ratio': velocity['ratio'],
                            'coingecko_trending': is_trending,
                            'trend_rank': trend_rank,
                            'price_change_24h': price_data.get('change_24h'),
                        },
                        'entry': price_data.get('current_price'),
                        'target': price_data.get('current_price') * 1.1 if price_data.get('current_price') else None,
                        'stop': price_data.get('current_price') * 0.95 if price_data.get('current_price') else None,
                    }
                    
                    signals.append(signal)
                    print(f"  SIGNAL: Social velocity spike detected!")
                    print(f"    Confidence: {confidence:.2f}")
                    print(f"    Reddit mentions: {reddit_mentions}")
                    print(f"    Trending: {is_trending}")
                else:
                    print(f"  SKIPPED: Buzz already reflected in price")
            else:
                print(f"  No signal: Velocity ratio {velocity['ratio']:.2f}")
        
        return signals


if __name__ == '__main__':
    pattern = SocialVelocitySpike()
    
    tickers = ['BTC', 'ETH', 'SOL', 'DOGE', 'SHIB', 'FET']
    signals = pattern.run(tickers)
    
    print(f"\n{'='*60}")
    print(f"TOTAL SIGNALS: {len(signals)}")
    print(f"{'='*60}")
