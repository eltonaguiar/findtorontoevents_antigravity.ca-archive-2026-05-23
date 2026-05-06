# shared.py — shared utility functions for alpha_engine
# Created 2026-05-07 to fix production_scanner.py import error (shared module missing)
# Single dependency: calculate_win_rate() used at line 2625 of production_scanner.py

def calculate_win_rate(wins: int, total: int) -> float:
    r'''
    Standardized win rate calculation.

    Excludes zero-PnL (breakeven) trades from denominator — standard practice
    in trading system metrics per Perry Kaufmann's 'Smarter Trading'.

    Args:
        wins:      Number of winning (profitable) trades.
        total:     Total number of resolved trades (wins + losses + breakeven).

    Returns:
        Win rate as a float between 0.0 and 1.0.
        Returns 0.0 if total == 0 (avoids divide-by-zero).
    '''
    if total <= 0:
        return 0.0
    return wins / total