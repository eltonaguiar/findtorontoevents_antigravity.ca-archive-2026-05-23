"""
Source Integration Module

Provides integration hooks for:
1. Filtering picks by source quality (uses DataSourceQualityGate)
2. Adding new sources for missing asset classes
3. Monitoring source health over time

Usage:
    from alpha_engine.source_integration import SourceIntegration
    
    integration = SourceIntegration()
    
    # Filter picks from poor sources
    filtered_picks = integration.filter_picks(raw_picks)
    
    # Get recommendations for new sources
    recommendations = integration.get_source_recommendations()
    
    # Check if a source is healthy
    is_healthy = integration.is_source_healthy(source_name)
"""

from __future__ import annotations
from typing import Dict, List, Optional, Set
import json
from pathlib import Path
from datetime import datetime, timezone

from alpha_engine.data_source_quality_gate import DataSourceQualityGate, SourceStatus


class SourceIntegration:
    """
    Integrates source quality filtering into the picks pipeline.
    
    Usage:
        integration = SourceIntegration()
        filtered = integration.filter_picks(raw_picks)
    """
    
    def __init__(self, closed_picks_path: str = "alpha_engine/data/closed_picks.json"):
        self.gate = DataSourceQualityGate(closed_picks_path)
        self.gate.evaluate_all_sources()
        self._disabled_sources: Set[str] = set(self.gate.get_disabled_sources())
        self._healthy_sources: Set[str] = self._get_healthy_sources()
    
    def _get_healthy_sources(self) -> Set[str]:
        """Get sources that are active or on probation."""
        healthy = set()
        for (source, asset_class), metrics in self.gate.metrics.items():
            if metrics.status in (SourceStatus.ACTIVE, SourceStatus.PROBATION, SourceStatus.NEW):
                if metrics.trades >= 5 or metrics.status == SourceStatus.NEW:
                    healthy.add(source)
        return healthy
    
    def filter_picks(self, picks: List[dict], verbose: bool = False) -> List[dict]:
        """
        Filter picks to only include those from healthy sources.
        
        Args:
            picks: List of pick dictionaries
            verbose: If True, print which picks are filtered
            
        Returns:
            Filtered list of picks
        """
        filtered = []
        filtered_count = 0
        
        for pick in picks:
            source = pick.get("source_system") or pick.get("source", "unknown")
            
            if source in self._disabled_sources:
                filtered_count += 1
                if verbose:
                    print(f"  [FILTERED] {source} - poor performance (WR < 35% or PF < 1.0)")
                continue
            
            filtered.append(pick)
        
        if verbose and filtered_count > 0:
            print(f"  Filtered {filtered_count} picks from disabled sources")
        
        return filtered
    
    def is_source_healthy(self, source: str) -> bool:
        """Check if a source is healthy (not disabled)."""
        return source not in self._disabled_sources
    
    def get_source_metrics(self, source: str) -> Optional[dict]:
        """Get metrics for a specific source."""
        for (src, asset_class), metrics in self.gate.metrics.items():
            if src == source:
                return {
                    "trades": metrics.trades,
                    "win_rate": metrics.win_rate,
                    "pnl_pct": metrics.pnl_pct,
                    "profit_factor": metrics.profit_factor,
                    "status": metrics.status.value,
                    "asset_classes": [asset_class]
                }
        return None
    
    def get_source_recommendations(self) -> dict:
        """Get recommendations for improving source coverage."""
        report = self.gate.get_quality_report()
        
        recommendations = {
            "disable": [],
            "add_sources": [],
            "investigate": []
        }
        
        for rec in report.get("recommendations", []):
            action = rec.get("action", "")
            if action == "disable":
                recommendations["disable"].append(rec)
            elif action == "add_sources":
                recommendations["add_sources"].append(rec)
        
        # Additional investigation recommendations
        for source, data in report.get("by_source", {}).items():
            if data.get("status") == "new" and data.get("trades", 0) < 5:
                recommendations["investigate"].append({
                    "source": source,
                    "reason": "Insufficient data to judge performance",
                    "trades": data.get("trades", 0)
                })
        
        return recommendations
    
    def get_missing_asset_classes(self) -> List[str]:
        """Get list of asset classes with no or poor coverage."""
        missing = []
        report = self.gate.get_quality_report()
        
        for ac, data in report.get("by_asset_class", {}).items():
            if data.get("trades", 0) < 50 or data.get("source_count", 0) < 1:
                missing.append(ac)
        
        return missing
    
    def get_active_sources(self) -> Dict[str, List[str]]:
        """Get active sources by asset class."""
        return self.gate.get_active_sources_by_asset_class()


