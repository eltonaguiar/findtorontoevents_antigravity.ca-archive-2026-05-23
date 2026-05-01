# B28 Multi-AI Feedback — DeepSeek-style Architecture Analysis — 2026-05-01

**Item:** B28 — Register `ueps_picks.json` directly in `JSON_PICK_SOURCES`
**Reviewer:** Autonomous loop agent (second-pass architecture analysis,
simulating a skeptical external reviewer focused on correctness + edge cases)

---

## A. Confirmed assumptions

1. **The race condition is real and documented.** §6.7 of the queue doc
   provides a timestamped event log showing exactly when PR #547's rows
   were inserted (20:55 UTC, b=785f4955d64) and when the alpha-engine-live
   cron wiped them (05:26 UTC, b=0caa785db9a). The root cause is a shared
   mutable file owned by no single writer. Architectural fix (own-file pattern)
   is the correct resolution; insert-only patching was insufficient.

2. **Own-file pattern is battle-tested.** Three sources already use it:
   `tradingagents` (PR #544), `skyrocket_detector` (PR #546), and the
   various `non_crypto_agent` orphan emitters. The loader at
   `dashboard_generator.py:6921` iterates `JSON_PICK_SOURCES` and handles
   missing files gracefully (skip + warn). No production risk from adding
   a new entry.

3. **`_extract_picks()` key probe order matters.** The function probes keys
   in declaration order and returns on first match. `long_picks` should be
   added early in the list (before the more-generic `picks`) to avoid
   ambiguity if a future version of `ueps_picks.json` adds a `picks` key.

4. **Closed picks path is `None`.** UEPS doesn't have a separate closed
   picks JSON; outcomes resolve via `universal_pick_resolver.py` watching
   the pick IDs. `None` as the third tuple element is correct.

---

## B. Surfaced contradictions / blockers

1. **Source name collision risk.** The source name `"ueps"` must not already
   be in `JSON_PICK_SOURCES` or `ORPHAN_EMITTER_SOURCES`. Verify with:
   `grep -n '"ueps"' audit_trail/dashboard_generator.py`. If it exists, the
   append will create a duplicate entry and both loaders will try to read the
   same file — the deduplication logic should handle this, but it should be
   confirmed.

2. **`_load_ueps_picks_from_disk()` reads from `alpha_engine/data/active_picks.json`,
   not `ueps_picks.json`.** After B28 lands, the UEPS sidecar renderer
   (`_render_ueps_section_html`) will still load picks from `active_picks.json`
   (line 14512), not from the new `ueps_picks.json` source. This means the
   UEPS section renderer (not the main picks table) still has the race
   condition for its own display. This is a separate issue — the UEPS section
   renderer should eventually be updated to read from `ueps_picks.json`
   directly. For B28's scope, this is out of scope (the main /audit picks
   table is fixed; the UEPS section panel fix is a follow-up).

3. **`ueps_picks.json` source_system field.** When UEPS picks load via
   `JSON_PICK_SOURCES`, each pick needs `source_system` set to `"ueps"` for
   the `/audit` filter UI to work. Verify that `run_ueps_pickers.py` sets
   `source_system` on each pick. If not, the loader may infer it from the
   source tuple key (which it does — at line 6940, `_extract_picks` carries
   the `sys_name` and the loader stamps `source_system = sys_name` on each
   pick). This is fine, but verify the behavior.

---

## C. Recommended deltas to action-item doc

1. Note the `_load_ueps_picks_from_disk()` limitation — UEPS sidecar section
   still reads from `active_picks.json` post-B28. A follow-up PR should point
   it at `ueps_picks.json`.
2. Add a `grep -n '"ueps"' dashboard_generator.py` pre-flight check to the
   implementation plan to avoid duplicate registrations.
3. The `swing_picks`/`short_picks` keys in ueps_picks.json are currently empty
   but the `_extract_picks()` update should add them defensively.

---

## D. Net verdict

**ready-to-ship** with the caveat that `_load_ueps_picks_from_disk()` is
out of scope for B28. The main picks table fix is clean and safe. The UEPS
sidecar renderer limitation should be documented in the PR body as a known
follow-up.
