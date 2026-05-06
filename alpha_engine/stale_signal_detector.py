"""
Stale Signal Detector
=====================
Detects stale signal files in prediction_market_agents/data/ directory.
Tracks files older than 48 hours to alert on stale/rotting data.

Usage:
    from stale_signal_detector import detect_stale_signals, check_prediction_market_files
    
    stale_files = check_prediction_market_files(age_hours_threshold=48)
    # Returns list of stale file entries

Integration:
    - Can be called as standalone script for cron/monitoring
    - Can be imported and used in forward_validator.py
"""

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple


# Default file age threshold in hours
DEFAULT_STALE_HOURS = 48

# Standard PM data files to monitor
PM_DATA_FILES = [
    "whale_signals.json",
    "consensus_signals.json", 
    "kalshi_signals.json",
    "momentum_signals.json",
    "polymarket_prices.json",
]


class StaleSignalDetector:
    """
    Detector for stale/aging signal files.
    
    Monitors prediction market signal files and detects when
    they haven't been updated within the expected timeframe.
    """
    
    def __init__(self, data_dir: Optional[Path] = None, 
                 stale_hours: int = DEFAULT_STALE_HOURS):
        """
        Initialize detector.
        
        Args:
            data_dir: Path to prediction_market_agents/data/ directory
            stale_hours: Age in hours to consider a file stale
        """
        if data_dir is None:
            # Try to auto-discover path
            data_dir = self._auto_discover_pm_data_dir()
        
        self.data_dir = Path(data_dir) if data_dir else None
        self.stale_hours = stale_hours
        self.stale_files: List[Dict] = []
        self.check_time = datetime.now(timezone.utc)
    
    def _auto_discover_pm_data_dir(self) -> Optional[Path]:
        """Auto-discover prediction_market_agents/data/ directory."""
        # Common paths to check
        candidate_paths = [
            Path("/mnt/c/findtorontoevents_antigravity.ca/prediction_market_agents/data"),
            Path("/mnt/c/findtorontoevents_antigravity.ca/.kilo/worktrees/stump-cycle/prediction_market_agents/data"),
            Path("./prediction_market_agents/data"),
            Path("../prediction_market_agents/data"),
            Path("../../prediction_market_agents/data"),
        ]
        
        for path in candidate_paths:
            if path.exists() and path.is_dir():
                return path
        
        return None
    
    def check_file(self, filepath: Path) -> Optional[Dict]:
        """
        Check if a single file is stale.
        
        Returns:
            Dict with file info if stale, None if fresh or doesn't exist
        """
        if not filepath.exists():
            return {
                "path": str(filepath),
                "filename": filepath.name,
                "exists": False,
                "is_stale": True,  # Missing files are considered "stale"
                "message": "File does not exist",
                "age_hours": None,
                "last_modified": None,
            }
        
        try:
            stat = filepath.stat()
            last_modified = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc)
            age = self.check_time - last_modified
            age_hours = age.total_seconds() / 3600
            
            is_stale = age_hours > self.stale_hours
            
            result = {
                "path": str(filepath),
                "filename": filepath.name,
                "exists": True,
                "is_stale": is_stale,
                "age_hours": round(age_hours, 2),
                "last_modified": last_modified.isoformat(),
                "stale_threshold_hours": self.stale_hours,
                "message": (f"File is {age_hours:.1f} hours old" 
                           if is_stale else "File is fresh"),
            }
            
            # Try to read and validate JSON content
            if filepath.suffix == '.json':
                try:
                    with open(filepath, 'r') as f:
                        content = f.read().strip()
                        if content:
                            data = json.loads(content)
                            # Check if file has active signals
                            if isinstance(data, list):
                                result["signal_count"] = len(data)
                                result["has_active_signals"] = len(data) > 0
                            elif isinstance(data, dict) and 'signals' in data:
                                result["signal_count"] = len(data['signals'])
                                result["has_active_signals"] = len(data['signals']) > 0
                        else:
                            result["is_empty"] = True
                            result["is_stale"] = True
                            result["message"] = "File is empty"
                except json.JSONDecodeError as e:
                    result["json_error"] = str(e)
                    result["is_stale"] = True
                    result["message"] = f"JSON decode error: {e}"
            
            return result
            
        except OSError as e:
            return {
                "path": str(filepath),
                "filename": filepath.name,
                "exists": True,
                "is_stale": True,
                "message": f"Error reading file: {e}",
                "age_hours": None,
                "last_modified": None,
            }
    
    def detect_stale_signals(self) -> List[Dict]:
        """
        Detect all stale signal files.
        
        Returns:
            List of stale file information dictionaries
        """
        if not self.data_dir or not self.data_dir.exists():
            return [{
                "error": "Data directory not found",
                "path": str(self.data_dir),
                "is_stale": False,
            }]
        
        stale_files = []
        
        # Check standard PM data files
        for filename in PM_DATA_FILES:
            filepath = self.data_dir / filename
            result = self.check_file(filepath)
            if result:
                stale_files.append(result)
        
        # Also check any other JSON files in the directory
        for filepath in self.data_dir.glob("*.json"):
            if filepath.name not in [f["filename"] for f in stale_files]:
                result = self.check_file(filepath)
                if result:
                    stale_files.append(result)
        
        self.stale_files = stale_files
        return stale_files
    
    def get_stale_summary(self) -> Dict:
        """
        Get summary of stale file detection.
        
        Returns:
            Dict with summary statistics
        """
        if not self.stale_files:
            self.detect_stale_signals()
        
        stale_count = sum(1 for f in self.stale_files if f.get("is_stale", False))
        missing_count = sum(1 for f in self.stale_files 
                         if not f.get("exists", True))
        
        return {
            "check_time": self.check_time.isoformat(),
            "data_directory": str(self.data_dir) if self.data_dir else None,
            "stale_threshold_hours": self.stale_hours,
            "total_files_checked": len(self.stale_files),
            "stale_files_count": stale_count,
            "missing_files_count": missing_count,
            "fresh_files_count": len(self.stale_files) - stale_count,
            "alert_level": "critical" if stale_count >= 3 
                          else "warning" if stale_count >= 1 
                          else "ok",
        }
    
    def get_alert_message(self) -> Optional[str]:
        """
        Get formatted alert message for stale files.
        
        Returns:
            Alert message string if there are stale files, None otherwise
        """
        if not self.stale_files:
            self.detect_stale_signals()
        
        stale = [f for f in self.stale_files if f.get("is_stale", False)]
        
        if not stale:
            return None
        
        lines = [
            f"⚠️ STALE SIGNAL DETECTION ALERT",
            f"Checked: {self.check_time.strftime('%Y-%m-%d %H:%M UTC')}",
            f"Threshold: {self.stale_hours} hours",
            f"",
            f"Found {len(stale)} stale file(s):",
            "",
        ]
        
        for f in stale:
            lines.append(f"  • {f['filename']}: {f.get('message', 'Unknown issue')}")
            if f.get('age_hours') is not None:
                lines.append(f"    Age: {f['age_hours']:.1f} hours")
        
        return "\n".join(lines)
    
    def export_stale_report(self, output_path: Optional[Path] = None) -> Path:
        """
        Export stale detection results to JSON.
        
        Args:
            output_path: Path to write report (default: data_dir/stale_signal_report.json)
            
        Returns:
            Path to the written report file
        """
        if output_path is None:
            if self.data_dir:
                output_path = self.data_dir.parent / "stale_signal_report.json"
            else:
                output_path = Path("stale_signal_report.json")
        
        report = {
            "summary": self.get_stale_summary(),
            "details": self.stale_files,
        }
        
        with open(output_path, 'w') as f:
            json.dump(report, f, indent=2)
        
        return output_path


