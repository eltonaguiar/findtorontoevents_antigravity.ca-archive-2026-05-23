# `audit_trail/blocklist_history.jsonl` — schema + contract

**Purpose:** anchor `tools/verify_quarantine.py --since <ts>` against an
auditable timeline of when each entry entered (or left) the blocklist
surface. Without this, "since" is operator-supplied and unverifiable
(GAP #1 from Agent E, 2026-05-10).

## File location

`audit_trail/blocklist_history.jsonl` — append-only JSON Lines.
One row per blocklist transition (add / remove / promote / demote).

## Why JSONL (not a `dict[str, dict]` rewrite of `BLOCKED_SOURCE_SYSTEMS`)

- Set-membership lookup at `audit_trail/quality_gates.py:4863` is hot-path —
  do not touch.
- History is append-only, so JSONL parses faster than a growing dict literal.
- `git log`-style diff is the natural audit format; one line per event.
- Existing convention: `audit_dashboard/data/*.jsonl` for append-only logs.

## Row schema (v1)

```json
{
  "schema_version": "v1",
  "ts": "2026-05-10T14:00:00Z",
  "event": "ADD" | "REMOVE" | "PROBATION_ENTER" | "PROBATION_EXIT" | "HARD_PAUSE" | "BAN_PROMOTE",
  "scope": "source_system" | "strategy" | "pair" | "asset_class",
  "key": "kimi_signal_tracking",
  "asset_class": "CRYPTO",
  "actor": "human" | "auto:drift-pause" | "auto:reconcile",
  "actor_ref": "0562bb9a306" | "<gh_run_id>" | "PR #879",
  "reason": "PF 0.26, n=657, -955 PnL%",
  "evidence": {
    "investigation_doc": "reports/strategy_kill_kimi_signal_tracking_2026-05-09.md",
    "mutation_analysis": "reports/mutation_analysis_kimi_signal_tracking_2026-05-09.txt",
    "drift_score": null,
    "consecutive_high_drift_hours": null
  },
  "rollback_window_until": "2026-05-17T14:00:00Z"
}
```

### Field rules

| Field | Required | Notes |
|---|---|---|
| `schema_version` | yes | Always `"v1"` for now. Bump on breaking change; consumers must support N-1. |
| `ts` | yes | RFC3339 UTC. |
| `event` | yes | One of the 6 enum values. `BAN_PROMOTE` = JSON-tier → permanent Python set; requires PR. |
| `scope` | yes | What the `key` refers to. `pair` = `<source>:<strategy>`. |
| `key` | yes | Lowercase, exact match against the surface (set membership / pair tuple / asset class string). |
| `asset_class` | conditional | Required for `scope=asset_class` and `scope=strategy` when the strategy block is class-aware. |
| `actor` | yes | `human` for direct PR; `auto:*` for automation. |
| `actor_ref` | yes | Commit SHA, PR number, or workflow run ID. |
| `reason` | yes | One-line human-readable. Long autopsies go in `evidence.investigation_doc`. |
| `evidence.investigation_doc` | conditional | REQUIRED for `ADD` and `BAN_PROMOTE` per `docs/STRATEGY_INVESTIGATION_BEFORE_KILL.md` Stage 1-4. |
| `evidence.mutation_analysis` | conditional | REQUIRED for `ADD` per `docs/MUTATION_THREE_AXIS_PROTOCOL.md`. Must show no axis with PF≥1.2 + n≥30. |
| `evidence.drift_score` | conditional | REQUIRED for `auto:drift-pause` events. |
| `rollback_window_until` | yes | When the entry can be auto-degraded (probation→exit) or auto-removed (manual ADD has 7d default). |

## Seeding from current state

The current `BLOCKED_SOURCE_SYSTEMS` set + `_RETIRED_STRATEGIES` set
have no historical timestamps. On first deploy of this file, a
backfill script (`tools/audit/backfill_blocklist_history.py` — not yet
written) reads inline comments at `audit_trail/quality_gates.py:1188-1257`
to extract dates + reasons + reports. For entries with no inline date,
backfill `ts` to `1970-01-01T00:00:00Z` ("ancient") so the verifier
treats them as always-present (any leak with `created_at >= ts` is real
no matter the lookback).

## Reader contract

`tools/verify_quarantine.py` reads this file to answer:
- "Was strategy X blocked at time T?"  (most recent `ADD`/`REMOVE`/`PROBATION_*` for that key, ts ≤ T)
- "When did strategy X first get blocked?"  (earliest `ADD` for that key)
- "What evidence backs the block?"  (latest `evidence.*` payload)
- "Is the rollback window still open?"  (latest `rollback_window_until` vs now)

Readers MUST handle:
- File missing → treat as "no history known", do NOT fail the verifier.
- Schema version mismatch → log warning, attempt best-effort read of common fields.
- Truncated last line (interrupted append) → skip silently.

## Writer contract

Writers MUST:
- Append a new line — never rewrite existing lines.
- Use atomic write (`tempfile + rename`) for the append, or take a `flock`.
- Preserve the chronological ts order (`ts >= last_row.ts` in the file).
- Never log secrets or pick-payload PII into `reason` / `evidence.*`.

The drift workflow (Agent D) is the primary `auto:*` writer. Manual
human edits (CLAUDE4-style) ship via PR with the matching JSONL row
appended in the same commit (committer is responsible).

## Integration callers (Wire-Up Rule)

- `tools/verify_quarantine.py` — Layer 1 verification orchestrator (Agent E).
- `tools/drift/reconcile_probation.py` — single writer for `auto:*` events (Agent D).
- `audit_trail/quality_gates.py::is_on_probation()` — reads latest
  state derived from this file (cached with mtime check, like
  `_load_probation()`).
- `audit_dashboard/template.html` — surfaces history under the
  Quarantined Strategies tile (timeline mini-view).

## Initial empty file

A zero-byte `audit_trail/blocklist_history.jsonl` ships alongside this
schema doc so callers can `open(path, "a")` without a `FileNotFoundError`
guard. The backfill script populates it.
