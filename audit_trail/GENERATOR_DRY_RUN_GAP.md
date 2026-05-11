# Generator `dry_run` entries — gap doc (E-D3 prereq)

**Status:** open. Blocks Layer 2 generation tests (Agent E E-D3).
**Date:** 2026-05-11
**Owner:** CLAUDE1 (next implementation cycle).

## Problem

Agent E's Layer 2 (generation verification) needs to call each pick
generator and assert no quarantined source/strategy reaches the output.
Pseudo:

```python
fn = importlib.import_module(mod).<entry>
out = fn(dry_run=True) or []
bad = [p for p in out if is_blocked_pick(p)]
assert not bad
```

This requires each generator to expose a pure-function entry that
returns a candidate list **without side effects** (no MySQL writes,
no file writes, no FTP, no real fetches).

## Current state — none of the 3 generators have `dry_run` mode

| Generator | File | Top-level entry | Side effects |
|---|---|---|---|
| Smart Picks | `alpha_engine/smart_picks_engine.py` | `def generate_*` (multiple, no single `dry_run` switch) | reads JSON, writes JSON to `alpha_engine/data/smart_picks.json`, optional MySQL sync |
| Production scanner | `alpha_engine/production_scanner.py` | top-level script (no clean function entry) | reads live API, writes JSON, posts Redis bus |
| Dashboard generator | `audit_trail/dashboard_generator.py` | `def generate()` at L12493, `def collect_all_picks()` at L7517 | reads from many sources, writes to `audit_dashboard/data/dashboard_data.json` + `audit_dashboard/index.html` |

## Proposed dry_run interface (additive, opt-in)

Each generator gets a module-level constant + env-var pair:

```python
# At module top
GENERATOR_DRY_RUN = os.environ.get("GENERATOR_DRY_RUN") == "1"
```

Plus the main entry function adds a kwarg:

```python
def generate(dry_run: bool = False, *, return_candidates: bool = False):
    """When dry_run=True: skip ALL writes (file, MySQL, Redis, FTP) and
    return the candidate pick list instead.
    When return_candidates=True: return the candidates regardless of
    dry_run (verifier can inspect both states).
    """
```

Side effects must be guarded:

```python
if not dry_run:
    json.dump(picks, open(out_path, "w"))   # only write if not dry_run
    mysql_sync(picks)                       # only sync if not dry_run

if return_candidates or dry_run:
    return picks
```

## Backwards-compat policy

- Default `dry_run=False` so existing callers see no change.
- `GENERATOR_DRY_RUN=1` env var sets module-level fallback so callers
  that don't pass the kwarg still skip writes (Agent E verifier sets
  this env var to be safe).
- No `dry_run` parameter on private `_*` helpers; only on the public
  top-level entry per module.

## Implementation order (E-D3 sequence)

1. `alpha_engine/smart_picks_engine.py` — easiest, mostly pure transforms; identify the top-level orchestrator first
2. `audit_trail/dashboard_generator.py::generate()` (L12493) — biggest blast radius; gate the JSON write at L~14000+ and HTML write at L~14400+
3. `alpha_engine/production_scanner.py` — hardest, needs guarded API fetches; consider mock-mode env var

Each step ships its own PR with:
- Unit test asserting `dry_run=True` produces output WITHOUT touching the side-effect file (use `tmp_path` fixture)
- Backwards-compat test asserting default behavior unchanged
- Layer 2 generation test added to `tests/test_quarantine_*.py` once entry is callable

## Acceptance criteria (E-D3 closeout)

- All 3 generators expose `dry_run=True` kwarg
- Calling each with `dry_run=True` produces a non-empty candidate list (when real data available)
- Calling each with `dry_run=True` produces ZERO file mutations (verified via `os.stat` mtime before/after)
- Layer 2 test `tests/test_quarantine_generation_e2e.py` runs each generator dry-run and asserts no quarantined source/strategy in output

## Why this isn't in the same commit as E-D2

E-D2 ships zero-risk structured logging. Dry-run refactors touch hot
paths and need their own review + smoke runs. Splitting protects the
logging work from review delays on the refactor.
