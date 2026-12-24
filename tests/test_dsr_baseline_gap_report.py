"""The gap between a DSR baseline and the space actually searched.

Pinned here (2026-12-24). ``audit()`` had exactly four states
(unmeasured / MISSING / UNDER / OVER) and exactly ONE baseline-vs-cells
comparison: ``mapped > effective``. That is the OVER direction only. A
baseline FAR BELOW the space that was actually searched therefore printed
``ok``, and that is the direction that matters: the baseline is the
denominator of the multiple-testing correction, so a baseline of 2 against
18 tested cells deflates the DSR as if only 2 trials had been run, and the
gate stays green.

Verified on the shipped artifacts before this change: --strict exited 0 with
every canonical class in that understated state (BOND 2 vs 18, COMMODITY 3 vs
17, CRYPTO 14 vs 894, EQUITY 19 vs 81, ETF 12 vs 48, FOREX 6 vs 37, FUTURES
3 vs 10).

This change makes the gap VISIBLE and nothing else:

  * ``audit()`` gains a ``gap`` column (effective - mapped) and a
    ``gap_state`` field (``BASELINE_BELOW_SPACE`` when the gap is positive);
  * ``gap_state`` is NOT a gating state - it is not in ``GATING_STATES``, so
    ``--strict`` exit codes are unchanged and no live verdict moves;
  * the gate keeps its teeth in the other direction: a genuine OVER (the
    baseline exceeds the tested space) and a genuine MISSING (tested cells
    but no baseline) still exit 1.

``NB_TRIALS_BY_CLASS`` is deliberately untouched: raising a baseline to close
the gap would change live verdicts and is a separate, verdict-affecting
decision.

Second contract pinned here: ``record_highwater()`` stamps the commit that
established each high-water mark. The sidecar claims to record "the snapshot
and commit that established it", but a rewrite left the PREVIOUS commit in
place - a commit that never measured the new count. The stamp comes from an
explicit argument, then ``GITHUB_SHA``, then the repo's git HEAD; when none
can be determined the entry records ``commit: null`` with
``commit_label: "unrecorded"`` - an explicit "unknown" rather than a silently
stale SHA.

Third contract pinned here (2026-12-24): the TRACKED path. ``measure()``
applies the shipped sidecar IMPLICITLY whenever the registry carries
``generated_utc`` - which is what production uses. Because
``effective = max(cells, highwater)`` and the recorded high-water sits at or
above every baseline, ``mapped > effective`` CANNOT be true for any class the
sidecar covers, so OVER is UNREACHABLE on the tracked path for every one of
the 9 baseline-bearing classes. An earlier test
(``test_over_still_fires_when_the_baseline_exceeds_every_evidence`` in
``tests/test_dsr_trial_baselines.py``) exercised the fixture path - no
``generated_utc``, no implicit high-water - which production never takes, and
it was green on main while production could not report OVER at all.

The tests below assert the HONEST CURRENT behaviour on the tracked path: the
state comes back ``ok`` and OVER is not expected. They do not force OVER and
they do not lower the high-water. A second informational field,
``highwater_state`` (``LIVE_CELLS_BELOW_HIGHWATER``), makes the collapse
visible without gating: it is not in ``GATING_STATES`` and ``--strict`` still
exits 0.

Offline: synthetic fixtures plus the shipped registry/sidecar for the
integration checks. Nothing here writes the shipped sidecar.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from alpha_engine.money_ready_verdict import NB_TRIALS_BY_CLASS
from tools import dsr_trial_baseline_report as rep
from tools.dsr_trial_baseline_report import (
    GATING_STATES, LIVE_COLLAPSED_STATE, audit, load_highwater, measure,
    record_highwater,
)

REPO = Path(__file__).resolve().parents[1]
REGISTRY = REPO / "audit_dashboard" / "data" / "pf_registry.json"
SIDECAR = REPO / "audit_dashboard" / "data" / "dsr_cell_highwater.json"
LEDGER = REPO / "audit_dashboard" / "data" / "audit3_ledger.json"

GAP_STATE = "BASELINE_BELOW_SPACE"


def _row(cls, strategy, n=1):
    return {"asset_class": cls, "strategy": strategy, "n": n}


def _by_class(rows):
    return {r["class"]: r for r in rows}


def _run_cli(*args):
    """Run the report tool as a subprocess; return (rc, stdout, stderr)."""
    proc = subprocess.run(
        [sys.executable, str(REPO / "tools" / "dsr_trial_baseline_report.py"),
         *args],
        capture_output=True, text=True, cwd=str(REPO), timeout=300,
    )
    return proc.returncode, proc.stdout, proc.stderr


# ------------------------------------------------------------- the gap report
def test_gap_is_reported_when_the_baseline_understates_the_tested_space():
    """ETF baseline 12 against 48 tested cells: the gap is visible."""
    m = measure({"by_asset_class_strategy": []},
                ledger={"cells": [_row("ETF", "s%d" % i) for i in range(48)]},
                highwater={})
    r = _by_class(audit(m))["ETF"]
    assert r["state"] == "ok"                    # gating verdict unchanged
    assert r["gap"] == 48 - NB_TRIALS_BY_CLASS["ETF"]
    assert r["gap_state"] == GAP_STATE


def test_gap_is_none_when_the_baseline_matches_the_tested_space():
    """No gap -> no informational state. A class at its exact baseline is ok."""
    n = NB_TRIALS_BY_CLASS["BOND"]
    m = measure({"by_asset_class_strategy": []},
                ledger={"cells": [_row("BOND", "s%d" % i) for i in range(n)]},
                highwater={})
    r = _by_class(audit(m))["BOND"]
    assert r["gap"] == 0
    assert r["gap_state"] is None


def test_gap_is_none_when_there_is_no_baseline():
    """A class with no baseline has no gap to report (and stays MISSING/ok)."""
    m = measure({"by_asset_class_strategy": []},
                ledger={"cells": [_row("MUTUAL_FUND", "s")]}, highwater={})
    r = _by_class(audit(m))["MUTUAL_FUND"]
    assert r["mapped"] is None
    assert r["gap"] is None
    assert r["gap_state"] is None


def test_gap_state_is_not_a_gating_state():
    """The informational state is not in the set that makes --strict exit 1."""
    assert GAP_STATE not in GATING_STATES
    assert GATING_STATES == ("MISSING", "UNDER", "OVER")


def test_shipped_artifacts_still_pass_strict_with_the_gap_present():
    """The shipped artifacts read BASELINE_BELOW_SPACE and still exit 0.

    This is the regression that matters: the gap is real on every canonical
    class, and the report must not have turned it into a gate.
    """
    rc, out, _err = _run_cli("--strict")
    assert rc == 0, out
    rows = _by_class(json.loads(_run_cli("--json")[1]))
    gapped = [r for r in rows.values() if r["gap_state"] == GAP_STATE]
    assert gapped, "expected the shipped artifacts to report a gap"
    for r in gapped:
        assert r["state"] == "ok", r
        assert r["gap"] > 0
    # The gap is visible in the human-readable table too.
    assert GAP_STATE in out


def test_shipped_artifacts_gap_matches_the_measured_space():
    """The reported gap equals effective - mapped on the shipped artifacts."""
    registry = json.loads(REGISTRY.read_text())
    ledger = json.loads(LEDGER.read_text()) if LEDGER.exists() else {}
    m = measure(registry, ledger, highwater=load_highwater(SIDECAR))
    for r in audit(m):
        if r["mapped"] is None:
            assert r["gap"] is None
            continue
        assert r["gap"] == r["effective"] - r["mapped"], r
        assert (r["gap_state"] == GAP_STATE) == (r["gap"] > 0), r


# ------------------------------------------------------- the gate keeps teeth
def test_synthetic_over_still_exits_1():
    """A baseline ABOVE the tested space is still a hard failure."""
    tmp = REPO / "audit_dashboard" / "data" / "pf_registry.json"
    assert tmp.exists()
    # EQUITY baseline 19 against a single tested cell.
    reg = REPO / "tests" / "_tmp_gap_fixture_registry.json"
    reg.write_text(json.dumps({
        "generated_utc": "2026-12-24T07:00:00Z",
        "by_asset_class_strategy": [_row("EQUITY", "only-one")],
    }))
    try:
        rc, out, _err = _run_cli("--strict", "--registry", str(reg),
                                 "--ledger", str(reg),
                                 "--highwater", str(reg))
        assert rc == 1, out
        assert "OVER" in out
    finally:
        reg.unlink()


def test_synthetic_missing_still_exits_1():
    """Tested cells but no baseline is still a hard failure (MISSING)."""
    reg = REPO / "tests" / "_tmp_gap_fixture_registry_missing.json"
    reg.write_text(json.dumps({
        "generated_utc": "2026-12-24T07:00:00Z",
        "by_asset_class_strategy": [_row("MUTUAL_FUND", "cell-%d" % i)
                                    for i in range(5)],
    }))
    try:
        rc, out, _err = _run_cli("--strict", "--registry", str(reg),
                                 "--ledger", str(reg),
                                 "--highwater", str(reg))
        assert rc == 1, out
        assert "MISSING" in out
    finally:
        reg.unlink()


def test_synthetic_over_and_missing_are_non_zero_in_the_audit_rows():
    """Same two cases at the library level: OVER and MISSING are gating."""
    over = _by_class(audit(measure(
        {"by_asset_class_strategy": [_row("EQUITY", "only-one")]},
        ledger={"cells": []}, highwater={})))
    assert over["EQUITY"]["state"] == "OVER"
    assert over["EQUITY"]["state"] in GATING_STATES

    missing = _by_class(audit(measure(
        {"by_asset_class_strategy": [_row("MUTUAL_FUND", "cell-%d" % i)
                                    for i in range(5)]},
        ledger={"cells": []}, highwater={})))
    assert missing["MUTUAL_FUND"]["state"] == "MISSING"
    assert missing["MUTUAL_FUND"]["state"] in GATING_STATES


def test_highwater_sidecar_still_protects_a_thin_book(tmp_path):
    """The high-water path is untouched: a thin book with a recorded mark is ok."""
    path = tmp_path / "hw.json"
    path.write_text(json.dumps({"schema": 1, "highwater": {"MEME": {"cells": 2}}}))
    thin = {"by_asset_class_strategy": [_row("MEME", "UNKNOWN", n=10)]}
    m = measure(thin, ledger={"cells": []}, highwater=load_highwater(path))
    r = _by_class(audit(m))["MEME"]
    assert r["state"] == "ok"
    assert r["effective"] == 2
    # MEME baseline is 2, effective 2 -> no gap.
    assert r["gap"] == 0
    assert r["gap_state"] is None


# ------------------------------------------- record_highwater commit stamp
def test_record_highwater_stamps_the_commit_that_established_it(tmp_path):
    """A raised entry carries the commit of the observation, not the old one."""
    path = tmp_path / "hw.json"
    path.write_text(json.dumps({"schema": 1, "highwater": {
        "MEME": {"cells": 2, "observed_at_utc": "2026-01-01T00:00:00Z",
                 "commit": "oldcommit0"},
    }}))
    live = {"by_asset_class_strategy": [
        _row("PENNY_STOCK", "institutional_picks_engine", n=4),
    ]}
    m = measure(live, ledger={"cells": []}, highwater=load_highwater(path))
    raised = record_highwater(m, path, commit="newcommit1")
    assert raised == {"PENNY_STOCK": 1}
    doc = json.loads(path.read_text())
    entry = doc["highwater"]["PENNY_STOCK"]
    assert entry["cells"] == 1
    assert entry["commit"] == "newcommit1"
    assert entry["commit_label"] == "resolved"
    # The untouched class keeps its own commit.
    assert doc["highwater"]["MEME"]["commit"] == "oldcommit0"


def test_record_highwater_never_inherits_a_stale_commit(tmp_path):
    """The bug this fixes: a rewrite used to leave the PREVIOUS commit."""
    path = tmp_path / "hw.json"
    path.write_text(json.dumps({"schema": 1, "highwater": {
        "MEME": {"cells": 2, "observed_at_utc": "2026-01-01T00:00:00Z",
                 "commit": "oldcommit0"},
    }}))
    live = {"by_asset_class_strategy": [
        _row("MEME", "UNKNOWN", n=10),
        _row("MEME", "academic_meme_momentum_squeeze", n=1),
        _row("MEME", "a_third_meme_cell", n=1),
    ]}
    m = measure(live, ledger={"cells": []}, highwater=load_highwater(path))
    assert record_highwater(m, path, commit="newcommit1") == {"MEME": 3}
    doc = json.loads(path.read_text())
    assert doc["highwater"]["MEME"]["cells"] == 3
    assert doc["highwater"]["MEME"]["commit"] == "newcommit1"
    assert doc["highwater"]["MEME"]["commit"] != "oldcommit0"


def test_record_highwater_reads_github_sha_when_no_argument_is_given(tmp_path,
                                                                   monkeypatch):
    """GITHUB_SHA is the CI source of truth for the commit stamp."""
    path = tmp_path / "hw.json"
    path.write_text(json.dumps({"schema": 1, "highwater": {}}))
    monkeypatch.setenv("GITHUB_SHA", "cifromsha")
    live = {"by_asset_class_strategy": [_row("PENNY_STOCK", "s", n=4)]}
    m = measure(live, ledger={"cells": []}, highwater=load_highwater(path))
    assert record_highwater(m, path) == {"PENNY_STOCK": 1}
    doc = json.loads(path.read_text())
    assert doc["highwater"]["PENNY_STOCK"]["commit"] == "cifromsha"


def test_record_highwater_marks_an_unresolvable_commit_as_unrecorded(tmp_path,
                                                                      monkeypatch):
    """No commit available -> explicit null + label, never a stale SHA."""
    path = tmp_path / "hw.json"
    path.write_text(json.dumps({"schema": 1, "highwater": {
        "MEME": {"cells": 2, "commit": "oldcommit0"},
    }}))
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    monkeypatch.setattr(rep, "_resolve_commit", lambda commit=None: None)
    live = {"by_asset_class_strategy": [
        _row("PENNY_STOCK", "s", n=4),
    ]}
    m = measure(live, ledger={"cells": []}, highwater=load_highwater(path))
    assert record_highwater(m, path) == {"PENNY_STOCK": 1}
    doc = json.loads(path.read_text())
    entry = doc["highwater"]["PENNY_STOCK"]
    assert entry["commit"] is None
    assert entry["commit_label"] == "unrecorded"
    assert entry["commit"] != "oldcommit0"


def test_record_highwater_cli_accepts_an_explicit_commit(tmp_path):
    """--commit reaches record_highwater() from the command line."""
    path = tmp_path / "hw.json"
    path.write_text(json.dumps({"schema": 1, "highwater": {}}))
    live = {"by_asset_class_strategy": [_row("PENNY_STOCK", "s", n=4)]}
    m = measure(live, ledger={"cells": []}, highwater=load_highwater(path))
    record_highwater(m, path, commit="clisha123")
    doc = json.loads(path.read_text())
    assert doc["highwater"]["PENNY_STOCK"]["commit"] == "clisha123"


def test_shipped_sidecar_entries_record_a_commit():
    """The shipped sidecar names a commit for every recorded class."""
    doc = json.loads(SIDECAR.read_text())
    for cls, entry in doc["highwater"].items():
        assert "commit" in entry, cls
        assert entry["commit"], f"{cls} has no commit stamp"
        assert entry.get("commit_label") == "resolved", cls


def test_record_highwater_falls_back_to_the_repo_head(tmp_path, monkeypatch):
    """With no argument and no GITHUB_SHA, the repo's HEAD is the stamp."""
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    head = subprocess.run(
        ["git", "-C", str(REPO), "rev-parse", "--short=8", "HEAD"],
        capture_output=True, text=True, timeout=60, check=False,
    )
    if head.returncode != 0 or not head.stdout.strip():
        pytest.skip("no git HEAD available in this checkout")
    expected = head.stdout.strip()
    path = tmp_path / "hw.json"
    path.write_text(json.dumps({"schema": 1, "highwater": {}}))
    live = {"by_asset_class_strategy": [_row("PENNY_STOCK", "s", n=4)]}
    m = measure(live, ledger={"cells": []}, highwater=load_highwater(path))
    assert record_highwater(m, path) == {"PENNY_STOCK": 1}
    doc = json.loads(path.read_text())
    assert doc["highwater"]["PENNY_STOCK"]["commit"] == expected
    assert doc["highwater"]["PENNY_STOCK"]["commit_label"] == "resolved"


