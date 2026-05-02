# GitHub PR Review Multi-AI Consensus Feedback
*Date: 2026-05-02 | Sources: Kimi Agent Review, Cerebras/Copilot Cross-Validation, Live Per-Asset Audit*

## Executive Summary
Consolidated feedback from 7 PR reviews (excluding #644 due to missing `pr_644_review.json`), post-merge audit of PR #687, and multi-AI validated live-data analysis. All PR reviews incorporate Cerebras, Copilot, and additional AI reviewer input as noted in individual PR bodies.

Key outcomes:
- 2 PRs merge-ready pending rebase
- 4 PRs require changes
- 1 PR on hold
- 4 critical production issues opened for broken strategies

---

## PR Triage Consensus (Multi-AI Validated)
| PR | Title | Verdict | Confidence | Key Consensus Findings |
|---|---|---|---|---|
| #597 | P0 fixes + USDCHF | REQUEST_CHANGES | HIGH | 4 bundled workstreams, index.html staleness filter regression, 14 failing tests |
| #608 | B26 live smoke test | HOLD | HIGH | Code gated correctly, zero CI impact when untriggered, but stale base causes CI failures |
| #615 | 5 scanner blockers | REQUEST_CHANGES | HIGH | 10 test failures, unsafe CB reset (-25,465% drawdown), broken yfinance timeout |
| #665 | B17 HC after-cost gate | REQUEST_CHANGES | HIGH | Undocumented walkforward payload removal breaks frontend, merge conflicts |
| #669 | B2 coverage lane grid | MERGE | HIGH | Clean additive UI, 12 passing tests, backward compatible |
| #676 | data(events) follow-up | MERGE | HIGH | Removes 2 duplicates, swaps SVG placeholders, zero code changes |
| #644 | per-asset-class gate plan | *Excluded* | - | Review file `pr_644_review.json` not found in provided materials |

### Merge-Ready (Pending Rebase)
Both #669 and #676 conflict with merged PR #687, require rebase onto latest `main` before merge.

---

## Live Audit Findings (Post-PR #687 Merge)
PR #687 (JPY-cross BUY rule fix) merged successfully, but simulated FOREX improvement is insufficient:

### Per-Asset Performance (dashboard_data.json, n=3500)
| Asset | 24h PF/WR | 7d PF/WR | 30d PF/WR | Verdict |
|---|---|---|---|---|
| CRYPTO | 2.70 / 62.7% | 1.30 / 43.5% | 1.33 / 43.4% | ✅ 24h Tier-1 |
| EQUITY | — | 0.87 / 41.0% | 2.18 / 54.3% | ✅ 30d Tier-1 |
| FOREX | 0.00 / 0.0% | 0.14 / 8.9% | 0.37 / 9.3% | 🔴 Catastrophic |
| COMMODITY | 0.00 / 0.0% | 1.18 / 20.0% | 0.81 / 11.2% | ⚠️ Thin |

### PR #687 Simulated Impact
| Window | Before #687 | After #687 | Delta |
|---|---|---|---|
| 72h | PF 0.12, WR 8.9% | PF 0.49, WR 25.0% | +0.37 PF |
| 7d | PF 0.14, WR 8.9% | PF 0.42, WR 17.4% | +0.28 PF |
| 30d | PF 0.37, WR 9.3% | PF 0.69, WR 8.8% | +0.32 PF |

*Verdict: JPY bug was symptom, not root cause*

### Root Cause: Broken Strategies (Unanimous Consensus)
1. **`forex_carry_momentum`**: 39% of FOREX volume, 7d PF 0.02, 1.8% WR (non-JPY PF 0.00)
2. **`goldmine_6x_consensus`**: EQUITY 0% WR across 30d (n=16)

---

## Validated Critical Issues
| Issue | Title | Priority | Consensus |
|---|---|---|---|
| #688 | Suspend `forex_carry_momentum` | P0 | Unanimous |
| #689 | Suspend `goldmine_6x_consensus` | P1 | Unanimous |
| #690 | Investigate `ml_enhanced_*` -2.00% SL pattern | P2 | Unanimous |
| #691 | Cap `quan_engine` volume dilution (19.6% CRYPTO vol, PF 0.64) | P2 | Unanimous |

---

## Do-Not-Merge Hold List (Fabrication Risk)
Multi-AI review flagged for exclusion:
- #660: Unsourced "+$1,901/month" P&L claims
- #658: Foolproof Action Plan v2.1 fabricated statistics
- #681: Author self-flagged DO-NOT-MERGE (56 files, unready)
- #661: Infrastructure v2.0 fabricated stat batch

---

## Strategic Recommendations
1. **Enforce single-concern PRs**: Reject bundled workstreams (e.g. #597's 4 unrelated changes)
2. **Mandatory pre-merge rebase**: All PRs must rebase onto `main` and pass CI before review
3. **Immediate strategy suspension**: Implement P0/P1 suspensions per Issues #688/#689
4. **Audit cadence**: Re-run per-asset audit after each dashboard refresh

---

## Action Items
1. Rebase #669, #676, #608, #615, #665 onto latest `main`
2. Split #597 into 4 separate PRs, restore staleness filter in `index.html`
3. Revert unsafe circuit breaker reset in #615
4. Restore walkforward payload or coordinate frontend cleanup for #665
5. Prioritize P0 strategy suspension PR for #688
