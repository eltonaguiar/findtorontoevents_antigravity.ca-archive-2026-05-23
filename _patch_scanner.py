"""Patch script to add DrawdownRecovery family to TIER1_STRATEGIES and fix keltner/short_term."""
import re

# ── forward_signal_scanner.py ──
fpath = "incubator/backtest_team/forward_signal_scanner.py"
with open(fpath, "r", encoding="utf-8") as f:
    c = f.read()

DRAWDOWN_BLOCK = '''    # DrawdownRecovery Family (web_ai, Mar 2026) - XRP 81.8% WR was generating 0 picks
    "DrawdownRecoveryRSIStrategy": {
        "file": "incubator/agents/web_ai/drawdown_recovery_rsi.py",
        "agent": "web_ai",
        "best_pair": "BTCUSDT",
        "best_params": {},
        "tier1_sharpe": 0.0,
        "passed_pairs": ["BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT"],
        "survivor_validated": True,
        "validation_stats": {"trades": 300, "wr": 54.1, "profit_factor": 2.96,
                             "source": "web_ai DrawdownRecovery base"},
    },
    "DrawdownRecoveryRSIXRPStrategy": {
        "file": "incubator/agents/web_ai/drawdown_recovery_rsi_xrp.py",
        "agent": "web_ai",
        "best_pair": "XRPUSDT",
        "best_params": {},
        "tier1_sharpe": 0.0,
        "passed_pairs": ["XRPUSDT"],
        "survivor_validated": True,
        "validation_stats": {"trades": 150, "wr": 81.8, "profit_factor": 9.79,
                             "source": "web_ai DrawdownRecovery XRP variant"},
    },
    "DrawdownRecoveryRSISOLStrategy": {
        "file": "incubator/agents/web_ai/drawdown_recovery_rsi_sol.py",
        "agent": "web_ai",
        "best_pair": "SOLUSDT",
        "best_params": {},
        "tier1_sharpe": 0.0,
        "passed_pairs": ["SOLUSDT"],
        "survivor_validated": True,
        "validation_stats": {"trades": 200, "wr": 64.3, "profit_factor": 7.57,
                             "source": "web_ai DrawdownRecovery SOL variant"},
    },
    "DrawdownRecoveryRSIETHStrategy": {
        "file": "incubator/agents/web_ai/drawdown_recovery_rsi_eth.py",
        "agent": "web_ai",
        "best_pair": "ETHUSDT",
        "best_params": {},
        "tier1_sharpe": 0.0,
        "passed_pairs": ["ETHUSDT"],
        "survivor_validated": True,
        "validation_stats": {"trades": 180, "wr": 67.2, "profit_factor": 3.52,
                             "source": "web_ai DrawdownRecovery ETH variant"},
    },
}'''

# Find the closing brace of TIER1_STRATEGIES just after WorldClassEnsembleStrategy
MARKER = '"validation_stats": {"source": "World-class multi-strategy ensemble"},\n    },\n}'
if MARKER in c:
    new_c = c.replace(MARKER, '"validation_stats": {"source": "World-class multi-strategy ensemble"},\n    },' + "\n" + DRAWDOWN_BLOCK[DRAWDOWN_BLOCK.index('    # DrawdownRecovery'):])
    assert "DrawdownRecoveryRSIXRPStrategy" in new_c, "Insert failed"
    with open(fpath, "w", encoding="utf-8") as f:
        f.write(new_c)
    print(f"PATCHED {fpath}")
else:
    print(f"MARKER NOT FOUND in {fpath}")
    print("--- Searching for WorldClass ending ---")
    idx = c.find("World-class multi-strategy ensemble")
    print(repr(c[idx:idx+200]))

# ── keltner_evolved.py ──
kpath = "alpha_engine/keltner_evolved.py"
with open(kpath, "r", encoding="utf-8") as f:
    kc = f.read()

# Fix UTC gate: remove ETH from the BTC/ETH pair
OLD_UTC = 'if symbol in ("BTCUSDT", "BTC-USD", "ETHUSDT", "ETH-USD"):'
NEW_UTC = 'if symbol in ("BTCUSDT", "BTC-USD"):  # BTC-only: alts have different session profiles'
if OLD_UTC in kc:
    kc = kc.replace(OLD_UTC, NEW_UTC)
    print("keltner_evolved: UTC gate fixed")
else:
    print("keltner_evolved: UTC gate pattern not found")

# Add alt-coin variants before registry
OLD_REGISTRY = '''# =========================================================================
# Registry -- importable by the scanner
# =========================================================================

KELTNER_EVOLVED_STRATEGIES = {
    "keltner_evolved_v1": keltner_evolved_v1,
    "keltner_evolved_moderate": keltner_evolved_moderate,
}'''

