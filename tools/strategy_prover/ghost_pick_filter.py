#!/usr/bin/env python3
"""
Ghost Pick Filter - Removes phantom/contaminated picks from signal generation

Issue: 663 MATIC trades at exactly 0% WR - ghost contamination
Issue: System-proven symbols showing negative edge
Fix: Filter by source concentration and symbol performance
"""

import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple, Set
from dataclasses import dataclass
from collections import defaultdict

@dataclass
class SymbolStats:
    """Track performance by symbol"""
    total_trades: int = 0
    wins: int = 0
    losses: int = 0
    total_pnl: float = 0.0
    time_exit: int = 0
    avg_hold_bars: float = 0.0

    @property
    def win_rate(self) -> float:
        if self.total_trades == 0:
            return 0.0
        return self.wins / self.total_trades

    @property
    def avg_pnl(self) -> float:
        if self.total_trades == 0:
            return 0.0
        return self.total_pnl / self.total_trades

    @property
    def time_exit_rate(self) -> float:
        if self.total_trades == 0:
            return 0.0
        return self.time_exit / self.total_trades


class GhostPickFilter:
    """
    Filters phantom/contaminated picks based on historical performance.

    Ghost picks are:
    1. Symbols with 0% WR over 100+ trades (MATIC issue)
    2. Symbols with net negative edge despite high signal count
    3. Source/symbol combinations showing concentration risk
    4. Picks with exactly 0% WR in batch patterns (bot errors)
    """

    # Minimum trades to consider a symbol's stats reliable
    MIN_TRADES_FOR_STATS = 20

    # Maximum acceptable time_exit rate (high rate = broken system)
    MAX_TIME_EXIT_RATE = 0.40

    # Ghost symbol patterns (exact 0% WR with high volume)
    GHOST_PATTERNS = [
        "MATICUSDT",  # 663 trades at 0% WR - confirmed ghost
        "PEPEUSDT",   # Known pump/dump with no edge
        "SHIBUSDT",   # Social token, no edge
    ]

    # Block these symbols completely
    BLOCKED_SYMBOLS = {
        "MATICUSDT",  # Ghost contamination
    }

    def __init__(self):
        self.symbol_stats: Dict[str, SymbolStats] = defaultdict(SymbolStats)
        self.source_symbol_stats: Dict[str, Dict[str, SymbolStats]] = defaultdict(lambda: defaultdict(SymbolStats))
        self.ghost_symbols: Set[str] = set()
        self.last_update = None

    def update_stats(self, picks: List[Dict]) -> None:
        """Update symbol statistics from closed picks"""
        for pick in picks:
            symbol = pick.get("symbol", "")
            source = pick.get("source_system", "unknown")
            pnl = pick.get("pnl_pct", 0)
            exit_reason = pick.get("exit_reason", "")
            hold_bars = pick.get("hold_bars", 0)

            if not symbol:
                continue

            # Update overall symbol stats
            stats = self.symbol_stats[symbol]
            stats.total_trades += 1
            stats.total_pnl += pnl
            stats.avg_hold_bars = (stats.avg_hold_bars * (stats.total_trades - 1) + hold_bars) / stats.total_trades

            if pnl > 0:
                stats.wins += 1
            else:
                stats.losses += 1

            if exit_reason == "TIME_EXIT":
                stats.time_exit += 1

            # Update source-symbol stats
            source_stats = self.source_symbol_stats[source][symbol]
            source_stats.total_trades += 1
            source_stats.total_pnl += pnl

            if pnl > 0:
                source_stats.wins += 1
            else:
                source_stats.losses += 1

            if exit_reason == "TIME_EXIT":
                source_stats.time_exit += 1

        self.last_update = datetime.utcnow()
        self._detect_ghosts()

    def _detect_ghosts(self) -> None:
        """Detect ghost symbols based on performance patterns"""
        for symbol, stats in self.symbol_stats.items():
            # Ghost condition: >20 trades with exactly 0% WR or very close
            if stats.total_trades >= 20 and stats.win_rate < 0.001:
                self.ghost_symbols.add(symbol)
                print(f"Ghost detected: {symbol} - {stats.total_trades} trades, 0% WR")

            # Ghost condition: >50% time exits with negative PnL
            if stats.total_trades >= 20 and stats.time_exit_rate > 0.50 and stats.avg_pnl < -0.05:
                self.ghost_symbols.add(symbol)
                print(f"Ghost detected: {symbol} - {stats.time_exit_rate:.0%} time exits, avg PnL={stats.avg_pnl:.2%}")

    def is_ghost(self, symbol: str) -> bool:
        """Check if symbol is a ghost"""
        return symbol in self.ghost_symbols or symbol in self.BLOCKED_SYMBOLS

    def get_symbol_stats(self, symbol: str) -> SymbolStats:
        """Get stats for a symbol"""
        return self.symbol_stats.get(symbol, SymbolStats())

    def get_source_edge(self, source: str, symbol: str = None) -> float:
        """
        Get edge estimate for a source/symbol combination.
        Returns expected win rate (0-1) or None if insufficient data.
        """
        if symbol:
            stats = self.source_symbol_stats.get(source, {}).get(symbol)
            if stats and stats.total_trades >= self.MIN_TRADES_FOR_STATS:
                return stats.win_rate
            return None

        # Aggregate across all symbols for a source
        source_stats = self.source_symbol_stats.get(source, {})
        total_trades = sum(s.total_trades for s in source_stats.values())
        total_wins = sum(s.wins for s in source_stats.values())

        if total_trades >= self.MIN_TRADES_FOR_STATS:
            return total_wins / total_trades
        return None

    def should_block_pick(self, pick: Dict) -> Tuple[bool, str]:
        """
        Determine if a pick should be blocked based on ghost detection.

        Returns: (should_block, reason)
        """
        symbol = pick.get("symbol", "")
        source = pick.get("source_system", "unknown")

        # 1. Check if symbol is blocked
        if symbol in self.BLOCKED_SYMBOLS:
            return True, f"BLOCKED_SYMBOL: {symbol} in blocklist"

        # 2. Check if symbol is ghost
        if self.is_ghost(symbol):
            return True, f"GHOST_SYMBOL: {symbol} shows no edge across {self.symbol_stats[symbol].total_trades} trades"

        # 3. Check time exit rate
        stats = self.symbol_stats.get(symbol)
        if stats and stats.total_trades >= 10:
            if stats.time_exit_rate > self.MAX_TIME_EXIT_RATE:
                return True, f"HIGH_TIME_EXIT: {symbol} time_exit={stats.time_exit_rate:.0%} (max={self.MAX_TIME_EXIT_RATE:.0%})"

        # 4. Check source-symbol edge
        edge = self.get_source_edge(source, symbol)
        if edge is not None and edge < 0.30:
            return True, f"LOW_EDGE: {source}/{symbol} edge={edge:.0%} (<30% threshold)"

        # 5. Check for batch patterns (multiple entries at same price)
        if self._detect_batch_pattern(pick):
            return True, "BATCH_PATTERN: Detected synchronized entries (likely bot error)"

        return False, "No blocks"

    def _detect_batch_pattern(self, pick: Dict) -> bool:
        """Detect batch pattern entries (same symbol, same hour, same price)"""
        # This is a simplified check - real implementation would query history
        entry_price = pick.get("entry_price", 0)
        symbol = pick.get("symbol", "")

        # Very tight entry price with high volume = batch pattern
        if entry_price == 0 or entry_price is None:
            return True  # Invalid price = ghost

        return False

    def get_blocklist(self) -> Set[str]:
        """Get the current blocklist"""
        return self.BLOCKED_SYMBOLS | self.ghost_symbols

    def export_blocklist(self) -> Dict:
        """Export blocklist with reasons"""
        result = {
            "blocked_symbols": list(self.BLOCKED_SYMBOLS),
            "ghost_symbols": list(self.ghost_symbols),
            "last_updated": self.last_update.isoformat() if self.last_update else None,
            "stats": {}
        }

        for symbol in self.ghost_symbols:
            stats = self.symbol_stats[symbol]
            result["stats"][symbol] = {
                "total_trades": stats.total_trades,
                "win_rate": stats.win_rate,
                "avg_pnl": stats.avg_pnl,
                "time_exit_rate": stats.time_exit_rate
            }

        return result


