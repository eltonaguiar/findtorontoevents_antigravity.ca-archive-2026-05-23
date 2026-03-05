"""Portfolio manager - allocates picks to 9 portfolios, tracks P&L, manages positions."""
import json
import logging
import pathlib
from collections import defaultdict
from datetime import datetime, timezone
from typing import List, Dict, Tuple

from paper_trading.models import NormalizedPick
from paper_trading.helpers import fetch_json, rate_limited
from paper_trading.db import get_conn, init_portfolios
from paper_trading.strategies import STRATEGY_PORTFOLIO_MAP

logger = logging.getLogger("paper_trading")

RISK_PER_TRADE = 0.02        # 2% of portfolio equity
MAX_SYMBOL_EXPOSURE = 0.10   # 10% max per symbol
TRANSACTION_COST = 0.007     # 0.7% round-trip for crypto
MAX_POSITIONS_PER_PORTFOLIO = 10
MAX_HOLD_DAYS = 7
DATA_DIR = pathlib.Path(__file__).parent / "data"


class PortfolioManager:
    def __init__(self):
        self.conn = get_conn()
        init_portfolios(self.conn)

    def process_picks(self, picks: List[NormalizedPick]) -> Dict[str, list]:
        """Main entry: allocate picks to portfolios, check TP/SL, return events."""
        events = {"entries": [], "exits": [], "updates": []}

        # 1. Check existing positions for TP/SL hits
        exits = self._check_exits()
        events["exits"] = exits

        # 2. Assign conviction tiers
        tiered_picks = self._assign_conviction_tiers(picks)

        # 3. Allocate to strategy-type portfolios
        for pick, tier in tiered_picks:
            portfolio_type = STRATEGY_PORTFOLIO_MAP.get(pick.strategy, "technical")
            entry_event = self._try_open_position(pick, portfolio_type, tier)
            if entry_event:
                events["entries"].append(entry_event)

        # 4. Snapshot equity
        self._snapshot_equity()

        # 5. Export JSON files
        self._export_json()

        return events

    def _assign_conviction_tiers(self, picks: List[NormalizedPick]) -> List[Tuple[NormalizedPick, str]]:
        """Group picks by (symbol, direction), assign conviction tier."""
        groups = defaultdict(list)
        for p in picks:
            key = (p.symbol, p.direction)
            groups[key].append(p)

        result = []
        for (symbol, direction), group in groups.items():
            if len(group) >= 3:
                tier = "high_conviction"
            elif len(group) == 2:
                tier = "medium_conviction"
            else:
                tier = "speculative"

            # Keep best pick per group (highest confidence)
            best = max(group, key=lambda p: p.confidence)
            # Boost confidence for consensus
            if len(group) >= 2:
                avg_conf = sum(p.confidence for p in group) / len(group)
                best.confidence = min(0.95, avg_conf + 0.05 * len(group))

            result.append((best, tier))

        return result

    def _try_open_position(self, pick: NormalizedPick, portfolio_type: str, tier: str) -> dict:
        """Try to open a position in the given portfolio. Returns event dict or None."""
        # Check if already have this symbol in this portfolio
        existing = self.conn.execute(
            "SELECT COUNT(*) FROM positions WHERE symbol=? AND portfolio_type=? AND status='ACTIVE'",
            (pick.symbol, portfolio_type)
        ).fetchone()[0]
        if existing > 0:
            return None

        # Check position count limit
        active_count = self.conn.execute(
            "SELECT COUNT(*) FROM positions WHERE portfolio_type=? AND status='ACTIVE'",
            (portfolio_type,)
        ).fetchone()[0]
        if active_count >= MAX_POSITIONS_PER_PORTFOLIO:
            return None

        # Get portfolio state
        pf = self.conn.execute("SELECT * FROM portfolios WHERE name=?", (portfolio_type,)).fetchone()
        if not pf:
            return None
        cash = pf["cash"]
        equity = pf["equity"]

        # Position sizing: 2% risk
        dist_sl = abs(pick.entry_price - pick.sl)
        if dist_sl <= 0:
            return None
        risk_amount = equity * RISK_PER_TRADE
        shares = risk_amount / dist_sl
        position_usd = shares * pick.entry_price

        # Cap at max symbol exposure
        max_pos = equity * MAX_SYMBOL_EXPOSURE
        if position_usd > max_pos:
            position_usd = max_pos
            shares = position_usd / pick.entry_price

        # Check cash
        if position_usd > cash:
            return None

        now = datetime.now(timezone.utc).isoformat()
        pos_id = f"pt_{pick.strategy}::{pick.symbol}::{now[:19]}"

        # Insert position
        self.conn.execute("""
            INSERT OR REPLACE INTO positions
            (id, symbol, direction, entry_price, current_price, tp, sl,
             strategy, strategy_name, portfolio_type, conviction_tier,
             position_size_usd, shares, entry_date, status, confidence, reason)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (pos_id, pick.symbol, pick.direction, pick.entry_price, pick.entry_price,
              pick.tp, pick.sl, pick.strategy, pick.strategy_name,
              portfolio_type, tier, round(position_usd, 2), round(shares, 6),
              now, "ACTIVE", pick.confidence, pick.reason))

        # Update portfolio cash
        new_cash = cash - position_usd
        self.conn.execute("UPDATE portfolios SET cash=? WHERE name=?", (round(new_cash, 2), portfolio_type))

        # Also open in conviction-tier portfolio
        tier_pf = self.conn.execute("SELECT * FROM portfolios WHERE name=?", (tier,)).fetchone()
        if tier_pf:
            tier_cash = tier_pf["cash"]
            if position_usd <= tier_cash:
                tier_pos_id = f"pt_{tier}_{pick.strategy}::{pick.symbol}::{now[:19]}"
                existing_tier = self.conn.execute(
                    "SELECT COUNT(*) FROM positions WHERE symbol=? AND portfolio_type=? AND status='ACTIVE'",
                    (pick.symbol, tier)
                ).fetchone()[0]
                if existing_tier == 0:
                    self.conn.execute("""
                        INSERT OR REPLACE INTO positions
                        (id, symbol, direction, entry_price, current_price, tp, sl,
                         strategy, strategy_name, portfolio_type, conviction_tier,
                         position_size_usd, shares, entry_date, status, confidence, reason)
                        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                    """, (tier_pos_id, pick.symbol, pick.direction, pick.entry_price, pick.entry_price,
                          pick.tp, pick.sl, pick.strategy, pick.strategy_name,
                          tier, tier, round(position_usd, 2), round(shares, 6),
                          now, "ACTIVE", pick.confidence, pick.reason))
                    self.conn.execute("UPDATE portfolios SET cash=? WHERE name=?",
                                     (round(tier_cash - position_usd, 2), tier))

        self.conn.commit()

        return {
            "type": "entry",
            "symbol": pick.symbol,
            "direction": pick.direction,
            "entry_price": pick.entry_price,
            "tp": pick.tp,
            "sl": pick.sl,
            "position_usd": round(position_usd, 2),
            "portfolio": portfolio_type,
            "tier": tier,
            "strategy": pick.strategy_name,
            "confidence": pick.confidence,
            "reason": pick.reason,
            "risk_reward": pick.risk_reward,
        }

    def _check_exits(self) -> list:
        """Check all active positions for TP/SL hits using latest prices."""
        exits = []
        active = self.conn.execute("SELECT * FROM positions WHERE status='ACTIVE'").fetchall()

        # Group by symbol for efficient price fetching
        symbols = set(row["symbol"] for row in active)
        prices = {}
        for sym in symbols:
            try:
                ticker = self._fetch_price(sym)
                prices[sym] = float(ticker.get("price", 0))
            except Exception:
                continue

        now = datetime.now(timezone.utc).isoformat()

        for pos in active:
            symbol = pos["symbol"]
            current = prices.get(symbol, 0)
            if current <= 0:
                continue

            entry = pos["entry_price"]
            direction = pos["direction"]

            if direction == "LONG":
                pnl_pct = ((current - entry) / entry) * 100
                mfe = max(pos["mfe"], pnl_pct)
                mae = min(pos["mae"], pnl_pct)
                tp_hit = current >= pos["tp"]
                sl_hit = current <= pos["sl"]
            else:  # SHORT
                pnl_pct = ((entry - current) / entry) * 100
                mfe = max(pos["mfe"], pnl_pct)
                mae = min(pos["mae"], pnl_pct)
                tp_hit = current <= pos["tp"]
                sl_hit = current >= pos["sl"]

            # Check max hold
            try:
                entry_dt = datetime.fromisoformat(pos["entry_date"].replace("Z", "+00:00"))
            except ValueError:
                entry_dt = datetime.now(timezone.utc)
            now_dt = datetime.now(timezone.utc)
            hold_days = (now_dt - entry_dt).days
            expired = hold_days >= MAX_HOLD_DAYS

            status = "ACTIVE"
            exit_reason = ""
            if tp_hit:
                status = "TP_HIT"
                exit_reason = "Take profit hit"
            elif sl_hit:
                status = "SL_HIT"
                exit_reason = "Stop loss hit"
            elif expired:
                status = "EXPIRED"
                exit_reason = f"Max hold {hold_days}d exceeded"

            # Apply transaction costs to P&L
            net_pnl_pct = pnl_pct - (TRANSACTION_COST * 100)
            pnl_usd = pos["position_size_usd"] * net_pnl_pct / 100

            # Update position
            self.conn.execute("""
                UPDATE positions SET current_price=?, pnl_pct=?, pnl_usd=?,
                mfe=?, mae=?, status=?, exit_price=?, exit_date=?
                WHERE id=?
            """, (current, round(net_pnl_pct, 3), round(pnl_usd, 2),
                  round(mfe, 3), round(mae, 3),
                  status,
                  current if status != "ACTIVE" else None,
                  now if status != "ACTIVE" else None,
                  pos["id"]))

            if status != "ACTIVE":
                # Update portfolio
                portfolio = pos["portfolio_type"]
                pf = self.conn.execute("SELECT * FROM portfolios WHERE name=?", (portfolio,)).fetchone()
                if pf:
                    new_cash = pf["cash"] + pos["position_size_usd"] + pnl_usd
                    new_equity = new_cash + self._get_active_value(portfolio)
                    new_trades = pf["total_trades"] + 1
                    new_wins = pf["wins"] + (1 if pnl_usd > 0 else 0)
                    new_losses = pf["losses"] + (1 if pnl_usd <= 0 else 0)
                    new_peak = max(pf["peak_equity"], new_equity)
                    dd = ((new_peak - new_equity) / new_peak * 100) if new_peak > 0 else 0
                    new_dd = max(pf["max_drawdown_pct"], dd)

                    self.conn.execute("""
                        UPDATE portfolios SET cash=?, equity=?, total_trades=?,
                        wins=?, losses=?, peak_equity=?, max_drawdown_pct=?
                        WHERE name=?
                    """, (round(new_cash, 2), round(new_equity, 2), new_trades,
                          new_wins, new_losses, round(new_peak, 2), round(new_dd, 2),
                          portfolio))

                exits.append({
                    "type": "exit",
                    "symbol": symbol,
                    "direction": direction,
                    "status": status,
                    "entry_price": entry,
                    "exit_price": current,
                    "pnl_pct": round(net_pnl_pct, 2),
                    "pnl_usd": round(pnl_usd, 2),
                    "hold_days": hold_days,
                    "portfolio": portfolio,
                    "strategy": pos["strategy_name"],
                    "reason": exit_reason,
                })

        self.conn.commit()
        return exits

    def _get_active_value(self, portfolio_name: str) -> float:
        """Sum of current market value for active positions in portfolio."""
        rows = self.conn.execute(
            "SELECT position_size_usd, pnl_usd FROM positions WHERE portfolio_type=? AND status='ACTIVE'",
            (portfolio_name,)
        ).fetchall()
        return sum(r["position_size_usd"] + r["pnl_usd"] for r in rows)

    @rate_limited("binance", 0.1)
    def _fetch_price(self, symbol: str) -> dict:
        return fetch_json("https://api.binance.com/api/v3/ticker/price",
                          params={"symbol": symbol})

    def _snapshot_equity(self):
        """Take equity snapshot for all portfolios."""
        now = datetime.now(timezone.utc).isoformat()
        portfolios = self.conn.execute("SELECT * FROM portfolios").fetchall()
        for pf in portfolios:
            active_value = self._get_active_value(pf["name"])
            equity = pf["cash"] + active_value
            self.conn.execute("UPDATE portfolios SET equity=? WHERE name=?",
                              (round(equity, 2), pf["name"]))
            self.conn.execute(
                "INSERT INTO equity_snapshots (portfolio_name, equity, timestamp) VALUES (?,?,?)",
                (pf["name"], round(equity, 2), now))
        self.conn.commit()

    def get_portfolio_summary(self) -> list:
        """Return all portfolio stats for Discord reporting."""
        portfolios = self.conn.execute("SELECT * FROM portfolios ORDER BY portfolio_type, name").fetchall()
        result = []
        for pf in portfolios:
            active = self.conn.execute(
                "SELECT COUNT(*) FROM positions WHERE portfolio_type=? AND status='ACTIVE'",
                (pf["name"],)
            ).fetchone()[0]
            wr = (pf["wins"] / pf["total_trades"] * 100) if pf["total_trades"] > 0 else 0
            pnl_pct = ((pf["equity"] - pf["starting_capital"]) / pf["starting_capital"]) * 100

            result.append({
                "name": pf["name"],
                "type": pf["portfolio_type"],
                "equity": pf["equity"],
                "cash": pf["cash"],
                "pnl_pct": round(pnl_pct, 2),
                "total_trades": pf["total_trades"],
                "wins": pf["wins"],
                "losses": pf["losses"],
                "win_rate": round(wr, 1),
                "active_positions": active,
                "max_drawdown": pf["max_drawdown_pct"],
            })
        return result

    def _export_json(self):
        """Export current state to JSON files for Git commits."""
        DATA_DIR.mkdir(parents=True, exist_ok=True)

        # Active picks — enriched with strategy metadata
        active = self.conn.execute("SELECT * FROM positions WHERE status='ACTIVE'").fetchall()
        active_list = []
        try:
            from paper_trading.strategies import STRATEGY_METADATA
        except ImportError:
            STRATEGY_METADATA = {}
        for r in active:
            pick = dict(r)
            meta = STRATEGY_METADATA.get(pick.get("strategy", ""), {})
            pick["system_name"] = meta.get("system_name", "Paper Trading")
            pick["dashboard_url"] = meta.get("dashboard_url", "")
            pick["display_name"] = meta.get("display_name", pick.get("strategy_name", ""))
            active_list.append(pick)
        (DATA_DIR / "active_picks.json").write_text(json.dumps(active_list, indent=2))

        # Closed picks
        closed = self.conn.execute(
            "SELECT * FROM positions WHERE status!='ACTIVE' ORDER BY exit_date DESC LIMIT 500"
        ).fetchall()
        closed_list = [dict(r) for r in closed]
        (DATA_DIR / "closed_picks.json").write_text(json.dumps(closed_list, indent=2))

        # Portfolio summary
        summary = self.get_portfolio_summary()
        (DATA_DIR / "portfolios.json").write_text(json.dumps(summary, indent=2))

        # Performance with history
        perf = {"portfolios": summary, "updated_at": datetime.now(timezone.utc).isoformat()}
        (DATA_DIR / "performance.json").write_text(json.dumps(perf, indent=2))

    def close(self):
        self.conn.close()
