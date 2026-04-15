"""
Score Threshold Validation
==========================
Validates score thresholds and provides safe loading with bounds checking.
"""

import json
from pathlib import Path
from typing import Dict, Any, Tuple
from pydantic import BaseModel, Field, validator


class ScoreThresholdConfig(BaseModel):
    """Validated score threshold configuration."""
    asset_class: str
    min_score: float = Field(gt=0, le=100)
    max_score: float = Field(gt=0, le=100)
    pf_killswitch: float = Field(ge=0, le=2.0)
    description: str = ""

    @validator('max_score')
    def max_score_ge_min(cls, v, values):
        if 'min_score' in values and v < values['min_score']:
            raise ValueError(f'max_score ({v}) must be >= min_score ({values["min_score"]})')
        return v

    class Config:
        schema_extra = {
            "example": {
                "asset_class": "CRYPTO",
                "min_score": 65,
                "max_score": 100,
                "pf_killswitch": 0.3,
                "description": "Crypto picks with PF circuit breaker"
            }
        }


class ThresholdValidator:
    """Validates and loads score thresholds safely."""

    def __init__(self, thresholds_path: Path):
        self.thresholds_path = thresholds_path
        self.validated_config = {}
        self.validation_errors = []

    def validate_file(self) -> Tuple[bool, Dict[str, Any]]:
        """
        Validate thresholds file structure and bounds.
        Returns (is_valid, report_dict)
        """
        report = {
            "timestamp": None,
            "valid": False,
            "errors": [],
            "warnings": [],
            "thresholds": {}
        }

        # Check file exists
        if not self.thresholds_path.exists():
            report["errors"].append(f"Thresholds file not found: {self.thresholds_path}")
            return False, report

        # Load JSON
        try:
            with open(self.thresholds_path) as f:
                data = json.load(f)
        except json.JSONDecodeError as e:
            report["errors"].append(f"Invalid JSON: {e}")
            return False, report
        except OSError as e:
            report["errors"].append(f"File read error: {e}")
            return False, report

        # Validate structure
        if not isinstance(data, dict):
            report["errors"].append("Root must be a dictionary")
            return False, report

        # Validate each threshold entry
        for asset_class, config in data.items():
            try:
                validated = ScoreThresholdConfig(**config)
                self.validated_config[asset_class] = validated
                report["thresholds"][asset_class] = {
                    "min_score": validated.min_score,
                    "max_score": validated.max_score,
                    "pf_killswitch": validated.pf_killswitch,
                    "status": "✓ valid"
                }
            except ValueError as e:
                report["errors"].append(f"{asset_class}: {str(e)}")
                report["thresholds"][asset_class] = {"status": "✗ invalid", "error": str(e)}

        # Check for warnings
        for asset_class, config in self.validated_config.items():
            # Warn if killswitch too low
            if config.pf_killswitch < 0.5:
                report["warnings"].append(
                    f"{asset_class}: PF circuit breaker very low ({config.pf_killswitch}) - "
                    f"asset class will disable frequently"
                )

            # Warn if min threshold very high (too restrictive)
            if config.min_score > 75:
                report["warnings"].append(
                    f"{asset_class}: Min threshold high ({config.min_score}) - "
                    f"may filter out too many picks"
                )

        report["valid"] = len(report["errors"]) == 0
        return report["valid"], report

    def load_validated(self) -> Dict[str, ScoreThresholdConfig]:
        """Load and return validated thresholds, or raise on error."""
        is_valid, report = self.validate_file()

        if not is_valid:
            error_msg = "Score threshold validation FAILED:\n"
            for error in report["errors"]:
                error_msg += f"  - {error}\n"
            raise ValueError(error_msg)

        return self.validated_config

    def get_threshold(self, asset_class: str, direction: str = "min") -> float:
        """
        Safely get a threshold value with fallback defaults.
        direction: 'min' or 'max'
        """
        if asset_class not in self.validated_config:
            # Log warning and return safe default
            print(f"Warning: No threshold for {asset_class}, using safe default (min_score=50)")
            return 50.0 if direction == "min" else 100.0

        config = self.validated_config[asset_class]
        if direction == "min":
            return config.min_score
        elif direction == "max":
            return config.max_score
        else:
            raise ValueError(f"Invalid direction: {direction}")


def validate_and_apply_thresholds(thresholds_path: Path) -> Tuple[bool, str]:
    """
    Full validation pipeline for score thresholds.
    Suitable for GitHub Actions pre-commit checks.
    Returns (success, message)
    """
    validator = ThresholdValidator(thresholds_path)
    is_valid, report = validator.validate_file()

    message = f"Score Threshold Validation Report\n"
    message += f"{'=' * 50}\n"

    if report["errors"]:
        message += f"\n❌ ERRORS ({len(report['errors'])}):\n"
        for error in report["errors"]:
            message += f"  - {error}\n"

    if report["warnings"]:
        message += f"\n⚠️  WARNINGS ({len(report['warnings'])}):\n"
        for warning in report["warnings"]:
            message += f"  - {warning}\n"

    if is_valid:
        message += f"\n✅ Valid thresholds: {len(report['thresholds'])} asset classes\n"
    else:
        message += f"\n❌ Validation FAILED\n"

    return is_valid, message
