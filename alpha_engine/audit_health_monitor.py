"""
Audit Dashboard Health Monitor
==============================
Automated checks for copytrader resilience, threshold validation, and strategy demotions.
Generates alerts to display on findtorontoevents.ca/audit dashboard.
"""

import json
import time
from pathlib import Path
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta


class HealthMonitor:
    """Monitor system health and generate alerts for audit dashboard."""

    def __init__(self, data_dir: Optional[Path] = None):
        self.data_dir = data_dir or Path(__file__).parent / "data"
        self.alerts = []
        self.checks_completed = []

    def check_copytrader_fallback_activation(self, warning_threshold: int = 3) -> Dict[str, Any]:
        """Check if copytrader fallback is being used (should be rare)."""
        fallback_log = self.data_dir / "fallback_usage_log.jsonl"
        check = {
            "name": "Copytrader Fallback Activation",
            "status": "OK",
            "alert": None,
            "details": {}
        }

        if not fallback_log.exists():
            check["details"]["message"] = "No fallback activations recorded (healthy)"
            self.checks_completed.append(check)
            return check

        try:
            activations = []
            with open(fallback_log) as f:
                for line in f:
                    if line.strip():
                        activations.append(json.loads(line))

            # Get activations from last 24 hours
            now = datetime.utcnow()
            recent = []
            for entry in activations:
                ts = datetime.fromisoformat(entry["timestamp"].replace("Z", "+00:00"))
                if now - ts < timedelta(hours=24):
                    recent.append(entry)

            if len(recent) >= warning_threshold:
                check["status"] = "WARNING"
                check["alert"] = {
                    "severity": "warn",
                    "message": f"Copytrader fallback activated {len(recent)} times in 24h (threshold: {warning_threshold})",
                    "action": "Check Redis uptime and data pipeline health"
                }

            check["details"]["recent_24h"] = len(recent)
            check["details"]["total_recorded"] = len(activations)
            check["details"]["last_activation"] = activations[-1]["timestamp"] if activations else None

        except (json.JSONDecodeError, OSError) as e:
            check["status"] = "ERROR"
            check["alert"] = {
                "severity": "error",
                "message": f"Failed to read fallback log: {str(e)}",
                "action": "Check log file permissions"
            }

        self.checks_completed.append(check)
        return check

    def check_threshold_validity(self) -> Dict[str, Any]:
        """Check if score thresholds are valid and fresh."""
        from alpha_engine.validate_thresholds import ThresholdValidator

        thresholds_file = self.data_dir.parent / "score_thresholds.json"
        check = {
            "name": "Score Threshold Validity",
            "status": "OK",
            "alert": None,
            "details": {}
        }

        if not thresholds_file.exists():
            check["status"] = "WARNING"
            check["alert"] = {
                "severity": "warn",
                "message": "Score thresholds file not found",
                "action": "Run optimize-score-thresholds workflow"
            }
            self.checks_completed.append(check)
            return check

        try:
            validator = ThresholdValidator(thresholds_file)
            is_valid, report = validator.validate_file()

            if not is_valid:
                check["status"] = "ERROR"
                error_list = "\n".join(report["errors"][:3])  # Show first 3 errors
                check["alert"] = {
                    "severity": "error",
                    "message": f"Score thresholds validation failed:\n{error_list}",
                    "action": "Review thresholds file and fix validation errors"
                }

            if report["warnings"]:
                if check["status"] == "OK":
                    check["status"] = "WARNING"
                warning_list = "\n".join(report["warnings"][:2])
                check["alert"] = {
                    "severity": "warn",
                    "message": f"Threshold warnings:\n{warning_list}",
                    "action": "Review threshold settings"
                }

            check["details"]["asset_classes"] = len(report["thresholds"])
            check["details"]["errors"] = len(report["errors"])
            check["details"]["warnings"] = len(report["warnings"])
            check["details"]["file_age_seconds"] = int(time.time() - thresholds_file.stat().st_mtime)

        except Exception as e:
            check["status"] = "ERROR"
            check["alert"] = {
                "severity": "error",
                "message": f"Threshold validation error: {str(e)}",
                "action": "Check validator implementation"
            }

        self.checks_completed.append(check)
        return check

    def check_demotion_audit_trail(self, max_days: int = 7) -> Dict[str, Any]:
        """Check demotion audit trail for unexpected changes."""
        audit_trail = self.data_dir.parent / "demotion_audit_trail.jsonl"
        check = {
            "name": "Strategy Demotion Audit Trail",
            "status": "OK",
            "alert": None,
            "details": {}
        }

        if not audit_trail.exists():
            check["details"]["message"] = "Audit trail not initialized (first run)"
            self.checks_completed.append(check)
            return check

        try:
            entries = []
            demotions = []
            now = datetime.utcnow()

            with open(audit_trail) as f:
                for line in f:
                    if line.strip():
                        entry = json.loads(line)
                        ts = datetime.fromisoformat(entry["timestamp"].replace("Z", "+00:00"))

                        # Only count recent entries
                        if now - ts < timedelta(days=max_days):
                            entries.append(entry)
                            # Check if it's a demotion
                            tier_rank = {
                                "PROVEN": 5, "RELIABLE": 4, "WATCH": 3,
                                "UNTRUSTED": 2, "BANNED": 1
                            }
                            old_rank = tier_rank.get(entry.get("old_tier", ""), 0)
                            new_rank = tier_rank.get(entry.get("new_tier", ""), 0)
                            if new_rank < old_rank:
                                demotions.append(entry)

            check["details"]["total_entries"] = len(entries)
            check["details"]["demotions_7d"] = len(demotions)

            # Alert if high demotion rate (>2 strategies demoted per week = drift)
            if len(demotions) > 2:
                check["status"] = "WARNING"
                demoted_systems = [d["system"] for d in demotions[:3]]
                check["alert"] = {
                    "severity": "warn",
                    "message": f"High demotion rate: {len(demotions)} strategies in 7 days ({', '.join(demoted_systems)}...)",
                    "action": "Review strategy performance metrics and validation rules"
                }

        except (json.JSONDecodeError, OSError) as e:
            check["status"] = "ERROR"
            check["alert"] = {
                "severity": "error",
                "message": f"Failed to read demotion audit trail: {str(e)}",
                "action": "Check file permissions and integrity"
            }

        self.checks_completed.append(check)
        return check

    def check_pipeline_health(self) -> Dict[str, Any]:
        """Check if copytrader data pipeline files are fresh."""
        check = {
            "name": "Copytrader Pipeline Health",
            "status": "OK",
            "alert": None,
            "details": {}
        }

        required_files = {
            "copy_trader_intel/data/okx_picks.json": "OKX picks",
            "copy_trader_intel/data/bybit_picks.json": "Bybit picks",
            "copy_trader_intel/data/trader_profiles.json": "Trader profiles"
        }

        repo_root = Path(__file__).parent.parent.parent
        missing = []
        stale = []

        for filepath, name in required_files.items():
            full_path = repo_root / filepath
            if not full_path.exists():
                missing.append(name)
            else:
                # Check if file is fresh (updated in last 24 hours)
                age_seconds = time.time() - full_path.stat().st_mtime
                if age_seconds > 86400:  # 24 hours
                    stale.append((name, int(age_seconds / 3600)))

        if missing:
            check["status"] = "ERROR"
            check["alert"] = {
                "severity": "error",
                "message": f"Missing copytrader data files: {', '.join(missing)}",
                "action": "Check copy_trader_intel workflows"
            }

        if stale:
            if check["status"] == "OK":
                check["status"] = "WARNING"
            stale_msg = ", ".join([f"{name} ({h}h old)" for name, h in stale])
            check["alert"] = {
                "severity": "warn",
                "message": f"Stale copytrader data: {stale_msg}",
                "action": "Trigger data refresh workflows"
            }

        check["details"]["missing"] = len(missing)
        check["details"]["stale_24h"] = len(stale)
        check["details"]["status"] = "healthy" if check["status"] == "OK" else "needs_attention"

        self.checks_completed.append(check)
        return check

    def run_all_checks(self) -> Dict[str, Any]:
        """Run all health checks and return summary."""
        self.checks_completed = []
        self.alerts = []

        # Run all checks
        self.check_copytrader_fallback_activation()
        self.check_threshold_validity()
        self.check_demotion_audit_trail()
        self.check_pipeline_health()

        # Collect alerts
        alerts = []
        for check in self.checks_completed:
            if check["alert"]:
                alerts.append({
                    "check": check["name"],
                    **check["alert"]
                })

        return {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "overall_status": "OK" if not alerts else ("WARNING" if any(a["severity"] == "warn" for a in alerts) else "ERROR"),
            "checks": self.checks_completed,
            "alerts": alerts,
            "alert_count": len(alerts)
        }

    def get_dashboard_summary(self) -> str:
        """Get concise summary for audit dashboard display."""
        report = self.run_all_checks()

        if report["alert_count"] == 0:
            return "✅ System health: All checks passing"

        alerts_text = []
        for alert in report["alerts"]:
            emoji = "🔴" if alert["severity"] == "error" else "🟡"
            alerts_text.append(f"{emoji} {alert['check']}: {alert['message'][:80]}...")

        return "\n".join(alerts_text)


def generate_health_report_for_dashboard() -> Dict[str, Any]:
    """Generate health report ready for embedding in audit dashboard."""
    monitor = HealthMonitor()
    report = monitor.run_all_checks()

    return {
        "health_check": {
            "timestamp": report["timestamp"],
            "overall_status": report["overall_status"],
            "summary": monitor.get_dashboard_summary(),
            "alerts": report["alerts"],
            "detailed_checks": report["checks"]
        }
    }
