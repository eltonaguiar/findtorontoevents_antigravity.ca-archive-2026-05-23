import json

try:
    with open('e:/findtorontoevents_antigravity.ca/audit_dashboard/data/claudes_test_state.json') as f:
        state = json.load(f)
        
    total_closed = 0
    total_pnl_pct = 0.0
    total_wins = 0

    for pid, port in state.items():
        if 'closed' in port:
            for trade in port['closed']:
                total_closed += 1
                total_pnl_pct += trade.get('pnl_pct', 0)
                if trade.get('pnl_pct', 0) > 0:
                    total_wins += 1

    print(f"--- Forward Testing Performance Status ---")
    print(f"Total Closed Trades Context: {total_closed}")
    if total_closed > 0:
        avg_pnl = total_pnl_pct / total_closed
        wr = (total_wins / total_closed) * 100
        print(f"Average PnL per Trade: {avg_pnl:.4f}%")
        print(f"Overall Win Rate: {wr:.2f}%")
        
        if avg_pnl > 0:
            print("Verdict: Average PnL is > 0. Positive Expectancy.")
        else:
            print("Verdict: Average PnL is < 0. Negative Expectancy. Mutation needed.")
            
        if wr > 50:
             print("Win rate is decent.")
        else:
             print("Win rate is poor.")
    else:
        print("No closed trades yet to analyze.")
except Exception as e:
    print(f"Error parsing state: {e}")
