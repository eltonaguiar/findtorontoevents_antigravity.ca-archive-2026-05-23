# Smoke test for drift_aware_scoring

if __name__ == "__main__":  # pragma: no cover
    import random
    random.seed(42)
    historical = [random.gauss(0.001, 0.02) for _ in range(500)]
    # Three test windows: identical, mild shift, big shift
    cases = [
        ("identical", [random.gauss(0.001, 0.02) for _ in range(100)]),
        ("mild_shift", [random.gauss(-0.003, 0.025) for _ in range(100)]),
        ("big_shift", [random.gauss(-0.02, 0.04) for _ in range(100)]),
    ]
    for name, recent in cases:
        sev = detect_simple_drift(recent, historical)
        pick_in = {
            "symbol": "BTCUSDT",
            "strategy": "demo",
            "direction": "LONG",
            "confidence": 0.85,
        }
        pick_out = apply_drift_conservatism(pick_in, sev)
        alert = format_drift_alert(
            sev, drifted_features=["pnl_pct"], asset_class="CRYPTO"
        )
        print(f"--- {name} ---")
        print(f"  severity:      {sev}")
        print(f"  pick.conf:     {pick_in['confidence']} -> {pick_out['confidence']:.3f}")
        print(f"  pos_size_mult: {pick_out['position_size_multiplier']}")
        print(f"  alert.tag:     {alert['tag']}  action={alert['action']}")