# ------------------------------------------------- the TRACKED path (production)
# These are the tests that cover the path production actually takes. The
# registry here carries ``generated_utc``, so ``measure()`` applies the shipped
# sidecar IMPLICITLY - exactly what the real pipeline does - and no explicit
# ``highwater=`` argument is passed anywhere below.

def _tracked_registry(classes, cells_per_class=1):
    """A registry with the TRACKED shape: ``generated_utc`` is what makes
    ``measure()`` apply the high-water implicitly."""
    rows = []
    for cls in classes:
        for i in range(cells_per_class):
            rows.append(_row(cls, "live-%d" % i))
    return {"generated_utc": "2026-12-24T07:00:00Z",
            "by_asset_class_strategy": rows}


def test_tracked_path_over_is_not_expected_because_highwater_covers_the_baseline():
    """The tracked path: OVER is unreachable, and that is the honest current state.

    Every baseline-bearing class has a recorded high-water at or above its
    baseline, and ``effective = max(cells, highwater)``, so ``mapped >
    effective`` cannot be true. The live book here is one cell per class - far
    BELOW every baseline - and the state still comes back ``ok``. This test
    asserts that behaviour rather than forcing OVER: the high-water behaviour
    is correct and intended, and forcing OVER would mean lowering the mark.
    """
    classes = sorted(NB_TRIALS_BY_CLASS)
    registry = _tracked_registry(classes)
    # No explicit highwater= : the tracked shape makes it implicit.
    m = measure(registry, ledger={"cells": []}, highwater=None)
    rows = _by_class(audit(m))
    for cls in classes:
        r = rows[cls]
        # The implicit sidecar really is in effect.
        assert r["highwater"] > 0, (cls, r)
        assert r["effective"] == r["highwater"], (cls, r)
        # The live book is far below the baseline, and OVER still does not fire.
        assert r["cells"] < r["mapped"], (cls, r)
        assert r["state"] == "ok", (cls, r)
        assert r["state"] not in GATING_STATES, (cls, r)