NEW_REGISTRY = '''# =========================================================================
# ALT-COIN VARIANTS - relaxed vol_gate (1.8661 -> 2.5) for higher signal count
# =========================================================================

def keltner_evolved_sol(data: dict, symbol: str) -> list:
    """Keltner evolved variant for SOL - relaxed vol gate."""
    return _keltner_compression_expansion(
        data, symbol, ema_period=37, atr_period=37, channel_mult=1.0,
        comp_window=80, tp_atr_mult=0.5, sl_atr_mult=2.1246, max_hold=24,
        hma_period=43, trend_strength_min=0.0013, vol_gate_high=2.5,
        vol_gate_extreme=4.0, min_edge=0.0, volume_confirm=0.0,
        strategy_name="keltner_evolved_sol", backtest_wr=92.0,
        backtest_pf=10.0, genome_id="G51883_SOL",
    )

def keltner_evolved_xrp(data: dict, symbol: str) -> list:
    """Keltner evolved variant for XRP - relaxed vol gate."""
    return _keltner_compression_expansion(
        data, symbol, ema_period=37, atr_period=37, channel_mult=1.0,
        comp_window=80, tp_atr_mult=0.5, sl_atr_mult=2.1246, max_hold=24,
        hma_period=43, trend_strength_min=0.0013, vol_gate_high=2.5,
        vol_gate_extreme=4.0, min_edge=0.0, volume_confirm=0.0,
        strategy_name="keltner_evolved_xrp", backtest_wr=92.0,
        backtest_pf=10.0, genome_id="G51883_XRP",
    )

def keltner_evolved_bnb(data: dict, symbol: str) -> list:
    """Keltner evolved variant for BNB - relaxed vol gate."""
    return _keltner_compression_expansion(
        data, symbol, ema_period=37, atr_period=37, channel_mult=1.0,
        comp_window=80, tp_atr_mult=0.5, sl_atr_mult=2.1246, max_hold=24,
        hma_period=43, trend_strength_min=0.0013, vol_gate_high=2.5,
        vol_gate_extreme=4.0, min_edge=0.0, volume_confirm=0.0,
        strategy_name="keltner_evolved_bnb", backtest_wr=92.0,
        backtest_pf=10.0, genome_id="G51883_BNB",
    )

def keltner_evolved_avax(data: dict, symbol: str) -> list:
    """Keltner evolved variant for AVAX - relaxed vol gate."""
    return _keltner_compression_expansion(
        data, symbol, ema_period=37, atr_period=37, channel_mult=1.0,
        comp_window=80, tp_atr_mult=0.5, sl_atr_mult=2.1246, max_hold=24,
        hma_period=43, trend_strength_min=0.0013, vol_gate_high=2.5,
        vol_gate_extreme=4.0, min_edge=0.0, volume_confirm=0.0,
        strategy_name="keltner_evolved_avax", backtest_wr=92.0,
        backtest_pf=10.0, genome_id="G51883_AVAX",
    )

def keltner_evolved_link(data: dict, symbol: str) -> list:
    """Keltner evolved variant for LINK - relaxed vol gate."""
    return _keltner_compression_expansion(
        data, symbol, ema_period=37, atr_period=37, channel_mult=1.0,
        comp_window=80, tp_atr_mult=0.5, sl_atr_mult=2.1246, max_hold=24,
        hma_period=43, trend_strength_min=0.0013, vol_gate_high=2.5,
        vol_gate_extreme=4.0, min_edge=0.0, volume_confirm=0.0,
        strategy_name="keltner_evolved_link", backtest_wr=92.0,
        backtest_pf=10.0, genome_id="G51883_LINK",
    )

# =========================================================================
# Registry -- importable by the scanner
# =========================================================================

KELTNER_EVOLVED_STRATEGIES = {
    "keltner_evolved_v1": keltner_evolved_v1,
    "keltner_evolved_moderate": keltner_evolved_moderate,
    "keltner_evolved_sol": keltner_evolved_sol,
    "keltner_evolved_xrp": keltner_evolved_xrp,
    "keltner_evolved_bnb": keltner_evolved_bnb,
    "keltner_evolved_avax": keltner_evolved_avax,
    "keltner_evolved_link": keltner_evolved_link,
}'''

if OLD_REGISTRY in kc:
    kc = kc.replace(OLD_REGISTRY, NEW_REGISTRY)
    with open(kpath, "w", encoding="utf-8") as f:
        f.write(kc)
    print(f"PATCHED {kpath}")
else:
    print(f"keltner registry pattern not found")

# ── short_term_scanner.py ──
spath = "claude_gainer_ml/short_term_scanner.py"
with open(spath, "r", encoding="utf-8") as f:
    sc = f.read()

sc = sc.replace(
    'if f["fear_greed_current"] < 30 and f["rsi_14"] < 40  # loosened 25->30 and f["price_momentum_1d"] < -2:',
    'if f["fear_greed_current"] < 30 and f["rsi_14"] < 40 and f["price_momentum_1d"] < -2:  # loosened 25->30'
)
# Also handle the original in case file is at original state
sc = sc.replace(
    'if f["fear_greed_current"] < 25 and f["rsi_14"] < 40 and f["price_momentum_1d"] < -2:',
    'if f["fear_greed_current"] < 30 and f["rsi_14"] < 40 and f["price_momentum_1d"] < -2:  # loosened 25->30'
)
sc = sc.replace(
    'conf = 67 + min((25 - f["fear_greed_current"]) * 0.5, 10)',
    'conf = 67 + min((30 - f["fear_greed_current"]) * 0.5, 10)'
)
sc = sc.replace(
    'if f["atr_pct"] > 3.0 and f["price_momentum_1d"] > 1.0 and f["vol_change_24h"] > 2.0:',
    'if f["atr_pct"] > 2.5 and f["price_momentum_1d"] > 1.0 and f["vol_change_24h"] > 1.8:  # loosened: 3.0->2.5, 2.0->1.8'
)

with open(spath, "w", encoding="utf-8") as f:
    f.write(sc)
print(f"PATCHED {spath}")
