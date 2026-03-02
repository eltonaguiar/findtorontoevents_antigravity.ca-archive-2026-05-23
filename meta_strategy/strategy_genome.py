"""Strategy DNA / Evolutionary Optimization for the Meta-Strategy Permutation Engine.

Encodes trading strategy combinations as "chromosomes" and uses evolutionary
algorithms (tournament selection, uniform crossover, mutation) to discover
optimal permutations that brute-force search would miss.

Each genome encodes:
  - systems: binary mask of which signal sources are active
  - logic_type: combination logic (majority, unanimous, weighted, etc.)
  - weights: per-system confidence weights [0.0, 1.0]
  - regime_gate: which market regime activates this combo
  - min_agreement: minimum systems that must agree
  - confluence_window: time window in minutes for signal matching

Fitness function uses the same composite score as the permutation engine:
  sharpe*20 + PF*15 + (30-maxDD)*1.5 + WR*50 + trades/20 + calmar*10

Usage:
  python -m meta_strategy.strategy_genome
"""
import copy
import json
import random
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional

import numpy as np

from meta_strategy.db import get_db, register_permutation, get_winners

# ── Constants ─────────────────────────────────────────────────────

KNOWN_SYSTEMS = [
    "alpha_engine", "claws_of_doom", "crypto_ml_edge", "mercury2",
    "regime_terminal", "social_predict", "goldmine", "stocks_comp",
    "ml_bg_a", "ml_bg_b", "ml_bg_c", "ml_bg_d", "ml_bg_e",
    "kimi_rotc", "signal_engine", "breakout_a", "breakout_b",
    "breakout_c", "ensemble", "ml_crypto_pred", "incubator_fwd",
    "quantum_fusion", "crypto_gainer",
]

LOGIC_TYPES = [
    "majority", "unanimous", "weighted", "cascade",
    "inverse", "consensus_plus_inverse", "evolved",
]

REGIME_GATES = ["bull", "bear", "sideways", "all"]

CONFLUENCE_WINDOWS = [15, 30, 60, 120, 240, 480, 1440]  # minutes

DATA_DIR = Path(__file__).parent / "data"
EVOLVED_PATH = DATA_DIR / "evolved_genomes.json"

# ── Genome dataclass ──────────────────────────────────────────────


@dataclass
class Genome:
    """A single strategy chromosome."""

    systems: list[int]             # binary mask, len == len(KNOWN_SYSTEMS)
    logic_type: str                # one of LOGIC_TYPES
    weights: list[float]           # per-system weight [0.0, 1.0], same length as KNOWN_SYSTEMS
    regime_gate: str               # one of REGIME_GATES
    min_agreement: int             # 1..len(active systems)
    confluence_window: int         # minutes
    fitness: float = 0.0
    combo_id: str = ""
    generation: int = 0
    metrics: dict = field(default_factory=dict)

    @property
    def active_systems(self) -> list[str]:
        """Return list of system names that are enabled."""
        return [KNOWN_SYSTEMS[i] for i, on in enumerate(self.systems) if on]

    @property
    def active_count(self) -> int:
        return sum(self.systems)

    def build_combo_id(self) -> str:
        """Generate combo_id string compatible with permutations table."""
        names = sorted(self.active_systems)
        self.combo_id = "+".join(names) + f"|{self.logic_type}"
        return self.combo_id

    def to_dict(self) -> dict:
        d = asdict(self)
        d["active_systems"] = self.active_systems
        return d


# ── Random genome creation ────────────────────────────────────────


def random_genome(rng: np.random.Generator, generation: int = 0) -> Genome:
    """Create a random genome with 2-6 active systems."""
    n = len(KNOWN_SYSTEMS)
    n_active = rng.integers(2, min(7, n + 1))
    mask = [0] * n
    for idx in rng.choice(n, size=n_active, replace=False):
        mask[idx] = 1

    weights = [round(float(rng.uniform(0.3, 1.0)), 2) if mask[i] else 0.0
               for i in range(n)]

    g = Genome(
        systems=mask,
        logic_type=rng.choice(LOGIC_TYPES),
        weights=weights,
        regime_gate=rng.choice(REGIME_GATES),
        min_agreement=int(rng.integers(1, n_active + 1)),
        confluence_window=int(rng.choice(CONFLUENCE_WINDOWS)),
        generation=generation,
    )
    g.build_combo_id()
    return g


# ── Seed from DB ──────────────────────────────────────────────────


