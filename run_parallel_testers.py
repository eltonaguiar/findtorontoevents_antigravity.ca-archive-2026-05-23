"""
Parallel Testing Runner
=======================

Runs multiple workers in parallel for tiered backtesting.
Each worker independently finds untested strategies and claims them.

Usage:
  python run_parallel_testers.py --workers 4
"""

import subprocess
import sys
import argparse
import time
import os


def run_worker(worker_id: str, max_strategies: int):
    """Run a single worker process."""
    cmd = [
        sys.executable,
        'parallel_tiered_backtest.py',
        '--worker-id', worker_id,
        '--max-strategies', str(max_strategies)
    ]
    
    # Run in background
    if sys.platform == 'win32':
        subprocess.Popen(cmd, creationflags=subprocess.CREATE_NEW_CONSOLE)
    else:
        subprocess.Popen(cmd)


def main():
    parser = argparse.ArgumentParser(description='Run parallel backtest workers')
    parser.add_argument('--workers', type=int, default=4, help='Number of parallel workers')
    parser.add_argument('--max-per-worker', type=int, default=50, help='Max strategies per worker')
    args = parser.parse_args()
    
    print("="*70)
    print("PARALLEL TIERED BACKTEST RUNNER")
    print("="*70)
    print(f"Workers: {args.workers}")
    print(f"Max per worker: {args.max_per_worker}")
    print("="*70)
    
    # Ensure directories exist
    os.makedirs('tmp/parallel_claims', exist_ok=True)
    os.makedirs('battleground/data/parallel_results', exist_ok=True)
    
    # Launch workers
    print("\nLaunching workers...")
    for i in range(args.workers):
        worker_id = f"worker_{i+1}"
        print(f"  Starting {worker_id}...")
        run_worker(worker_id, args.max_per_worker)
        time.sleep(1)  # Stagger starts
    
    print(f"\n{args.workers} workers launched!")
    print("Each worker will:")
    print("  1. Find untested strategies")
    print("  2. Claim one (file-based lock)")
    print("  3. Run Tier 1 + Tier 2 testing")
    print("  4. Save results")
    print("  5. Release claim")
    print("\nCheck battleground/data/parallel_results/ for progress")


if __name__ == "__main__":
    main()
