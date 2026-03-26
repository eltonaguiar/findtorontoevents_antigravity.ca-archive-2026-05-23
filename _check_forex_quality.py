#!/usr/bin/env python3
"""Investigate forex picks quality across all data sources."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# ── Active picks ─────────────────────────────────────────────────────────────
ap_path = ROOT / "alpha_engine" / "data" / "active_picks.json"
if ap_path.exists():
    ap = json.loads(ap_path.read_text(encoding="utf-8"))
    if isinstance(ap, list):
        pass
    elif isinstance(ap, dict):
        ap = ap.get("picks", list(ap.values()))
else:
    ap = []

print(f"=== ACTIVE PICKS total={len(ap)} ===")
cats = {}
for p in ap:
    cat = (p.get("asset_class") or p.get("category") or "UNKNOWN").upper()
    cats[cat] = cats.get(cat, 0) + 1
for k, v in sorted(cats.items(), key=lambda x: -x[1]):
    print(f"  {k}: {v}")

FOREX_CURRENCIES = {"EUR", "GBP", "JPY", "AUD", "CAD", "CHF", "NZD", "USD", "SEK", "NOK", "SGD", "HKD"}


def is_forex_symbol(sym):
    s = (sym or "").upper().replace("/", "").replace("-", "").replace("=X", "")
    for cur in FOREX_CURRENCIES:
        if s.startswith(cur) and len(s) >= 6:
            partner = s[len(cur):len(cur)+3]
            if partner in FOREX_CURRENCIES:
                return True
    return "=X" in (sym or "")


forex_ap = [p for p in ap if
            (p.get("asset_class") or "").upper() == "FOREX" or
            (p.get("category") or "").lower() == "forex" or
            is_forex_symbol(p.get("symbol", ""))]

print(f"\n=== FOREX picks in active_picks.json: {len(forex_ap)} ===")
if forex_ap:
    KEY_FIELDS = ["elite_score", "confidence", "ml_score", "regime_at_entry",
                  "technical_alignment", "forward_wr", "forward_trades",
                  "pnl_pct", "reason", "risk_reward", "source_system",
                  "take_profit", "stop_loss"]
    print("\nBlank/null field rates:")
    for f in KEY_FIELDS:
        blanks = sum(1 for p in forex_ap if p.get(f) is None or p.get(f) == "")
        pct = blanks / len(forex_ap) * 100
        flag = " *** HIGH ***" if pct > 50 else (" * moderate *" if pct > 20 else "")
        print(f"  {f:30s}: {blanks}/{len(forex_ap)} ({pct:.0f}%){flag}")

    print("\nForex picks sample:")
    for p in forex_ap[:10]:
        sym = p.get("symbol", "-")
        strat = (p.get("strategy") or "-")[:35]
        score = p.get("elite_score", "-")
        conf = p.get("confidence", "-")
        regime = p.get("regime_at_entry", "MISSING")
        tch = p.get("technical_alignment", "MISSING")
        src = (p.get("source_system") or "-")[:30]
        print(f"  {sym:15s} {strat:35s} score={score:4} conf={conf} regime={str(regime):10s} tech={str(tch):5s} src={src}")
else:
    print("  (no forex picks found in active_picks.json)")

# ── All data source files ─────────────────────────────────────────────────────
print("\n=== FOREX DATA SOURCE FILES ===")
forex_source_files = [
    ("copy_trader_intel/data/forex_copytrader_picks.json", "COPY TRADER FOREX"),
    ("copy_trader_intel/data/forex_ml_picks.json", "ML FOREX"),
    ("copy_trader_intel/data/forex_asset_analysis.json", "ASSET ANALYSIS"),
    ("audit_dashboard/data/forex_futures_picks.json", "AUDIT DASHBOARD FOREX"),
    ("alpha_engine/data/prediction_market_picks.json", "PREDICTION MARKET"),
    ("alpha_engine/data/polymarket_signals.json", "POLYMARKET SIGNALS"),
    ("alpha_engine/data/kalshi_signals.json", "KALSHI SIGNALS"),
    ("alpha_engine/data/research_forex_top10.json", "RESEARCH FOREX TOP10"),
    ("alpha_engine/data/forex_deep_audit.json", "FOREX DEEP AUDIT"),
    ("alpha_engine/data/forex_backtest_results.json", "FOREX BACKTEST"),
]
for rel, label in forex_source_files:
    p = ROOT / rel
    if not p.exists():
        print(f"  [MISSING] {rel}")
        continue
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, list):
            picks = data
        elif isinstance(data, dict):
            picks = data.get("picks", data.get("picks_list", []))
        count = len(picks)
        forex_count = sum(1 for x in picks if isinstance(x, dict) and
                          ((x.get("asset_class") or "").upper() == "FOREX" or
                           (x.get("category") or "").lower() == "forex" or
                           is_forex_symbol(x.get("symbol", ""))))
        total_repr = data.get("total_picks", data.get("forex_count", count)) if isinstance(data, dict) else count
        print(f"  [{label}] {rel}: {count} picks ({forex_count} FOREX)")
    except Exception as e:
        print(f"  [ERROR] {rel}: {e}")

# ── Prediction market check ───────────────────────────────────────────────────
print("\n=== PREDICTION MARKET PICKS ===")
pm_path = ROOT / "alpha_engine" / "data" / "prediction_market_picks.json"
if pm_path.exists():
    pm = json.loads(pm_path.read_text(encoding="utf-8"))
    print(f"  wallet_input: {pm.get('wallet_input', 0)}")
    print(f"  polymarket_input: {pm.get('polymarket_input', 0)}")
    print(f"  kalshi_input: {pm.get('kalshi_input', 0)}")
    print(f"  pick_count: {pm.get('pick_count', 0)}")
    picks_pm = pm.get("picks", [])
    forex_pm = [x for x in picks_pm if is_forex_symbol(x.get("symbol", "")) or
                (x.get("asset_class") or "").upper() == "FOREX"]
    print(f"  FOREX picks: {len(forex_pm)} / {len(picks_pm)}")

# ── Copy trader forex check ───────────────────────────────────────────────────
print("\n=== COPY TRADER FOREX PICKS ===")
ct_path = ROOT / "copy_trader_intel" / "data" / "forex_copytrader_picks.json"
if ct_path.exists():
    ct = json.loads(ct_path.read_text(encoding="utf-8"))
    if isinstance(ct, list):
        ct_picks = ct
    else:
        ct_picks = ct if isinstance(ct, list) else []
    print(f"  Total: {len(ct_picks)}")
    ct_blank = {}
    if ct_picks:
        for f in ["elite_score", "confidence", "regime_at_entry", "technical_alignment", "pnl_pct", "source_system"]:
            blanks = sum(1 for p in ct_picks if p.get(f) is None or p.get(f) == "")
            ct_blank[f] = blanks
        print("  Blank fields:")
        for f, cnt in ct_blank.items():
            pct = cnt / len(ct_picks) * 100
            flag = " *** HIGH ***" if pct > 50 else ""
            print(f"    {f:30s}: {cnt}/{len(ct_picks)} ({pct:.0f}%){flag}")

# ── Check if forex feeds into audit db ───────────────────────────────────────
print("\n=== AUDIT DASHBOARD FOREX CHECK ===")
ad_path = ROOT / "audit_dashboard" / "data" / "forex_futures_picks.json"
if ad_path.exists():
    ad = json.loads(ad_path.read_text(encoding="utf-8"))
    total = ad.get("total_picks", 0)
    forex_cnt = ad.get("forex_count", 0)
    by_cat = ad.get("by_category", {})
    print(f"  total_picks: {total}, forex_count: {forex_cnt}")
    print(f"  by_category: {by_cat}")
    picks_ad = ad.get("picks", [])
    # Check elite_score presence
    missing_score = [p for p in picks_ad if p.get("asset_class") == "FOREX" and not p.get("elite_score")]
    print(f"  Forex picks missing elite_score: {len(missing_score)}")
    missing_regime = [p for p in picks_ad if p.get("asset_class") == "FOREX" and not p.get("regime_at_entry")]
    print(f"  Forex picks missing regime: {len(missing_regime)}")
    missing_tech = [p for p in picks_ad if p.get("asset_class") == "FOREX" and p.get("technical_alignment") is None]
    print(f"  Forex picks missing technical_alignment: {len(missing_tech)}")

# ── Check audit_trail recorder for forex classification ──────────────────────
print("\n=== SYMBOL CLASSIFICATION BUG CHECK ===")
# Edge cases: EURUSD vs EURUSDT (could misclassify as crypto), etc.
test_symbols = ["EURUSD", "EUR/USD", "EURUSD=X", "GBPJPY=X", "USDJPY=X", "USDCAD=X",
                "EURUSDT", "XAUUSD", "BTCUSD", "USD"]
from audit_trail.recorder import derive_asset_class
for sym in test_symbols:
    cls = derive_asset_class(sym)
    flag = " *** WRONG" if (("EUR" in sym or "GBP" in sym or "JPY" in sym or "AUD" in sym) and cls != "FOREX") else ""
    print(f"  {sym:15s} -> {cls}{flag}")

print("\nDone.")