def seed_from_db(conn, max_seeds: int = 50) -> list[Genome]:
    """Load existing winning permutations as seed genomes."""
    winners = get_winners(conn, min_sharpe=0.1, min_trades=3)
    genomes = []

    for row in winners[:max_seeds]:
        systems_list = json.loads(row["systems"]) if isinstance(row["systems"], str) else row["systems"]
        mask = [1 if s in systems_list else 0 for s in KNOWN_SYSTEMS]
        n_active = sum(mask)
        if n_active < 2:
            continue

        # Reconstruct weights (equal if not stored)
        weights = [round(1.0 / n_active, 2) if mask[i] else 0.0
                   for i in range(len(KNOWN_SYSTEMS))]

        g = Genome(
            systems=mask,
            logic_type=row.get("logic_type", "majority"),
            weights=weights,
            regime_gate="all",
            min_agreement=min(2, n_active),
            confluence_window=60,
            generation=0,
        )
        g.build_combo_id()
        g.metrics = {
            "sharpe": row.get("sharpe", 0),
            "profit_factor": row.get("profit_factor", 0),
            "max_drawdown_pct": row.get("max_drawdown_pct", 0),
            "win_rate": row.get("win_rate", 0),
            "total_trades": row.get("total_trades", 0),
            "p_value": row.get("p_value", 1.0),
        }
        g.fitness = compute_fitness(g.metrics)
        genomes.append(g)

    return genomes


# ── Fitness function ──────────────────────────────────────────────


def compute_fitness(metrics: dict) -> float:
    """Composite fitness score matching the permutation engine scoring.

    Formula:
      sharpe*20 + PF*15 + (30 - maxDD)*1.5 + WR*50 + trades/20 + calmar*10

    Penalties:
      - fewer than 5 trades: fitness * 0.3
      - statistical significance bonus if p < 0.05
    """
    sharpe = metrics.get("sharpe", 0)
    pf = metrics.get("profit_factor", 0)
    max_dd = metrics.get("max_drawdown_pct", 100)
    wr = metrics.get("win_rate", 0)
    trades = metrics.get("total_trades", 0)
    p_value = metrics.get("p_value", 1.0)

    # Calmar = sharpe / max_dd (avoid div/0)
    calmar = sharpe / max(max_dd, 0.01) if max_dd > 0 else 0

    score = (
        sharpe * 20
        + pf * 15
        + (30 - max_dd) * 1.5
        + wr * 50
        + trades / 20
        + calmar * 10
    )

    # Penalty for too few trades
    if trades < 5:
        score *= 0.3

    # Bonus for statistical significance
    if p_value < 0.05:
        score *= 1.25

    return round(score, 4)


# ── Genetic operations ────────────────────────────────────────────


