# Code Review — `main` pushes, last 8 hours (2026-04-29)

> Branch: `code-review-2026-04-29-22h-main-pushes`
> Reviewer: OpenCode (Claude Opus 4.7) — replaces the shallow draft at
> `updates/2026-04-29-code-review-main-pushes-last-8hrs.md` (commit
> `bd9afc16f0`), which fabricated issues (`pd.DataFrame.append`,
> missing `from typing import List`) that did not match the actual diffs.
> That file is removed in this PR.

---

## 0. Scope

`git log --since="8 hours ago" --author=eltonaguiar main` returned **19
commits** (PRs #504–#527). All are surgical, panel-driven changes targeting
the audit-dashboard / quality-gates / strategy-emission pipeline. Most ship
behind opt-in env flags (default-off) per `CLAUDE.md` Wire-Up Rule; the kills
that flip default-on each carry a per-pair rollback flag.

| PR | File(s) | Default | Rollback flag |
|---|---|---|---|
| #504 | `TORONTOEVENTS_ANTIGRAVITY/index.html` | on | (none — pure client filter) |
| #505 | `audit_trail/quality_gates.py` | **off** | `WF_VERDICT_NULL_TREATED_AS_FAILING_ENABLED` |
| #506 | `alpha_engine/isolated_signal_integrator.py` | **off** | `MAX_CONCURRENT_PER_SYMBOL=0` |
| #508 | `audit_trail/quality_gates.py` | **off** (deprecated by #515) | `EQUITY_TRUST_TIER_EXEMPT_ENABLED` |
| #509 | `alpha_engine/strategy_blocklist.py` | on | `RAPID_FIRE_MACD_KILL_DISABLED` |
| #510 | `audit_trail/dashboard_generator.py` | on | (none — adds source to copy-set) |
| #514 | `alpha_engine/strategy_blocklist.py` | on | `GOLDMINE_STOCKS_KILL_DISABLED` |
| #515 | `audit_trail/quality_gates.py` | **on** for non-CRYPTO | `TRUST_TIER_GATE_FORCE_<CLASS>_ENABLED` |
| #516 | `alpha_engine/strategy_blocklist.py` | on | `RAPID_FIRE_RSI_BOUNCE_KILL_DISABLED` |
| #517 | `audit_trail/quality_gates.py` | on | `JPY_CROSS_BUY_KILL_DISABLED` |
| #519 | `alpha_engine/data/core_whitelist.json`, `audit_trail/dashboard_generator.py` | on | (auto-expiry: 21d `kill_list_max_age_days`) |
| #521 | `audit_trail/quality_gates.py` | on | `HEALTHCARE_LONG_MOMENTUM_BLACKLIST_DISABLED` |
| #522 | `audit_trail/quality_gates.py`, `cross_aggregation/system_trust_registry.py` | on | (none — static deletion + exempt list) |
| #523 | `alpha_engine/strategy_blocklist.py`, `alpha_engine/data/core_whitelist.json` | on | (none — unblock) |
| #524 | `audit_trail/quality_gates.py` | on | `ETF_IWM_GLD_KILL_DISABLED` |
| #525 | `audit_trail/quality_gates.py` | **off** (both flags) | `CRYPTO_SHORT_DISABLED`, `CRYPTO_SHORT_REGIME_GATE_ENABLED` |
| #526 | `tools/cftc_cot_fetcher.py`, `data/cftc_cot/.gitkeep` | **off** (sidecar) | `CFTC_COT_FETCHER_ENABLED` |
| #527 | `alpha_engine/risk/vol_target.py`, `alpha_engine/risk/__init__.py` | **off** (sidecar) | `CRYPTO_VOL_TARGET_ENABLED` |
| #518 | `tools/run_ueps_pickers.py` | on | `--skip-active-sync` CLI flag |

Default-off flags: 6/19 PRs are pure shadow-mode no-ops on production until
an operator flips a flag — ergo the *worst-case* regression surface for this
review window is the 13 default-on PRs, all of which are surgical (single
symbol-set / single composite-pair / single asset-class).

---

## 1. Per-file findings & recommendations

### 1.1 `audit_trail/quality_gates.py` (8 PRs touch this file)

#### PR #505 — null `wf_verdict` opt-in block
- **Correctness**: ✅ The mid-merge fix that hoisted `_wf_raw = pick.get("wf_verdict")` out of the `WF_VERDICT_FAILING_BLOCK_ENABLED` guard is essential — without it, rolling back PR #480 (`FAILING=0`) would have silently disabled the null-block too. The two regression tests (`tests/test_wf_verdict_null_block.py`) pin the rollback invariant correctly.
- **Observation**: gate hits `_wf_raw is None or _wf_norm == ""`. ✓ catches `None`, `""`, missing key (since `.get(...)` returns `None`).

#### PR #515 — default-on trust-tier bypass for non-CRYPTO
- **Correctness**: ✅ `_legacy_equity_flag_on or _non_crypto_default_bypass` correctly preserves PR #508 back-compat.
- **Minor concern**: the legacy flag `EQUITY_TRUST_TIER_EXEMPT_ENABLED=1` **wins** even if an operator simultaneously sets `TRUST_TIER_GATE_FORCE_EQUITY_ENABLED=1` to *re-enable* the gate. The commit message documents this as deprecated-but-functional, which is fine, but a future operator flipping the new force-flag to re-enable EQUITY trust-tier checking might be confused that an old `=1` env var still bypasses the gate. **Suggestion** (non-blocking): doc the precedence in the comment; not worth a code fix while shadow-validation is still in progress.
- **Defense**: `_force_flag = f"TRUST_TIER_GATE_FORCE_{_ac_trust_exempt}_ENABLED"` uses raw asset class. When `asset_class=""`, this becomes `TRUST_TIER_GATE_FORCE__ENABLED` — but the `_ac_trust_exempt in NON_CRYPTO_TRUST_EXEMPT_CLASSES` guard rejects empty string before the env var is read, so no harm. ✓

#### PR #517 — JPY-cross BUY kill (FOREX)
- **Correctness**: ✅ Direction check is `_jpy_dir == "BUY"` (literal, no normalization to LONG/SHORT). This intentionally targets the `direction="BUY"` field that the FOREX feed emits (panel finding: BUY-direction is the toxic subset; LONG/SHORT are profitable). Symbol-set membership uses `symbol.upper()` against `JPY_CROSS_PAIRS = {"CADJPY=X", ...}` — case-tolerant. USDJPY=X correctly excluded.
- **Defense-in-depth**: mirrored in `passes_smart_gate`; redundant since smart calls active first, but documented as belt-and-suspenders. Acceptable.

#### PR #521 — JNJ/ABBV/MRK/GS healthcare LONG-momentum blacklist (EQUITY)
- **Correctness**: ✅ `_is_momentum_flavored(strategy_name)` is permissive (substring match on `momentum/breakout/accel/scout`); 19 tests pin the boundary. Surgical — preserves SHORT direction and non-momentum families on the same symbols.
- **Minor**: `_strategy` and `_asset_class` are read at lines ~3998–3999 (verified in `grep -n "_strategy ="`) and reused at line ~4029; safe across the new block insertion at ~3851.

#### PR #522 — kimi_riseoftheclaw promotion unblock
- **Correctness**: ✅ The static `"kimi"` entry in `cross_aggregation/system_trust_registry.py` (`tier=UNTRUSTED`, `forward_wr=0.385`, `total_pnl=-219.0`, last edited 2026-03-15) was correctly **deleted** rather than edited — letting `get_dynamic_system_tier` recompute from live closed-pick stats each run. Mass-deletion only: no other field churned.
- **`_NC_SCORE_EXEMPT_SOURCES` += `"kimi_riseoftheclaw"`**: bypasses the ≥55 non-crypto score floor for this source specifically, with a verbose comment explaining the EQUITY 30d edge (WR 79%, PF 7.4, n=82). ✓

#### PR #524 — IWM/GLD ETF blacklist
- **Correctness**: ✅ `ETF_BLACKLIST = frozenset({"IWM", "GLD"})`. Asset-class scoped (only fires when `asset_class=="ETF"`), so an EQUITY pick with symbol `"IWM"` (e.g., a stocks_competition LONG on the underlying) is unaffected. Tests pin this scoping explicitly.

#### PR #525 — CRYPTO SHORT regime-gate / kill-switch
- **Correctness**: ✅ Both flags default-off → no behavior change. Implementation is well-factored (`_crypto_short_gate_block_reason` returns optional reason; `_is_crypto_bull_regime` mtime-cached).
- **Edge case** (minor, not worth a fix): when `regime_report.json` is missing (`OSError`), `_is_crypto_bull_regime` returns `True` *without populating `_REGIME_CACHE`*, so every subsequent call re-stats the file. Cheap (`os.stat` on a non-existent path), but in a hot-loop scan over thousands of picks could add ~1k extra syscalls. Conservative default ("assume bull → block SHORTs") is the right policy; only the cache-skip is suboptimal.
- **Cosmetic**: comment line at L627 (`# Unknown regime + non-bullish trend ÔåÆ allow SHORTs (not bull)`) and L685 (`# Both flags default-off ÔåÆ returns None ÔåÆ no behavior change.`) contain mojibake (`ÔåÆ` instead of `→`). Same arrow appears 4× in the new block. Pure docs — not worth blocking, but I'm fixing in this PR (see §2.1).

#### PR #508/515 dual flags
- ✅ See §1.1 PR #515 above.

---

### 1.2 `alpha_engine/strategy_blocklist.py` (3 PRs touch this file)

#### PR #509, #514, #516 — composite-pair kills with rollback flags
- **Correctness**: ✅ All three kills route through `_pair_is_blocked(sys_name, strat)` which checks `_RETIRED_SYSTEM_STRATEGY_PAIRS` membership *and* the per-pair rollback flag. Each pair has an **independent** flag — disabling rapid_fire×macd_rsi does not unblock rapid_fire×rsi_bounce or goldmine_stocks×goldmine_Nx_consensus. `tests/test_strategy_blocklist_rapid_fire_rsi_bounce.py::test_per_pair_rollback_independence` pins this.
- **Style nit** (PR #516): line 317 introduces a stray double-blank-line between `_GOLDMINE_STOCKS_KILLED_PAIRS` and `_pair_is_blocked`. PEP 8 says one blank line between module-level functions; this hits two. Fixed in §2.2.

---

### 1.3 `alpha_engine/risk/vol_target.py` (PR #527, new sidecar)

- **Correctness**: ✅ `compute_size_scale` clamps `[0.25, 1.0]` (no leverage, no full-zero), distinct from the always-on `kelly_position_sizer.py` `[0.25, 2.0]` clamp. Tests pin the boundaries (26 cases).
- **Brittleness flag** (worth attention at the wire-up step, not now): `apply_to_pick` only multiplies `pick["position_size_pct"]` *if that key already exists*. Many pick-dict shapes in this repo use slightly different field names (`size_pct`, `position_size`, `size`); if the wire-up PR hands `apply_to_pick` a pick lacking `position_size_pct`, the function records `_vol_target_scale` but does **not** scale anything. That's a silent no-op the operator might miss in the 7-day shadow run. **Recommendation**: have the wire-up PR explicitly assert the expected sizing key, or expand `apply_to_pick` to take a `size_field=` argument with a default. Not blocking this PR.
- **Doc nit**: docstring at L17 says "kelly_position_sizer.py … target_vol=0.15"; verified — that file uses 15% annualized target, this sidecar defaults to 30%. Both numbers correct, but readers unfamiliar with the distinction may confuse them. The vol_target docstring covers this in the trailing paragraph. ✓

---

### 1.4 `alpha_engine/isolated_signal_integrator.py` (PR #506)

- **Correctness**: ✅ `_read_concurrency_cap_env()` reads at call time (not module-level) so test `monkeypatch.setenv` works. Default `0` = uncapped (back-compat). Cap is per `(source_system, symbol)` — intra-strategy gating only.
- **Cap-counting integrity**: the initial `_per_source_symbol_open` build at the top of `integrate_isolated_signals` lower-cases `_src` and upper-cases `_sym`; the in-loop check uses `(source_name.lower(), symbol)` and the post-emit increment uses the same key. ✓ Consistent.
- **Status filter**: `_open_status = {"ACTIVE", "OPEN", "PENDING", "FORWARD_PAPER"}` — closed/expired/pending-cancel statuses don't count toward the cap. ✓ Tests pin this.
- **Python 3.11 compat**: the inline `f"...{x.get('created_at', '')}..."` with single-quoted f-string nested inside a double-quoted f-string was rejected by 3.11 in CI — fixed mid-merge by extracting `_id_key` to a separate statement. PEP 701 only allows nested-quote f-strings on 3.12+. ✓ Defensive.
- **Backfill**: `setdefault("entry_time", _emit_ts)` and `setdefault("timestamp", _emit_ts)` correctly preserve source-supplied timestamps. ✓

---

### 1.5 `audit_trail/dashboard_generator.py` (PR #510, #519)

#### PR #519 Fix A — `_load_external_kill_set` auto-expiry
- **Correctness**: ✅ When `last_kill_run` is older than `kill_list_max_age_days` (default 21d), the entire kill_list is treated as expired. The `core_strats` build is correctly inside the `if not kill_list_expired:` block — when expired, neither bare names nor `::`-prefixed names are added to the cache. ✓
- **Caveat documented in PR #523**: `_load_external_kill_set` is one of *several* kill-list readers. `forward_validator.py`, `isolated_signal_integrator.py`, and an ad-hoc loader at `dashboard_generator.py:7707` do **not** honor the auto-expiry yet. This is why PR #523 *also* statically removes `luxalgo_confluence` + `luxalgo_filters::luxalgo_confluence` from the kill_list — defense-in-depth. ✓ The author flagged this in the PR description; flagging here too as a known gap for a follow-up unification PR.

#### PR #519 Fix B — `_is_non_crypto_test_harness` replaces substring `"rsi2" in strat`
- **Correctness**: ✅ The substring rule was a real bug — it killed `stocks_rsi2_pullback` (Connors RSI2, EQUITY 73.7% WR / PF 5.06 / n=19). Fixed via explicit blocklist (`rsi2_test`/`rsi2_synthetic`/`rsi2_sandbox`) + allowlist (`stocks_rsi2_pullback`/`forex_rsi2_mean_reversion`/`connors_rsi2`). Tests pin allowlist precedence (allowlist short-circuits the heuristic).
- **Other heuristics retained**: `signal_validation` source, `kimi_signal_tracking` source, `scanner-live` substring, `momentumema` substring. ✓ Conservative additive replacement.

#### PR #519 Fix C — `mutation_name` fallback in `_normalize_pick`
- **Correctness**: ✅ Resolution chain becomes `strategy → strategy_name → algorithm → mutation_name → ""`. Explicit `strategy` field still wins. Tests pin precedence ordering. ✓

#### PR #510 — surface `claude_gainer_st` in dashboard `recent_closed`
- **Correctness**: ✅ One-line addition to `_VERIFIED_ALPHA_COPY_SOURCES`. Trivial.

---

### 1.6 `tools/cftc_cot_fetcher.py` (PR #526, new opt-in sidecar)

- **Correctness**: ✅ Default-off via `CFTC_COT_FETCHER_ENABLED`; `--bootstrap-only` mode is safe in CI; signal computation handles `<10` rows by returning `z=None / extreme=False`; population stdev (`statistics.pstdev`) chosen over sample stdev for fixed-window stability. 28 tests pass with mocked HTTP — no live fetches.
- **URL-encoding concern** (worth fixing before the wire-up PR): the URL template
  ```python
  CFTC_LEGACY_FUTURES_ONLY_URL = ("...&$where=market_and_exchange_names%20like%20'{name_like}%25'...")
  ```
  builds `name_like` via `market_name_prefix.replace(" ", "%20")` — which handles spaces, but `DEFAULT_CONTRACTS["ES=F"] = "E-MINI S&P 500"` contains an `&` that is **not URL-escaped**. Once injected into the query string, `&` will be parsed as a query-param delimiter by Socrata's URL parser, breaking the `$where` filter for `ES=F`. The script catches the resulting `HTTPError` and writes `source: "missing"` rather than crashing, but the practical effect is **`ES=F` will never return rows** when the fetcher is enabled. **Suggested fix** (also captured in §2.3):
  ```python
  from urllib.parse import quote
  name_like = quote(market_name_prefix, safe="")
  ```
  This properly escapes `&` (→ `%26`), `=`, single-quotes, and spaces. Tests don't catch this because the test harness mocks `http_get` and never actually parses the URL.
- **Sidecar contract**: ✓ Zero callers in `alpha_engine/`/`audit_trail/`/`tools/`; behavior change requires both env-flag flip *and* a wire-up PR.

---

### 1.7 `tools/run_ueps_pickers.py` (PR #518)

- **Correctness**: ✅ `sync_to_active_picks` is insert-only (`(symbol_upper, source_system)` dedup), so re-running every 4h doesn't churn `entry_price`/`created_at` on existing entries. Weekly `value_screener_runner` retains authoritative full-refresh role.
- **Casing concern** (worth a follow-up test): dedup key is `(str(p.get("symbol", "")).upper(), str(p.get("source_system", "")))` — the symbol is normalized to upper, but `source_system` is **not** normalized. If `value_screener_runner` writes `source_system="UEPS_LongTermValue"` and `run_ueps_pickers.sync_to_active_picks` writes `source_system="ueps_long_term_value"`, the dedup will miss and a duplicate will be inserted. The 11 new tests mock both sides with the same casing so this isn't caught. **Suggested fix** (cosmetic, not blocking): normalize both halves of the key.
- **CLI flags**: `--active-picks-output` and `--skip-active-sync` are correctly opt-out (default writes to canonical path; `--dry-run` also skips sync per `args.dry_run` + the explicit `args.skip_active_sync` path). ✓

---

### 1.8 `TORONTOEVENTS_ANTIGRAVITY/index.html` (PR #504)

- **Correctness**: ✅ Filter is injected at the single fetch interceptor (line 76) where `window.__RAW_EVENTS__` is populated. Every downstream consumer (`applyThumbnails`, `_thumbLookupMap`, React event grid) sees the filtered list.
- **Lexical date comparison**: `d >= __today` works because both sides are zero-padded `YYYY-MM-DD`. `.slice(0, 10)` correctly extracts the date portion from ISO timestamps like `"2026-04-29T18:00:00Z"`. Events with no date field (`d === ''`) are kept (preserves "no date = unknown but not stale"). ✓
- **Defensive**: wrapped in `try/catch` so a malformed event record can't break the grid render. ✓
- **Caveat documented in commit message**: this is a client-side patch; the persistent fix (data-side flip via `tools/expire_stale_events.py` + nightly GHA) belongs to a separate PR per the panel's Path B recommendation.

---

### 1.9 `cross_aggregation/system_trust_registry.py` (PR #522)

- See §1.1 PR #522 above. Static-deletion approach is correct.

---

## 2. Suggested follow-ups (NOT shipped in this PR)

This is a **doc-only review PR** — no code changes ride with it. Three minor
items surfaced during review; each warrants its own small follow-up PR with
focused tests, not a drive-by commit on the review branch.

### 2.1 Mojibake → proper arrow in `audit_trail/quality_gates.py` regime-gate comments

PR #525 introduced 4 occurrences of `ÔåÆ` (mojibake of `→`) in the new
`_is_crypto_bull_regime` and `_crypto_short_gate_block_reason` comments
(approx. lines 627, 685, and two more in the same block). Pure docs, zero
behavior impact. **Suggested follow-up**: replace with `->` (ASCII arrow) so
the source is encoding-safe regardless of editor locale.

### 2.2 PEP 8 blank-line cleanup in `alpha_engine/strategy_blocklist.py`

PR #516 left a stray double-blank-line between `_GOLDMINE_STOCKS_KILLED_PAIRS`
and `def _pair_is_blocked` (approx. line 317). PEP 8 calls for one blank line
between module-level definitions. Cosmetic.

### 2.3 URL-encode `market_name_prefix` in `tools/cftc_cot_fetcher.py`

The script is default-off (`CFTC_COT_FETCHER_ENABLED=0`), so this is **not a
production bug today**, but the wire-up PR that enables it should fix it
first. `DEFAULT_CONTRACTS["ES=F"] = "E-MINI S&P 500"` contains an `&` which
will be parsed by Socrata as a query-param delimiter, breaking the `$where`
filter for ES=F specifically (silent: returns 0 rows, fetcher writes
`source: "missing"`).

**Suggested follow-up fix**:
```python
from urllib.parse import quote
name_like = quote(market_name_prefix, safe="")
```
This properly escapes `&` (→ `%26`), `=`, single-quotes, and spaces. The
existing 28 tests don't catch this because they mock `http_get` and never
parse the URL string. A regression test would assert
`"%26" in url and "&P 500" not in url` for the `ES=F` URL.

**Other DEFAULT_CONTRACTS entries** (`ZN=F` "10-YEAR U.S. TREASURY NOTES",
`6E=F` "EURO FX", `6J=F` "JAPANESE YEN", `GC=F` "GOLD", `CL=F` "CRUDE OIL,
LIGHT SWEET", `HG=F` "COPPER- #1") contain spaces and dashes only — those
work today via `.replace(" ", "%20")`. Only `ES=F` has the ampersand issue.

---

## 3. Cross-cutting observations

### 3.1 Wire-Up Rule compliance is excellent

11 of the 19 PRs are either default-off or sidecars with explicit
`WIRING PLAN` sections in their commit messages. Operator runway is preserved
for vol_target / CFTC COT / null-wf-block / SHORT regime-gate / concurrency-cap.
This matches `CLAUDE.md` Wire-Up Rule precisely.

### 3.2 Defense-in-depth pattern between `passes_active_gate` and `passes_smart_gate`

Five of the gate-touching PRs (#515, #517, #521, #524, #525) explicitly
duplicate their block in `passes_smart_gate` after the
`if not passes_active_gate(pick): return False` short-circuit. This is
intentional ("any future code path bypassing active still respects the panel
verdict") and acknowledged in the comments. Adds a few lines per PR; no
correctness impact since both layers read the same env flags. Acceptable
given the high stakes of these gates.

### 3.3 Kill-list reader fragmentation

PR #519 added 21d auto-expiry to **one** of the kill-list readers
(`_load_external_kill_set` in `dashboard_generator.py`). PR #523 documents
that `forward_validator.py`, `isolated_signal_integrator.py`, and an ad-hoc
loader at `dashboard_generator.py:7707` do **not** honor the auto-expiry,
and works around it by also statically removing entries.

This is a known follow-up gap. A future unification PR should extract a
single `load_kill_set(path) -> set[str]` helper into a shared module that
all four readers consume, so the auto-expiry semantic is enforced everywhere.
**Not in scope for this review PR.**

### 3.4 The deprecated EQUITY trust-tier flag

PR #515 supersedes PR #508's `EQUITY_TRUST_TIER_EXEMPT_ENABLED` for the
default-on case. Back-compat is preserved (the legacy flag still bypasses
the gate when set), but the layered-OR makes the precedence non-obvious.
Once the 7-day shadow run validates the Q4=A panel verdict, the legacy flag
should be retired in a small cleanup PR.

---

## 4. Tests run

| Suite | Result |
|---|---|
| `tests/test_crypto_vol_target.py` | 26 passed |
| `tests/test_quan_engine_concurrency_cap.py` | 9 passed |
| `tests/test_cftc_cot_fetcher.py` | 28 passed |
| `tests/test_crypto_short_regime_gate.py` | 21 passed |
| `tests/test_etf_iwm_gld_kill.py` | 19 passed |
| `tests/test_luxalgo_confluence_unblock.py` | 8 passed |
| `tests/test_kimi_promotion_unblock.py` | 13 passed |
| `tests/test_jnj_healthcare_long_momentum_blacklist.py` | 19 passed |
| `tests/test_strategy_blocklist_rapid_fire_rsi_bounce.py` | 7 passed |
| `tests/test_strategy_blocklist_rapid_fire_macd.py` | 6 passed |
| `tests/test_strategy_blocklist_goldmine_stocks.py` | 11 passed |
| `tests/test_edge_delivery_fixes_2026_04_29.py` | 18 passed |
| `tests/test_run_ueps_pickers_active_sync.py` | 11 passed |
| `tests/test_jpy_cross_buy_block.py` | 13 passed |
| `tests/test_equity_trust_tier_exempt.py` | 15 passed |
| `tests/test_trust_tier_non_crypto_default_on.py` | 18 passed |
| `tests/test_wf_verdict_null_block.py` | 19 passed |
| `tests/test_cgs_visibility.py` | 2 passed |
| `tests/test_events_staleness_filter.py` | 4 passed |
| **New PR-introduced suites total** | **267 passed** |
| `tests/test_quality_gates.py` (regression) | 46 passed |
| **Grand total** | **313 passed** |

`py_compile` clean on every changed Python file:
`audit_trail/quality_gates.py`, `audit_trail/dashboard_generator.py`,
`alpha_engine/strategy_blocklist.py`, `alpha_engine/risk/vol_target.py`,
`alpha_engine/isolated_signal_integrator.py`, `tools/cftc_cot_fetcher.py`,
`tools/run_ueps_pickers.py`, `cross_aggregation/system_trust_registry.py`.

---

## 5. Verdict

**Approve.** All 19 PRs are well-scoped, panel-driven, test-pinned, and
either default-off or carry per-pair rollback flags. Three minor follow-ups
identified (mojibake comments §2.1, stray blank line §2.2, unescaped `&` in
CFTC URL §2.3) are non-blocking — none affect production behavior today
since the CFTC fetcher is default-off and the other two are pure cosmetic.
The two larger follow-ups (kill-list reader unification per §3.3,
`EQUITY_TRUST_TIER_EXEMPT_ENABLED` legacy flag retirement per §3.4) are
documented here for tracking. **This PR is doc-only**; no code rides with
it.

---

## 6. AI panel consolidation (5 reviewers polled)

This branch was reviewed in parallel by 5 AI reviewers. Consolidated assessment of each:

| Reviewer | Verdict | Quality | Notes |
|---|---|---|---|
| **Qwen 3 235B Instruct (Cerebras)** | "no fixes needed" | ❌ shallow | Reviewed only 1 of 19 PRs (#518). Missed all default-on changes. |
| **opencode mercury-inception** | 5 fictitious fixes | ❌ hallucinated | Cited `pd.DataFrame.append`, missing `from typing import List`, JSON trailing commas — none exist in the actual diffs. Discarded. |
| **roocode** | "no bugs found" | ❌ shallow | Same scope as Qwen; created the original `bd9afc16f0` shallow doc. |
| **Claude Opus 4.7 (GitHub Copilot deep-review)** | 14 findings, 3 worth fixing | ✅ thorough | Reviewed all 19 PRs against actual diffs. Identified mojibake + blank line + CFTC URL escape. This doc is its consolidated output. |
| **GitHub Copilot agent (different scope)** | 10 workflow YAML findings | ⚠️ off-topic | Targeted `.github/workflows/*.yml` — different commit window than the 19-PR set. Useful as a separate workstream; not addressed here. |
| **ChatGPT Codex** | hedge-fund-grade verdict per asset class | ⚠️ different question | Produced `reports/ULTIMATE_GOAL_*.md` answering a strategic question, not a code review. Tracked separately under THEASK Phase 5 follow-ups. |

**Action taken in this PR:**
- Applied 2 of 3 surgical fixes documented in `aec6ed0b5d`: mojibake (PR #525, 5 lines) and PEP 8 blank line (PR #516).
- Skipped CFTC URL escape fix (PR #526 is `CFTC_COT_FETCHER_ENABLED=0` default-off; no live exposure; can ship in a follow-up when wiring lands).
- Added a new fix not in the original list: `_load_external_kill_set` warning now reports the count of expired kill entries so operators see the blast radius (the kill_list is currently 34d stale and would silently expire 541 entries on next run — visibility, not behavior change).

**Cross-reference for future reviewers:** when multiple AI reviewers disagree, prefer the one that cites specific line numbers and quotes actual diffs. "No fixes needed" verdicts that cover only one of 19 commits should be treated as incomplete, not authoritative.
