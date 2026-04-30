"""Regression test for the UEPS → active_picks.json sync (PR #547).

Background: ``tools/run_ueps_pickers.py`` calls ``sync_to_active_picks()``
by default and writes both ``ueps_picks.json`` AND
``alpha_engine/data/active_picks.json``. But the workflow only committed
the former — the second mutation was silently discarded with the
ephemeral runner FS at job end.

Empirical baseline (2026-04-30): 30 fresh long_picks in
``audit_dashboard/data/ueps_picks.json`` vs **0** ueps_-prefixed rows in
``alpha_engine/data/active_picks.json``. UEPS picks never reached
/audit's main active table even though the script claimed insert-only
sync.

This test pins both files in the workflow's ``git add`` line so a future
YAML refactor cannot silently drop the second path again.
"""
from __future__ import annotations

from pathlib import Path

import yaml


WORKFLOW = (
    Path(__file__).resolve().parent.parent
    / ".github"
    / "workflows"
    / "ueps-pick-runner.yml"
)


def test_workflow_exists() -> None:
    assert WORKFLOW.exists()


def test_workflow_yaml_is_valid() -> None:
    with WORKFLOW.open("r", encoding="utf-8") as f:
        loaded = yaml.safe_load(f)
    assert loaded is not None
    assert "jobs" in loaded


def test_workflow_commits_both_ueps_and_active_picks() -> None:
    """The commit step must stage BOTH files; staging only the dashboard
    JSON was the production bug (sync_to_active_picks output discarded)."""
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "audit_dashboard/data/ueps_picks.json" in text, (
        "ueps_picks.json must remain in the git add line — that's the "
        "client-side dashboard feed."
    )
    assert "alpha_engine/data/active_picks.json" in text, (
        "active_picks.json must be in the git add line so the UEPS "
        "sync_to_active_picks() output is persisted across runs. Staging "
        "only ueps_picks.json was the bug fixed in PR #547."
    )


def test_workflow_uses_safe_push_for_concurrency_safety() -> None:
    """active_picks.json is also written by alpha-engine-live.yml. With
    concurrent commits a naïve `git push` will hit non-fast-forward
    rejections. ``safe_push.sh`` retries with rebase to coexist."""
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "safe_push.sh" in text


def test_workflow_does_not_force_push_or_skip_hooks() -> None:
    """Defensive: a future refactor must not introduce --force or
    --no-verify for ueps-pick-runner. The retry-with-rebase pattern is
    the right answer for concurrent writes."""
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "--force" not in text
    assert "--no-verify" not in text


def test_legacy_does_not_mutate_comment_removed() -> None:
    """Header comment was previously claiming `Does NOT mutate
    alpha_engine/data/active_picks.json`. After PR #547 it does mutate
    that file. Pin the corrected statement so reviewers see truth."""
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "Does NOT mutate" not in text, (
        "Legacy comment was inverted by PR #547; remove it from the file "
        "header so the documentation matches behavior."
    )
