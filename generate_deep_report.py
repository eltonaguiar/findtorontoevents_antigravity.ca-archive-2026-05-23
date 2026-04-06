import json
import pandas as pd
import numpy as np
import os

def generate_deep_edge_report(file_path):
    if not os.path.exists(file_path):
        print(f"File {file_path} not found.")
        return

    with open(file_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    df = pd.DataFrame(data)
    
    # Categorize
    if 'asset_class' not in df.columns:
        df['asset_class'] = 'CRYPTO'
        if 'symbol' in df.columns:
            df.loc[df['symbol'].str.contains('-USD|AAPL|TSLA|SPY|QQQ|EUR|GBP|JPY|GLD'), 'asset_class'] = 'NON-CRYPTO'
            df.loc[df['symbol'].str.contains('EUR|GBP|JPY|USD='), 'asset_class'] = 'FOREX'
            df.loc[df['symbol'].str.contains('AAPL|TSLA|NVDA|SPY|QQQ|IWM'), 'asset_class'] = 'EQUITY'
            df.loc[df['symbol'].str.contains('GLD|SLV|USO|CPER'), 'asset_class'] = 'COMMODITY'

    # Pre-process
    numeric_cols = ['pnl_pct', 'elite_score', 'ml_composite_score', 'method_a_score', 'confidence', 'trust_score', 'score']
    for c in numeric_cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors='coerce').fillna(0)
    
    report_md = "# Deeper Edge & Flaw Analysis (Asset-Class Specific)\n\n"
    
    for asset, group in df.groupby('asset_class'):
        report_md += f"## Analysis: {asset} (n={len(group)})\n\n"
        
        # Performance
        avg_pnl = group['pnl_pct'].mean()
        win_rate = (group['pnl_pct'] > 0).mean() * 100
        report_md += f"*   **Performance**: Avg PnL: {avg_pnl:.4f}% | Win Rate: {win_rate:.2f}%\n"
        
        # Scoring Correlation
        avail_scores = [c for c in numeric_cols if c in group.columns and c != 'pnl_pct']
        if avail_scores:
            corrs = group[['pnl_pct'] + avail_scores].corr()['pnl_pct'].sort_values(ascending=False).drop('pnl_pct')
            report_md += "*   **Scoring Correlation**:\n"
            for score, corr in corrs.items():
                status = "✅ PASS" if corr > 0.3 else ("⚠️ WEAK" if corr > 0.05 else "❌ BROKEN")
                if corr < 0: status = "⛔ INVERSE"
                report_md += f"    *   `{score}`: {corr:.4f} ({status})\n"
            
            # Find the best score for this asset
            best_score = corrs.idxmax()
            report_md += f"*   **Best Scoring Engine for {asset}**: `{best_score}`\n"

        # Strategy Insight
        if 'strategy' in group.columns:
            strat_stats = group.groupby('strategy')['pnl_pct'].agg(['count', 'mean', 'sum']).sort_values('sum', ascending=False)
            report_md += "*   **High-Alpha Edge Strategies**:\n"
            for strat, row in strat_stats.head(3).iterrows():
                report_md += f"    *   `{strat}`: {row['mean']:.2f}% avg over {row['count']} trades\n"
            
            report_md += "*   **Toxic Flaw Strategies (Quarantine candidates)**:\n"
            for strat, row in strat_stats.tail(3).iterrows():
                report_md += f"    *   `{strat}`: {row['mean']:.2f}% avg over {row['count']} trades\n"
        
        report_md += "\n---\n\n"

    # Save Markdown report
    with open('e:/findtorontoevents_antigravity.ca/DEEP_EDGE_FLAW_ANALYSIS.md', 'w') as f:
        f.write(report_md)
    print(f"Report saved to DEEP_EDGE_FLAW_ANALYSIS.md")

if __name__ == "__main__":
    target = 'e:/findtorontoevents_antigravity.ca/audit_trail/data/universal_resolved_picks.json'
    generate_deep_edge_report(target)
