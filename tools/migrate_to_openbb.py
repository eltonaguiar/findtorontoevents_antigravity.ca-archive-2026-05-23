#!/usr/bin/env python3
"""
Migration script to help transition from direct API usage to OpenBB.

This script:
1. Scans codebase for yfinance/CCXT usage
2. Identifies migration candidates
3. Generates OpenBB equivalent code
4. Creates compatibility wrappers
"""

import ast
import re
from pathlib import Path
from typing import Dict, List, Set, Tuple
from dataclasses import dataclass


@dataclass
class APICall:
    """Represents an API call found in the codebase."""
    file_path: str
    line_number: int
    api_type: str  # 'yfinance', 'ccxt', 'binance_direct'
    call_type: str  # 'price', 'ohlcv', 'news', etc.
    symbol: str = None
    

class CodebaseScanner:
    """Scan codebase for API usage patterns."""
    
    def __init__(self, root_path: str = "."):
        self.root = Path(root_path)
        self.findings: List[APICall] = []
        
    def scan(self) -> List[APICall]:
        """Scan Python files for API usage."""
        print("Scanning codebase for API usage...")
        
        python_files = list(self.root.rglob("*.py"))
        print(f"Found {len(python_files)} Python files")
        
        for file_path in python_files:
            if 'venv' in str(file_path) or '__pycache__' in str(file_path):
                continue
            self._scan_file(file_path)
        
        return self.findings
    
    def _scan_file(self, file_path: Path):
        """Scan a single file for API patterns."""
        try:
            content = file_path.read_text(encoding='utf-8', errors='ignore')
            lines = content.split('\n')
            
            for line_num, line in enumerate(lines, 1):
                # yfinance patterns
                if 'yfinance' in line or 'yf.' in line:
                    if any(x in line for x in ['download', 'Ticker', 'history']):
                        self.findings.append(APICall(
                            file_path=str(file_path),
                            line_number=line_num,
                            api_type='yfinance',
                            call_type=self._detect_call_type(line)
                        ))
                
                # CCXT patterns
                if 'ccxt' in line:
                    if any(x in line for x in ['fetch_ohlcv', 'fetch_ticker']):
                        self.findings.append(APICall(
                            file_path=str(file_path),
                            line_number=line_num,
                            api_type='ccxt',
                            call_type=self._detect_call_type(line)
                        ))
                
                # Direct Binance API
                if 'binance.com/api' in line:
                    self.findings.append(APICall(
                        file_path=str(file_path),
                        line_number=line_num,
                        api_type='binance_direct',
                        call_type=self._detect_call_type(line)
                    ))
                    
        except Exception as e:
            print(f"Warning: Could not read {file_path}: {e}")
    
    def _detect_call_type(self, line: str) -> str:
        """Detect what type of data is being fetched."""
        line_lower = line.lower()
        if any(x in line_lower for x in ['klines', 'ohlcv', 'candle']):
            return 'ohlcv'
        elif any(x in line_lower for x in ['price', 'ticker']):
            return 'price'
        elif any(x in line_lower for x in ['news', 'sentiment']):
            return 'news'
        elif any(x in line_lower for x in ['volume', '24hr']):
            return 'volume'
        return 'unknown'
    
    def generate_report(self) -> str:
        """Generate migration report."""
        if not self.findings:
            return "No API calls found."
        
        # Group by API type
        by_api: Dict[str, List[APICall]] = {}
        for finding in self.findings:
            by_api.setdefault(finding.api_type, []).append(finding)
        
        report = []
        report.append("="*60)
        report.append("CODEBASE API USAGE REPORT")
        report.append("="*60)
        report.append(f"\nTotal API calls found: {len(self.findings)}\n")
        
        for api_type, calls in sorted(by_api.items()):
            report.append(f"\n{api_type.upper()}: {len(calls)} calls")
            report.append("-" * 40)
            
            # Group by file
            by_file: Dict[str, List[APICall]] = {}
            for call in calls:
                by_file.setdefault(call.file_path, []).append(call)
            
            for file_path, file_calls in sorted(by_file.items()):
                report.append(f"\n  {file_path}")
                for call in file_calls[:3]:  # Show first 3
                    report.append(f"    Line {call.line_number}: {call.call_type}")
                if len(file_calls) > 3:
                    report.append(f"    ... and {len(file_calls) - 3} more")
        
        return '\n'.join(report)