class StrategyConcentrationFilter:
    """
    Filters picks with high strategy/symbol concentration.

    Issue: Edge concentrated in few symbols (MATIC 21.4% of system)
    Fix: Track concentration and apply multipliers
    """

    # Max acceptable concentration for any symbol
    MAX_SYMBOL_CONCENTRATION = 0.15  # 15% of system

    # Max acceptable concentration for any strategy
    MAX_STRATEGY_CONCENTRATION = 0.25  # 25% of system

    def __init__(self):
        self.symbol_exposure: Dict[str, float] = defaultdict(float)
        self.strategy_exposure: Dict[str, float] = defaultdict(float)
        self.total_exposure = 0.0

    def update_exposure(self, picks: List[Dict]) -> None:
        """Update exposure tracking from active picks"""
        self.symbol_exposure.clear()
        self.strategy_exposure.clear()
        self.total_exposure = 0.0

        for pick in picks:
            symbol = pick.get("symbol", "")
            strategy = pick.get("strategy", "unknown")
            pnl = pick.get("pnl_pct", 0)

            self.symbol_exposure[symbol] += abs(pnl)
            self.strategy_exposure[strategy] += abs(pnl)
            self.total_exposure += abs(pnl)

    def get_symbol_concentration(self, symbol: str) -> float:
        """Get concentration percentage for a symbol"""
        if self.total_exposure == 0:
            return 0.0
        return self.symbol_exposure.get(symbol, 0) / self.total_exposure

    def get_strategy_concentration(self, strategy: str) -> float:
        """Get concentration percentage for a strategy"""
        if self.total_exposure == 0:
            return 0.0
        return self.strategy_exposure.get(strategy, 0) / self.total_exposure

    def should_block_concentration(self, symbol: str, strategy: str) -> Tuple[bool, str]:
        """Check if adding this pick would exceed concentration limits"""
        # Estimate new concentration
        current_symbol_conc = self.get_symbol_concentration(symbol)
        current_strategy_conc = self.get_strategy_concentration(strategy)

        if current_symbol_conc > self.MAX_SYMBOL_CONCENTRATION:
            return True, f"SYMBOL_CONCENTRATION: {symbol} at {current_symbol_conc:.0%} (max={self.MAX_SYMBOL_CONCENTRATION:.0%})"

        if current_strategy_conc > self.MAX_STRATEGY_CONCENTRATION:
            return True, f"STRATEGY_CONCENTRATION: {strategy} at {current_strategy_conc:.0%} (max={self.MAX_STRATEGY_CONCENTRATION:.0%})"

        return False, "Concentration OK"