# Convenience functions
def check_prediction_market_files(data_dir: Optional[Path] = None,
                                   age_hours_threshold: int = DEFAULT_STALE_HOURS) -> List[Dict]:
    """
    One-off function to check prediction market files for staleness.
    
    Args:
        data_dir: Path to prediction_market_agents/data/ directory
        age_hours_threshold: Hours to consider a file stale
        
    Returns:
        List of stale file information
    """
    detector = StaleSignalDetector(data_dir, age_hours_threshold)
    return detector.detect_stale_signals()


def is_file_stale(filepath: Path, hours: int = DEFAULT_STALE_HOURS) -> bool:
    """
    Check if a single file is stale.
    
    Args:
        filepath: Path to file
        hours: Staleness threshold in hours
        
    Returns:
        True if file is stale, False otherwise
    """
    if not filepath.exists():
        return True
    
    try:
        stat = filepath.stat()
        last_modified = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc)
        age = datetime.now(timezone.utc) - last_modified
        return age.total_seconds() / 3600 > hours
    except OSError:
        return True


# Command-line interface
if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Detect stale signal files")
    parser.add_argument("--data-dir", type=Path, 
                       help="Path to prediction_market_agents/data/ directory")
    parser.add_argument("--threshold", type=int, default=DEFAULT_STALE_HOURS,
                       help=f"Staleness threshold in hours (default: {DEFAULT_STALE_HOURS})")
    parser.add_argument("--export", action="store_true",
                       help="Export report to JSON")
    parser.add_argument("--output", type=Path,
                       help="Output path for exported report")
    
    args = parser.parse_args()
    
    detector = StaleSignalDetector(args.data_dir, args.threshold)
    stale_files = detector.detect_stale_signals()
    
    print(f"\nStale Signal Detection Report")
    print(f"=" * 50)
    print(f"Checked at: {detector.check_time.strftime('%Y-%m-%d %H:%M UTC')}")
    print(f"Data directory: {detector.data_dir}")
    print(f"Threshold: {args.threshold} hours")
    print(f"\n")
    
    summary = detector.get_stale_summary()
    print(f"Files checked: {summary['total_files_checked']}")
    print(f"Stale files: {summary['stale_files_count']}")
    print(f"Missing files: {summary['missing_files_count']}")
    print(f"Status: {summary['alert_level'].upper()}")
    
    stale = [f for f in stale_files if f.get("is_stale", False)]
    if stale:
        print(f"\n⚠️ Stale files detected:")
        for f in stale:
            print(f"  • {f['filename']}: {f.get('message', 'Unknown issue')}")
    else:
        print(f"\n✓ All signal files are fresh")
    
    if args.export:
        output_path = detector.export_stale_report(args.output)
        print(f"\nReport exported to: {output_path}")
