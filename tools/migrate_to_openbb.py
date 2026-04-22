#!/usr/bin/env python3
"""
Migration script to transition from current data providers to OpenBB.

This script helps migrate existing code that uses CCXT and other data providers
to use the unified OpenBB data provider interface.
"""

import os
import re
import ast
import logging
from pathlib import Path
from typing import Dict, List, Set

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DataProviderMigrator:
    """
    Tool to migrate existing data provider code to OpenBB.
    """
    
    def __init__(self, project_root: str = "."):
        self.project_root = Path(project_root)
        self.ccxt_patterns = [
            r"import ccxt",
            r"from ccxt",
            r"ccxt\.[a-zA-Z_]+\(\)",
            r"exchange\.fetch_ohlcv",
            r"exchange\.fetch_ticker",
            r"exchange\.fetch_order_book"
        ]
        
        self.yfinance_patterns = [
            r"import yfinance",
            r"from yfinance",
            r"yf\.download",
            r"yfinance\.download"
        ]
        
        self.other_provider_patterns = [
            r"akshare",
            r"tushare", 
            r"alpha_vantage",
            r"polygon"
        ]
    
    def find_files_using_providers(self) -> List[Path]:
        """Find files that use existing data providers."""
        python_files = list(self.project_root.rglob("*.py"))
        
        files_with_providers = []
        
        for file_path in python_files:
            try:
                content = file_path.read_text(encoding='utf-8')
                
                # Check for any provider patterns
                patterns = self.ccxt_patterns + self.yfinance_patterns + self.other_provider_patterns
                
                for pattern in patterns:
                    if re.search(pattern, content):
                        files_with_providers.append(file_path)
                        break
                        
            except Exception as e:
                logger.warning(f"Could not read {file_path}: {e}")
        
        return files_with_providers
    
    def analyze_file_usage(self, file_path: Path) -> Dict[str, List[str]]:
        """Analyze how a file uses data providers."""
        content = file_path.read_text(encoding='utf-8')
        
        usage = {
            "ccxt": [],
            "yfinance": [],
            "other": [],
            "imports": []
        }
        
        # Find imports
        import_lines = re.findall(r"^(import|from)\s+([a-zA-Z0-9_]+)", content, re.MULTILINE)
        for imp_type, module in import_lines:
            if module in ["ccxt", "yfinance", "akshare", "tushare", "alpha_vantage", "polygon"]:
                usage["imports"].append(f"{imp_type} {module}")
        
        # Find CCXT usage
        for pattern in self.ccxt_patterns:
            matches = re.findall(pattern, content)
            usage["ccxt"].extend(matches)
        
        # Find yfinance usage  
        for pattern in self.yfinance_patterns:
            matches = re.findall(pattern, content)
            usage["yfinance"].extend(matches)
        
        # Find other providers
        for pattern in self.other_provider_patterns:
            matches = re.findall(pattern, content)
            usage["other"].extend(matches)
        
        return usage
    
    def generate_migration_report(self) -> str:
        """Generate a comprehensive migration report."""
        files = self.find_files_using_providers()
        
        report = ["# Data Provider Migration Report", "",]
        report.append(f"Found {len(files)} files using existing data providers:")
        report.append("")
        
        total_ccxt = 0
        total_yfinance = 0
        total_other = 0
        
        for file_path in files:
            relative_path = file_path.relative_to(self.project_root)
            usage = self.analyze_file_usage(file_path)
            
            report.append(f"## {relative_path}")
            
            if usage["imports"]:
                report.append("**Imports:**")
                for imp in usage["imports"]:
                    report.append(f"- {imp}")
            
            if usage["ccxt"]:
                report.append("**CCXT Usage:**")
                for usage_line in set(usage["ccxt"]):
                    report.append(f"- `{usage_line}`")
                total_ccxt += len(usage["ccxt"])
            
            if usage["yfinance"]:
                report.append("**yfinance Usage:**")
                for usage_line in set(usage["yfinance"]):
                    report.append(f"- `{usage_line}`")
                total_yfinance += len(usage["yfinance"])
            
            if usage["other"]:
                report.append("**Other Providers:**")
                for usage_line in set(usage["other"]):
                    report.append(f"- `{usage_line}`")
                total_other += len(usage["other"])
            
            report.append("")
        
        # Summary
        report.append("## Migration Summary")
        report.append(f"- Total files to migrate: {len(files)}")
        report.append(f"- CCXT usage patterns: {total_ccxt}")
        report.append(f"- yfinance usage patterns: {total_yfinance}")
        report.append(f"- Other provider patterns: {total_other}")
        report.append("")
        
        # Migration recommendations
        report.append("## Migration Recommendations")
        report.append("")
        report.append("### 1. Import Replacement")
        report.append("Replace:")
        report.append("```python")
        report.append("import ccxt")
        report.append("import yfinance as yf")
        report.append("```")
        report.append("With:")
        report.append("```python")
        report.append("from data_providers.openbb_provider import get_openbb_provider")
        report.append("```")
        report.append("")
        
        report.append("### 2. CCXT Migration Examples")
        report.append("Replace CCXT code:")
        report.append("```python")
        report.append("exchange = ccxt.binance()")
        report.append("ohlcv = exchange.fetch_ohlcv('BTC/USDT', '1h')")
        report.append("```")
        report.append("With OpenBB:")
        report.append("```python")
        report.append("provider = get_openbb_provider()")
        report.append("ohlcv = provider.get_ohlcv('BTCUSD', 'crypto', '1h', provider='yfinance')")
        report.append("```")
        report.append("")
        
        report.append("### 3. yfinance Migration Examples")
        report.append("Replace yfinance code:")
        report.append("```python")
        report.append("data = yf.download('AAPL', period='1mo', interval='1d')")
        report.append("```")
        report.append("With OpenBB:")
        report.append("```python")
        report.append("provider = get_openbb_provider()")
        report.append("data = provider.get_ohlcv('AAPL', 'equity', '1d', provider='yfinance')")
        report.append("```")
        report.append("")
        
        report.append("### 4. Additional Benefits")
        report.append("- Unified interface across 100+ data sources")
        report.append("- Built-in failover between providers")
        report.append("- News and sentiment data integration")
        report.append("- Technical indicators support")
        report.append("- Multiple provider comparison")
        
        return "\n".join(report)
    
    def create_migration_plan(self, output_file: str = "MIGRATION_PLAN.md") -> None:
        """Create a detailed migration plan document."""
        report = self.generate_migration_report()
        
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(report)
        
        logger.info(f"Migration plan saved to {output_file}")

def main():
    """Main function to run migration analysis."""
    print("=" * 60)
    print("DATA PROVIDER MIGRATION ANALYSIS")
    print("=" * 60)
    
    migrator = DataProviderMigrator()
    
    # Find files using providers
    files = migrator.find_files_using_providers()
    print(f"Found {len(files)} files using data providers:")
    
    for file_path in files:
        print(f"  - {file_path.relative_to('.')}")
    
    # Generate migration plan
    migrator.create_migration_plan()
    
    print("\n" + "=" * 60)
    print("✓ Migration analysis completed!")
    print("✓ Review MIGRATION_PLAN.md for detailed instructions")
    print("=" * 60)
    print("\nNext steps:")
    print("1. Install OpenBB: python tools/install_trading_tools.py")
    print("2. Test OpenBB provider: python data_providers/openbb_provider.py")
    print("3. Begin migrating files according to the plan")

if __name__ == "__main__":
    main()
