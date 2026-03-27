from pathlib import Path
import json
from statistics import median
from typing import Dict, Any


def load_state_file(state_file_path: Path) -> Dict[str, Any]:
    with open(state_file_path, "r") as f:
        return json.load(f)


def calculate_metrics(state: Dict[str, Any]) -> Dict[str, float]:
    closed_pnls = []

    for pid, port in state.items():
        if "closed" in port:
            for trade in port["closed"]:
                pnl_pct = trade.get("pnl_pct", 0)
                closed_pnls.append(pnl_pct)

    if not closed_pnls:
        return {"total_closed": 0, "avg_pnl": 0.0, "wr": 0.0, "median_pnl": 0.0}

    wins = [pnl for pnl in closed_pnls if pnl > 0]

    return {
        "total_closed": len(closed_pnls),
        "avg_pnl": sum(closed_pnls) / len(closed_pnls),
        "wr": (len(wins) / len(closed_pnls)) * 100,
        "median_pnl": median(closed_pnls),
    }


def print_performance_report(metrics: Dict[str, float]) -> None:
    print(f"--- Forward Testing Performance Status ---")
    print(f"Total Closed Trades Context: {metrics['total_closed']}")

    if metrics["total_closed"] > 0:
        print(f"Average PnL per Trade: {metrics['avg_pnl']:.4f}%")
        print(f"Median PnL per Trade: {metrics['median_pnl']:.4f}%")
        print(f"Overall Win Rate: {metrics['wr']:.2f}%")

        if metrics["avg_pnl"] > 0:
            print("Verdict: Average PnL is > 0. Positive Expectancy.")
        else:
            print("Verdict: Average PnL is < 0. Negative Expectancy. Mutation needed.")

        if metrics["wr"] > 50:
            print("Win rate is decent.")
        else:
            print("Win rate is poor.")
    else:
        print("No closed trades yet to analyze.")


def main():
    state_file_path = Path(
        "e:/findtorontoevents_antigravity.ca/audit_dashboard/data/claudes_test_state.json"
    )

    try:
        state = load_state_file(state_file_path)
        metrics = calculate_metrics(state)
        print_performance_report(metrics)
    except FileNotFoundError:
        print(f"Error: State file not found at {state_file_path}")
    except json.JSONDecodeError as e:
        print(f"Error parsing state file: {e}")
    except Exception as e:
        print(f"Unexpected error: {e}")


if __name__ == "__main__":
    main()
