"""
Example Usage — Multi-Researcher Framework
===========================================

Demonstrates how to initialize and run the multi-researcher system
to conduct a comprehensive research program on crypto prediction.

Usage:
  python -m ml_crypto_predictor.researchers.example_usage

This will:
  1. Initialize the research coordinator
  2. Register specialized researchers
  3. Add research questions to the agenda
  4. Run investigations (selectively or all)
  5. Generate synthesis report
"""

from pathlib import Path
import sys

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from researchers import (
    ResearchCoordinator,
    SequenceModelResearcher,
    TransformerResearcher,
    GraphNeuralResearcher,
    ContrastiveResearcher,
    MetaLearningResearcher,
    EnsembleResearcher,
    RegimeResearcher,
    FeatureResearcher,
    ResearchQuestion,
)
from researchers.config import get_active_researchers, get_researcher_config


def main():
    """Run example research program."""
    
    print("="*70)
    print("MULTI-RESEARCHER CRYPTO PREDICTION FRAMEWORK")
    print("Academic Deep Learning Approaches")
    print("="*70)
    
    # ─── Initialize Coordinator ───────────────────────────────────────────────────
    base_dir = Path(__file__).parent.parent
    coordinator = ResearchCoordinator(base_dir=base_dir)
    
    # ─── Register Researchers ─────────────────────────────────────────────────────
    researcher_classes = {
        "sequence_models": SequenceModelResearcher,
        "transformers": TransformerResearcher,
        "graph_neural": GraphNeuralResearcher,
        "contrastive": ContrastiveResearcher,
        "meta_learning": MetaLearningResearcher,
        "ensemble": EnsembleResearcher,
        "regime_detection": RegimeResearcher,
        "feature_engineering": FeatureResearcher,
    }
    
    active_rids = get_active_researchers()
    print(f"\n[1] Registering {len(active_rids)} active researchers...")
    
    for rid in active_rids:
        if rid in researcher_classes:
            config = get_researcher_config(rid)
            researcher = researcher_classes[rid](config={"base_dir": base_dir, **config})
            coordinator.register_researcher(researcher)
    
    # ─── Define Research Program ──────────────────────────────────────────────────
    print("\n[2] Defining research agenda...")
    
    # High-priority questions (quick wins)
    priority_1_questions = [
        # Sequence Models
        ResearchQuestion(
            id="seq_001_quick",
            title="Quick Architecture Comparison: LSTM vs GRU vs CNN",
            description="Rapid comparison of sequence models on 1h BTC data to identify "
                      "promising architecture for deeper investigation.",
            hypothesis="CNN-GRU hybrid will perform best, but LSTM most stable.",
            methodology="Train each model on BTC 1h data (1000 samples), compare AUC.",
            success_criteria={"min_auc": 0.60},
            priority=1,
        ),
        # Transformers
        ResearchQuestion(
            id="trf_001_quick",
            title="Transformer Baseline: Can It Compete with RNNs?",
            description="Establish baseline Transformer performance on crypto data.",
            hypothesis="Transformer will match or exceed LSTM performance with proper tuning.",
            methodology="Train 4-layer Transformer on 1h data, compare with LSTM baseline.",
            success_criteria={"transformer_not_worse_than_lstm": True},
            priority=1,
        ),
        # Ensemble
        ResearchQuestion(
            id="ens_001_quick",
            title="Stacking Ensemble: Best Base Learner Combination",
            description="Identify optimal set of base learners for stacking.",
            hypothesis="XGBoost + LightGBM + Random Forest + CatBoost will be best.",
            methodology="Test various combinations of 3-5 base learners with LR meta.",
            success_criteria={"stacking_beats_best_single": 0.03},
            priority=1,
        ),
        # Regime Detection
        ResearchQuestion(
            id="reg_001_quick",
            title="Regime Detection: K-Means vs GMM",
            description="Quick comparison of regime detection methods on BTC daily.",
            hypothesis="GMM will outperform K-Means due to probabilistic nature.",
            methodology="Compare silhouette scores and regime stability.",
            success_criteria={"gmm_better": True},
            priority=1,
        ),
        # Feature Engineering
        ResearchQuestion(
            id="feat_001_quick",
            title="Feature Selection: Reduce to 30 Core Features",
            description="Use SHAP and mutual information to find minimal feature set.",
            hypothesis="We can reduce from 70+ to 20-30 features with <2% AUC loss.",
            methodology="Apply multiple selection methods, find consensus.",
            success_criteria={"reduction_to_30": True, "auc_loss_lt_2pct": True},
            priority=1,
        ),
    ]
    
    # Add questions to coordinator
    for q in priority_1_questions:
        coordinator.add_research_question(q)
    
    print(f"  Added {len(priority_1_questions)} high-priority questions")
    
    # ─── Run Investigations ───────────────────────────────────────────────────────
    print("\n[3] Running investigations...")
    
    # Get all question IDs
    all_qids = list(coordinator.all_questions.keys())
    
    # Run all (in production, would run selectively based on dependencies)
    results = coordinator.run_investigation(question_ids=all_qids)
    
    print(f"\n  Completed {len(results)} investigations")
    
    # ─── Save Program State ───────────────────────────────────────────────────────
    coordinator.save_program_state()
    
    # ─── Print Summary ────────────────────────────────────────────────────────────
    print("\n" + "="*70)
    print("RESEARCH PROGRAM COMPLETE")
    print("="*70)
    
    print(f"\nTotal questions: {len(coordinator.all_questions)}")
    print(f"Completed: {len(coordinator.results)}")
    print(f"Researchers: {len(coordinator.researchers)}")
    
    print("\nResults by researcher:")
    for rid, researcher in coordinator.researchers.items():
        researcher_results = [r for r in results.values() if r.researcher_id == rid]
        print(f"  {researcher.name}: {len(researcher_results)} completed")
    
    print("\nKey findings:")
    for qid, result in results.items():
        print(f"\n  {qid}:")
        print(f"    Confidence: {result.confidence:.1%}")
        print(f"    Reproducible: {result.reproducible}")
        if result.limitations:
            print(f"    Limitations: {', '.join(result.limitations[:3])}")
    
    print(f"\nDetailed reports saved to: {coordinator.results_dir}")
    print(f"  - synthesis_report.json")
    print(f"  - program_state.json")
    print(f"  - Individual results: researcher_*_*.json")
    
    return results