# New source integrations for missing asset classes
# These are placeholder integrations that would need API keys

NEW_SOURCE_TEMPLATES = {
    "forex": {
        "fcsapi": {
            "name": "FCS API",
            "type": "forex_signals",
            "api_endpoint": "https://fcsapi.com/api/v3/",
            "assets": ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", "USDCHF"],
            "description": "Real-time forex data and signals"
        },
        "tradermade": {
            "name": "TraderMade",
            "type": "forex_signals", 
            "api_endpoint": "https://marketdata.tradermade.com/",
            "assets": ["EURUSD", "GBPUSD", "USDJPY"],
            "description": "Institutional-grade forex data"
        }
    },
    "equity": {
        "alpha_vantage": {
            "name": "Alpha Vantage",
            "type": "equity_signals",
            "api_endpoint": "https://www.alphavantage.co/query/",
            "assets": ["AAPL", "MSFT", "GOOGL", "NVDA", "TSLA", "AMZN", "META"],
            "description": "Stock signals and technical indicators"
        },
        "finnhub": {
            "name": "Finnhub",
            "type": "equity_signals",
            "api_endpoint": "https://finnhub.io/api/v1/",
            "assets": ["AAPL", "MSFT", "GOOGL", "NVDA"],
            "description": "Real-time stock prices and signals"
        }
    },
    "commodity": {
        "commoditysignal_ai": {
            "name": "CommoditySignal.ai",
            "type": "commodity_signals",
            "api_endpoint": "https://api.commoditysignal.ai/",
            "assets": ["GC=F", "SI=F", "CL=F", "ZC=F", "ZS=F"],
            "description": "AI-powered commodity futures signals"
        },
        "barchart": {
            "name": "Barchart OnDemand",
            "type": "commodity_signals",
            "api_endpoint": "https://api.barchartondemand.com/api/v1/",
            "assets": ["GC=F", "SI=F", "CL=F"],
            "description": "Commodity market data and signals"
        }
    },
    "futures": {
        "cme_direct": {
            "name": "CME Group",
            "type": "futures_signals",
            "api_endpoint": "https://www.cmegroup.com/data-api/",
            "assets": ["ES=F", "NQ=F", "YM=F", "RTY=F", "MES=F", "MNQ=F"],
            "description": "Direct futures market data from CME"
        },
        "databento": {
            "name": "Databento",
            "type": "futures_signals",
            "api_endpoint": "https://api.databento.com/v0/",
            "assets": ["ES=F", "NQ=F", "YM=F", "RTY=F"],
            "description": "Institutional futures market data"
        }
    }
}


def get_new_source_recommendations() -> dict:
    """Get recommendations for which new sources to add per asset class."""
    integration = SourceIntegration()
    missing = integration.get_missing_asset_classes()
    
    recommendations = {}
    for ac in missing:
        if ac in NEW_SOURCE_TEMPLATES:
            recommendations[ac] = NEW_SOURCE_TEMPLATES[ac]
    
    return recommendations


if __name__ == "__main__":
    # Demo usage
    integration = SourceIntegration()
    
    print("="*70)
    print("SOURCE INTEGRATION STATUS")
    print("="*70)
    
    print(f"\nDisabled Sources: {list(integration._disabled_sources)}")
    print(f"Healthy Sources: {list(integration._healthy_sources)}")
    print(f"Missing Asset Classes: {integration.get_missing_asset_classes()}")
    
    print(f"\nSource Recommendations:")
    recs = integration.get_source_recommendations()
    for category, items in recs.items():
        if items:
            print(f"  {category}: {len(items)} items")
    
    print(f"\nNew Source Templates Available:")
    for ac, sources in NEW_SOURCE_TEMPLATES.items():
        print(f"  {ac}: {list(sources.keys())}")