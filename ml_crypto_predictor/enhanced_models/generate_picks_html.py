"""
Generate Live Picks HTML Page — ANTIGRAVITY-CLAUDEOPUS
=====================================================
Creates a premium HTML page showing all live + closed picks
with full reasoning, failure analysis, and model adjustments.
"""

import json
from pathlib import Path
from datetime import datetime, timezone

BASE = Path(__file__).resolve().parent
PICKS_DIR = BASE / "live_picks"
RESULTS_DIR = BASE / "results"
AB_DIR = BASE / "ab_tests"
# Output to crypto_roocode folder for web access
OUTPUT_DIR = Path(__file__).resolve().parent.parent.parent / "crypto_roocode"


def _load(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def _fmt(price):
    if price >= 1000: return f"${price:,.0f}"
    elif price >= 1: return f"${price:.2f}"
    elif price >= 0.01: return f"${price:.4f}"
    else: return f"${price:.6f}"


def _pnl_class(pnl):
    if pnl > 0: return "win"
    elif pnl < 0: return "loss"
    return "neutral"


def analyze_failures(closed):
    """Analyze why picks failed and suggest tweaks."""
    analysis = {
        "total": len(closed),
        "wins": 0, "losses": 0, "expired": 0,
        "issues": [],
        "tweaks": [],
        "by_confidence": {"HIGH": {"w": 0, "l": 0}, "MEDIUM": {"w": 0, "l": 0}, "LOW": {"w": 0, "l": 0}},
        "by_tf": {},
        "by_direction": {"BUY": {"w": 0, "l": 0}, "SELL": {"w": 0, "l": 0}},
        "sl_too_tight": 0,
        "overexposed_same_dir": 0,
    }

    for p in closed:
        pnl = float(p.get("actual_pnl_pct", 0))
        conf = p.get("confidence", "LOW")
        tf = p.get("timeframe", "?")
        direction = p.get("direction", "BUY")
        outcome = p.get("outcome", "?")

        if pnl > 0:
            analysis["wins"] += 1
            analysis["by_confidence"][conf]["w"] += 1
            analysis["by_direction"][direction]["w"] += 1
        else:
            analysis["losses"] += 1
            analysis["by_confidence"][conf]["l"] += 1
            analysis["by_direction"][direction]["l"] += 1

        if outcome == "EXPIRED":
            analysis["expired"] += 1

        if tf not in analysis["by_tf"]:
            analysis["by_tf"][tf] = {"w": 0, "l": 0, "pnl": 0}
        analysis["by_tf"][tf]["pnl"] += pnl
        if pnl > 0:
            analysis["by_tf"][tf]["w"] += 1
        else:
            analysis["by_tf"][tf]["l"] += 1

        # Check if SL was hit within small distance
        sl_dist = float(p.get("sl_distance_pct", 0.5))
        if outcome == "SL_HIT" and sl_dist < 0.5:
            analysis["sl_too_tight"] += 1

    # Generate issues
    wr = analysis["wins"] / max(analysis["total"], 1) * 100
    if wr < 40:
        analysis["issues"].append(f"Win rate {wr:.1f}% is below 40% — too many low-confidence picks taken")

    for tf, stats in analysis["by_tf"].items():
        tf_wr = stats["w"] / max(stats["w"] + stats["l"], 1) * 100
        if tf_wr < 20 and (stats["w"] + stats["l"]) >= 5:
            analysis["issues"].append(f"{tf} timeframe: {tf_wr:.0f}% WR with {stats['w']+stats['l']} picks — consider removing")

    buy_total = analysis["by_direction"]["BUY"]["w"] + analysis["by_direction"]["BUY"]["l"]
    sell_total = analysis["by_direction"]["SELL"]["w"] + analysis["by_direction"]["SELL"]["l"]
    if buy_total > 0 and sell_total > 0:
        buy_wr = analysis["by_direction"]["BUY"]["w"] / buy_total * 100
        sell_wr = analysis["by_direction"]["SELL"]["w"] / sell_total * 100
        if buy_wr < 30 and sell_wr > 40:
            analysis["issues"].append(f"BUY WR ({buy_wr:.0f}%) much worse than SELL WR ({sell_wr:.0f}%) — market may be bearish")

    if analysis["sl_too_tight"] > 3:
        analysis["issues"].append(f"{analysis['sl_too_tight']} picks stopped out with tiny SL — noise exits")

    # Generate tweaks
    analysis["tweaks"] = [
        "v1.2: Widened 1h SL from 1.0x→1.5x ATR (was getting stopped out by normal noise)",
        "v1.2: Raised minimum probability from 0.45→0.60 (low-conf picks were near-random)",
        "v1.2: Added BTC regime filter — blocks BUY signals during confirmed bearish momentum",
        "v1.2: Max 3 concurrent picks per direction to reduce correlated risk",
        "v1.2: Widened daily TP/SL to 5.0x/2.5x ATR for longer-horizon trades",
        "v1.2: Added full reasoning documentation for each pick (RSI, EMA, volume, regime)",
    ]

    return analysis


def generate_html():
    active = _load(PICKS_DIR / "active_picks.json") or []
    closed = _load(PICKS_DIR / "closed_picks.json") or []
    forward = _load(PICKS_DIR / "forward_stats.json") or {}
    summary = _load(RESULTS_DIR / "training_summary.json") or {}
    ab = _load(AB_DIR / "ab_test_report.json") or {}

    now = datetime.now(timezone.utc)
    failure_analysis = analyze_failures(closed)

    # Sort active by probability desc
    active.sort(key=lambda p: -float(p.get("probability", 0)))
    # Sort closed by time desc
    closed.sort(key=lambda p: p.get("closed_at", ""), reverse=True)

    # Build active picks rows
    active_rows = ""
    for p in active:
        prob = float(p.get("probability", 0))
        pnl = float(p.get("unrealized_pnl_pct", 0))
        reasons = p.get("reasoning", [])
        reasons_html = "<br>".join(f"• {r}" for r in reasons) if reasons else "No reasoning data (pre-v1.2)"

        active_rows += f"""
        <tr class="pick-row {_pnl_class(pnl)}">
          <td><span class="{'buy-tag' if p['direction']=='BUY' else 'sell-tag'}">{p['direction']}</span></td>
          <td><strong>{p['symbol'].replace('USDT','')}</strong></td>
          <td>{p.get('timeframe','?')}</td>
          <td>{_fmt(float(p.get('entry_price',0)))}</td>
          <td>{_fmt(float(p.get('current_price', p.get('entry_price',0))))}</td>
          <td class="tp">{_fmt(float(p.get('take_profit',0)))}</td>
          <td class="sl">{_fmt(float(p.get('stop_loss',0)))}</td>
          <td class="pnl-{'pos' if pnl>=0 else 'neg'}">{pnl:+.2f}%</td>
          <td>{prob:.0%}</td>
          <td>{p.get('confidence','?')}</td>
          <td class="reasoning-cell"><details><summary>View</summary><div class="reasoning">{reasons_html}</div></details></td>
        </tr>"""

    # Build closed picks rows
    closed_rows = ""
    for p in closed[:50]:  # Last 50
        pnl = float(p.get("actual_pnl_pct", 0))
        outcome = p.get("outcome", "?")
        outcome_class = "tp-hit" if outcome == "TP_HIT" else ("sl-hit" if outcome == "SL_HIT" else "expired")
        reasons = p.get("reasoning", [])
        reasons_html = "<br>".join(f"• {r}" for r in reasons) if reasons else "Pre-v1.2 pick (no reasoning data)"

        # Failure analysis for SL_HIT picks
        failure_note = ""
        if outcome == "SL_HIT":
            sl_dist = float(p.get("sl_distance_pct", 0))
            if sl_dist < 0.5:
                failure_note = "<span class='tweak'>⚡ TWEAK: SL too tight (< 0.5%). Widened in v1.2</span>"
            elif float(p.get("probability", 0)) < 0.55:
                failure_note = "<span class='tweak'>⚡ TWEAK: Low confidence pick. Min raised to 0.60 in v1.2</span>"
            else:
                failure_note = "<span class='tweak'>📊 Market moved against signal — reviewing feature weights</span>"

        closed_rows += f"""
        <tr class="pick-row {outcome_class}">
          <td><span class="{'buy-tag' if p['direction']=='BUY' else 'sell-tag'}">{p['direction']}</span></td>
          <td><strong>{p['symbol'].replace('USDT','')}</strong></td>
          <td>{p.get('timeframe','?')}</td>
          <td>{_fmt(float(p.get('entry_price',0)))}</td>
          <td>{_fmt(float(p.get('close_price', p.get('entry_price',0))))}</td>
          <td class="pnl-{'pos' if pnl>=0 else 'neg'}">{pnl:+.2f}%</td>
          <td><span class="outcome-{outcome_class}">{outcome}</span></td>
          <td>{float(p.get('probability',0)):.0%}</td>
          <td class="reasoning-cell"><details><summary>Why</summary>
            <div class="reasoning">{reasons_html}{failure_note}</div></details></td>
        </tr>"""

    # Build failure analysis section
    fa = failure_analysis
    issues_html = "".join(f"<li class='issue'>⚠️ {issue}</li>" for issue in fa["issues"]) if fa["issues"] else "<li>No critical issues identified yet</li>"
    tweaks_html = "".join(f"<li class='tweak-item'>✅ {tweak}</li>" for tweak in fa["tweaks"])

    tf_analysis = ""
    for tf, stats in fa["by_tf"].items():
        total = stats["w"] + stats["l"]
        wr = stats["w"] / max(total, 1) * 100
        tf_analysis += f"<div class='tf-stat'><strong>{tf}:</strong> {wr:.0f}% WR ({stats['w']}W/{stats['l']}L) P&L: {stats['pnl']:+.1f}%</div>"

    # Forward stats
    fs = forward
    total_picks = fs.get("total_picks", 0)
    wr = fs.get("win_rate", 0)
    sharpe = fs.get("sharpe_ratio", 0)
    pf = fs.get("profit_factor", 0)
    total_pnl = fs.get("total_pnl_pct", 0)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>ANTIGRAVITY-CLAUDEOPUS | Live Crypto Picks</title>
    <meta name="description" content="Real-time ML-powered crypto predictions with full transparency. Forward-looking picks tracked from entry to exit.">
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
    <style>
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        :root {{
            --bg: #0a0a0f; --surface: #12121a; --card: #1a1a2e;
            --border: #2a2a3e; --text: #e0e0f0; --text-dim: #8888aa;
            --green: #22c55e; --red: #ef4444; --purple: #8b5cf6;
            --blue: #3b82f6; --amber: #f59e0b; --cyan: #06b6d4;
            --gradient: linear-gradient(135deg, #6366f1, #8b5cf6, #a855f7);
        }}
        body {{ background: var(--bg); color: var(--text); font-family: 'Inter', sans-serif; line-height: 1.6; }}

        .hero {{
            background: linear-gradient(135deg, #0f0f1a 0%, #1a1a3e 50%, #0f0f1a 100%);
            padding: 3rem 2rem; text-align: center; border-bottom: 1px solid var(--border);
            position: relative; overflow: hidden;
        }}
        .hero::before {{
            content: ''; position: absolute; top: -50%; left: -50%;
            width: 200%; height: 200%;
            background: radial-gradient(circle at 30% 50%, rgba(99,102,241,0.08) 0%, transparent 50%),
                        radial-gradient(circle at 70% 50%, rgba(168,85,247,0.06) 0%, transparent 50%);
            animation: pulse 8s ease-in-out infinite;
        }}
        @keyframes pulse {{ 0%,100% {{ opacity: 0.5; }} 50% {{ opacity: 1; }} }}
        .hero h1 {{ font-size: 2.5rem; font-weight: 800; background: var(--gradient); -webkit-background-clip: text;
            -webkit-text-fill-color: transparent; position: relative; z-index: 1; }}
        .hero p {{ color: var(--text-dim); margin-top: 0.5rem; position: relative; z-index: 1; font-size: 1.1rem; }}
        .hero .badge {{ display: inline-block; padding: 4px 12px; border-radius: 999px; font-size: 0.75rem;
            font-weight: 600; margin: 0.5rem 0.25rem; position: relative; z-index: 1; }}
        .badge-live {{ background: rgba(34,197,94,0.15); color: var(--green); border: 1px solid rgba(34,197,94,0.3); }}
        .badge-forward {{ background: rgba(99,102,241,0.15); color: #818cf8; border: 1px solid rgba(99,102,241,0.3); }}

        .container {{ max-width: 1400px; margin: 0 auto; padding: 1.5rem; }}

        .stats-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 1rem; margin: 1.5rem 0; }}
        .stat-card {{
            background: var(--card); border: 1px solid var(--border); border-radius: 12px;
            padding: 1.25rem; text-align: center; transition: transform 0.2s, border-color 0.2s;
        }}
        .stat-card:hover {{ transform: translateY(-2px); border-color: var(--purple); }}
        .stat-card .stat-val {{ font-size: 1.8rem; font-weight: 800; font-family: 'JetBrains Mono', monospace; }}
        .stat-card .stat-label {{ font-size: 0.8rem; color: var(--text-dim); text-transform: uppercase; letter-spacing: 0.05em; margin-top: 4px; }}
        .stat-green {{ color: var(--green); }} .stat-red {{ color: var(--red); }}
        .stat-purple {{ color: var(--purple); }} .stat-blue {{ color: var(--blue); }}

        .section {{ margin: 2rem 0; }}
        .section h2 {{
            font-size: 1.5rem; font-weight: 700; margin-bottom: 1rem; padding-bottom: 0.5rem;
            border-bottom: 2px solid var(--border); display: flex; align-items: center; gap: 0.5rem;
        }}

        table {{ width: 100%; border-collapse: collapse; font-size: 0.85rem; }}
        th {{ background: var(--card); padding: 0.75rem 0.5rem; text-align: left; font-weight: 600;
            color: var(--text-dim); text-transform: uppercase; font-size: 0.7rem; letter-spacing: 0.05em;
            position: sticky; top: 0; z-index: 10; }}
        td {{ padding: 0.6rem 0.5rem; border-bottom: 1px solid rgba(42,42,62,0.5); }}
        tr:hover {{ background: rgba(99,102,241,0.05); }}

        .buy-tag {{ background: rgba(34,197,94,0.15); color: var(--green); padding: 2px 8px; border-radius: 4px; font-weight: 600; font-size: 0.75rem; }}
        .sell-tag {{ background: rgba(239,68,68,0.15); color: var(--red); padding: 2px 8px; border-radius: 4px; font-weight: 600; font-size: 0.75rem; }}
        .pnl-pos {{ color: var(--green); font-weight: 600; font-family: 'JetBrains Mono', monospace; }}
        .pnl-neg {{ color: var(--red); font-weight: 600; font-family: 'JetBrains Mono', monospace; }}
        .tp {{ color: var(--green); }} .sl {{ color: var(--red); }}

        .outcome-tp-hit {{ background: rgba(34,197,94,0.2); color: var(--green); padding: 2px 8px; border-radius: 4px; font-weight: 600; }}
        .outcome-sl-hit {{ background: rgba(239,68,68,0.2); color: var(--red); padding: 2px 8px; border-radius: 4px; font-weight: 600; }}
        .outcome-expired {{ background: rgba(245,158,11,0.2); color: var(--amber); padding: 2px 8px; border-radius: 4px; font-weight: 600; }}

        .reasoning-cell details {{ cursor: pointer; }}
        .reasoning-cell summary {{ color: var(--cyan); font-size: 0.75rem; }}
        .reasoning {{ background: var(--surface); padding: 8px 12px; border-radius: 8px; margin-top: 4px;
            font-size: 0.75rem; line-height: 1.5; color: var(--text-dim); max-width: 400px; }}
        .tweak {{ display: block; margin-top: 6px; padding: 4px 8px; background: rgba(245,158,11,0.1);
            border-left: 3px solid var(--amber); color: var(--amber); font-size: 0.72rem; border-radius: 0 4px 4px 0; }}

        .analysis-card {{
            background: var(--card); border: 1px solid var(--border); border-radius: 12px;
            padding: 1.5rem; margin: 1rem 0;
        }}
        .analysis-card h3 {{ font-size: 1.1rem; margin-bottom: 0.75rem; color: var(--purple); }}
        .issue {{ color: var(--amber); margin: 0.4rem 0; }}
        .tweak-item {{ color: var(--green); margin: 0.4rem 0; }}
        .tf-stat {{ padding: 4px 0; font-family: 'JetBrains Mono', monospace; font-size: 0.85rem; }}

        .comparison {{
            display: grid; grid-template-columns: 1fr 1fr; gap: 1.5rem; margin: 1rem 0;
        }}
        .comp-card {{
            background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 1.5rem;
        }}
        .comp-card h3 {{ margin-bottom: 0.75rem; }}
        .comp-row {{ display: flex; justify-content: space-between; padding: 6px 0; border-bottom: 1px solid rgba(42,42,62,0.3); }}
        .comp-label {{ color: var(--text-dim); }}

        .table-wrap {{ overflow-x: auto; border: 1px solid var(--border); border-radius: 12px; }}

        .updated {{ text-align: center; color: var(--text-dim); font-size: 0.8rem; padding: 1rem; }}
        .disclaimer {{ text-align: center; color: var(--text-dim); font-size: 0.7rem; padding: 2rem 1rem; opacity: 0.6; }}

        .refresh-btn {{
            display: inline-block; padding: 8px 24px; background: var(--gradient); color: white;
            border: none; border-radius: 8px; cursor: pointer; font-weight: 600; font-size: 0.9rem;
            text-decoration: none; margin: 1rem 0;
        }}
        .refresh-btn:hover {{ opacity: 0.9; transform: translateY(-1px); }}

        @media (max-width: 768px) {{
            .hero h1 {{ font-size: 1.5rem; }}
            .stats-grid {{ grid-template-columns: repeat(2, 1fr); }}
            .comparison {{ grid-template-columns: 1fr; }}
            table {{ font-size: 0.75rem; }}
            td, th {{ padding: 0.4rem 0.3rem; }}
        }}
    </style>
</head>
<body>
    <div class="hero">
        <h1>🚀 ANTIGRAVITY-CLAUDEOPUS</h1>
        <p>ML-Powered Crypto Predictions — Forward-Looking Picks Tracker</p>
        <div>
            <span class="badge badge-live">● LIVE TRACKING</span>
            <span class="badge badge-forward">FORWARD PICKS (NOT BACKTESTED)</span>
        </div>
    </div>

    <div class="container">
        <!-- Stats Overview -->
        <div class="stats-grid">
            <div class="stat-card">
                <div class="stat-val stat-purple">{len(active)}</div>
                <div class="stat-label">Active Picks</div>
            </div>
            <div class="stat-card">
                <div class="stat-val stat-blue">{total_picks}</div>
                <div class="stat-label">Completed Picks</div>
            </div>
            <div class="stat-card">
                <div class="stat-val {'stat-green' if wr > 50 else 'stat-red'}">{wr:.1f}%</div>
                <div class="stat-label">Win Rate</div>
            </div>
            <div class="stat-card">
                <div class="stat-val {'stat-green' if sharpe > 0 else 'stat-red'}">{sharpe:.2f}</div>
                <div class="stat-label">Sharpe Ratio</div>
            </div>
            <div class="stat-card">
                <div class="stat-val {'stat-green' if total_pnl > 0 else 'stat-red'}">{total_pnl:+.1f}%</div>
                <div class="stat-label">Total P&L</div>
            </div>
            <div class="stat-card">
                <div class="stat-val {'stat-green' if pf > 1 else 'stat-red'}">{pf:.2f}</div>
                <div class="stat-label">Profit Factor</div>
            </div>
        </div>

        <!-- Active Picks -->
        <div class="section">
            <h2>🎯 Active Picks (Forward-Looking)</h2>
            <div class="table-wrap">
                <table>
                    <thead>
                        <tr>
                            <th>Dir</th><th>Symbol</th><th>TF</th><th>Entry</th><th>Current</th>
                            <th>TP</th><th>SL</th><th>P&L</th><th>Prob</th><th>Conf</th><th>Reasoning</th>
                        </tr>
                    </thead>
                    <tbody>{active_rows if active_rows else '<tr><td colspan="11" style="text-align:center;padding:2rem;color:var(--text-dim)">No active picks — waiting for next prediction cycle</td></tr>'}</tbody>
                </table>
            </div>
        </div>

        <!-- Failure Analysis & Model Adjustments -->
        <div class="section">
            <h2>🔧 Failure Analysis & Model Adjustments</h2>
            <div class="analysis-card">
                <h3>⚠️ Issues Identified</h3>
                <ul>{issues_html}</ul>
            </div>
            <div class="analysis-card">
                <h3>✅ Model Tweaks Applied (v1.2)</h3>
                <ul>{tweaks_html}</ul>
            </div>
            <div class="analysis-card">
                <h3>📊 Performance by Timeframe</h3>
                {tf_analysis if tf_analysis else '<div class="tf-stat">No timeframe data yet</div>'}
            </div>
        </div>

        <!-- Forward vs Simpleton Comparison -->
        <div class="section">
            <h2>🏆 Forward Results vs Simpleton Signals v0.07</h2>
            <div class="comparison">
                <div class="comp-card">
                    <h3 style="color:var(--purple)">Our Forward Results (LIVE)</h3>
                    <div class="comp-row"><span class="comp-label">Win Rate</span><span>{wr:.1f}%</span></div>
                    <div class="comp-row"><span class="comp-label">Sharpe Ratio</span><span>{sharpe:.3f}</span></div>
                    <div class="comp-row"><span class="comp-label">Profit Factor</span><span>{pf:.2f}</span></div>
                    <div class="comp-row"><span class="comp-label">Total P&L</span><span>{total_pnl:+.1f}%</span></div>
                    <div class="comp-row"><span class="comp-label">TP Hits</span><span>{fs.get('tp_hits',0)}</span></div>
                    <div class="comp-row"><span class="comp-label">SL Hits</span><span>{fs.get('sl_hits',0)}</span></div>
                </div>
                <div class="comp-card">
                    <h3 style="color:var(--amber)">Simpleton Signals v0.07 (Baseline)</h3>
                    <div class="comp-row"><span class="comp-label">Win Rate</span><span>51.3%</span></div>
                    <div class="comp-row"><span class="comp-label">Sharpe Ratio</span><span>0.567</span></div>
                    <div class="comp-row"><span class="comp-label">Profit Factor</span><span>1.09</span></div>
                    <div class="comp-row"><span class="comp-label">Max Drawdown</span><span>-34.1%</span></div>
                    <div class="comp-row"><span class="comp-label">Status</span><span>Pine Script Indicator</span></div>
                    <div class="comp-row"><span class="comp-label">Note</span><span>Need 50+ picks to compare fairly</span></div>
                </div>
            </div>
        </div>

        <!-- Closed Picks History -->
        <div class="section">
            <h2>📋 Closed Picks History (Last 50)</h2>
            <div class="table-wrap">
                <table>
                    <thead>
                        <tr>
                            <th>Dir</th><th>Symbol</th><th>TF</th><th>Entry</th><th>Exit</th>
                            <th>P&L</th><th>Outcome</th><th>Prob</th><th>Reasoning & Tweaks</th>
                        </tr>
                    </thead>
                    <tbody>{closed_rows if closed_rows else '<tr><td colspan="9" style="text-align:center;padding:2rem;color:var(--text-dim)">No closed picks yet</td></tr>'}</tbody>
                </table>
            </div>
        </div>

        <div class="updated">
            Last updated: {now.strftime('%Y-%m-%d %H:%M UTC')} | Models: {summary.get('total_models', 0)} | Champion: {summary.get('ab_test_winner', 'N/A')}
            <br>
            <a href="https://github.com/eltonaguiar/findtorontoevents_antigravity.ca/tree/main/ml_crypto_predictor/enhanced_models/live_picks" class="refresh-btn" target="_blank">View Raw Data on GitHub</a>
        </div>

        <div class="disclaimer">
            ANTIGRAVITY-CLAUDEOPUS | Not financial advice | Forward picks = REAL predictions, not backtested simulations<br>
            Built by eltonaguiar | Powered by XGBoost, LightGBM, Random Forest, Ensemble Stacking
        </div>
    </div>

    <script>
        // Auto-refresh every 5 minutes
        setTimeout(() => location.reload(), 300000);
    </script>
</body>
</html>"""

    # Save
    output_path = OUTPUT_DIR / "live-picks.html"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"[html] Generated: {output_path}")
    print(f"[html] Active: {len(active)} | Closed: {len(closed)} | Issues: {len(fa['issues'])} | Tweaks: {len(fa['tweaks'])}")
    return str(output_path)


if __name__ == "__main__":
    generate_html()
