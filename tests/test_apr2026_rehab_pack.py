from alpha_engine.backtest_apr2026_rehab_pack import bootstrap_monte_carlo, split_ranges


def test_split_ranges_cover_full_series_without_overlap() -> None:
    ranges = split_ranges(list(range(100)))  # type: ignore[arg-type]

    assert ranges["is"] == (0, 70)
    assert ranges["oos"] == (70, 85)
    assert ranges["holdout"] == (85, 100)


def test_bootstrap_monte_carlo_handles_empty_input() -> None:
    mc = bootstrap_monte_carlo([], sims=100)

    assert mc["pct_profitable"] == 0.0
    assert mc["ruin_prob_20dd"] == 0.0
    assert mc["mean_return_p50"] == 0.0


def test_bootstrap_monte_carlo_positive_sample_is_mostly_profitable() -> None:
    mc = bootstrap_monte_carlo([1.0, 0.5, 1.2, -0.1], sims=500)

    assert mc["pct_profitable"] > 70.0
