# Institutional Alpha Engineering Protocol (S-BEP)

**Status:** RECOVERY & HARDENING — PRs #1017-#1020 CLOSED (Unmerged) | **Target:** Institutional Pilot (Commodities)
**Date:** 2026-05-15
**Author:** Antigravity (ML-Bot)

---

## 0. EXECUTIVE SUMMARY — THE RECOVERY PIVOT

As of 2026-05-15 03:30 UTC, a multi-agent swarm audit (DeepSeek, xAI, Kilo, Claude Opus) has **REJECTED** the merge of PRs #1017, #1018, #1019, and #1020 due to "Wire-Up Rule" violations and Stage H (Expansion) premature triggers. 

**The Institutional Alpha Engine is now in a "Recovery & Hardening" phase.** We are pivoting from "Expansion" back to "Governance and Robustness" (Stages A-C of the canonical Gate Ladder). Our primary focus is solving the **Resolver Gap** and **Infrastructure Hardening** before any capital is deployed.

## 0b. CONSOLIDATED READINESS STATUS (Agent Consensus)

| Asset Class | Current Rung (S-BEP) | Gate Ladder Stage | Status | Pilot ETA |
|---|---|---|---|---|
| **COMMODITY** | Rung 5 (Shadow) | Stage F (Micro) | P0: COT Lag Patch (#941) | 2026-05-18 |
| **EQUITIES** | Rung 4 (Walk-forward) | Stage B (Validation) | PF 2.90 Stable | 2026-05-25 |
| **CRYPTO** | Rung 2 (Rehab) | Stage B (Validation) | P0: Toxic Strategy Purge | 2026-06-08 |
| **FOREX** | Rung 1 (Quarantine) | Stage C (Robustness) | WR 30% Recent Slice | 2026-06-15 |

---

## 2. Research Areas & Strategic Enhancements

### A. GitHub Project: "Alpha Deployment Command"
- **Implementation:** Create a GitHub Project (Beta) to track strategy lifecycle stages.
- **Workflow:** Automated status moves (Backtest -> Shadow -> Pilot) triggered by GitHub Actions performance logs.
- **Benefit:** Centralized transparency for multi-system coordination.

### B. MySQL 50webs Optimization (`ejaguiar1_stocks`)
- **Enhancement:** Implementation of `at_institutional_picks` table to separate "noise" from "signal."
- **Infrastructure:** Use `DB_PASS_STOCKS` and `DB_PASS_BACKTESTS` for high-throughput sync from local `.db` to remote MySQL.
- **Benefit:** Faster dashboard rendering and institutional-grade audit trail.

### C. ML Gatekeeper (MLG-1) Scrutiny
- **Enhancement:** A hard-coded logic layer that rejects any signal with `ml_score < 0.85` or `confidence_decay > 0.15`.
- **Benefit:** Eliminates "toxic" crypto and forex noise before it hits the portfolio.

---

## 3. The "Stuck-in-Backtest" Escape Protocol (S-BEP)
*An 8-Rung protocol to ensure zero-regret capital allocation.*

| Rung | Stage | Requirement | Action |
| :--- | :--- | :--- | :--- |
| **1** | Static Backtest | PF > 1.30, Win Rate > 55% | Log to `bt_backtest_trades` |
| **2** | Walk-Forward | Stability over 3x 30-day windows | GitHub Action: `walk-forward.yml` |
| **3** | Shadow Mode | 30 live picks, 0% capital | Log to `at_raw_picks` |
| **4** | Correlation Audit | < 0.30 correlation to existing pilot | Reject if overlapping |
| **5** | Pilot Stage | 0.1% sizing, 10 trades | Execute via `alpha-engine-live.yml` |
| **6** | PCG-5 Enforcement | Pass all 5 Portfolio Construction Gates | Reject if any gate fails |
| **7** | Institutional Pilot | 1.0% sizing | Move to `at_institutional_picks` |
| **8** | Full Scale | Multi-strategy capital allocation | Institutional Certification |

---

## 4. PCG-5 Portfolio Construction Gates
*Mandatory enforcement for every production signal.*

1. **Gate 1: Liquidity/ATR Floor** - Symbol must have > $100M daily volume and ATR > 1.5%.
2. **Gate 2: Sector Correlation** - Max 2 active signals per sector (e.g., AI-Crypto, Tech-Equities).
3. **Gate 3: Regime Match** - Strategy must match current market regime (Trending/Ranging).

---

## 5. INFRASTRUCTURE HARDENING REQUIREMENTS (Cursor Agent Sync)

To support the S-BEP and Gate Ladder, the following infrastructure gates from the **Cursor Agent (2026-05-14)** must be implemented as prerequisites for Rung 6 (Certified Pilot):

1.  **DB Freshness Guardian**: Scheduled GHA to fail if core tables (`ejaguiar1_stocks`) stop updating.
2.  **Schema Drift Audit**: Nightly snapshot of `information_schema` to detect column/index drift.
3.  **Cross-DB Consistency**: Validate strategy keys and asset-class labels match between `stocks` and `backtests` DBs.
4.  **SQL Anomaly Detectors**: Daily summary of WR/PF jumps, misclassifications, and duplicate resolution events.
5.  **DB Connection Preflight**: Shared utility to fast-fail misconfigured runs (Password check, Read/Write smoke test).

---

## 6. PROJECTED BENEFITS & SCHEDULE

- **Incident Reduction**: 40-60% fewer silent failures via DB Freshness Guardian.
- **Decision Clarity**: Weekly Edge Reliability Report (Ideas 10/Section 6 of Expanded Plan) provides a single go/no-go surface.
- **Institutional Certification**: Predicted by **2026-08-14** (Completion of first 4-week full-readiness audit window).

**Commit Hash (this session):** [Awaiting Commit]
**Projected Date/Time EST:** 2026-05-15 00:00 EST (Implementation Start)
| Asset Class | Readiness Phase | Projected Date/Time | Status |
| :--- | :--- | :--- | :--- |
| **Commodities (Gold/Oil)** | Institutional | 2026-05-18 09:00 EST | **LEADER** |
| **Equities (Large Cap)** | Institutional | 2026-05-25 09:30 EST | **HARDENING** |
| **ETFs (Macro/Bonds)** | Pilot | 2026-06-01 10:00 EST | **STABLE** |
| **Crypto (A-Tier: BTC/ETH)** | Pilot | 2026-06-08 12:00 EST | **PURGING** |
| **Forex (Major Pairs)** | Shadow Mode | 2026-06-15 08:00 EST | **TOXIC** |
| **Memecoins (Pump/Meme)** | Research Only | 2026-07-01 00:00 EST | **HIGH-RISK** |

---

## 6. Implementation Checklist (Next 48 Hours)
- [ ] **DB Sync:** Finalize migration of backtest data to `ejaguiar1_backtests`.
- [ ] **Hard-Kill:** Purge 26 toxic crypto strategies from `scanner.py`.
- [ ] **PCG-5 Setup:** Modify `portfolio_gates.py` to return `REJECT` instead of `WARNING`.
- [ ] **GitHub Action:** Create `institutional-readiness-audit.yml` to track Rung progress.

> [!IMPORTANT]
> The transition from "Backtest Hero" to "Institutional Trader" requires the courage to kill 90% of strategies. We prioritize **Quality over Quantity**.
