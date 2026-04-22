#!/usr/bin/env python3
"""
Migration Progress Tracker

Tracks the migration of files from old data providers to OpenBB.
Manages priorities, progress, and validation.
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

class MigrationProgressTracker:
    """Tracks migration progress for trading tools integration."""
    
    def __init__(self, migration_plan_file: str = "MIGRATION_PLAN.md"):
        self.migration_plan_file = migration_plan_file
        self.progress_file = "migration_progress.json"
        self.progress = self.load_progress()
    
    def load_progress(self) -> Dict:
        """Load existing progress or initialize new."""
        if os.path.exists(self.progress_file):
            with open(self.progress_file, 'r') as f:
                return json.load(f)
        return {
            "started": datetime.now().isoformat(),
            "total_files": 0,
            "migrated": [],
            "in_progress": [],
            "pending": [],
            "failed": [],
            "statistics": {
                "by_priority": {"high": 0, "medium": 0, "low": 0},
                "by_type": {}
            }
        }
    
    def save_progress(self) -> None:
        """Save progress to file."""
        with open(self.progress_file, 'w') as f:
            json.dump(self.progress, f, indent=2)
    
    def categorize_files(self) -> Dict:
        """Categorize files by priority based on usage patterns."""
        # High priority: Core alpha engine, frequently used
        high_priority_patterns = [
            "alpha_engine/scanner.py",
            "alpha_engine/production_scanner.py",
            "alpha_engine/backtest",
            "paper_trading",
            "trading/",
        ]
        
        # Medium priority: Strategy files
        medium_priority_patterns = [
            "alpha_engine/strategies",
            "alpha_engine/new_strategies",
            "baby_strategies",
            "proven_strategies",
        ]
        
        # Low priority: Analysis, testing, misc
        low_priority_patterns = [
            "tests/",
            "analysis/",
            "research/",
        ]
        
        return {
            "high": high_priority_patterns,
            "medium": medium_priority_patterns,
            "low": low_priority_patterns
        }
    
    def get_next_batch(self, batch_size: int = 5) -> List[str]:
        """Get next batch of files to migrate."""
        # Prioritize by: high priority first, then by dependency order
        pending = self.progress.get("pending", [])
        
        # Sort by priority
        def priority_score(file):
            if any(p in file for p in self.categorize_files()["high"]):
                return 3
            elif any(p in file for p in self.categorize_files()["medium"]):
                return 2
            else:
                return 1
        
        sorted_pending = sorted(pending, key=priority_score, reverse=True)
        return sorted_pending[:batch_size]
    
    def mark_migrated(self, file_path: str, validation_result: bool = True) -> None:
        """Mark a file as successfully migrated."""
        if file_path in self.progress["in_progress"]:
            self.progress["in_progress"].remove(file_path)
        
        if file_path in self.progress["pending"]:
            self.progress["pending"].remove(file_path)
        
        self.progress["migrated"].append({
            "file": file_path,
            "migrated_at": datetime.now().isoformat(),
            "validated": validation_result
        })
        
        self.save_progress()
    
    def mark_in_progress(self, file_path: str) -> None:
        """Mark a file as in progress."""
        if file_path in self.progress["pending"]:
            self.progress["pending"].remove(file_path)
        
        if file_path not in self.progress["in_progress"]:
            self.progress["in_progress"].append(file_path)
        
        self.save_progress()
    
    def mark_failed(self, file_path: str, error: str) -> None:
        """Mark a file as failed."""
        if file_path in self.progress["in_progress"]:
            self.progress["in_progress"].remove(file_path)
        
        if file_path in self.progress["pending"]:
            self.progress["pending"].remove(file_path)
        
        self.progress["failed"].append({
            "file": file_path,
            "failed_at": datetime.now().isoformat(),
            "error": error
        })
        
        self.save_progress()
    
    def get_statistics(self) -> Dict:
        """Get migration statistics."""
        total = self.progress.get("total_files", 0)
        migrated = len(self.progress.get("migrated", []))
        in_progress = len(self.progress.get("in_progress", []))
        failed = len(self.progress.get("failed", []))
        pending = len(self.progress.get("pending", []))
        
        completion_rate = (migrated / total * 100) if total > 0 else 0
        
        return {
            "total_files": total,
            "migrated": migrated,
            "in_progress": in_progress,
            "failed": failed,
            "pending": pending,
            "completion_rate": round(completion_rate, 2),
            "estimated_completion": self._estimate_completion(migrated, total)
        }
    
    def _estimate_completion(self, migrated: int, total: int) -> str:
        """Estimate completion date based on current progress."""
        if migrated == 0:
            return "Unknown"
        
        # Calculate rate
        started = datetime.fromisoformat(self.progress.get("started", datetime.now().isoformat()))
        elapsed = (datetime.now() - started).days
        
        if elapsed == 0:
            return "Calculating..."
        
        rate = migrated / elapsed  # files per day
        remaining = total - migrated
        days_remaining = remaining / rate if rate > 0 else 999
        
        estimated = datetime.now() + __import__('datetime').timedelta(days=days_remaining)
        return estimated.strftime("%Y-%m-%d")
    
    def generate_report(self) -> str:
        """Generate a text report of migration progress."""
        stats = self.get_statistics()
        
        report = []
        report.append("=" * 70)
        report.append("MIGRATION PROGRESS REPORT")
        report.append("=" * 70)
        report.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report.append("")
        
        report.append("STATISTICS:")
        report.append(f"  Total Files: {stats['total_files']}")
        report.append(f"  Migrated: {stats['migrated']} ({stats['completion_rate']}%)")
        report.append(f"  In Progress: {stats['in_progress']}")
        report.append(f"  Failed: {stats['failed']}")
        report.append(f"  Pending: {stats['pending']}")
        report.append(f"  Est. Completion: {stats['estimated_completion']}")
        report.append("")
        
        if self.progress.get("migrated"):
            report.append("RECENTLY MIGRATED:")
            for item in self.progress["migrated"][-5:]:
                report.append(f"  [OK] {item['file']}")
            report.append("")
        
        if self.progress.get("in_progress"):
            report.append("IN PROGRESS:")
            for file in self.progress["in_progress"]:
                report.append(f"  [-] {file}")
            report.append("")
        
        if self.progress.get("failed"):
            report.append("FAILED:")
            for item in self.progress["failed"][-5:]:
                report.append(f"  [X] {item['file']}: {item.get('error', 'Unknown error')}")
            report.append("")
        
        next_batch = self.get_next_batch(5)
        if next_batch:
            report.append("NEXT BATCH (Priority):")
            for file in next_batch:
                report.append(f"  [>] {file}")
            report.append("")
        
        report.append("=" * 70)
        
        return "\n".join(report)
    
    def print_report(self) -> None:
        """Print migration report to console."""
        print(self.generate_report())


def main():
    """Main function."""
    tracker = MigrationProgressTracker()
    
    # Initialize with sample data if empty
    if not tracker.progress.get("pending"):
        # Load from MIGRATION_PLAN.md if exists
        if os.path.exists("MIGRATION_PLAN.md"):
            print("Loading migration plan...")
            # Parse migration plan to extract files
            # For now, use sample data
            tracker.progress["pending"] = [
                "alpha_engine/scanner.py",
                "alpha_engine/production_scanner.py",
                "paper_trading/backtest_runner.py",
                "trading/backtester.py",
                "alpha_engine/backtest_new_strategies.py",
            ]
            tracker.progress["total_files"] = len(tracker.progress["pending"])
            tracker.save_progress()
    
    # Print report
    tracker.print_report()
    
    # Save report to file
    with open("migration_report.txt", "w") as f:
        f.write(tracker.generate_report())
    
    print("\nReport saved to: migration_report.txt")


if __name__ == "__main__":
    main()