if __name__ == "__main__":
    print("=== Ghost Pick Filter Demo ===")

    # Create filter
    ghost_filter = GhostPickFilter()

    # Simulate loading data (would be from actual closed picks)
    print("\nBlocked Symbols:")
    print(f"  {ghost_filter.BLOCKED_SYMBOLS}")

    print("\nGhost Detection Patterns:")
    print("  - >20 trades with <0.1% WR = ghost")
    print("  - >50% time exits + negative avg PnL = ghost")
    print("  - Batch patterns (same price, same hour) = ghost")

    print("\nFiltering Rules:")
    print("  - BLOCKED_SYMBOLS: Always block")
    print("  - Ghost symbols: Block after detection")
    print("  - High time exit rate (>40%): Block")
    print("  - Low edge (<30%): Block")

    print("\n=== Strategy Concentration Demo ===")

    conc_filter = StrategyConcentrationFilter()

    print("\nConcentration Limits:")
    print(f"  Max symbol concentration: {conc_filter.MAX_SYMBOL_CONCENTRATION:.0%}")
    print(f"  Max strategy concentration: {conc_filter.MAX_STRATEGY_CONCENTRATION:.0%}")

    print("\n=== Summary ===")
    print("KEY ISSUE: MATICUSDT has 663 trades at 0% WR")
    print("ACTION: Add MATICUSDT to BLOCKED_SYMBOLS immediately")
    print("SECONDARY: Track source concentration, block >15% symbol exposure")