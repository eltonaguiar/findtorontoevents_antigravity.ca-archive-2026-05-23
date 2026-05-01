"""Regression test for the UEPS workflow commit step.

History:
  PR #547 — fixed the workflow to stage BOTH ueps_picks.json AND
  active_picks.json so sync_to_active_picks() output wasn't discarded.

  B28 (2026-05-01) — superseded that fix by registering ueps_picks.json
  directly in JSON_PICK_SOURCES.  The active_picks.json race condition
  (competing crons overwriting the file and wiping UEPS rows) is now
  avoided by not writing through that shared file at all.  The workflow
  now stages ONLY audit_dashboard/data/ueps_picks.json.

Tests updated in B28:
  - test_workflow_commits_both_ueps_and_active_picks renamed +
    updated to assert active_picks.json is NOT in the git add line.
  - test_legacy_does_not_mutate_comment_removed updated: the comment
    about "Does NOT mutate" was removed from the file header in B28.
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


def test_workflow_commits_only_ueps_picks_json() -> None:
    """B28: workflow must stage ONLY ueps_picks.json (not active_picks.json).

    PR #547 added active_picks.json to the git add line to persist
    sync_to_active_picks() output.  B28 removes it because competing
    alpha-engine-live / copy-trader-intel crons were overwriting the file
    wholesale and wiping the UEPS rows within ~4h of every sync.

    The fix is to register ueps_picks.json directly in JSON_PICK_SOURCES;
    see tests/test_ueps_dashboard_wireup.py for that contract.
    """
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "audit_dashboard/data/ueps_picks.json" in text, (
        "ueps_picks.json must remain staged — it is the sidecar feed "
        "read directly by dashboard_generator.JSON_PICK_SOURCES."
    )
    assert "alpha_engine/data/active_picks.json" not in text, (
        "active_picks.json must NOT be in the git add line (B28). "
        "Staging it causes a race condition with competing crons that "
        "overwrite the file wholesale.  UEPS picks now reach /audit via "
        "the JSON_PICK_SOURCES 'ueps' entry instead."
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


def test_legacy_does_not_mutate_comment_absent() -> None:
    """B28 removed the active_picks.json reference from both the header
    and the git add step; no stale "mutate" language should remain."""
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "Does NOT mutate" not in text
