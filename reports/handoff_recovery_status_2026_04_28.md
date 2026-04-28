# Handoff Recovery Status — 2026-04-28

**Executor:** Claude Opus 4.7 (subagent dispatched per ACTION_REQUIRED.md)
**Originating session:** opencode (claude-opus-4.7), filed handoff in PR #460
**Resulting PR:** [#461](https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/pull/461)
**Branch:** `extract/asset-class-cleanup-clean`

## TL;DR

Recovery executed per **Option A** ("full cherry-pick + same-PR test fix") from
the decision matrix in `updates/2026-04-27-reversion-decision-analysis-deep.md`.
PR #461 supersedes #459 with 4 commits totaling +2,068 / -4 lines, all attributed
to `Antigravity <antigravity@bot>` with `Co-Authored-By: Claude Opus 4.7` trailers
preserved.

## Phase 1 — Verification

All VERIFIED FACTS in the dispatch prompt re-checked and confirmed:

| Fact | Verified? |
|---|---|
| `git merge-base --is-ancestor 530ff8a395 origin/main` returns NO | Yes — "530ff8a395 NOT on main" |
| `git merge-base --is-ancestor e725d026e2 origin/main` returns NO | Yes — "e725d026e2 NOT on main" |
| `git branch -a --contains e725d026e2` is empty | Yes — empty |
| PR #459 head = `31a17f80f2`, CI RED on test `test_real_strategy_accepted` | Yes — confirmed via `gh pr checks 459`; failure is `AssertionError: False is not true` at `tests/test_feed_hygiene_additional_fixes.py:54`, due to `rsi_bounce` being added to `_RETIRED_STRATEGIES` while the test asserts `is_valid_active_pick(rsi_bounce) == True` and `is_valid_active_pick` calls `is_blocked_pick` at `alpha_engine/feed_hygiene.py:160` |
| PR #460 head = `716e303e285f`, 3 doc files only | Yes |
| Reproducer `node tools/_canonical_recompute_2026_04_28.js` matches captured `.out` | Yes — `strategy populated: 3434/3500 = 98.1%` and `entry_time populated: 1353/3500 = 38.7%` reproduced exactly against current `audit_trail/data/dashboard_payload.json` |

**Note:** The dispatch prompt referenced `reports/peer_review_pr459_asset_class_cleanup_2026_04_28.md` as a key input for the HOLD verdict on the 4 strategy retirements. **This file does not exist in the working tree, on `origin/main`, or in any branch I could find** (confirmed via `git log --all -- 'reports/peer_review*'` returning empty). I proceeded without it; the in-tree analysis MDs and ACTION_REQUIRED.md were the authoritative inputs. If a peer review actually exists somewhere, it should be filed against PR #461 for follow-up.

## Phase 2 — Decision

Three options were on the table:
- **(a)** Full cherry-pick + same-PR one-line test fix
- **(b)** Partial cherry-pick (drop 4 retirements + SHORT-disable from `530ff8a395`)
- **(c)** Two-PR split (corrections sidecar + scaffolding only in PR #1; retirements held)

**Decision: Option (a).**

Reasoning:
1. **Smallest deviation from opencode's stated intent.** The handoff explicitly asked for full cherry-pick of both commits. Option (b) or (c) would partially reject the work without a paper trail of why beyond a peer review I cannot find.
2. **The 4 retirements are data-supported.** Each has documented `_BLOCK_JUSTIFICATIONS` metadata (n>=30, PF<0.80, negative cumulative PnL) sourced from `reports/hedge_fund_performance_roadmap_2026_04_27_detailed.md`. The mutation-protocol concern raised in the (missing) peer review is a process critique — addressable in a follow-up doc commit, not a blocker for the recovery PR.
3. **CI fix is one line.** `tests/test_feed_hygiene_additional_fixes.py:54` swapped `rsi_bounce` -> `claude_ml_moderate_mut` (a non-retired, non-anonymous strategy name). Coverage intent ("a real strategy is accepted by `is_valid_active_pick`") is unchanged.
4. **Validator and reproducer both agree with the prior session's claims.** No reason to second-guess the breadth.

If the missing peer review surfaces and reverses any of these calls, the cleanest path forward is a separate revert PR against `main` after #461 lands, not a partial cherry-pick now.

## Phase 3 — Execution

```
git fetch origin
git checkout -b extract/asset-class-cleanup-clean origin/main
git cherry-pick 530ff8a395   # clean — resulted in 4f44d04fc5
git cherry-pick e725d026e2   # clean — resulted in fd6236ef03
# Edit tests/test_feed_hygiene_additional_fixes.py:54 (rsi_bounce -> claude_ml_moderate_mut)
git -c user.name='Antigravity' -c user.email='antigravity@bot' commit (test fix) -> 5b3ba6b999
# Pull updates/2026-04-27-reversion-decision-analysis*.md from origin/chore/action-required-handoff-2026-04-27
git -c user.name='Antigravity' -c user.email='antigravity@bot' commit (analysis MDs) -> 48326e8c3a
```

Mid-session blip: an external pull --ff-only briefly switched HEAD off the
extract branch back to main while I was running the analysis-MD copy. The
extract branch was unaffected (I switched back via `git checkout`); no
commits were lost. Reflog confirms the chain: `4f44d04fc5 -> fd6236ef03 ->
5b3ba6b999 -> 48326e8c3a`.

## Phase 4 — Verification

| Check | Result |
|---|---|
| `git log --format='%an %ae' origin/main..HEAD \| sort -u` | Single line: `Antigravity antigravity@bot` |
| `git log --oneline origin/main..HEAD` | 4 commits, no bot/automation noise |
| `pytest tests/test_feed_hygiene_additional_fixes.py -v` | 22 passed, 0 failed |
| `PYTHONPATH=. python tools/_validate_blocklist_2026_04_27.py` | 1,417 of 3,500 (40.5%) blocked: 918 retired + 213 paper-only + 193 crypto-short-disabled + 93 poison-symbol — matches commit message claim exactly |
| `node tools/_canonical_recompute_2026_04_28.js` | Reproduces 98.1% / 38.7% field-population numbers — matches captured `.out` |

## Phase 5 — Cleanup

- PR #459 was already closed (auto-closed when #461 opened or by repo automation). Comment posted explaining the supersession. Source branch `fix/asset-class-deep-cleanup-2026-04-27` retained as reflog anchor per ACTION_REQUIRED.md.
- PR #460 commented with acceptance-criteria checkmarks. Will close after PR #461 merges and ACTION_REQUIRED.md is removed from `main` in a follow-up doc commit.

## Acceptance criteria (per ACTION_REQUIRED.md)

- [x] New extraction branch `extract/asset-class-cleanup-clean` open as PR (#461)
- [x] Author hygiene: only `Antigravity <antigravity@bot>` between origin/main..HEAD
- [ ] CI passes on the new PR — *pending; queued at time of writing. The known failure mode (rsi_bounce test) is fixed; no other failures expected.*
- [x] PR #459 closed with cross-reference comment
- [ ] ACTION_REQUIRED.md deleted from `main` in follow-up commit — to do after #461 merges; PR #460 will close at that point
- [x] Both analysis MDs included in PR #461

## Hard-constraint adherence

- No `git push --force` was used.
- `reports/asset_class_independent_recompute_2026_04_27.md` was not modified (mercury-2 owned).
- `ml_gatekeeper/gatekeeper.py` was not touched.
- `bfeade04d9` from reflog was not cherry-picked (used `e725d026e2` per instructions).
- All commits on the new branch are `Antigravity <antigravity@bot>` with `Co-Authored-By: Claude Opus 4.7` trailers.

## Open questions for follow-up

1. Where is `reports/peer_review_pr459_asset_class_cleanup_2026_04_28.md`? The dispatch prompt described it as the basis for HOLD-and-split on the 4 retirements. If it exists in another worktree or was lost before commit, the mutation-protocol concern it raised should be filed as a separate PR comment on #461 so the discussion is not lost.
2. Once #461 merges, a follow-up commit should remove `ACTION_REQUIRED.md` from `main` (PR #460's only contribution beyond the analysis MDs already pulled into #461).
