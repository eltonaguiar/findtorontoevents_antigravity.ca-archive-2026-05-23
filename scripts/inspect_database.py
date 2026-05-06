#!/usr/bin/env python3
"""
Database Inspector for ejaguiar1_stocks and ejaguiar1_backtests
Once the SQL dump finishes downloading, this script can extract and analyze key tables.

Usage:
    python scripts/inspect_database.py --dump-path "C:/Users/zerou/Downloads/10_123_0_33 (4).sql" --analyze

Author: Hermes Agent
Date: 2026-05-08
"""

import os
import sys
import re
import argparse
from collections import defaultdict
from typing import Dict, List, Optional


class DatabaseInspector:
    """Inspector for large SQL dump files."""
    
    def __init__(self, dump_path: str):
        self.dump_path = dump_path
        self.tables = {}
        self.table_counts = defaultdict(int)
        
    def check_file_status(self) -> bool:
        """Check if the SQL dump file exists and is complete."""
        if not os.path.exists(self.dump_path):
            print(f"✗ Database dump not found: {self.dump_path}")
            return False
            
        size = os.path.getsize(self.dump_path)
        print(f"✓ Database dump found")
        print(f"  Path: {self.dump_path}")
        print(f"  Size: {size / (1024**3):.2f} GB ({size:,} bytes)")
        
        # Check if still being downloaded (crdownload extension)
        if '.crdownload' in self.dump_path:
            print(f"  ⚠ Warning: File appears to still be downloading (.crdownload extension)")
            return False
            
        return True
    
    def extract_table_schema(self, max_lines: int = 50000) -> Dict[str, Dict]:
        """Extract table schemas from SQL dump."""
        print(f"\n🔍 Scanning dump file for table schemas (first {max_lines:,} lines)...")
        
        tables = {}
        current_table = None
        
        try:
            with open(self.dump_path, 'r', encoding='utf-8', errors='ignore') as f:
                for i, line in enumerate(f):
                    if i >= max_lines:
                        break
                        
                    # Detect CREATE TABLE statements
                    if 'CREATE TABLE' in line.upper():
                        match = re.search(r'`(\w+)`', line)
                        if match:
                            current_table = match.group(1)
                            tables[current_table] = {
                                'schema_line': i,
                                'columns': [],
                                'estimated_rows': 0
                            }
                    
                    # Capture column definitions
                    elif current_table and '`' in line and 'PRIMARY' not in line.upper():
                        col_match = re.search(r'`(\w+)`\s+(\w+)', line)
                        if col_match:
                            tables[current_table]['columns'].append({
                                'name': col_match.group(1),
                                'type': col_match.group(2)
                            })
        except Exception as e:
            print(f"  Error scanning: {e}")
            
        self.tables = tables
        print(f"  Found {len(tables)} tables")
        return tables
    
    def estimate_row_counts(self, sample_size: int = 100000) -> Dict[str, int]:
        """Estimate row counts by sampling INSERT statements."""
        print(f"\n📊 Estimating row counts (sampling {sample_size:,} lines)...")
        
        counts = defaultdict(int)
        
        try:
            with open(self.dump_path, 'r', encoding='utf-8', errors='ignore') as f:
                for i, line in enumerate(f):
                    if i >= sample_size:
                        break
                        
                    if 'INSERT INTO `' in line:
                        match = re.search(r'INSERT INTO `(\w+)`', line)
                        if match:
                            table = match.group(1)
                            counts[table] += 1
        except Exception as e:
            print(f"  Error counting: {e}")
            
        self.table_counts = dict(counts)
        return dict(counts)
    
    def find_relevant_tables(self) -> List[str]:
        """Find tables related to trading/backtests."""
        keywords = [
            'backtest', 'trade', 'pick', 'signal', 'strategy', 'algorithm',
            'position', 'order', 'order_history', 'trade_history', 'pnl',
            'performance', 'metrics', 'analytics'
        ]
        
        relevant = []
        for table_name in self.tables.keys():
            name_lower = table_name.lower()
            if any(kw in name_lower for kw in keywords):
                relevant.append(table_name)
                
        return relevant
    
    def print_table_summary(self):
        """Print summary of discovered tables."""
        print("\n" + "="*80)
        print("DATABASE TABLE SUMMARY")
        print("="*80)
        
        if not self.tables:
            print("  No tables found (dump may be incomplete or scanning limit reached)")
            return
        
        # Group by likely purpose
        trading_tables = []
        backtest_tables = []
        other_tables = []
        
        for name in self.tables.keys():
            name_lower = name.lower()
            if any(kw in name_lower for kw in ['backtest', 'test_']):
                backtest_tables.append(name)
            elif any(kw in name_lower for kw in ['trade', 'pick', 'signal', 'strategy', 'position', 'order']):
                trading_tables.append(name)
            else:
                other_tables.append(name)
        
        if trading_tables:
            print(f"\n📈 TRADING TABLES ({len(trading_tables)}):")
            for t in sorted(trading_tables)[:20]:
                col_count = len(self.tables[t]['columns'])
                row_estimate = self.table_counts.get(t, 'N/A')
                print(f"  - {t}: {col_count} cols, ~{row_estimate} rows")
        
        if backtest_tables:
            print(f"\n🧪 BACKTEST TABLES ({len(backtest_tables)}):")
            for t in sorted(backtest_tables)[:20]:
                col_count = len(self.tables[t]['columns'])
                print(f"  - {t}: {col_count} cols")
        
        if other_tables:
            print(f"\n📁 OTHER TABLES ({len(other_tables)}, showing first 10):")
            for t in sorted(other_tables)[:10]:
                col_count = len(self.tables[t]['columns'])
                print(f"  - {t}: {col_count} cols")
    
    def compare_with_json_data(self, closed_picks_path: str = 'alpha_engine/data/closed_picks.json'):
        """Compare database structure with JSON pick data."""
        print("\n" + "="*80)
        print("JSON vs DATABASE COMPARISON")
        print("="*80)
        
        # Load JSON data
        try:
            import json
            with open(closed_picks_path) as f:
                json_picks = json.load(f)
            print(f"✓ JSON picks: {len(json_picks)} records")
            
            # Analyze JSON fields
            if json_picks:
                sample = json_picks[0]
                print(f"\n📋 JSON fields (from sample record):")
                for field, value in sorted(sample.items()):
                    print(f"  - {field}: {type(value).__name__}")
                    
        except Exception as e:
            print(f"✗ Could not load JSON: {e}")
    
    def generate_inspection_report(self, output_path: str = 'audit_trail/db_inspection_report.json'):
        """Generate JSON report of findings."""
        import json
        
        report = {
            'dump_path': self.dump_path,
            'dump_size_gb': os.path.getsize(self.dump_path) / (1024**3) if os.path.exists(self.dump_path) else 0,
            'tables_discovered': len(self.tables),
            'trading_related_tables': self.find_relevant_tables(),
            'table_schemas': {
                name: {
                    'columns': [c['name'] for c in data['columns']],
                    'estimated_rows': self.table_counts.get(name, 0)
                }
                for name, data in self.tables.items()
            }
        }
        
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, 'w') as f:
            json.dump(report, f, indent=2)
        
        print(f"\n✓ Inspection report saved to: {output_path}")
        return output_path
    
    def run(self) -> bool:
        """Run full inspection."""
        print("="*80)
        print("DATABASE INSPECTOR")
        print("Target: ejaguiar1_stocks & ejaguiar1_backtests")
        print("="*80)
        
        if not self.check_file_status():
            return False
        
        self.extract_table_schema()
        self.estimate_row_counts()
        self.print_table_summary()
        self.compare_with_json_data()
        
        report_path = self.generate_inspection_report()
        
        print("\n" + "="*80)
        print("INSPECTION COMPLETE")
        print("="*80)
        print(f"Next steps:")
        print(f"  1. If database is still downloading, wait and re-run")
        print(f"  2. To import to MySQL: mysql -u USER -p ejaguiar1_stocks < dump.sql")
        print(f"  3. Report saved to: {report_path}")
        
        return True


def main():
    parser = argparse.ArgumentParser(description='Inspect large SQL database dumps')
    parser.add_argument('--dump-path', type=str, 
                       default="C:/Users/zerou/Downloads/10_123_0_33 (4).sql",
                       help='Path to SQL dump file')
    parser.add_argument('--analyze', action='store_true', help='Run full analysis')
    
    args = parser.parse_args()
    
    # Check WSL path translation
    if 'C:/' in args.dump_path or 'C:\\\\' in args.dump_path:
        # Convert Windows path to WSL
        wsl_path = args.dump_path.replace('C:/', '/mnt/c/').replace('C:\\\\', '/mnt/c/').replace('\\\\', '/')
        print(f"Converting Windows path to WSL: {wsl_path}")
        if os.path.exists(wsl_path):
            args.dump_path = wsl_path
    
    inspector = DatabaseInspector(args.dump_path)
    success = inspector.run()
    
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
