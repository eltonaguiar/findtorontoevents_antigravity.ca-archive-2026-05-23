# Asset Classification Skill

> **Hermes Skill Reference — Created 2026-05-05**
> **Location in Hermes:** `~/.hermes/skills/asset-classification/SKILL.md`

---

Asset classification system for trading picks using regex patterns and ML enrichment.

## When to Use
- Classifying new picks by asset type (FOREX, CRYPTO, EQUITY, COMMODITY, BOND, ETF, etc.)
- Enriching pick data with `asset_class` field
- Validating asset classifications in resolved picks
- Handling ambiguous symbols that regex patterns can't classify

## Core Functionality
- Regex-based pattern matching for asset types
- ML enrichment for ambiguous symbols (92% UNKNOWN → <5% target)
- Integration with `universal_pick_resolver.py`

## Key Patterns
- **FOREX:** EURUSD, GBPJPY, AUDNZD, etc. (6-char, uppercase, ends in currency pairs)
- **CRYPTO:** BTC-USD, ETH-USD, SOLUSDT, etc. (ends in USDT/USD/PERP)
- **EQUITY:** AAPL, TSLA, MSFT, etc. (1-5 char uppercase, no currency suffix)
- **COMMODITY:** XAUUSD, XAGUSD, CL=F, NG=F, etc.
- **BOND:** TLT, IEF, SHY, TMF, etc.
- **ETF:** SPY, QQQ, IWM, DIA, etc.

## Project Files
- `audit_trail/asset_classification.py`
- `alpha_engine/config.py` (asset class definitions)
- `audit_trail/universal_pick_resolver.py` (classification integration point)

## Enhancement Roadmap
1. Add ML classifier for ambiguous symbols
2. Confidence scoring for uncertain classifications
3. Real-time reclassification when new data arrives
