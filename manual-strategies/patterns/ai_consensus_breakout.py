#!/usr/bin/env python3
"""
Pattern: AI Consensus Breakout

Collects predictions from multiple free AI models via OpenRouter
and generates signal based on consensus confidence.

Manual Strategy ID: manual-ai-consensus-breakout
"""

import json
import os
import sys
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import requests
import mysql.connector
from dataclasses import dataclass, asdict

# Add project path for imports
sys.path.insert(0, '/mnt/c/findtorontoevents_antigravity.ca')

@dataclass
class AIPrediction:
    model: str
    direction: str  # 'long', 'short', 'neutral'
    confidence: float  # 0.0-1.0
    reasoning: str
    timestamp: datetime

@dataclass
class ConsensusSignal:
    ticker: str
    asset_class: str
    direction: str
    entry: float
    target: float
    stop: float
    confidence: float
    consensus_type: str  # 'unanimous', 'majority', 'split', 'contrarian'
    ai_predictions: List[AIPrediction]
    ai_genius_scores: Dict[str, float]


class AIConsensusBreakout:
    """
    Queries multiple AI models for directional predictions
    and generates signals based on consensus.
    """
    
    # Free tier models on OpenRouter
    FREE_MODELS = {
        'coordinator': 'tencent/hy3-preview:free',
        'research': 'nvidia/nemotron-3-super-120b-a12b:free',
        'lightweight': 'nvidia/nemotron-3-nano-30b-a3b:free',
        'fallback': 'minimax/minimax-m1:free',
    }
    
    # Paid backup models (use sparingly)
    PAID_MODELS = {
        'claude': 'anthropic/claude-3.5-sonnet',
        'gpt4': 'openai/gpt-4o-mini',
    }
    
    PATTERN_NAME = 'ai-consensus-breakout'
    
    def __init__(self, db_config: Optional[Dict] = None):
        self.api_key = os.getenv('OPENROUTER_API_KEY')
        if not self.api_key:
            raise ValueError("OPENROUTER_API_KEY not set")
        
        self.db_config = db_config or self._default_db_config()
        self.ai_genius_cache = {}
        
    def _default_db_config(self) -> Dict:
        return {
            'host': 'mysql.50webs.com',
            'user': os.getenv('DB_USER', 'ejaguiar1_stocks'),
            'password': os.getenv('DB_PASS', ''),
            'database': 'ejaguiar1_stocks',
        }
    
    def _query_ai(self, model: str, prompt: str, ticker: str, context: Dict) -> AIPrediction:
        """Query single AI model for prediction."""
        
        system_prompt = f"""You are a quantitative trading analyst specializing in {context.get('asset_class', 'crypto')} trading.
Analyze the provided market data for {ticker} and predict direction.

Respond ONLY in this JSON format:
{{
    "direction": "long|short|neutral",
    "confidence": 0.0-1.0,
    "reasoning": "brief explanation",
    "entry": price_level,
    "target": price_level,
    "stop_loss": price_level
}}

Consider: technical indicators, recent price action, volume, sentiment, and market structure."""

        try:
            response = requests.post(
                'https://openrouter.ai/api/v1/chat/completions',
                headers={
                    'Authorization': f'Bearer {self.api_key}',
                    'Content-Type': 'application/json',
                    'HTTP-Referer': 'https://findtorontoevents.ca',
                },
                json={
                    'model': model,
                    'messages': [
                        {'role': 'system', 'content': system_prompt},
                        {'role': 'user', 'content': prompt}
                    ],
                    'max_tokens': 500,
                    'temperature': 0.3,
                },
                timeout=30
            )
            
            if response.status_code != 200:
                print(f"  {model}: API error {response.status_code}")
                return None
                
            data = response.json()
            content = data['choices'][0]['message']['content']
            
            # Parse JSON from response
            try:
                parsed = json.loads(content)
            except json.JSONDecodeError:
                # Try to extract JSON from markdown
                import re
                match = re.search(r'\{.*\}', content, re.DOTALL)
                if match:
                    parsed = json.loads(match.group())
                else:
                    raise
            
            return AIPrediction(
                model=model.split('/')[-1],
                direction=parsed.get('direction', 'neutral'),
                confidence=float(parsed.get('confidence', 0.5)),
                reasoning=parsed.get('reasoning', ''),
                timestamp=datetime.now()
            )
            
        except Exception as e:
            print(f"  {model}: Error - {e}")
            return None
    
    def _build_prompt(self, ticker: str, asset_class: str, data: Dict) -> str:
        """Build context-rich prompt for AI analysis."""
        return f"""Analyze {ticker} ({asset_class.upper()}):

Price Data:
- Current: ${data.get('current_price', 'N/A')}
- 24h Change: {data.get('change_24h', 'N/A')}%
- 7d Change: {data.get('change_7d', 'N/A')}%
- Volume: {data.get('volume', 'N/A')}

Technical:
- RSI: {data.get('rsi', 'N/A')}
- Trend: {data.get('trend', 'N/A')}

Market Context:
- BTC Dominance: {data.get('btc_dominance', 'N/A')}
- Fear/Greed: {data.get('fear_greed', 'N/A')}

What is your directional prediction?"""

    def _calculate_consensus(self, predictions: List[AIPrediction]) -> Tuple[str, float]:
        """Determine consensus type and aggregated confidence."""
        if not predictions:
            return 'no_data', 0.0
        
        directions = [p.direction for p in predictions]
        confidences = [p.confidence for p in predictions]
        
        # Count directions
        long_count = directions.count('long')
        short_count = directions.count('short')
        neutral_count = directions.count('neutral')
        
        total = len(directions)
        
        # Determine consensus type
        if long_count == total:
            consensus_type = 'unanimous_long'
        elif short_count == total:
            consensus_type = 'unanimous_short'
        elif long_count / total >= 0.6:
            consensus_type = 'majority_long'
        elif short_count / total >= 0.6:
            consensus_type = 'majority_short'
        elif long_count > 0 and short_count > 0:
            consensus_type = 'split'
        else:
            consensus_type = 'weak_consensus'
        
        # Weighted average confidence
        avg_confidence = sum(confidences) / len(confidences)
        
        return consensus_type, avg_confidence
    
    def _get_ai_genius_scores(self, asset_class: str) -> Dict[str, float]:
        """Fetch historical accuracy for each AI model on this asset class."""
        try:
            conn = mysql.connector.connect(**self.db_config)
            cursor = conn.cursor(dictionary=True)
            
            cursor.execute("""
                SELECT model_name, accuracy_percent, is_genius
                FROM ai_genius_tracker
                WHERE asset_class = %s
            """, (asset_class,))
            
            results = cursor.fetchall()
            genius_scores = {
                r['model_name']: {
                    'accuracy': r['accuracy_percent'],
                    'is_genius': r['is_genius']
                }
                for r in results
            }
            
            cursor.close()
            conn.close()
            
            return genius_scores
            
        except Exception as e:
            print(f"  Warning: Could not fetch genius scores - {e}")
            return {}
    
    def _store_signal(self, signal: ConsensusSignal, run_id: str):
        """Store generated signal to database."""
        try:
            conn = mysql.connector.connect(**self.db_config)
            cursor = conn.cursor()
            
            signal_id = f"manual-{self.PATTERN_NAME}-{datetime.now().strftime('%Y%m%d%H%M%S')}"
            
            cursor.execute("""
                INSERT INTO manual_signals (
                    signal_id, pattern_name, asset_class, ticker, direction,
                    entry_price, target_price, stop_loss, confidence_score,
                    ai_models_used, ai_consensus_vote, ai_individual_scores,
                    signal_sources, pattern_parameters, status, expected_resolution
                ) VALUES (
                    %s, %s, %s, %s, %s,
                    %s, %s, %s, %s,
                    %s, %s, %s,
                    %s, %s, %s, %s
                )
            """, (
                signal_id,
                self.PATTERN_NAME,
                signal.asset_class,
                signal.ticker,
                signal.direction,
                signal.entry,
                signal.target,
                signal.stop,
                signal.confidence,
                json.dumps([p.model for p in signal.ai_predictions]),
                signal.consensus_type,
                json.dumps(signal.ai_genius_scores),
                json.dumps({'openrouter': True, 'coingecko': signal.asset_class == 'crypto'}),
                json.dumps({'threshold': 0.6, 'min_models': 3}),
                'active',
                (datetime.now() + timedelta(days=7)).date()
            ))
            
            conn.commit()
            cursor.close()
            conn.close()
            
            print(f"  Stored signal: {signal_id}")
            return signal_id
            
        except Exception as e:
            print(f"  Warning: Could not store signal - {e}")
            return None
    
    def run(self, tickers: List[str], asset_class: str = 'crypto', 
            use_paid_models: bool = False) -> List[ConsensusSignal]:
        """
        Run AI consensus breakout pattern on provided tickers.
        
        Args:
            tickers: List of assets to analyze
            asset_class: 'crypto', 'stocks', 'forex', 'futures'
            use_paid_models: Whether to include paid backup models
        """
        print(f"\n{'='*60}")
        print(f"PATTERN: AI Consensus Breakout")
        print(f"ASSET CLASS: {asset_class}")
        print(f"TICKERS: {len(tickers)}")
        print(f"{'='*60}\n")
        
        signals = []
        run_id = f"{self.PATTERN_NAME}-{datetime.now().strftime('%Y%m%d%H%M%S')}"
        
        # Get AI genius scores for weighting
        genius_scores = self._get_ai_genius_scores(asset_class)
        
        # Build model list
        models = list(self.FREE_MODELS.values())
        if use_paid_models:
            models.extend(self.PAID_MODELS.values())
        
        for ticker in tickers:
            print(f"\nAnalyzing {ticker}...")
            
            # TODO: Fetch real market data from CoinGecko/Yahoo
            market_data = {
                'current_price': 100.0,  # Placeholder
                'change_24h': 5.0,
                'change_7d': 10.0,
                'volume': '1M',
                'rsi': 65,
                'trend': 'up',
                'btc_dominance': 52,
                'fear_greed': 75,
            }
            
            prompt = self._build_prompt(ticker, asset_class, market_data)
            
            # Query all models
            predictions = []
            for model_name, model_id in self.FREE_MODELS.items():
                pred = self._query_ai(model_id, prompt, ticker, market_data)
                if pred:
                    predictions.append(pred)
                    print(f"  {model_name}: {pred.direction} ({pred.confidence:.2f})")
            
            if len(predictions) < 3:
                print(f"  SKIPPED: Only {len(predictions)} models responded")
                continue
            
            # Calculate consensus
            consensus_type, confidence = self._calculate_consensus(predictions)
            
            # Determine primary direction from consensus
            long_votes = sum(1 for p in predictions if p.direction == 'long')
            short_votes = sum(1 for p in predictions if p.direction == 'short')
            
            if long_votes > short_votes:
                direction = 'long'
                entry = market_data['current_price']
                target = entry * 1.05  # 5% target
                stop = entry * 0.97    # 3% stop
            elif short_votes > long_votes:
                direction = 'short'
                entry = market_data['current_price']
                target = entry * 0.95  # 5% target
                stop = entry * 1.03    # 3% stop
            else:
                direction = 'neutral'
                entry = target = stop = market_data['current_price']
            
            # Only generate signal if strong consensus
            if confidence >= 0.6 and consensus_type not in ['split', 'weak_consensus']:
                signal = ConsensusSignal(
                    ticker=ticker,
                    asset_class=asset_class,
                    direction=direction,
                    entry=entry,
                    target=target,
                    stop=stop,
                    confidence=confidence,
                    consensus_type=consensus_type,
                    ai_predictions=predictions,
                    ai_genius_scores=genius_scores
                )
                
                signal_id = self._store_signal(signal, run_id)
                if signal_id:
                    signals.append(signal)
                    print(f"  SIGNAL GENERATED: {direction.upper()} (conf: {confidence:.2f})")
            else:
                print(f"  NO SIGNAL: Consensus too weak ({consensus_type}, {confidence:.2f})")
        
        return signals


if __name__ == '__main__':
    # Example usage
    pattern = AIConsensusBreakout()
    
    # Test tickers by asset class
    test_tickers = {
        'crypto': ['BTC', 'ETH', 'SOL', 'FET'],
        'stocks': ['AAPL', 'TSLA', 'NVDA', 'META'],
        'forex': ['EURUSD', 'GBPUSD', 'USDJPY'],
    }
    
    for asset, tickers in test_tickers.items():
        signals = pattern.run(tickers[:2], asset_class=asset)  # Limit for testing
        print(f"\nGenerated {len(signals)} signals for {asset}")
