"""
Picks Router - Route signals to appropriate Discord channels

Routes:
- #freshpicks: Regular picks (confidence 0.6-0.79)
- #master-picks: High-confidence buy-now picks (confidence >= 0.8)
- #crypto-automation: System alerts and health
- #sandbox: Decommissioned/bad systems
"""

import os
import json
import logging
from typing import Dict, List, Optional
from datetime import datetime
import requests

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Import master-picks tracker
try:
    from signal_aggregator.master_picks_tracker import get_tracker
    TRACKER_AVAILABLE = True
except ImportError:
    TRACKER_AVAILABLE = False
    logger.warning("Master-picks tracker not available")

# Import price fetcher for validation
try:
    from signal_aggregator.price_fetcher import validate_entry_price, get_current_price
    PRICE_FETCHER_AVAILABLE = True
except ImportError:
    PRICE_FETCHER_AVAILABLE = False
    logger.warning("Price fetcher not available")


class PicksRouter:
    """
    Routes trading signals to appropriate Discord channels based on confidence.
    """
    
    # Confidence thresholds
    MASTER_PICKS_THRESHOLD = 0.80  # Buy-now level
    FRESHPICKS_THRESHOLD = 0.60    # Regular picks
    
    def __init__(self):
        """Initialize router with webhook URLs from environment."""
        self.webhooks = {
            'freshpicks': os.getenv('DISCORD_FRESHPICKS'),
            'master_picks': os.getenv('DISCORD_MASTER_PICKS'),
            'general': os.getenv('DISCORD_GENERAL'),
            'notifications': os.getenv('DISCORD_NOTIFICATIONS'),
            'sandbox': os.getenv('DISCORD_SANDBOX'),
            'automation': os.getenv('DISCORD_WEBHOOK_URL')  # crypto-automation
        }
        self.min_master_unique_systems = max(
            1, int(os.getenv("MASTER_MIN_UNIQUE_SYSTEMS", "2"))
        )
        self.min_master_consensus_score = float(
            os.getenv("MASTER_MIN_CONSENSUS_SCORE", "0.55")
        )
        
        # Validate webhooks
        self.available_channels = [k for k, v in self.webhooks.items() if v]
        logger.info(f"Available Discord channels: {self.available_channels}")

    def _extract_unique_systems(self, signal: Dict) -> List[str]:
        """Extract unique system names from signal metadata."""
        raw_systems = []
        for key in ("agreeing_systems", "systems"):
            value = signal.get(key)
            if isinstance(value, list):
                raw_systems.extend([str(s).strip() for s in value if s])

        base_system = signal.get("system")
        if base_system:
            raw_systems.append(str(base_system).strip())

        unique = []
        seen = set()
        for system in raw_systems:
            if system and system not in seen:
                seen.add(system)
                unique.append(system)
        return unique

    def _passes_master_consensus_gate(self, signal: Dict) -> tuple[bool, str]:
        """
        Master picks must have multi-system agreement.

        Gate rules:
        - at least `min_master_unique_systems` unique systems
        - consensus_score must meet threshold when provided
        """
        unique_systems = self._extract_unique_systems(signal)
        declared_count = signal.get("consensus_count")
        try:
            declared_count = int(declared_count) if declared_count is not None else None
        except Exception:
            declared_count = None
        consensus_count = declared_count if declared_count is not None else len(unique_systems)

        if consensus_count < self.min_master_unique_systems:
            return (
                False,
                f"consensus_count={consensus_count} < required={self.min_master_unique_systems}",
            )

        consensus_score = signal.get("consensus_score")
        if consensus_score is not None:
            try:
                c_score = float(consensus_score)
                if c_score < self.min_master_consensus_score:
                    return (
                        False,
                        f"consensus_score={c_score:.2f} < required={self.min_master_consensus_score:.2f}",
                    )
            except Exception:
                pass

        return True, "passed"
    
    def _is_crypto_symbol(self, symbol: str) -> bool:
        """Check if symbol is a cryptocurrency (not stock/ETF)."""
        if not symbol:
            return False
        
        symbol_upper = symbol.upper()
        
        # Stock/ETF symbols to exclude
        stock_symbols = {
            'SPY', 'QQQ', 'IWM', 'VIX', 'GLD', 'SLV', 'TLT', 'HYG',
            'AAPL', 'MSFT', 'AMZN', 'GOOGL', 'TSLA', 'META', 'NVDA',
            'NFLX', 'AMD', 'INTC', 'BA', 'DIS', 'JPM', 'V', 'MA',
            'PG', 'KO', 'PEP', 'WMT', 'TGT', 'COST', 'HD', 'LOW'
        }
        
        # Check if it's a known stock
        if symbol_upper in stock_symbols:
            return False
        
        # Check for stock patterns (no USDT, USD, BTC, ETH, etc.)
        crypto_suffixes = ('USDT', 'USD', 'BTC', 'ETH', 'BNB', 'BUSD')
        if any(symbol_upper.endswith(s) for s in crypto_suffixes):
            return True
        
        # Check for common crypto patterns
        crypto_patterns = ('-USD', '-USDT', 'PERP', 'SWAP')
        if any(p in symbol_upper for p in crypto_patterns):
            return True
        
        # Default: if it doesn't look like a stock ticker (1-4 chars, no suffix)
        # be conservative and reject
        return False
    
    def _is_valid_signal(self, signal: Dict) -> bool:
        """
        Validate signal has all required fields with reasonable values.
        
        Returns:
            True if signal is valid, False otherwise
        """
        # Check required fields exist
        required = ['symbol', 'direction', 'confidence', 'entry_price']
        for field in required:
            if field not in signal or signal[field] is None:
                return False
        
        # Filter out non-crypto symbols (stocks, ETFs)
        symbol = signal.get('symbol', '')
        if not self._is_crypto_symbol(symbol):
            logger.debug(f"Skipping non-crypto symbol: {symbol}")
            return False
        
        # Check entry price is valid (not 0 or negative)
        entry = signal.get('entry_price')
        if not entry or entry <= 0:
            logger.warning(f"Invalid entry price for {signal.get('symbol')}: {entry}")
            return False
        
        # Check TP and SL if they exist (should be positive if present)
        tp = signal.get('tp_price')
        sl = signal.get('sl_price')
        
        if tp is not None and tp <= 0:
            logger.warning(f"Invalid TP for {signal.get('symbol')}: {tp}")
            return False
        
        if sl is not None and sl <= 0:
            logger.warning(f"Invalid SL for {signal.get('symbol')}: {sl}")
            return False
        
        # Check confidence is reasonable
        confidence = signal.get('confidence', 0)
        if not (0 <= confidence <= 1):
            logger.warning(f"Invalid confidence for {signal.get('symbol')}: {confidence}")
            return False
        
        # Price sanity check: entry price should be within acceptable range of current market price
        # Uses different thresholds for LONG vs SHORT to handle surge scenarios
        symbol = signal.get('symbol', '')
        direction = signal.get('direction', 'LONG')
        
        if PRICE_FETCHER_AVAILABLE:
            current_price = get_current_price(symbol)
            
            if current_price and current_price > 0:
                deviation_pct = abs(entry - current_price) / current_price * 100
                
                # For LONG signals: entry should be AT OR BELOW current price (or very close)
                # Buying 21% above market is a guaranteed loss
                if direction == 'LONG':
                    if entry > current_price * 1.05:  # Entry > 5% above current = reject
                        logger.warning(
                            f"LONG entry TOO HIGH for {symbol}: "
                            f"entry=${entry:.2f}, current=${current_price:.2f}, "
                            f"entry is {deviation_pct:.1f}% ABOVE market!"
                        )
                        return False
                    elif entry > current_price:
                        logger.warning(
                            f"LONG entry slightly above market for {symbol}: "
                            f"entry=${entry:.2f}, current=${current_price:.2f}"
                        )
                        # Allow but warn (within 5%)
                
                # For SHORT signals: entry can be above current price (we're shorting high)
                # But not more than 40% deviation
                elif direction == 'SHORT':
                    if deviation_pct > 40.0:
                        logger.warning(
                            f"SHORT entry too far from market for {symbol}: "
                            f"entry=${entry:.2f}, current=${current_price:.2f}, "
                            f"deviation={deviation_pct:.1f}%"
                        )
                        return False
        
        return True
    
    def route_signal(self, signal: Dict) -> str:
        """
        Determine which channel a signal should go to.
        
        Returns:
            Channel name ('master_picks', 'freshpicks', or 'sandbox')
        """
        # Validate signal first
        if not self._is_valid_signal(signal):
            return 'sandbox'
        
        confidence = signal.get('confidence', 0)
        system = signal.get('system', 'unknown')
        
        # Check if system is decommissioned/bad
        bad_systems = self._get_bad_systems()
        if system in bad_systems:
            return 'sandbox'
        
        # Route based on confidence
        if confidence >= self.MASTER_PICKS_THRESHOLD:
            passes, reason = self._passes_master_consensus_gate(signal)
            if passes:
                return 'master_picks'
            logger.info(
                "Downgrading %s from master-picks to freshpicks (%s)",
                signal.get("symbol", "UNKNOWN"),
                reason,
            )
            return 'freshpicks'
        elif confidence >= self.FRESHPICKS_THRESHOLD:
            return 'freshpicks'
        else:
            return 'sandbox'  # Low confidence goes to sandbox
    
    def _get_bad_systems(self) -> List[str]:
        """Get list of decommissioned or bad systems."""
        # This could be loaded from a config file
        return os.getenv('BAD_SYSTEMS', '').split(',') if os.getenv('BAD_SYSTEMS') else []
    
    def send_signal(self, signal: Dict, channel: Optional[str] = None) -> bool:
        """
        Send a signal to appropriate Discord channel.
        
        Args:
            signal: Signal dictionary with symbol, direction, confidence, etc.
            channel: Optional override channel
            
        Returns:
            True if sent successfully
        """
        if channel is None:
            channel = self.route_signal(signal)
        elif channel == 'master_picks':
            # Prevent manual overrides from bypassing master consensus safety.
            passes, reason = self._passes_master_consensus_gate(signal)
            if not passes:
                rerouted = self.route_signal(signal)
                logger.warning(
                    "Blocked forced master-picks send for %s (%s). Rerouting to %s",
                    signal.get("symbol", "UNKNOWN"),
                    reason,
                    rerouted,
                )
                channel = rerouted
        
        webhook_url = self.webhooks.get(channel)
        if not webhook_url:
            logger.warning(f"No webhook configured for channel: {channel}")
            return False
        
        # Build Discord embed
        embed = self._build_signal_embed(signal, channel)
        
        payload = {
            'embeds': [embed]
        }
        
        try:
            response = requests.post(
                webhook_url,
                json=payload,
                timeout=10,
                headers={'Content-Type': 'application/json'}
            )
            
            if response.status_code == 204:
                logger.info(f"Signal sent to #{channel}: {signal.get('symbol')}")
                
                # Log to master-picks tracker if sent to master_picks
                if channel == 'master_picks' and TRACKER_AVAILABLE:
                    try:
                        tracker = get_tracker()
                        systems = signal.get('systems', [signal.get('system', 'unknown')])
                        tracker.add_pick(signal, systems)
                        logger.info(f"Logged master-pick to tracker: {signal.get('symbol')}")
                    except Exception as e:
                        logger.error(f"Failed to log master-pick: {e}")
                
                return True
            else:
                logger.error(f"Failed to send to #{channel}: {response.status_code}")
                return False
                
        except Exception as e:
            logger.error(f"Error sending to #{channel}: {e}")
            return False
    
    def _build_signal_embed(self, signal: Dict, channel: str) -> Dict:
        """Build Discord embed for a signal."""
        symbol = signal.get('symbol', 'UNKNOWN')
        direction = signal.get('direction', 'NEUTRAL')
        confidence = signal.get('confidence', 0)
        system = signal.get('system', 'unknown')
        
        # Try to get substrategy info
        substrategy = signal.get('substrategy') or signal.get('strategy')
        if substrategy:
            # Format: system/substrategy or just substrategy
            system_display = f"{system}/{substrategy}"
        else:
            system_display = system
        
        # Determine color based on direction and channel
        if channel == 'master_picks':
            color = 0x00ff00  # Green for master picks
            title = f"MASTER PICK: {symbol} {direction}"
        elif channel == 'freshpicks':
            color = 0x3498db  # Blue for fresh picks
            title = f"{symbol} {direction}"
        else:
            color = 0x95a5a6  # Gray for sandbox
            title = f"{symbol} {direction} (Low Confidence)"
        
        # Build fields
        fields = [
            {
                'name': 'Confidence',
                'value': f"{confidence:.1%}",
                'inline': True
            },
            {
                'name': 'System',
                'value': system_display,
                'inline': True
            }
        ]
        
        # Add price info if available
        entry = signal.get('entry_price')
        tp = signal.get('tp_price')
        sl = signal.get('sl_price')
        
        if entry:
            fields.append({
                'name': 'Entry',
                'value': f"${entry:,.2f}",
                'inline': True
            })
        
        if tp:
            fields.append({
                'name': 'Target',
                'value': f"${tp:,.2f}",
                'inline': True
            })
        
        if sl:
            fields.append({
                'name': 'Stop Loss',
                'value': f"${sl:,.2f}",
                'inline': True
            })
        
        # Calculate R:R if both TP and SL available
        if tp and sl and entry:
            risk = abs(entry - sl)
            reward = abs(tp - entry)
            if risk > 0:
                rr = reward / risk
                fields.append({
                    'name': 'Risk:Reward',
                    'value': f"1:{rr:.2f}",
                    'inline': True
                })
        
        # Add ML quality score if available
        quality = signal.get('ml_quality', {})
        if quality and isinstance(quality, dict):
            quality_score = quality.get('quality_score')
            if quality_score:
                fields.append({
                    'name': 'ML Quality',
                    'value': f"{quality_score:.1%}",
                    'inline': True
                })
        
        embed = {
            'title': title,
            'color': color,
            'fields': fields,
            'timestamp': datetime.now().isoformat(),
            'footer': {
                'text': f'{system} | KIMI Research'
            }
        }
        
        # Add description for master picks
        if channel == 'master_picks':
            embed['description'] = (
                f"**High-confidence {direction} signal**\n"
                f"This signal meets our strict master pick criteria "
                f"({confidence:.1%} confidence). Consider position sizing appropriately."
            )
        
        return embed
    
    def send_batch(self, signals: List[Dict]) -> Dict[str, int]:
        """
        Send multiple signals, routing each appropriately.
        
        Returns:
            Dict with count per channel
        """
        counts = {
            'master_picks': 0,
            'freshpicks': 0,
            'sandbox': 0,
            'failed': 0
        }
        
        for signal in signals:
            channel = self.route_signal(signal)
            if self.send_signal(signal, channel):
                counts[channel] += 1
            else:
                counts['failed'] += 1
        
        logger.info(f"Batch send complete: {counts}")
        return counts
    
    def send_system_alert(self, message: str, level: str = 'info') -> bool:
        """
        Send system alert to automation channel.
        
        Args:
            message: Alert message
            level: 'info', 'warning', 'critical'
        """
        webhook_url = self.webhooks.get('automation') or self.webhooks.get('notifications')
        if not webhook_url:
            return False
        
        colors = {
            'info': 0x3498db,
            'warning': 0xf39c12,
            'critical': 0xe74c3c
        }
        
        payload = {
            'embeds': [{
                'title': f'System {level.upper()}',
                'description': message,
                'color': colors.get(level, 0x3498db),
                'timestamp': datetime.now().isoformat()
            }]
        }
        
        try:
            response = requests.post(webhook_url, json=payload, timeout=10)
            return response.status_code == 204
        except Exception as e:
            logger.error(f"Failed to send alert: {e}")
            return False
    
    def send_health_report(self, report: Dict) -> bool:
        """Send health report to automation channel."""
        webhook_url = self.webhooks.get('automation')
        if not webhook_url:
            return False
        
        status = report.get('overall_status', 'UNKNOWN')
        colors = {
            'HEALTHY': 0x2ecc71,
            'WARNING': 0xf39c12,
            'ERROR': 0xe74c3c,
            'CRITICAL': 0x992d22
        }
        
        fields = []
        for check_name, check_data in report.get('checks', {}).items():
            status_emoji = '✅' if check_data.get('status') == 'OK' else '⚠️'
            fields.append({
                'name': f"{status_emoji} {check_name}",
                'value': check_data.get('status', 'Unknown'),
                'inline': True
            })
        
        payload = {
            'embeds': [{
                'title': f'🏥 Health Check: {status}',
                'color': colors.get(status, 0x95a5a6),
                'fields': fields,
                'timestamp': datetime.now().isoformat(),
                'footer': {
                    'text': 'Auto-generated health report'
                }
            }]
        }
        
        try:
            response = requests.post(webhook_url, json=payload, timeout=10)
            return response.status_code == 204
        except Exception as e:
            logger.error(f"Failed to send health report: {e}")
            return False
    
    def send_master_picks_health_score(self) -> bool:
        """
        Send master-picks health score to #master-picks channel.
        Returns True if sent successfully.
        """
        if not TRACKER_AVAILABLE:
            logger.warning("Master-picks tracker not available")
            return False
        
        webhook_url = self.webhooks.get('master_picks')
        if not webhook_url:
            logger.warning("No webhook configured for master_picks channel")
            return False
        
        try:
            tracker = get_tracker()
            embed = tracker.format_health_embed()
            
            payload = {'embeds': [embed]}
            
            response = requests.post(
                webhook_url,
                json=payload,
                timeout=10,
                headers={'Content-Type': 'application/json'}
            )
            
            if response.status_code == 204:
                logger.info("Master-picks health score sent successfully")
                return True
            else:
                logger.error(f"Failed to send health score: {response.status_code}")
                return False
                
        except Exception as e:
            logger.error(f"Error sending master-picks health score: {e}")
            return False
    
    def send_closed_picks_summary(self, days: int = 30) -> bool:
        """
        Send closed picks summary to #master-picks channel.
        Use this for the !closed command.
        Returns True if sent successfully.
        """
        if not TRACKER_AVAILABLE:
            logger.warning("Master-picks tracker not available")
            return False
        
        webhook_url = self.webhooks.get('master_picks')
        if not webhook_url:
            logger.warning("No webhook configured for master_picks channel")
            return False
        
        try:
            tracker = get_tracker()
            embed = tracker.format_closed_picks_embed(days)
            
            if not embed:
                # Send "no data" message
                embed = {
                    'title': 'Closed Master-Picks',
                    'description': 'No closed picks data available',
                    'color': 0x95a5a6,
                    'timestamp': datetime.now().isoformat()
                }
            
            payload = {'embeds': [embed]}
            
            response = requests.post(
                webhook_url,
                json=payload,
                timeout=10,
                headers={'Content-Type': 'application/json'}
            )
            
            if response.status_code == 204:
                logger.info(f"Closed picks summary sent successfully ({days}d)")
                return True
            else:
                logger.error(f"Failed to send closed picks: {response.status_code}")
                return False
                
        except Exception as e:
            logger.error(f"Error sending closed picks summary: {e}")
            return False


# Convenience function for quick routing
def route_and_send(signal: Dict) -> bool:
    """Quick function to route and send a single signal."""
    router = PicksRouter()
    return router.send_signal(signal)


if __name__ == '__main__':
    # Test routing
    router = PicksRouter()
    
    test_signals = [
        {
            'symbol': 'BTCUSDT',
            'direction': 'LONG',
            'confidence': 0.85,
            'system': 'alpha_engine',
            'entry_price': 85000,
            'tp_price': 90000,
            'sl_price': 82000
        },
        {
            'symbol': 'ETHUSDT',
            'direction': 'SHORT',
            'confidence': 0.65,
            'system': 'mercury2',
            'entry_price': 2500,
            'tp_price': 2300,
            'sl_price': 2600
        },
        {
            'symbol': 'SOLUSDT',
            'direction': 'LONG',
            'confidence': 0.45,  # Low confidence
            'system': 'test_system'
        }
    ]
    
    for signal in test_signals:
        channel = router.route_signal(signal)
        print(f"{signal['symbol']} -> #{channel}")