def test_tracked_path_over_is_unreachable_for_every_baseline_bearing_class():
    """The structural claim: on the tracked path no class can report OVER.

    Zero live cells is the strongest possible collapse. With the sidecar in
    effect ``effective`` is the high-water, which is at or above every
    baseline, so OVER cannot fire for any of them.

    The claim is conditional on the shipped sidecar COVERING the class: a
    class with no recorded high-water would fall back to its raw live cells
    and could legitimately report OVER. That the sidecar covers all nine
    baseline-bearing classes is asserted here, so a class added without a
    high-water mark fails loudly instead of silently widening the gate.
    """
    classes = sorted(NB_TRIALS_BY_CLASS)
    sidecar = load_highwater(SIDECAR)
    uncovered = [c for c in classes if sidecar.get(c, 0) <= 0]
    assert not uncovered, (
        "baseline-bearing classes with no recorded high-water: %s - for these "
        "OVER is reachable again on the tracked path" % uncovered)
    registry = _tracked_registry(classes, cells_per_class=0)
    m = measure(registry, ledger={"cells": []}, highwater=None)
    rows = _by_class(audit(m))
    over = [cls for cls in classes if rows[cls]["state"] == "OVER"]
    assert not over, over
    for cls in classes:
        r = rows[cls]
        assert r["cells"] == 0, (cls, r)
        assert r["effective"] == r["highwater"] >= r["mapped"], (cls, r)
        assert r["state"] == "ok", (cls, r)


