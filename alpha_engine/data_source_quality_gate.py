"""
Data Source Quality Gate System

Automatically evaluates all prediction and copy trader data sources by asset class.
Disables underperformers and highlights high-quality sources for expansion.

This addresses the critical issue where:
- quan_engine lost -484% PnL (should be disabled)
- rapid_fire lost -80% PnL (should be disabled)  
- No non-crypto sources were generating winning picks
"""

from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional, Tuple
import json
from pathlib import Path
from collections import defaultdict
from datetime import datetime, timezone

# Import asset classification from existing module
try:
    from audit_trail.asset_classification import classify_asset as _classify_asset, AssetClass as _AssetClass
    HAS_ASSET_CLASS = True
except ImportError:
    HAS_ASSET_CLASS = False


class SourceStatus(Enum):
    """Status of a data source."""
    ACTIVE = "active"
    PROBATION = "probation"  # Under review
    DISABLED = "disabled"    # Poor performance
    NEW = "new"              # Not enough data


class AssetClass(Enum):
    """Supported asset classes."""
    CRYPTO = "crypto"
    FOREX = "forex"
    EQUITY = "equity"
    COMMODITY = "commodity"
    FUTURES = "futures"


@dataclass
class SourceMetrics:
    """Performance metrics for a source x asset class combination."""
    source: str
    asset_class: str
    trades: int = 0
    wins: int = 0
    pnl_pct: float = 0.0
    avg_win: float = 0.0
    avg_loss: float = 0.0
    largest_win: float = 0.0
    largest_loss: float = 0.0
    profit_factor: float = 0.0
    last_updated: str = ""

    @property
    def win_rate(self) -> float:
        return self.wins / self.trades if self.trades > 0 else 0.0

    @property
    def status(self) -> SourceStatus:
        # Need minimum 5 trades to judge (not 5 total across all asset classes)
        if self.trades < 5:
            return SourceStatus.NEW
        # Use stricter thresholds
        if self.win_rate >= 0.45 and self.pnl_pct > 0 and self.profit_factor >= 1.2:
            return SourceStatus.ACTIVE
        # 2026-04-11: threshold converted from fraction (-0.15) to percent (-15.0) per canonical pnl_pct convention
        # pnl_pct is in PERCENT units (e.g., -15.0 means -15%), not a fraction.
        if self.win_rate >= 0.35 and self.pnl_pct > -15.0:
            return SourceStatus.PROBATION
        return SourceStatus.DISABLED


# Hedge fund quality thresholds
QUALITY_THRESHOLDS = {
    "min_win_rate": 0.45,        # 45% minimum WR for ACTIVE
    "min_profit_factor": 1.2,    # 1.2 PF minimum
    "min_trades_for_judgment": 5, # Need 5+ trades to judge
    "max_drawdown_pct": 0.20,    # 20% max drawdown
    "probation_wr": 0.35,        # Below this = probation
    "disable_wr": 0.30,          # Below this = disabled
}


