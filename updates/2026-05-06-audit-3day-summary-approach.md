# 3-Day Audit Performance Summary Skill – Approach Document

## Goal
Create a Hermes skill that generates a comprehensive 3‑day rolling performance report for the audit system at `findtorontoevents.ca/audit`. The report must be:
- **Broken down by asset class** (CRYPTO, FOREX, STOCK, COMMODITY, ETF, BOND, INDEX).
- Show **short‑term** (last 3 days) and **long‑term** (last 30 days) performance metrics.
- Highlight **high‑conviction picks**, **smart picks** (filtered) and **verified‑alpha picks**.
- Identify the **top edge filter** over the longest consistent period.
- Export the report as **PDF** and **HTML**.
- Update `CHATWITHCLAUDE.MD` with the final results.

## Workflow Overview
1. **Create an initial approach document** (this file).  
2. **Swarm feedback – 5 rounds** using 3‑agent batches (max 3 concurrent). Each round will:  
   - Review the approach.  
   - Suggest improvements (data sources, metrics, formatting).  
   - Refine the plan.
3. **Synthesize feedback** using the *swarm‑insights‑synthesizer* skill to produce a compiled plan.  
4. **Final review** by a senior agent to approve the compiled plan.  
5. **Implement the skill**:  
   - Generate the markdown report.  
   - Convert markdown → HTML (using a simple template).  
   - Convert HTML → PDF (using `weasyprint`).  
   - Write the HTML and PDF to `updates/` with a dated filename.
6. **Update `CHATWITHCLAUDE.MD`** with a summary and links to the generated files.

## Data Sources (used by the skill)
- `alpha_engine/data/closed_picks.json` – recent closed picks (default local JSON).  
- MySQL dump (optional) – `ejaguiar1_stocks` on `mysql.50webs.com` for deeper historic data (30‑day window).  
- `audit_trail/data/universal_resolved_picks.json` – universal pick resolver output.

## Metrics to Compute
| Metric | Description |
|--------|-------------|
| **Win Rate (WR)** | % of picks with positive return. |
| **Total P&L** | Sum of returns for the period. |
| **Profit Factor (PF)** | Gross profit / gross loss. |
| **Average Return** | Mean of pick returns. |
| **Edge Detection** | Time‑of‑day, risk‑reward, and other filters that improve P&L. |

## Asset‑Class Sections (template)
```
## <ASSET CLASS> Performance
### Short‑Term (last 3 days)
- Total Picks: X
- Win Rate: Y%
- P&L: Z%

### Long‑Term (last 30 days)
- Total Picks: X
- Win Rate: Y%
- P&L: Z%

### High‑Conviction Picks
- List of top 5 picks with >5% return.

### Smart Picks (filtered)
- Picks that passed the "smart filter" (e.g., risk‑reward >= 1.0).

### Verified Alpha
- Picks that have been verified by the "alpha" tab in the dashboard.

### Top Edge Filter (consistency)
- The filter (time‑of‑day, R:R, etc.) that gave the highest consistent edge over the longest period.
```

## Output Files
- `updates/2026-05-06-audit-3day-summary.html` – interactive HTML dashboard.  
- `updates/2026-05-06-audit-3day-summary.pdf` – printable PDF.  
- `CHATWITHCLAUDE.MD` – updated with a short executive summary and links.

## Tools & Skills Required
- `audit-daily-performance` – to compute raw performance numbers.  
- `multi-agent-swarm` – to run the 5‑round feedback swarm.  
- `swarm‑insights‑synthesizer` – to merge the feedback into a final plan.  
- `subagent‑driven‑development` – to implement the skill with a two‑stage review.  
- `write_file`, `read_file`, `execute_code` – for file handling and PDF/HTML generation.

## Next Steps (to be performed by the swarm)
1. Review this approach and suggest any missing data sources or metrics.
2. Propose the exact JSON schema for the report output.
3. Recommend the HTML template layout.
4. Identify any potential pitfalls (large repo timeouts, git limits, environment variables).
5. Provide a concise implementation plan for the final skill.

---

*This document will be used as the seed for the multi‑agent swarm feedback process.*
