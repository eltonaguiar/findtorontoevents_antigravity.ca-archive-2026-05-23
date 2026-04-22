"""Tests for alpha_engine.ml_drift_repair_workflow."""

import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from alpha_engine.ml_drift_repair_workflow import (  # noqa: E402
    CryptoDriftJobConfig,
    execute_repair_plan,
    prediction_distribution_drift,
    repair_recommendation,
    run_crypto_price_drift_job,
    write_drift_artifact,
)


def test_prediction_drift_same_gaussian_low_drift():
    rng = np.random.default_rng(42)
    ref = rng.normal(0, 1.0, size=600)
    cur = rng.normal(0, 1.0, size=400)
    rep = prediction_distribution_drift(ref, cur)
    assert rep["reference_n"] == 600
    assert rep["current_n"] == 400
    assert rep["psi"] is not None
    # Same DGP: PSI should usually stay in the "stable" band; allow sampling slack.
    assert rep["psi"] < 0.25
    if rep.get("ks_pvalue") is not None:
        assert rep["ks_pvalue"] > 0.01


def test_prediction_drift_shifted_mean_raises_psi_and_low_ks_p():
    rng = np.random.default_rng(1)
    ref = rng.normal(0, 1.0, size=400)
    cur = rng.normal(0.8, 1.0, size=200)
    rep = prediction_distribution_drift(ref, cur)
    assert rep["psi"] is not None
    assert rep["psi"] > 0.10
    if rep.get("ks_pvalue") is not None:
        assert rep["ks_pvalue"] < 0.01


def test_repair_recommendation_insufficient():
    rep = {"note": "insufficient_samples", "psi": None}
    plan = repair_recommendation(rep)
    assert plan["tier"] == "none"


def test_execute_repair_plan_dry_run_no_command():
    plan = {"tier": "retrain", "reasons": ["psi>=0.25"]}
    out = execute_repair_plan(plan, dry_run=True, command=None, env_var="___MISSING_ENV___")
    assert out["executed"] is False
    assert out.get("skipped") == "no_command"


def test_run_crypto_price_drift_job_json(tmp_path):
    ref_path = tmp_path / "ref.json"
    cur_path = tmp_path / "cur.json"
    out_path = tmp_path / "out.json"
    ref_path.write_text(
        json.dumps([{"y_pred": 0.01 * i} for i in range(50)]), encoding="utf-8"
    )
    cur_path.write_text(
        json.dumps([{"y_pred": 0.5 + 0.01 * i} for i in range(30)]), encoding="utf-8"
    )
    res = run_crypto_price_drift_job(
        CryptoDriftJobConfig(
            reference_path=ref_path,
            current_path=cur_path,
            value_key="y_pred",
            out_path=out_path,
        )
    )
    assert "drift" in res and "plan" in res
    assert out_path.is_file()


def test_write_drift_artifact(tmp_path):
    p = tmp_path / "d.json"
    write_drift_artifact({"psi": 0.2}, {"tier": "monitor"}, p)
    data = json.loads(p.read_text(encoding="utf-8"))
    assert data["drift"]["psi"] == 0.2
    assert data["plan"]["tier"] == "monitor"