class DataSourceQualityGate:
    """
    Evaluates data sources and provides recommendations.
    
    Usage:
        gate = DataSourceQualityGate()
        gate.evaluate_all_sources()
        report = gate.get_quality_report()
        gate.apply_auto_disables()  # Disable poor performers
    """
    
    def __init__(self, closed_picks_path: str = "alpha_engine/data/closed_picks.json"):
        self.closed_picks_path = Path(closed_picks_path)
        self.metrics: Dict[Tuple[str, str], SourceMetrics] = {}
        self.evaluation_date = datetime.now(timezone.utc).isoformat()
        
    def _classify_asset_class(self, symbol: str) -> str:
        """Classify a symbol into an asset class."""
        # Use existing asset classification if available
        if HAS_ASSET_CLASS:
            try:
                result = _classify_asset(symbol)
                return result.value.lower()
            except:
                pass
        
        # Fallback to simple classification
        sym = str(symbol).upper()
        
        # Crypto - USDT/USDC pairs and major cryptos
        if "USDT" in sym or "USDC" in sym:
            return "crypto"
        if any(p in sym for p in ["BTC", "ETH", "SOL", "XRP", "ADA", "DOGE"]):
            return "crypto"
            
        # Futures
        if sym.endswith("=F"):
            # Commodities within futures
            if any(p in sym for p in ["GC=F", "SI=F", "CL=F", "ZC=F", "ZS=F", "ZW=F", 
                                       "KE=F", "HG=F", "NG=F", "RB=F", "HO=F", "QM=F", 
                                       "QG=F", "PL=F", "PA=F", "MGC=F", "MSI=F"]):
                return "commodity"
            return "futures"
            
        # Forex - major pairs
        if any(p in sym for p in ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", 
                                   "USDCHF", "NZDUSD", "EURGBP", "EURJPY", "GBPJPY"]) or "=X" in sym:
            return "forex"
            
        # Default to equity
        return "equity"
    
    def load_closed_picks(self) -> List[dict]:
        """Load closed picks from JSON file."""
        if not self.closed_picks_path.exists():
            return []
        with open(self.closed_picks_path) as f:
            data = json.load(f)
        if isinstance(data, dict):
            return data.get("picks", [])
        return data
    
    def evaluate_all_sources(self) -> None:
        """Evaluate all sources across all asset classes."""
        picks = self.load_closed_picks()
        
        # Aggregate by source + asset_class
        stats: Dict[Tuple[str, str], Dict] = defaultdict(
            lambda: {"trades": 0, "wins": 0, "pnl": 0, "wins_list": [], "losses_list": []}
        )
        
        for pick in picks:
            source = pick.get("source_system") or pick.get("source", "unknown")
            symbol = pick.get("symbol", "")
            asset_class = self._classify_asset_class(symbol)
            pnl = float(pick.get("pnl_pct", 0) or 0)
            
            key = (source, asset_class)
            stats[key]["trades"] += 1
            if pnl > 0:
                stats[key]["wins"] += 1
                stats[key]["wins_list"].append(pnl)
            else:
                stats[key]["losses_list"].append(abs(pnl))
            stats[key]["pnl"] += pnl
        
        # Convert to SourceMetrics
        for (source, asset_class), data in stats.items():
            wins_list = data["wins_list"]
            losses_list = data["losses_list"]
            
            avg_win = sum(wins_list) / len(wins_list) if wins_list else 0
            avg_loss = sum(losses_list) / len(losses_list) if losses_list else 0
            pf = avg_win / avg_loss if avg_loss > 0 else 0
            
            self.metrics[(source, asset_class)] = SourceMetrics(
                source=source,
                asset_class=asset_class,
                trades=data["trades"],
                wins=data["wins"],
                pnl_pct=data["pnl"],
                avg_win=avg_win,
                avg_loss=avg_loss,
                largest_win=max(wins_list) if wins_list else 0,
                largest_loss=max(losses_list) if losses_list else 0,
                profit_factor=pf,
                last_updated=self.evaluation_date
            )
    
    def get_quality_report(self) -> dict:
        """Generate a comprehensive quality report."""
        report = {
            "evaluation_date": self.evaluation_date,
            "thresholds": QUALITY_THRESHOLDS,
            "summary": {
                "total_sources": len(set(k[0] for k in self.metrics.keys())),
                "total_asset_classes": len(set(k[1] for k in self.metrics.keys())),
                "active_sources": 0,
                "probation_sources": 0,
                "disabled_sources": 0,
            },
            "by_source": {},
            "by_asset_class": {},
            "recommendations": []
        }
        
        # Aggregate by source
        source_summary: Dict[str, Dict] = defaultdict(
            lambda: {"trades": 0, "wins": 0, "pnl": 0, "asset_classes": set(), "status": SourceStatus.ACTIVE}
        )
        
        for (source, asset_class), metrics in self.metrics.items():
            source_summary[source]["trades"] += metrics.trades
            source_summary[source]["wins"] += metrics.wins
            source_summary[source]["pnl"] += metrics.pnl_pct
            source_summary[source]["asset_classes"].add(asset_class)
            
            # Overall source status is worst of all asset classes
            if metrics.status == SourceStatus.DISABLED:
                source_summary[source]["status"] = SourceStatus.DISABLED
            elif metrics.status == SourceStatus.PROBATION and source_summary[source]["status"] != SourceStatus.DISABLED:
                source_summary[source]["status"] = SourceStatus.PROBATION
        
        # Calculate source-level WR and add to report
        for source, data in source_summary.items():
            wr = data["wins"] / data["trades"] if data["trades"] > 0 else 0
            data["win_rate"] = wr
            data["asset_classes"] = list(data["asset_classes"])
            
            if data["status"] == SourceStatus.ACTIVE:
                report["summary"]["active_sources"] += 1
            elif data["status"] == SourceStatus.PROBATION:
                report["summary"]["probation_sources"] += 1
            else:
                report["summary"]["disabled_sources"] += 1
            
            # Convert enum to string for JSON serialization
            data["status"] = data["status"].value
        
        # Convert to JSON-serializable dict
        # Convert to JSON-serializable dict - ensure status is always a string
        report_by_source = {}
        for k, v in source_summary.items():
            status_val = v.get("status")
            if isinstance(status_val, SourceStatus):
                status_str = status_val.value
            else:
                status_str = "new"
            report_by_source[k] = {
                "trades": v["trades"],
                "wins": v["wins"],
                "pnl": v["pnl"],
                "win_rate": v.get("win_rate", 0),
                "asset_classes": v.get("asset_classes", []),
                "status": status_str
            }
        report["by_source"] = report_by_source
        
        # Save report to JSON file
        try:
            report_path = Path("alpha_engine/data/source_quality_report.json")
            report_path.parent.mkdir(parents=True, exist_ok=True)
            # Create a JSON-serializable version
            json_report = {
                "evaluation_date": report["evaluation_date"],
                "thresholds": report["thresholds"],
                "summary": report["summary"],
                "by_source": report_by_source,
                "by_asset_class": {k: dict(v) for k, v in report["by_asset_class"].items()},
                "recommendations": report["recommendations"]
            }
            with open(report_path, "w") as f:
                json.dump(json_report, f, indent=2)
        except Exception as e:
            print(f"Warning: Could not save report to JSON: {e}")
        
        # Aggregate by asset class
        ac_summary: Dict[str, Dict] = defaultdict(
            lambda: {"trades": 0, "wins": 0, "pnl": 0, "sources": set()}
        )
        
        for (source, asset_class), metrics in self.metrics.items():
            ac_summary[asset_class]["trades"] += metrics.trades
            ac_summary[asset_class]["wins"] += metrics.wins
            ac_summary[asset_class]["pnl"] += metrics.pnl_pct
            ac_summary[asset_class]["sources"].add(source)
        
        for ac, data in ac_summary.items():
            wr = data["wins"] / data["trades"] if data["trades"] > 0 else 0
            data["win_rate"] = wr
            data["source_count"] = len(data["sources"])
            data["sources"] = list(data["sources"])
        
        report["by_asset_class"] = dict(ac_summary)
        
        # Generate recommendations
        # 1. Sources to disable
        for source, data in source_summary.items():
            if data["status"] == SourceStatus.DISABLED and data["trades"] >= 5:
                report["recommendations"].append({
                    "action": "disable",
                    "source": source,
                    "reason": f"Win rate {data['win_rate']:.1%} below {QUALITY_THRESHOLDS['disable_wr']:.1%} threshold",
                    "trades": data["trades"],
                    "pnl": data["pnl"]
                })
        
        # 2. Asset classes needing more sources
        for ac, data in ac_summary.items():
            if data["trades"] < 50 or data["source_count"] < 2:
                report["recommendations"].append({
                    "action": "add_sources",
                    "asset_class": ac,
                    "current_trades": data["trades"],
                    "current_sources": data["source_count"],
                    "reason": f"Insufficient coverage for {ac}"
                })
        
        return report
    
    def get_disabled_sources(self) -> List[str]:
        """Get list of sources that should be disabled."""
        disabled = []
        for (source, asset_class), metrics in self.metrics.items():
            if metrics.status == SourceStatus.DISABLED and metrics.trades >= 5:
                if source not in disabled:
                    disabled.append(source)
        return disabled
    
    def get_active_sources_by_asset_class(self) -> Dict[str, List[str]]:
        """Get active sources organized by asset class."""
        active: Dict[str, List[str]] = defaultdict(list)
        for (source, asset_class), metrics in self.metrics.items():
            if metrics.status == SourceStatus.ACTIVE:
                active[asset_class].append(source)
        return dict(active)
    
    def filter_picks_by_source_quality(self, picks: List[dict]) -> List[dict]:
        """
        Filter picks to only include those from active/probation sources.
        Disabled sources are filtered out.
        
        Usage in scanner/picks engine:
            gate = DataSourceQualityGate()
            gate.evaluate_all_sources()
            filtered_picks = gate.filter_picks_by_source_quality(raw_picks)
        """
        disabled_sources = set(self.get_disabled_sources())
        
        filtered = []
        for pick in picks:
            source = pick.get("source_system") or pick.get("source", "unknown")
            if source not in disabled_sources:
                filtered.append(pick)
            else:
                print(f"  [FILTERED] {source} - poor performance")
        
        return filtered


