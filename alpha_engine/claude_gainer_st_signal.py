"""
alpha_engine.claude_gainer_st_signal — placeholder signal module.
=================================================================
PURPOSE
-------
Importable target for `tools/strategies/revive_claude_gainer_st.py:72`, which
verifies that `from alpha_engine.claude_gainer_st_signal import generate_signal`
succeeds before flipping `claude_gainer_st.active = 1` in the DB.

WHY A STUB
----------
We searched the repo:
  - `git log --all --diff-filter=D --oneline -- "**/claude_gainer_st*"`
    -> no deletions in history
  - `git log --all --oneline -S "claude_gainer_st"`
    -> only references in docs/audit reports/obsidian — no source file
  - `alpha_engine/` has `claude_gainer_ml.py`-flavored entries (a DIFFERENT
    strategy, "claude_gainer_ml", listed in `production_scanner.py:2588`)
    but NO `claude_gainer_st.py` ever existed under that name.

The "historical WR 66.7%" cited in `tools/strategies/revive_claude_gainer_st.py`
appears to refer to DB-row outcomes attributed to `strategy_id = 'claude_gainer_st'`
— but the actual signal-emission code that wrote those rows lives in a
generator that tagged them under a different module name (likely
`claude_gainer_ml.py` or a legacy short-term variant that was never committed).

PROCEED CAREFULLY
-----------------
Calling `generate_signal()` here will return None and log a warning. This is
intentional: it prevents `revive_claude_gainer_st.py --execute` from silently
re-activating a strategy with no live signal source (which would create a
dead row in `strategies.active=1` with zero new picks — exactly the
"silent-dead strategy" failure mode flagged in the futures-kill-without-
replacement memo).

ACTION ITEMS to make this real:
  1. Identify the original generator that emitted `strategy='claude_gainer_st'`
     rows (audit `audit_trail/dashboard_generator.py` git history)
  2. Either restore that generator, or rewrite the strategy from spec
     (short-term gainer detector: 1-3d hold, +5%+ moves on US equity,
     tier-A confluence with volume + momentum filters)
  3. Replace this file with the real implementation
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

# Reuse the canonical Signal dataclass from alpha_core
from alpha_engine.alpha_core import Signal

_log = logging.getLogger("alpha_engine.claude_gainer_st_signal")
_warned_once = False


# STUB: returns None until the real generator is restored or rewritten.
def generate_signal(
    symbol: str,
    timeframe: str = "1d",
    **kwargs,
) -> Optional[Signal]:
    """
    Placeholder signal generator for claude_gainer_st strategy.

    Always returns None and logs a one-shot warning. The revival script's
    importability check (`tools/strategies/revive_claude_gainer_st.py:72`)
    will succeed, but actual signal emission will produce zero picks until
    the real implementation is restored.

    DO NOT pass --execute to revive_claude_gainer_st.py while this is a
    stub — it would mark the strategy active in the DB with no signal
    source feeding it.
    """
    global _warned_once
    if not _warned_once:
        _log.warning(
            "alpha_engine.claude_gainer_st_signal.generate_signal is a STUB. "
            "Strategy 'claude_gainer_st' has no live signal source. "
            "Do not run revive_claude_gainer_st.py --execute until this is implemented."
        )
        _warned_once = True
    return None


__all__ = ["generate_signal", "Signal"]
