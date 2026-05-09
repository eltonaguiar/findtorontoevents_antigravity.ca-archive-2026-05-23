# TV Cycle-4 — REFRESHED Picks (2026-05-09 from live dashboard)

**Dashboard refresh:** `audit_dashboard/data/dashboard_data.json` 2026-05-09T17:14Z (vs cycle-4 draft 2026-05-08T18:25Z — 18h newer).

**Why refresh:** AAPL moved from $290 → $267 (-8%) and BTCUSDT yesterday's signal flipped from LONG to SHORT. SOXX/XLK/UBER no longer in active picks. Re-ranking yields different roster.

**Note:** TV CDP still down (port 9222 refused) — user needs to launch manually:
```powershell
Get-Process TradingView -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Seconds 2
& "C:\Program Files\WindowsApps\TradingView.Desktop_3.1.0.7818_x64__n534cwy3pjxzj\TradingView.exe" --remote-debugging-port=9222 --remote-allow-origins=*
```

## Refreshed top quality LONG picks (elite ≥ 40, trust ≥ 5, conf < 0.95, no JPY/non_crypto_consensus)

| Rank | Symbol | Elite | Trust | Conf | Class | Strategy |
|------|--------|-------|-------|------|-------|----------|
| 1 | XRPUSDT | **84** | **9** | 0.818 | CRYPTO | drawdown_recovery_rsi_xrp |
| 2 | BNBUSDT | 77 | 6 | 0.665 | CRYPTO | strong consensus (quan_engine) |
| 3 | NEARUSDT | 74 | 6 | 0.665 | CRYPTO | strong consensus (claude_ml) |
| 4 | AVAXUSDT | 74 | 6 | 0.665 | CRYPTO | strong consensus (ml_crypto) |
| 5 | AAPL | 67 | 6 | 0.519 | EQUITY | adx-trend-scout |
| 6 | SOXX | 66 | 6 | 0.615 | EQUITY | rs-breakout-scout |
| 7 | XLK | 66 | 6 | 0.615 | ETF | rs-breakout-scout |
| 8 | UBER | 64 | 6 | 0.615 | EQUITY | donchian-stock-breakout |
| 9 | BTCUSDT | 62 | 6 | 0.700 | CRYPTO | AuditEnsemble_LONG |
| 10 | BAC | 54 | 6 | 0.764 | EQUITY | super signal (strong) |
| 11 | APTUSDT | 52 | 6 | 0.848 | CRYPTO | super signal (strong) |

## Cycle-4 final pick set

### zerounderscore (~$100K, 6 picks, ~3% each = ~18% deployed)

#### 1. XRPUSDT LONG — anchor (elite 84 trust 9, highest trust I've seen)
| Field | Value |
|-------|-------|
| Symbol | BINANCE:XRPUSDT |
| Qty | 2,100 XRP (~$2,982 @ 1.42 = ~3.0%) |
| Entry | ~1.42 |
| TP | 1.45 (+2.1%) |
| SL | 1.40 (-1.4%) |
| R:R | 1.50 |

**Justification:** Top elite + trust pair on board. drawdown_recovery_rsi_xrp = post-pullback rebound strategy at sweet-spot conf 0.818. Anchor crypto.

#### 2. BNBUSDT LONG (elite 77)
| Field | Value |
|-------|-------|
| Symbol | BINANCE:BNBUSDT |
| Qty | 4.6 BNB (~$2,993 @ 650.7 = ~3.0%) |
| Entry | ~650.7 |
| TP | 670.22 (+3.0%) |
| SL | 637.69 (-2.0%) |
| R:R | 1.50 |

**Justification:** quan_engine consensus + 0.665 conf in healthy band. Diversifies XRP-only crypto exposure.

#### 3. NEARUSDT LONG (elite 74)
| Field | Value |
|-------|-------|
| Symbol | BINANCE:NEARUSDT |
| Qty | 1,875 NEAR (~$2,998 @ 1.599 = ~3.0%) |
| Entry | ~1.599 |
| TP | 1.746 (+9.2%) |
| SL | 1.515 (-5.3%) |
| R:R | 1.74 |