def run_single_researcher(researcher_id: str, question_id: Optional[str] = None):
    """
    Run a single researcher's investigation.
    
    Args:
        researcher_id: ID of researcher to run
        question_id: Optional specific question to run
    """
    base_dir = Path(__file__).parent.parent
    
    # Create researcher
    config = get_researcher_config(researcher_id)
    researcher_classes = {
        "sequence_models": SequenceModelResearcher,
        "transformers": TransformerResearcher,
        "graph_neural": GraphNeuralResearcher,
        "contrastive": ContrastiveResearcher,
        "meta_learning": MetaLearningResearcher,
        "ensemble": EnsembleResearcher,
        "regime_detection": RegimeResearcher,
        "feature_engineering": FeatureResearcher,
    }
    
    if researcher_id not in researcher_classes:
        print(f"Unknown researcher: {researcher_id}")
        print(f"Available: {list(researcher_classes.keys())}")
        return
    
    researcher = researcher_classes[researcher_id](config={"base_dir": base_dir, **config})
    
    # Run investigation
    if question_id:
        print(f"Running single question: {question_id}")
        results = researcher.run_full_investigation(question_id=question_id)
    else:
        print(f"Running all questions for {researcher.name}")
        results = researcher.run_full_investigation()
    
    print(f"\nCompleted {len(results)} investigations")
    return results


if __name__ == "__main__":
    # Run full program
    main()
    
    # Or run single researcher:
    # run_single_researcher("sequence_models")
    # run_single_researcher("transformers")
    # run_single_researcher("ensemble")