def crossover(parent_a: Genome, parent_b: Genome, rng: np.random.Generator,
              generation: int) -> Genome:
    """Uniform crossover: each gene independently chosen from either parent."""
    n = len(KNOWN_SYSTEMS)

    # Systems mask: per-position coin flip
    child_mask = [
        parent_a.systems[i] if rng.random() < 0.5 else parent_b.systems[i]
        for i in range(n)
    ]

    # Ensure at least 2 active systems
    if sum(child_mask) < 2:
        indices = list(range(n))
        rng.shuffle(indices)
        for idx in indices:
            if child_mask[idx] == 0:
                child_mask[idx] = 1
                if sum(child_mask) >= 2:
                    break

    # Weights: blend from both parents
    child_weights = [
        round((parent_a.weights[i] + parent_b.weights[i]) / 2, 2)
        if child_mask[i] else 0.0
        for i in range(n)
    ]

    # Logic type: pick from one parent
    logic = parent_a.logic_type if rng.random() < 0.5 else parent_b.logic_type

    # Regime gate: pick from one parent
    regime = parent_a.regime_gate if rng.random() < 0.5 else parent_b.regime_gate

    # Min agreement: average
    min_ag = max(1, (parent_a.min_agreement + parent_b.min_agreement) // 2)
    min_ag = min(min_ag, sum(child_mask))

    # Confluence window: pick from one parent
    cw = parent_a.confluence_window if rng.random() < 0.5 else parent_b.confluence_window

    child = Genome(
        systems=child_mask,
        logic_type=logic,
        weights=child_weights,
        regime_gate=regime,
        min_agreement=min_ag,
        confluence_window=cw,
        generation=generation,
    )
    child.build_combo_id()
    return child


def mutate(genome: Genome, rng: np.random.Generator, mutation_rate: float = 0.15) -> Genome:
    """Apply random mutations to a genome.

    Possible mutations (each applied independently with mutation_rate probability):
      - Flip a random system on/off
      - Change logic type
      - Perturb a weight by +/-0.1
      - Change regime gate
      - Change min_agreement by +/-1
      - Change confluence window
    """
    g = copy.deepcopy(genome)
    n = len(KNOWN_SYSTEMS)

    # Flip a system
    if rng.random() < mutation_rate:
        idx = rng.integers(0, n)
        g.systems[idx] = 1 - g.systems[idx]
        # Ensure at least 2 active
        if sum(g.systems) < 2:
            g.systems[idx] = 1
            # Activate one more random system
            off_indices = [i for i in range(n) if g.systems[i] == 0]
            if off_indices:
                g.systems[rng.choice(off_indices)] = 1

    # Change logic type
    if rng.random() < mutation_rate:
        g.logic_type = rng.choice(LOGIC_TYPES)

    # Perturb a weight
    if rng.random() < mutation_rate:
        active_indices = [i for i in range(n) if g.systems[i] == 1]
        if active_indices:
            idx = rng.choice(active_indices)
            delta = float(rng.uniform(-0.1, 0.1))
            g.weights[idx] = round(max(0.05, min(1.0, g.weights[idx] + delta)), 2)

    # Change regime gate
    if rng.random() < mutation_rate:
        g.regime_gate = rng.choice(REGIME_GATES)

    # Change min_agreement
    if rng.random() < mutation_rate:
        delta = int(rng.choice([-1, 1]))
        g.min_agreement = max(1, min(g.min_agreement + delta, sum(g.systems)))

    # Change confluence window
    if rng.random() < mutation_rate:
        g.confluence_window = int(rng.choice(CONFLUENCE_WINDOWS))

    # Sync weights for newly inactive systems
    for i in range(n):
        if g.systems[i] == 0:
            g.weights[i] = 0.0
        elif g.weights[i] == 0.0:
            g.weights[i] = round(float(rng.uniform(0.3, 1.0)), 2)

    g.build_combo_id()
    return g


def tournament_select(population: list[Genome], rng: np.random.Generator,
                      tournament_size: int = 5) -> Genome:
    """Select best genome from a random subset of the population."""
    indices = rng.choice(len(population), size=min(tournament_size, len(population)),
                         replace=False)
    candidates = [population[i] for i in indices]
    return max(candidates, key=lambda g: g.fitness)


# ── Fitness evaluation from DB ────────────────────────────────────


def evaluate_genome_from_db(conn, genome: Genome) -> float:
    """Look up metrics for this genome's combo_id in permutation_results.

    If the exact combo_id is not found, estimate fitness by averaging metrics
    of similar combos (same systems, different logic).
    """
    combo_id = genome.build_combo_id()

    # Direct match
    row = conn.execute("""
        SELECT sharpe, profit_factor, max_drawdown_pct, win_rate,
               total_trades, p_value
        FROM permutation_results
        WHERE combo_id = ?
        ORDER BY last_updated DESC LIMIT 1
    """, (combo_id,)).fetchone()

    if row:
        metrics = dict(row)
        genome.metrics = metrics
        genome.fitness = compute_fitness(metrics)
        return genome.fitness

    # Approximate: find combos sharing at least 70% of systems
    active = genome.active_systems
    if not active:
        genome.fitness = 0.0
        return 0.0

    all_results = conn.execute("""
        SELECT pr.sharpe, pr.profit_factor, pr.max_drawdown_pct,
               pr.win_rate, pr.total_trades, pr.p_value, p.systems
        FROM permutation_results pr
        JOIN permutations p ON p.combo_id = pr.combo_id
        WHERE pr.total_trades >= 3
    """).fetchall()

    if not all_results:
        # No data at all: assign baseline fitness from genome structure
        genome.metrics = _estimate_structural_fitness(genome)
        genome.fitness = compute_fitness(genome.metrics)
        return genome.fitness

    # Find similar combos by Jaccard similarity
    scores = []
    for r in all_results:
        rd = dict(r)
        try:
            other_sys = set(json.loads(rd["systems"]))
        except (json.JSONDecodeError, TypeError):
            continue
        active_set = set(active)
        jaccard = len(active_set & other_sys) / max(len(active_set | other_sys), 1)
        if jaccard >= 0.5:
            scores.append((jaccard, rd))

    if not scores:
        genome.metrics = _estimate_structural_fitness(genome)
        genome.fitness = compute_fitness(genome.metrics)
        return genome.fitness

    # Weighted average by Jaccard similarity
    total_w = sum(s[0] for s in scores)
    metrics = {}
    for key in ["sharpe", "profit_factor", "max_drawdown_pct", "win_rate",
                "total_trades", "p_value"]:
        metrics[key] = sum(s[0] * s[1].get(key, 0) for s in scores) / max(total_w, 1e-9)

    # Discount for being an approximation
    genome.metrics = metrics
    genome.fitness = compute_fitness(metrics) * 0.85
    return genome.fitness


def _estimate_structural_fitness(genome: Genome) -> dict:
    """Heuristic fitness estimate when no DB data exists.

    Rewards diversity (more systems), balanced weights, and moderate agreement.
    """
    n_active = genome.active_count
    if n_active < 2:
        return {"sharpe": 0, "profit_factor": 0, "max_drawdown_pct": 100,
                "win_rate": 0, "total_trades": 0, "p_value": 1.0}

    # More systems = potentially better diversification (diminishing returns)
    diversity_bonus = min(n_active / 6.0, 1.0)

    # Weight balance: prefer not all-same weights
    active_weights = [genome.weights[i] for i in range(len(KNOWN_SYSTEMS))
                      if genome.systems[i]]
    weight_std = float(np.std(active_weights)) if len(active_weights) > 1 else 0
    balance_score = min(weight_std * 5, 0.5)

    # Agreement ratio
    agreement_ratio = genome.min_agreement / max(n_active, 1)
    agreement_score = 1.0 - abs(agreement_ratio - 0.5) * 2  # best at 50%

    base_wr = 0.50 + diversity_bonus * 0.05 + balance_score * 0.02 + agreement_score * 0.03

    return {
        "sharpe": diversity_bonus * 0.8,
        "profit_factor": 1.0 + diversity_bonus * 0.3,
        "max_drawdown_pct": 15 + (1 - diversity_bonus) * 10,
        "win_rate": base_wr,
        "total_trades": 3,  # low count triggers penalty
        "p_value": 0.15,
    }


# ── Evolution engine ──────────────────────────────────────────────


class EvolutionEngine:
    """Evolutionary optimizer for strategy permutations."""

    def __init__(self, population_size: int = 100, seed: Optional[int] = None):
        self.population_size = population_size
        self.rng = np.random.default_rng(seed)
        self.population: list[Genome] = []
        self.best_per_generation: list[dict] = []
        self.conn = None

    def initialize(self) -> None:
        """Seed population from DB winners + random genomes."""
        self.conn = get_db()

        # Load existing winners
        seeds = seed_from_db(self.conn, max_seeds=self.population_size // 2)
        print(f"Seeded {len(seeds)} genomes from DB winners")

        self.population = seeds[:]

        # Fill remainder with random genomes
        while len(self.population) < self.population_size:
            self.population.append(random_genome(self.rng, generation=0))

        # Trim if over-seeded
        self.population = self.population[:self.population_size]

        # Evaluate all genomes
        for g in self.population:
            if g.fitness == 0.0:
                evaluate_genome_from_db(self.conn, g)

        self._sort_population()

    def evolve(self, generations: int = 50) -> list[Genome]:
        """Run the evolutionary loop.

        Each generation:
          1. Elitism: top 10% survive unchanged
          2. Tournament selection of parents
          3. Crossover to produce children
          4. Mutation of children
          5. Evaluate fitness
          6. Replace population (elites + children)
        """
        if not self.population:
            self.initialize()

        elite_count = max(2, self.population_size // 10)

        for gen in range(1, generations + 1):
            # Elitism: preserve top performers
            self._sort_population()
            elites = [copy.deepcopy(g) for g in self.population[:elite_count]]
            for e in elites:
                e.generation = gen

            # Breed new children
            children: list[Genome] = []
            target = self.population_size - elite_count

            while len(children) < target:
                parent_a = tournament_select(self.population, self.rng)
                parent_b = tournament_select(self.population, self.rng)

                # Avoid self-crossover
                attempts = 0
                while parent_b.combo_id == parent_a.combo_id and attempts < 5:
                    parent_b = tournament_select(self.population, self.rng)
                    attempts += 1

                child = crossover(parent_a, parent_b, self.rng, generation=gen)
                child = mutate(child, self.rng)
                children.append(child)

            # Evaluate children
            for child in children:
                evaluate_genome_from_db(self.conn, child)

            # New population = elites + children
            self.population = elites + children[:target]
            self._sort_population()

            best = self.population[0]
            self.best_per_generation.append({
                "generation": gen,
                "combo_id": best.combo_id,
                "fitness": best.fitness,
                "active_systems": best.active_systems,
                "logic_type": best.logic_type,
                "regime_gate": best.regime_gate,
            })

            if gen % 10 == 0 or gen == 1:
                avg_fit = sum(g.fitness for g in self.population) / len(self.population)
                print(f"  Gen {gen:3d} | best={best.fitness:8.2f} "
                      f"avg={avg_fit:7.2f} | {best.combo_id}")

        return self.population

    def top_n(self, n: int = 10) -> list[Genome]:
        """Return top N genomes by fitness."""
        self._sort_population()
        return self.population[:n]

    def save_evolved(self, path: Optional[Path] = None) -> Path:
        """Save top genomes to JSON."""
        out_path = path or EVOLVED_PATH
        out_path.parent.mkdir(parents=True, exist_ok=True)

        top = self.top_n(50)
        data = {
            "evolved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "generations": len(self.best_per_generation),
            "population_size": self.population_size,
            "total_evaluated": self.population_size * max(len(self.best_per_generation), 1),
            "best_fitness": top[0].fitness if top else 0,
            "convergence": [g for g in self.best_per_generation],
            "top_genomes": [g.to_dict() for g in top],
        }

        out_path.write_text(json.dumps(data, indent=2, default=str))
        return out_path

    def write_winners_to_db(self, top_n: int = 20) -> int:
        """Register top evolved genomes back to permutations table."""
        if not self.conn:
            self.conn = get_db()

        count = 0
        for genome in self.top_n(top_n):
            if genome.active_count < 2:
                continue

            systems = genome.active_systems
            weights_dict = {KNOWN_SYSTEMS[i]: genome.weights[i]
                           for i in range(len(KNOWN_SYSTEMS))
                           if genome.systems[i]}

            combo_id = genome.build_combo_id()
            parameters = {
                "regime_gate": genome.regime_gate,
                "confluence_window": genome.confluence_window,
                "evolved_fitness": genome.fitness,
                "evolved_generation": genome.generation,
            }

            register_permutation(
                self.conn,
                combo_id=combo_id,
                systems=systems,
                logic_type="evolved",
                weights=weights_dict,
                min_agreement=genome.min_agreement,
                parameters=parameters,
            )
            count += 1

        print(f"Registered {count} evolved permutations to DB")
        return count

    def _sort_population(self) -> None:
        """Sort population by fitness, descending."""
        self.population.sort(key=lambda g: g.fitness, reverse=True)

    def close(self) -> None:
        if self.conn:
            self.conn.close()
            self.conn = None


# ── Main ──────────────────────────────────────────────────────────


def main():
    """Run evolutionary optimization and print results."""
    print("=" * 70)
    print("Strategy Genome - Evolutionary Optimization Engine")
    print("=" * 70)

    engine = EvolutionEngine(population_size=100, seed=42)

    print("\n[1/4] Initializing population from DB + random genomes...")
    engine.initialize()
    print(f"  Population: {len(engine.population)} genomes")
    if engine.population:
        print(f"  Best seed fitness: {engine.population[0].fitness:.2f}")

    print("\n[2/4] Running evolution (50 generations)...")
    engine.evolve(generations=50)

    print("\n[3/4] Top 10 evolved genomes:")
    print("-" * 70)
    for i, genome in enumerate(engine.top_n(10), 1):
        systems_str = ", ".join(genome.active_systems[:4])
        if genome.active_count > 4:
            systems_str += f" +{genome.active_count - 4} more"
        print(f"  #{i:2d} | fitness={genome.fitness:8.2f} | "
              f"{genome.logic_type:20s} | regime={genome.regime_gate:8s} | "
              f"systems=[{systems_str}]")
        if genome.metrics:
            m = genome.metrics
            print(f"       sharpe={m.get('sharpe', 0):.2f} "
                  f"PF={m.get('profit_factor', 0):.2f} "
                  f"WR={m.get('win_rate', 0):.1%} "
                  f"DD={m.get('max_drawdown_pct', 0):.1f}% "
                  f"trades={m.get('total_trades', 0):.0f}")

    print("\n[4/4] Saving results...")
    out_path = engine.save_evolved()
    print(f"  Saved to: {out_path}")

    n_written = engine.write_winners_to_db(top_n=20)
    print(f"  Wrote {n_written} evolved combos to meta_strategy.db")

    engine.close()
    print("\nDone.")


if __name__ == "__main__":
    main()