**Justification:** claude_ml consensus, larger TP/SL bracket (+9/-5%) gives more breathing room than tight bracket. Alt diversifier.

#### 4. AVAXUSDT LONG (elite 74)
| Field | Value |
|-------|-------|
| Symbol | BINANCE:AVAXUSDT |
| Qty | 302 AVAX (~$2,998 @ 9.928 = ~3.0%) |
| Entry | ~9.928 |
| TP | 10.226 (+3.0%) |
| SL | 9.729 (-2.0%) |
| R:R | 1.50 |

**Justification:** ml_crypto consensus. AVAX history of TP-hitting in zero (cycle-3 +$148 win at +5%).

#### 5. AAPL LONG (elite 67, equity)
| Field | Value |
|-------|-------|
| Symbol | NASDAQ:AAPL |
| Qty | 11 sh (~$2,945 @ 267.61 LIVE = ~2.9%) |
| Entry | ~267.61 (live, NOT dashboard cached 290.58) |
| TP | +8% from entry = ~289.02 |
| SL | -5% from entry = ~254.23 |
| R:R | 1.60 |

**Note:** Dashboard entry of 290.58 is STALE — live price is $267.61. Use live entry, scale TP/SL by % delta.

#### 6. BAC LONG (sweet-spot conf 0.764)
| Field | Value |
|-------|-------|
| Symbol | NYSE:BAC |
| Qty | 60 sh (~$3,079 @ 51.31 = ~3.1%) |
| Entry | ~51.31 |
| TP | 53.68 (+4.6%) |
| SL | 49.77 (-3.0%) |
| R:R | 1.53 |

**Justification:** Confidence 0.764 = exact sweet-spot per skill. Banks sector diversifier.

**Total zero new exposure:** ~$17,995 = 18% of $100K. Plus existing LLY (-0.93%). Conservative book.

### V4 (~$1K, 1 fresh pick)

#### 7. BAC LONG MARKET
| Field | Value |
|-------|-------|
| Symbol | NYSE:BAC |
| Qty | 3 sh (~$154 = 15.4%) |
| Entry | ~51.31 |
| TP | 53.68 (+4.6%) |
| SL | 49.77 (-3.0%) |

**Justification:** Same as zero #6, scaled to $1K acct. With KO (+0.28%), V4 has 2 equity positions (consumer staples + financials).

## Picks DROPPED from yesterday's draft

- ~~SOXX~~ — back in active picks today; INCLUDED in roster (kept rank 6 pre-cut, ranked too low for top 6)
- ~~XLK~~ — same
- ~~UBER~~ — same  
- These are still valid but ranked below the 4 crypto names + AAPL + BAC in fresh dashboard. Could swap if we want fewer crypto + more equity — equal-quality choices.
- ~~BTCUSDT~~ — elite 62 / TP only +0.4% — too tight, not worth a slot
- ~~APTUSDT~~ — conf 0.848 OK but elite 52 below my AAPL/SOXX threshold

## Hedge-fund adjustments from yesterday
- Anchor swapped from BTCUSDT → XRPUSDT (elite 72→84, trust 8→9)
- More crypto weight (4 picks vs 1 yesterday) since 3 of top 4 are crypto today
- AAPL kept but use LIVE entry, not stale dashboard cache
- BAC retained (sweet-spot conf)

## Memory rules applied
- `feedback_long_source_bias.md` — all LONG, regime supports
- `feedback_audit_tile_vs_json_blocks.md` — picks justified from `picks.active`, not aggregations
- `feedback_dashboard_data_local_staleness.md` — pulled fresh dashboard from origin/main this turn
- `feedback_quality_picks_filter` (skill) — sweet-spot conf 0.65-0.85 prioritized

## Source
- `audit_dashboard/data/dashboard_data.json` (2026-05-09T17:14Z, refreshed)
- `reports/db_query_bank_2026-05-07/FINDINGS.md` — DB filters
