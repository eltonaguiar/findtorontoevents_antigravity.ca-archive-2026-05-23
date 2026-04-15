"""
Strategy Demotion Audit Trail
==============================
Maintains a detailed audit trail of all strategy tier changes.
Enables accountability, debugging, and trend analysis.
"""

import json
import hashlib
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime


class DemotionAuditTrail:
    """Manages demotion/promotion audit trail with data provenance."""

    def __init__(self, storage_path: Optional[Path] = None):
        self.storage_path = storage_path or Path(__file__).parent.parent / "alpha_engine" / "data" / "demotion_audit_trail.jsonl"
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)

    def record_tier_change(self,
                          system_name: str,
                          old_tier: str,
                          new_tier: str,
                          reason: str,
                          source_data: Dict[str, Any],
                          triggered_by: str = "automated") -> Dict[str, Any]:
        """
        Record a tier change with full provenance.

        Args:
            system_name: System being demoted/promoted
            old_tier: Previous tier (PROVEN, RELIABLE, etc)
            new_tier: New tier
            reason: Human-readable reason for change
            source_data: Metrics that triggered the change (WR, PF, PnL, etc)
            triggered_by: Who/what triggered (e.g. "attribution_tracker", "manual_review")

        Returns:
            Audit entry dict
        """
        # Compute hash of source data for validation/reproducibility
        source_json = json.dumps(source_data, sort_keys=True)
        data_hash = hashlib.sha256(source_json.encode()).hexdigest()[:16]

        entry = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "system": system_name,
            "old_tier": old_tier,
            "new_tier": new_tier,
            "reason": reason,
            "source_data": source_data,
            "data_hash": data_hash,  # For detecting accidental data changes
            "triggered_by": triggered_by,
            "git_commit": self._get_git_commit()
        }

        self._write_entry(entry)
        return entry

    def _write_entry(self, entry: Dict[str, Any]) -> None:
        """Write entry to JSONL audit trail."""
        try:
            with open(self.storage_path, "a") as f:
                f.write(json.dumps(entry) + "\n")
        except OSError as e:
            print(f"❌ Failed to write demotion audit trail: {e}")

    def _get_git_commit(self) -> Optional[str]:
        """Get current git commit hash if available."""
        try:
            import subprocess
            result = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=self.storage_path.parent,
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0:
                return result.stdout.strip()[:12]
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError):
            pass
        return None

    def get_system_history(self, system_name: str) -> List[Dict[str, Any]]:
        """Get all tier changes for a system."""
        if not self.storage_path.exists():
            return []

        history = []
        try:
            with open(self.storage_path) as f:
                for line in f:
                    if not line.strip():
                        continue
                    try:
                        entry = json.loads(line)
                        if entry.get("system") == system_name:
                            history.append(entry)
                    except json.JSONDecodeError:
                        pass
        except OSError:
            pass

        return sorted(history, key=lambda x: x.get("timestamp", ""))

    def get_demotion_stats(self) -> Dict[str, Any]:
        """Get overall demotion statistics."""
        if not self.storage_path.exists():
            return {"total_changes": 0, "systems_affected": set(), "avg_time_to_demotion": None}

        stats = {
            "total_changes": 0,
            "systems_affected": set(),
            "demotions": 0,
            "promotions": 0,
            "by_trigger": {},
            "recent_changes": []
        }

        try:
            with open(self.storage_path) as f:
                entries = []
                for line in f:
                    if not line.strip():
                        continue
                    try:
                        entry = json.loads(line)
                        entries.append(entry)
                    except json.JSONDecodeError:
                        pass

            stats["total_changes"] = len(entries)

            for entry in entries:
                system = entry.get("system", "unknown")
                stats["systems_affected"].add(system)

                trigger = entry.get("triggered_by", "unknown")
                stats["by_trigger"][trigger] = stats["by_trigger"].get(trigger, 0) + 1

                if entry.get("new_tier") != entry.get("old_tier"):
                    if self._is_demotion(entry.get("old_tier"), entry.get("new_tier")):
                        stats["demotions"] += 1
                    else:
                        stats["promotions"] += 1

            # Get 5 most recent
            stats["recent_changes"] = entries[-5:] if entries else []
            stats["systems_affected"] = list(stats["systems_affected"])

        except OSError:
            pass

        return stats

    @staticmethod
    def _is_demotion(old_tier: str, new_tier: str) -> bool:
        """Check if tier change is a demotion."""
        tier_rank = {
            "PROVEN": 5,
            "RELIABLE": 4,
            "WATCH": 3,
            "UNTRUSTED": 2,
            "BANNED": 1,
        }
        return tier_rank.get(new_tier, -1) < tier_rank.get(old_tier, 0)

    def generate_report(self) -> str:
        """Generate human-readable audit trail report."""
        stats = self.get_demotion_stats()

        report = "Strategy Tier Change Audit Trail\n"
        report += "=" * 60 + "\n\n"

        report += f"Total Changes: {stats['total_changes']}\n"
        report += f"Systems Affected: {len(stats['systems_affected'])}\n"
        report += f"Demotions: {stats['demotions']} | Promotions: {stats['promotions']}\n\n"

        if stats["by_trigger"]:
            report += "Changes by Trigger:\n"
            for trigger, count in sorted(stats["by_trigger"].items(), key=lambda x: x[1], reverse=True):
                report += f"  - {trigger}: {count}\n"
            report += "\n"

        if stats["recent_changes"]:
            report += "Recent Changes:\n"
            for entry in stats["recent_changes"]:
                ts = entry.get("timestamp", "unknown")[:10]
                system = entry.get("system", "unknown")
                old_tier = entry.get("old_tier", "?")
                new_tier = entry.get("new_tier", "?")
                reason = entry.get("reason", "no reason")[:50]
                report += f"  {ts} | {system:20} | {old_tier:10} → {new_tier:10} | {reason}\n"

        return report