class OpenBBMigrationHelper:
    """Generate OpenBB equivalent code."""
    
    MAPPINGS = {
        'yfinance': {
            'crypto': {
                'import': 'from openbb import obb',
                'ohlcv': 'obb.crypto.price.historical(symbol="{symbol}", start_date="{start}", end_date="{end}", interval="{interval}")',
                'price': 'obb.crypto.price.quote(symbol="{symbol}")',
            },
            'equity': {
                'import': 'from openbb import obb',
                'ohlcv': 'obb.equity.price.historical(symbol="{symbol}", start_date="{start}", end_date="{end}", interval="{interval}")',
                'price': 'obb.equity.price.quote(symbol="{symbol}")',
                'news': 'obb.news.company(symbol="{symbol}")',
            }
        },
        'ccxt': {
            'crypto': {
                'import': 'from openbb import obb',
                'ohlcv': 'obb.crypto.price.historical(symbol="{symbol}", provider="ccxt")',
                'price': 'obb.crypto.price.quote(symbol="{symbol}", provider="ccxt")',
            }
        }
    }
    
    def generate_wrapper(self, api_type: str, asset_class: str, call_type: str) -> str:
        """Generate OpenBB wrapper code."""
        mapping = self.MAPPINGS.get(api_type, {}).get(asset_class, {})
        template = mapping.get(call_type, '# No direct mapping available')
        
        wrapper = f'''"""
OpenBB wrapper for {api_type} {call_type} calls.

Original: {api_type}
Migrated: OpenBB
"""

from openbb import obb
import pandas as pd
from datetime import datetime, timedelta


def fetch_{call_type}_{asset_class}(
    symbol: str,
    start_date: str = None,
    end_date: str = None,
    interval: str = "1d"
) -> pd.DataFrame:
    """
    Fetch {call_type} data using OpenBB.
    
    Args:
        symbol: Trading symbol
        start_date: Start date (YYYY-MM-DD)
        end_date: End date (YYYY-MM-DD)
        interval: Data interval (1d, 1h, etc.)
    
    Returns:
        DataFrame with OHLCV data
    """
    if end_date is None:
        end_date = datetime.now().strftime("%Y-%m-%d")
    if start_date is None:
        start = datetime.now() - timedelta(days=30)
        start_date = start.strftime("%Y-%m-%d")
    
    try:
        data = {template}
        return data.to_df()
    except Exception as e:
        print(f"OpenBB fetch failed: {{e}}")
        return pd.DataFrame()
'''
        return wrapper
    
    def generate_migration_guide(self) -> str:
        """Generate comprehensive migration guide."""
        guide = '''# OpenBB Migration Guide

## Quick Reference

### yfinance → OpenBB

| Operation | yfinance | OpenBB |
|-----------|----------|--------|
| Crypto OHLCV | `yf.download("BTC-USD")` | `obb.crypto.price.historical("BTCUSD")` |
| Equity OHLCV | `yf.download("AAPL")` | `obb.equity.price.historical("AAPL")` |
| News | N/A | `obb.news.company("AAPL")` |
| Fundamentals | `ticker.info` | `obb.equity.fundamental.income("AAPL")` |

### CCXT → OpenBB

| Operation | CCXT | OpenBB |
|-----------|------|--------|
| OHLCV | `exchange.fetch_ohlcv()` | `obb.crypto.price.historical()` |
| Ticker | `exchange.fetch_ticker()` | `obb.crypto.price.quote()` |

## Benefits of Migration

1. **Unified API**: One interface for 100+ data sources
2. **Provider Failover**: Automatic fallback if one source fails
3. **Standardized Output**: Consistent DataFrame format
4. **Extended Data**: Access to alternative data sources
5. **Active Development**: Regular updates and new features

## Migration Steps

1. **Install OpenBB**: `pip install openbb`
2. **Test Current Code**: Ensure existing functionality works
3. **Identify Hotspots**: Use this scanner to find API calls
4. **Create Wrappers**: Use generated wrapper functions
5. **Gradual Migration**: Replace one module at a time
6. **Validate**: Compare outputs between old and new

## Provider Configuration

OpenBB supports multiple providers per asset class:

```python
from openbb import obb

# Crypto providers: yfinance, ccxt, binance, etc.
obb.crypto.price.historical("BTCUSD", provider="ccxt")

# Equity providers: yfinance, fmp, polygon, etc.
obb.equity.price.historical("AAPL", provider="fmp")
```

## Error Handling

```python
try:
    data = obb.crypto.price.historical("BTCUSD")
    df = data.to_df()
except Exception as e:
    # Fallback to yfinance
    import yfinance as yf
    df = yf.download("BTC-USD")
```
'''
        return guide


def main():
    """Main migration helper."""
    print("OpenBB Migration Helper")
    print("="*60)
    
    # Scan codebase
    scanner = CodebaseScanner()
    findings = scanner.scan()
    
    # Print report
    print(scanner.generate_report())
    
    # Generate migration files
    helper = OpenBBMigrationHelper()
    
    # Create wrappers directory
    wrappers_dir = Path("data_providers/openbb_wrappers")
    wrappers_dir.mkdir(exist_ok=True)
    
    # Generate wrapper files
    print("\n" + "="*60)
    print("GENERATING WRAPPER FILES")
    print("="*60)
    
    wrappers = [
        ('yfinance', 'crypto', 'ohlcv'),
        ('yfinance', 'equity', 'ohlcv'),
        ('yfinance', 'equity', 'news'),
        ('ccxt', 'crypto', 'ohlcv'),
    ]
    
    for api_type, asset_class, call_type in wrappers:
        wrapper_code = helper.generate_wrapper(api_type, asset_class, call_type)
        filename = f"{api_type}_to_openbb_{asset_class}_{call_type}.py"
        filepath = wrappers_dir / filename
        filepath.write_text(wrapper_code)
        print(f"Created: {filepath}")
    
    # Generate migration guide
    guide_path = Path("OPENBB_MIGRATION_GUIDE.md")
    guide_path.write_text(helper.generate_migration_guide())
    print(f"\nCreated: {guide_path}")
    
    print("\n" + "="*60)
    print("NEXT STEPS")
    print("="*60)
    print("1. Review the API usage report above")
    print("2. Check generated wrappers in data_providers/openbb_wrappers/")
    print("3. Read OPENBB_MIGRATION_GUIDE.md")
    print("4. Start with non-critical modules for migration")
    print("5. Test thoroughly before replacing production code")


if __name__ == "__main__":
    main()
