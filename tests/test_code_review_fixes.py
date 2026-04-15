"""
Tests for code review fixes:
- Threshold validation
- Copytrader fallback chain
- Demotion audit trail
"""

import pytest
import json
import tempfile
from pathlib import Path
from alpha_engine.validate_thresholds import ThresholdValidator, ScoreThresholdConfig, validate_and_apply_thresholds
from alpha_engine.demotion_audit_trail import DemotionAuditTrail


class TestScoreThresholdValidation:
    """Test score threshold validation."""

    def test_valid_threshold_config(self):
        """Test that valid threshold config passes."""
        config = ScoreThresholdConfig(
            asset_class="CRYPTO",
            min_score=60,
            max_score=100,
            pf_killswitch=0.3,
            description="Test"
        )
        assert config.asset_class == "CRYPTO"
        assert config.min_score == 60

    def test_max_score_must_exceed_min_score(self):
        """Test that max_score must be >= min_score."""
        with pytest.raises(ValueError):
            ScoreThresholdConfig(
                asset_class="FOREX",
                min_score=70,
                max_score=50,  # Invalid: less than min
                pf_killswitch=0.3
            )

    def test_bounds_checking(self):
        """Test that bounds are enforced."""
        with pytest.raises(ValueError):
            ScoreThresholdConfig(
                asset_class="EQUITY",
                min_score=-10,  # Invalid: negative
                max_score=100,
                pf_killswitch=0.3
            )

        with pytest.raises(ValueError):
            ScoreThresholdConfig(
                asset_class="EQUITY",
                min_score=0,  # Invalid: zero
                max_score=100,
                pf_killswitch=0.3
            )

        with pytest.raises(ValueError):
            ScoreThresholdConfig(
                asset_class="EQUITY",
                min_score=50,
                max_score=150,  # Invalid: exceeds 100
                pf_killswitch=0.3
            )

    def test_validator_with_valid_file(self, tmp_path):
        """Test validator loading valid file."""
        thresholds_file = tmp_path / "thresholds.json"
        thresholds_file.write_text(json.dumps({
            "CRYPTO": {
                "asset_class": "CRYPTO",
                "min_score": 65,
                "max_score": 100,
                "pf_killswitch": 0.3,
                "description": "Crypto picks"
            },
            "FOREX": {
                "asset_class": "FOREX",
                "min_score": 40,
                "max_score": 100,
                "pf_killswitch": 0.5,
                "description": "Forex picks"
            }
        }))

        validator = ThresholdValidator(thresholds_file)
        is_valid, report = validator.validate_file()

        assert is_valid
        assert len(report["thresholds"]) == 2
        assert report["thresholds"]["CRYPTO"]["status"] == "✓ valid"

    def test_validator_with_invalid_json(self, tmp_path):
        """Test validator catches invalid JSON."""
        thresholds_file = tmp_path / "broken.json"
        thresholds_file.write_text("{ not valid json")

        validator = ThresholdValidator(thresholds_file)
        is_valid, report = validator.validate_file()

        assert not is_valid
        assert any("Invalid JSON" in err for err in report["errors"])

    def test_validator_with_out_of_bounds(self, tmp_path):
        """Test validator catches out-of-bounds values."""
        thresholds_file = tmp_path / "oob.json"
        thresholds_file.write_text(json.dumps({
            "CRYPTO": {
                "asset_class": "CRYPTO",
                "min_score": 200,  # Out of bounds
                "max_score": 100,
                "pf_killswitch": 0.3
            }
        }))

        validator = ThresholdValidator(thresholds_file)
        is_valid, report = validator.validate_file()

        assert not is_valid
        assert any("CRYPTO" in err for err in report["errors"])


class TestDemotionAuditTrail:
    """Test demotion audit trail."""

    def test_record_demotion(self, tmp_path):
        """Test recording a demotion."""
        trail = DemotionAuditTrail(tmp_path / "audit.jsonl")

        entry = trail.record_tier_change(
            system_name="super_signals",
            old_tier="PROVEN",
            new_tier="WATCH",
            reason="WR degraded from 68.6% to 50.4%",
            source_data={"wr": 0.504, "pf": 0.77, "n": 119},
            triggered_by="attribution_tracker"
        )

        assert entry["system"] == "super_signals"
        assert entry["old_tier"] == "PROVEN"
        assert entry["new_tier"] == "WATCH"
        assert "data_hash" in entry

    def test_get_system_history(self, tmp_path):
        """Test retrieving system history."""
        trail = DemotionAuditTrail(tmp_path / "audit.jsonl")

        # Record multiple changes
        trail.record_tier_change("system_a", "PROVEN", "RELIABLE", "Test 1", {})
        trail.record_tier_change("system_b", "RELIABLE", "WATCH", "Test 2", {})
        trail.record_tier_change("system_a", "RELIABLE", "WATCH", "Test 3", {})

        history_a = trail.get_system_history("system_a")
        assert len(history_a) == 2
        assert history_a[0]["old_tier"] == "PROVEN"
        assert history_a[1]["old_tier"] == "RELIABLE"

    def test_demotion_stats(self, tmp_path):
        """Test demotion statistics."""
        trail = DemotionAuditTrail(tmp_path / "audit.jsonl")

        trail.record_tier_change("sys1", "PROVEN", "RELIABLE", "Demotion", {})
        trail.record_tier_change("sys2", "WATCH", "PROVEN", "Promotion", {})
        trail.record_tier_change("sys1", "RELIABLE", "WATCH", "Demotion", {})

        stats = trail.get_demotion_stats()
        assert stats["total_changes"] == 3
        assert stats["demotions"] == 2
        assert stats["promotions"] == 1
        assert len(stats["systems_affected"]) == 2

    def test_generate_report(self, tmp_path):
        """Test report generation."""
        trail = DemotionAuditTrail(tmp_path / "audit.jsonl")

        trail.record_tier_change("test_system", "PROVEN", "WATCH", "Test reason", {})

        report = trail.generate_report()
        assert "Strategy Tier Change Audit Trail" in report
        assert "Total Changes: 1" in report
        assert "test_system" in report


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
