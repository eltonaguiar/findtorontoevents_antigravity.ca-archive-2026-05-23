"""Regression tests for the UEPS workflow git-staging behaviour.

PR #547 fixed the original bug (workflow only staged ueps_picks.json but
not active_picks.json, so sync_to_active_picks() output was discarded).

B28 (2026-05-01) supersedes that fix: ueps_picks.json is now registered
directly in JSON_PICK_SOURCES (audit_trail/dashboard_generator.py), so
the dashboard reads UEPS picks from that file without going through the
shared active_picks.json ledger. The workflow NO LONGER stages
active_picks.json — that was the root cause of the race condition where
competing crons (alpha-engine-live, copy-trader-intelligence) would
wholesale-overwrite active_picks.json every ~4h and wipe the UEPS rows.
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


def test_workflow_commits_ueps_picks_json() -> None:
    """The commit step must stage ueps_picks.json — that's the file
    registered in JSON_PICK_SOURCES and read by the dashboard directly."""
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "audit_dashboard/data/ueps_picks.json" in text, (
        "ueps_picks.json must remain in the git add line — it is the "
        "authoritative UEPS feed registered in JSON_PICK_SOURCES."
    )


def test_workflow_does_not_stage_active_picks_json() -> None:
    """B28: active_picks.json must NOT be in the git add line.

    Competing crons (alpha-engine-live, copy-trader-intelligence) wholesale-
    overwrite active_picks.json every ~4h, wiping any UEPS rows inserted by
    sync_to_active_picks(). The fix (B28) is to read ueps_picks.json directly
    via JSON_PICK_SOURCES, making active_picks.json staging unnecessary and
    harmful (false confidence that UEPS picks persist when they don't).
    """
    text = WORKFLOW.read_text(encoding="utf-8")
    # The file path may still appear in comments (describing the old behaviour).
    # We specifically check the `git add` command line.
    git_add_line = ""
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("git add ") and "ueps_picks" in stripped:
            git_add_line = stripped
            break
    assert "alpha_engine/data/active_picks.json" not in git_add_line, (
        "B28: active_picks.json must not be staged by ueps-pick-runner. "
        "Use JSON_PICK_SOURCES registration instead (see dashboard_generator.py)."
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


def test_workflow_commit_message_no_longer_references_active_picks_sync() -> None:
    """B28: The commit message template should not claim active_picks sync.

    After B28, the workflow only persists ueps_picks.json. The old commit
    message 'ueps picks refresh + active_picks sync' is misleading.
    """
    text = WORKFLOW.read_text(encoding="utf-8")
    assert "active_picks sync" not in text, (
        "B28: commit message must not claim 'active_picks sync' since "
        "active_picks.json is no longer staged by this workflow."
    )
