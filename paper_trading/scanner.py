"""Main scanner entry point - runs all strategies, feeds portfolio manager, reports to Discord."""
import logging
from datetime import datetime, timezone

from paper_trading.strategies import ALL_STRATEGIES
from paper_trading.portfolio_manager import PortfolioManager
from paper_trading import discord_reporter

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger("paper_trading")


def main():
    logger.info("=" * 60)
    logger.info("Paper Trading Scanner v1.0 -- 10 strategies, 9 portfolios")
    logger.info("=" * 60)

    # 1. Run all strategies
    all_picks = []
    for strategy in ALL_STRATEGIES:
        try:
            picks = strategy.run()
            all_picks.extend(picks)
        except Exception as e:
            logger.error(f"Strategy {strategy.name} crashed: {e}")

    logger.info(f"Total raw picks: {len(all_picks)}")

    # 2. Feed to portfolio manager
    pm = PortfolioManager()
    try:
        events = pm.process_picks(all_picks)

        entries = events.get("entries", [])
        exits = events.get("exits", [])
        logger.info(f"New entries: {len(entries)}")
        logger.info(f"Exits (TP/SL/expiry): {len(exits)}")

        # 3. Get portfolio summary
        summary = pm.get_portfolio_summary()

        # 4. Report to Discord
        discord_reporter.send_events(events, portfolio_summary=summary)

        # 5. Print summary to stdout for CI logs
        print("\nPortfolio Summary:")
        for p in summary:
            print(f"  {p['name']:<18} ${p['equity']:>10,.2f}  {p['pnl_pct']:>+7.2f}%  "
                  f"WR: {p['win_rate']:>5.1f}%  Trades: {p['total_trades']}")

        print(f"\nScanner complete at {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")

    finally:
        pm.close()


if __name__ == "__main__":
    main()
