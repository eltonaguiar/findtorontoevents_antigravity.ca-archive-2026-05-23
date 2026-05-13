# Penny picks vs BROKIE suitability check — 2026-05-13

## Verdict

**Penny picks are NOT suitable for BROKIE placement today.** Three independent
blockers, ranked by severity:

1. **Data is 16 days stale.** `findstocks/portfolio2/data/penny_picks_latest.json`
   was generated 2026-04-27. The generator workflow
   `.github/workflows/penny-stock-picks.yml` was deliberately disabled
   2026-02-21 (per `reports/penny_picks_cron_investigation_2026-05-08.md`),
   one of ~14 pick-generation workflows mass-disabled the same day. The
   alternate writer that produced the 2026-04-27 file has also stopped —
   no fresh picks exist.

2. **Exchange-coverage mismatch.** Of the cached top-20, **10 are Canadian**
   (TSX 6, TSX-V 3, CSE 1). BROKIE runs on TradingView paper-trade through
   the `tv-paper-trade` skill which paths picks via `BINANCE:`,
   `NASDAQ:`, `NYSE:`, etc — the four-portfolio playbook
   (SCALPER/TESTER/TRUSTOURSCORE/BROKIE/zerounderscore) does not list
   TSX-V or CSE adapters. Without confirming TV symbol coverage for
   `TSX:CVVY` / `TSX-V:LCX` etc, those 10 names are paper-only on the
   Canadian side, not executable here.

3. **Rating thin.** Only 1 STRONG_BUY (LCX.V, the Canadian) and 5 BUY
   among the top-20. The other 14 are HOLD — BROKIE charter requires
   "verified alpha, highest conviction only" equivalent thresholds, and
   HOLD doesn't clear that bar.

## What the cached top-10 looks like

| Rank | Symbol | Price | Score | Rating | Exchange | RSI | mom_3m | TP | SL |
|---|---|---|---|---|---|---|---|---|---|
| 1 | LCX.V | $2.28 | 77.0 | STRONG_BUY | TSX-V | 68.4 | +228.6% | $2.96 | $1.94 |
| 2 | BTE | $4.58 | 66.0 | BUY | NYSE | 55.2 | +33.1% | $5.95 | $3.89 |
| 3 | BATL | $3.74 | 65.7 | BUY | NYSE-A | 45.3 | +350.9% | $4.86 | $3.18 |
| 4 | TRX | $1.24 | 63.3 | BUY | NYSE-A | 22.8 | +43.2% | $1.61 | $1.05 |
| 5 | VFF | $2.84 | 62.8 | BUY | NASDAQ | 54.5 | -21.9% | $3.69 | $2.41 |
| 6 | CVVY.TO | $1.35 | 62.8 | BUY | TSX | 52.7 | +42.7% | $1.75 | $1.15 |
| 7 | CRON | $2.68 | 61.4 | HOLD | NASDAQ | 56.4 | -4.7% | $3.48 | $2.28 |
| 8 | ABEV | $2.88 | 60.8 | HOLD | NYSE | 40.7 | +20.3% | $3.74 | $2.45 |
| 9 | THX.V | $1.38 | 59.4 | HOLD | TSX-V | 45.5 | -2.0% | $1.79 | $1.17 |
| 10 | ORE.TO | $2.25 | 59.2 | HOLD | TSX | 42.4 | +18.2% | $2.92 | $1.91 |

Note: prices are 16 days old. Several have likely moved out of these
ranges; specifically TRX at RSI 22.8 was deeply oversold and may have
bounced, BATL at +350.9% 3m-momentum is exactly the kind of name that
reverts hard.

## Risk fit if the pipeline were live

Assuming fresh picks + TV exchange coverage existed, BROKIE charter says:
$1K balance, 5-10% sizing, 0.75x ATR SL / 1.5x ATR TP.

For a $2-3 penny stock with ~5% daily ATR:
- 5% size of $1K = $50 per trade
- 0.75x ATR SL = ~3.75% stop = max loss ~$1.88 per trade
- 1.5x ATR TP = ~7.5% target = win ~$3.75

Risk math is tolerable, but with thin volume on TSX-V names and live
slippage, real fills can drift 2-5 % from entry. NYSE-listed names
(BTE, ABEV, CRON, VFF) are the only safe candidates.

## Recommended next steps

1. **Investigate the alternate writer.** Per the 2026-05-08 cron audit,
   something wrote to the penny_picks output between 2026-02-21 and
   2026-04-27. Find that workflow / process and check why it stopped.
2. **Decide on workflow re-enable.** If the disable was deliberate
   (cost / debt / consolidation), don't re-enable unilaterally.
3. **Once fresh data exists**, filter to NYSE / NASDAQ rating>=BUY
   (5 candidates from the stale set: BTE, BATL, TRX, VFF, CRON if
   rating is current) and swarm-vet before placing.

## Refs

- Stale picks: `findstocks/portfolio2/data/penny_picks_latest.json` (mtime 2026-04-27)
- Generator workflow (disabled): `.github/workflows/penny-stock-picks.yml`
- Cron investigation: `reports/penny_picks_cron_investigation_2026-05-08.md`
- BROKIE charter: `.claude/skills/tv-paper-trade/SKILL.md` (Portfolio Definitions table)