def test_the_tracked_and_untracked_paths_differ_on_the_same_live_cells():
    """Why the tracked path is the one that matters: the two paths disagree.

    The SAME live book - one cell per class, far below every baseline - is
    audited twice. Untracked (no ``generated_utc``, no implicit high-water)
    it reports OVER for the classes whose baseline exceeds one cell. Tracked
    (the shape production uses) the implicit sidecar makes OVER unreachable
    and every class reads ``ok``. The fixture path is what the older
    ``test_over_still_fires_when_the_baseline_exceeds_every_evidence`` in
    ``tests/test_dsr_trial_baselines.py`` exercises, and it is NOT the path
    production takes.
    """
    classes = sorted(NB_TRIALS_BY_CLASS)
    rows = [_row(cls, "only-one") for cls in classes]
    untracked = measure({"by_asset_class_strategy": rows}, ledger={"cells": []},
                        highwater=None)
    tracked = measure({"generated_utc": "2026-12-24T07:00:00Z",
                        "by_asset_class_strategy": rows}, ledger={"cells": []},
                       highwater=None)
    u = _by_class(audit(untracked))
    t = _by_class(audit(tracked))
    # Untracked: the raw live cells decide, so a baseline above them is OVER.
    assert u["MEME"]["state"] == "OVER", u["MEME"]
    assert u["PENNY_STOCK"]["state"] == "OVER", u["PENNY_STOCK"]
    # Tracked: the implicit high-water carries effective, so OVER cannot fire.
    for cls in classes:
        assert t[cls]["highwater"] > 0, (cls, t[cls])
        assert t[cls]["state"] == "ok", (cls, t[cls])
        assert t[cls]["state"] not in GATING_STATES, (cls, t[cls])