def run_quality_gate():
    """Run the quality gate and save report."""
    gate = DataSourceQualityGate()
    gate.evaluate_all_sources()
    report = gate.get_quality_report()
    
    # Save report
    report_path = Path("alpha_engine/data/source_quality_report.json")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)
    
    print("\n" + "="*70)
    print("DATA SOURCE QUALITY GATE REPORT")
    print("="*70)
    
    print(f"\nSummary:")
    print(f"  Total Sources: {report['summary']['total_sources']}")
    print(f"  Active: {report['summary']['active_sources']}")
    print(f"  Probation: {report['summary']['probation_sources']}")
    print(f"  Disabled: {report['summary']['disabled_sources']}")
    
    print(f"\nBy Source:")
    print(f"  {'Source':<30} {'Trades':>8} {'WR%':>8} {'PnL%':>10} {'Status':<12}")
    print("  " + "-"*75)
    for source, data in sorted(report["by_source"].items(), key=lambda x: -x[1]["trades"]):
        status_str = data.get("status", "new")
        if hasattr(status_str, "value"):
            status_str = status_str.value
        print(f"  {source[:29]:<30} {data['trades']:>8} {data['win_rate']*100:>7.1f}% {data['pnl']:>10.1f}% {status_str:<12}")
    
    print(f"\nBy Asset Class:")
    print(f"  {'Asset Class':<12} {'Trades':>8} {'WR%':>8} {'Sources':>8}")
    print("  " + "-"*45)
    for ac, data in sorted(report["by_asset_class"].items(), key=lambda x: -x[1]["trades"]):
        print(f"  {ac:<12} {data['trades']:>8} {data['win_rate']*100:>7.1f}% {data['source_count']:>8}")
    
    print(f"\nRecommendations:")
    for rec in report["recommendations"]:
        print(f"  [{rec['action'].upper()}] {rec.get('source', rec.get('asset_class', 'N/A'))}: {rec['reason']}")
    
    print(f"\nSources to Disable: {gate.get_disabled_sources()}")
    
    return report


if __name__ == "__main__":
    run_quality_gate()