#!/usr/bin/env python3
"""
Strategy Evolution Script
=========================

Runs genetic algorithm evolution on strategy population.
Designed for scheduled execution (GitHub Actions, cron).

Usage:
    python genome/evolve_strategies.py
    python genome/evolve_strategies.py --generations 20 --population 100
    python genome/evolve_strategies.py --symbol BTC --mutate-best
"""

import argparse
import json
import logging
import sys
import random
from datetime import datetime
from pathlib import Path
from typing import List, Tuple

sys.path.insert(0, str(Path(__file__).parent.parent))

from genome import (
    DNAPermutationEngine,
    StrategyRegistry,
    StrategyDNA,
    FitnessScore,
    MarketRegime,
    create_strategy_dna
)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('EvolveStrategies')


def load_population(registry: StrategyRegistry, symbol: str = None, min_sharpe: float = 0.5) -> List[Tuple[StrategyDNA, FitnessScore]]:
    """Load existing strategies as initial population."""
    strategies = registry.list_strategies(
        status='active',
        symbol=symbol,
        min_sharpe=min_sharpe,
        limit=100
    )
    
    population = []
    for strategy in strategies:
        # Get latest performance
        perf = registry.get_strategy_performance(strategy.strategy_id, symbol)
        if perf:
            latest = perf[0]
            fitness = FitnessScore(
                sharpe_ratio=latest.get('sharpe_ratio', 0),
                win_rate=latest.get('win_rate', 0),
                profit_factor=latest.get('profit_factor', 0),
                max_drawdown=latest.get('max_drawdown_pct', 0),
                total_return=latest.get('total_return_pct', 0)
            )
            fitness._compute_composite_scores()
        else:
            # Default fitness for new strategies
            fitness = FitnessScore(overall_fitness=0.5, risk_adjusted_fitness=0.5)
        
        population.append((strategy, fitness))
    
    logger.info(f"Loaded {len(population)} strategies for evolution")
    return population


def evolve(
    initial_population: List[Tuple[StrategyDNA, FitnessScore]],
    generations: int = 10,
    population_size: int = 50,
    mutation_rate: float = 0.1,
    elite_ratio: float = 0.1,
    seed: int = None
) -> Tuple[List[StrategyDNA], List[dict]]:
    """Run genetic algorithm evolution."""
    engine = DNAPermutationEngine(seed=seed)
    
    final_pop, history = engine.evolve_population(
        initial_population,
        generations=generations,
        population_size=population_size,
        mutation_rate=mutation_rate,
        elite_ratio=elite_ratio
    )
    
    return final_pop, history


def save_evolution_results(
    population: List[StrategyDNA],
    history: List[dict],
    registry: StrategyRegistry,
    output_dir: str = "genome/results"
):
    """Save evolution results."""
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    
    # Save evolved strategies
    evolved_data = {
        'timestamp': datetime.utcnow().isoformat(),
        'count': len(population),
        'strategies': [s.to_dict() for s in population]
    }
    
    output_file = Path(output_dir) / f"evolved_population_{timestamp}.json"
    with open(output_file, 'w') as f:
        json.dump(evolved_data, f, indent=2)
    
    # Save evolution history
    history_file = Path(output_dir) / f"evolution_history_{timestamp}.json"
    with open(history_file, 'w') as f:
        json.dump({
            'timestamp': datetime.utcnow().isoformat(),
            'history': history
        }, f, indent=2)
    
    # Register new strategies
    registry.auto_register_strategies(population)
    
    logger.info(f"Evolution results saved to {output_dir}")
    return output_file, history_file


def main():
    parser = argparse.ArgumentParser(description='Evolve strategy population using genetic algorithm')
    parser.add_argument('--generations', type=int, default=10, help='Number of generations')
    parser.add_argument('--population', type=int, default=50, help='Population size')
    parser.add_argument('--mutation-rate', type=float, default=0.1, help='Mutation rate (0-1)')
    parser.add_argument('--elite-ratio', type=float, default=0.1, help='Elite preservation ratio')
    parser.add_argument('--symbol', type=str, default=None, help='Symbol to specialize for')
    parser.add_argument('--seed', type=int, default=None, help='Random seed for reproducibility')
    parser.add_argument('--output-dir', type=str, default='genome/results', help='Output directory')
    
    args = parser.parse_args()
    
    logger.info(f"Starting evolution: {args.generations} generations, population {args.population}")
    
    # Initialize registry
    registry = StrategyRegistry()
    
    # Load initial population
    initial_pop = load_population(registry, args.symbol)
    
    if len(initial_pop) < 5:
        logger.warning("Too few strategies, adding synthetic ones")
        # Add some synthetic strategies
        for i in range(5 - len(initial_pop)):
            s = create_strategy_dna(f"Synthetic_{i}", timeframe=random.choice(['1h', '4h']))
            initial_pop.append((s, FitnessScore(overall_fitness=0.5)))
    
    # Run evolution
    final_pop, history = evolve(
        initial_pop,
        generations=args.generations,
        population_size=args.population,
        mutation_rate=args.mutation_rate,
        elite_ratio=args.elite_ratio,
        seed=args.seed
    )
    
    # Save results
    output_file, history_file = save_evolution_results(
        final_pop, history, registry, args.output_dir
    )
    
    # Print summary
    print(f"\n{'='*60}")
    print(f"Evolution Complete")
    print(f"{'='*60}")
    print(f"Generations: {len(history)}")
    if history:
        print(f"Initial best fitness: {history[0]['best_fitness']:.4f}")
        print(f"Final best fitness: {history[-1]['best_fitness']:.4f}")
        print(f"Improvement: {(history[-1]['best_fitness'] - history[0]['best_fitness']):.4f}")
    print(f"Final population: {len(final_pop)}")
    print(f"Results saved: {output_file}")
    print(f"{'='*60}")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