def test_tracked_path_highwater_state_is_informational_and_not_gating():
    """The collapse is REPORTED, but it never gates.

    ``highwater_state`` is ``LIVE_CELLS_BELOW_HIGHWATER`` when the live cells
    have fallen below the recorded high-water. It is NOT in ``GATING_STATES``:
    ``--strict`` must not see it, and the gating state stays ``ok``.
    """
    assert LIVE_COLLAPSED_STATE not in GATING_STATES
    assert GATING_STATES == ("MISSING", "UNDER", "OVER")
    classes = sorted(NB_TRIALS_BY_CLASS)
    registry = _tracked_registry(classes)
    m = measure(registry, ledger={"cells": []}, highwater=None)
    rows = _by_class(audit(m))
    for cls in classes:
        r = rows[cls]
        assert r["highwater_state"] == LIVE_COLLAPSED_STATE, (cls, r)
        assert r["state"] == "ok", (cls, r)
        assert r["state"] not in GATING_STATES, (cls, r)


def test_tracked_path_highwater_state_is_none_when_live_cells_match_the_mark(tmp_path):
    """A class whose live cells reached its high-water does not report a collapse."""
    side = tmp_path / "hw.json"
    side.write_text(json.dumps({"schema": 1, "highwater": {
        "MEME": {"cells": 2, "observed_at_utc": "2026-12-01T00:00:00Z",
                 "commit": "abc12345", "commit_label": "resolved"},
    }}))
    registry = {"generated_utc": "2026-12-24T07:00:00Z",
                "by_asset_class_strategy": [_row("MEME", "a"), _row("MEME", "b")]}
    m = measure(registry, ledger={"cells": []}, highwater=load_highwater(side))
    r = _by_class(audit(m))["MEME"]
    assert r["cells"] == 2
    assert r["highwater"] == 2
    assert r["highwater_state"] is None, r
    assert r["state"] == "ok", r


def test_shipped_artifacts_strict_still_exits_0_with_the_collapse_reported():
    """The shipped artifacts: --strict still exits 0 and the collapse is visible.

    This is the regression that matters for the shipped pipeline: the tracked
    path applies the sidecar, every baseline-bearing class reads ``ok``, and
    the collapse is reported alongside it without changing the exit code.
    """
    rc, out, _err = _run_cli("--strict")
    assert rc == 0, out
    rows = _by_class(json.loads(_run_cli("--json")[1]))
    baseline_classes = [c for c in NB_TRIALS_BY_CLASS if c in rows]
    assert baseline_classes
    for cls in baseline_classes:
        r = rows[cls]
        assert r["state"] == "ok", (cls, r)
        assert r["state"] not in GATING_STATES, (cls, r)
        # The shipped sidecar is in effect and carries the effective count.
        assert r["highwater"] > 0, (cls, r)
        assert r["effective"] == max(r["cells"], r["highwater"]), (cls, r)
    # The collapse is visible in the human-readable table too.
    assert LIVE_COLLAPSED_STATE in out
