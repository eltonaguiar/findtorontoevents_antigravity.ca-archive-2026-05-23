#!/usr/bin/env python3
"""
Standalone Research Runner — World-Class Crypto Prediction Model
=================================================================

This script runs the multi-researcher framework to conduct comprehensive
research and generate production-ready models.

Usage:
  python run_research.py [options]

Options:
  --researchers SEQ,TRF,ENS,REG,FEAT  Comma-separated list of researchers to run
  --questions QID1,QID2                Specific question IDs to investigate
  --all                                Run all active researchers with all questions
  --quick                              Run only high-priority quick-win questions
  --config CONFIG_PATH                 Path to custom config file

Examples:
  python run_research.py --all
  python run_research.py --researchers sequence_models,transformers --quick
  python run_research.py --questions seq_001,trf_001,ens_001
"""

import sys
import argparse
from pathlib import Path
from datetime import datetime, timezone

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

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


def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Run multi-researcher crypto prediction framework"
    )
    parser.add_argument(
        "--researchers",
        type=str,
        help="Comma-separated researcher IDs (e.g., sequence_models,transformers,ensemble)"
    )
    parser.add_argument(
        "--questions",
        type=str,
        help="Comma-separated question IDs to run"
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Run all active researchers with all their questions"
    )
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Run only high-priority quick-win questions"
    )
    parser.add_argument(
        "--config",
        type=str,
        help="Path to custom configuration file"
    )
    return parser.parse_args()


def load_custom_config(config_path: str) -> dict:
    """Load custom configuration from file."""
    import json
    with open(config_path) as f:
        return json.load(f)


def get_researcher_class(researcher_id: str):
    """Get researcher class by ID."""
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
    return researcher_classes.get(researcher_id)


def run_all_active(coordinator: ResearchCoordinator, quick_only: bool = False):
    """Run all active researchers with their full set of questions."""
    results = {}
    
    for researcher_id, researcher in coordinator.researchers.items():
        print(f"\n{'='*70}")
        print(f"Researcher: {researcher.name}")
        print(f"Specialization: {researcher.specialization}")
        print(f"{'='*70}")
        
        # Get researcher's questions
        questions = researcher.formulate_questions()
        
        if quick_only:
            # Only high priority
            questions = [q for q in questions if q.priority == 1]
            print(f"Running {len(questions)} high-priority questions")
        else:
            print(f"Running all {len(questions)} questions")
        
        # Add questions to coordinator
        for question in questions:
            coordinator.add_research_question(question, assignee=researcher_id)
        
        # Run this researcher's questions
        researcher_results = researcher.run_full_investigation()
        results.update(researcher_results)
    
    return results


def run_specific_researchers(coordinator: ResearchCoordinator, researcher_ids: list):
    """Run only specified researchers."""
    results = {}
    
    for rid in researcher_ids:
        if rid not in coordinator.researchers:
            print(f"[WARN] Researcher {rid} not found or not registered")
            continue
        
        researcher = coordinator.researchers[rid]
        print(f"\n{'='*70}")
        print(f"Researcher: {researcher.name}")
        print(f"{'='*70}")
        
        # Get and add all questions
        questions = researcher.formulate_questions()
        for question in questions:
            coordinator.add_research_question(question, assignee=rid)
        
        # Run
        researcher_results = researcher.run_full_investigation()
        results.update(researcher_results)
    
    return results


def run_specific_questions(coordinator: ResearchCoordinator, question_ids: list):
    """Run specific research questions across all researchers."""
    results = {}
    
    # Find which researcher owns each question
    for qid in question_ids:
        # Check if question already exists
        if qid in coordinator.all_questions:
            question = coordinator.all_questions[qid]
            # Find researcher by ID pattern
            for rid, researcher in coordinator.researchers.items():
                if qid.startswith(rid.split('_')[0]):  # Simple matching
                    print(f"\nRunning {qid} with {researcher.name}")
                    result = researcher.run_full_investigation(question_id=qid)
                    results.update(result)
                    break
        else:
            print(f"[WARN] Question {qid} not found")
    
    return results


def main():
    """Main entry point."""
    args = parse_args()
    
    print("="*70)
    print("WORLD-CLASS CRYPTO PREDICTION RESEARCH FRAMEWORK")
    print("="*70)
    print(f"Start time: {datetime.now(timezone.utc).isoformat()}")
    
    # Load configuration
    config = {}
    if args.config:
        config = load_custom_config(args.config)
        print(f"Loaded custom config: {args.config}")
    
    # Initialize coordinator
    base_dir = PROJECT_ROOT
    coordinator = ResearchCoordinator(base_dir=base_dir)
    
    # Determine which researchers to run
    if args.researchers:
        researcher_ids = args.researchers.split(',')
    elif args.all:
        researcher_ids = get_active_researchers()
    else:
        # Default to active researchers
        researcher_ids = get_active_researchers()
    
    # Register selected researchers
    print(f"\n[1] Registering {len(researcher_ids)} researchers...")
    for rid in researcher_ids:
        researcher_class = get_researcher_class(rid)
        if researcher_class:
            # Get researcher-specific config
            from researchers.config import get_researcher_config
            rconfig = get_researcher_config(rid)
            rconfig.update(config)
            
            researcher = researcher_class(config={"base_dir": base_dir, **rconfig})
            coordinator.register_researcher(researcher)
        else:
            print(f"[WARN] Unknown researcher ID: {rid}")
    
    # Determine which questions to run
    if args.questions:
        question_ids = args.questions.split(',')
        print(f"\n[2] Running {len(question_ids)} specific questions...")
        results = run_specific_questions(coordinator, question_ids)
    elif args.quick:
        print(f"\n[2] Running quick-win questions for all researchers...")
        results = run_all_active(coordinator, quick_only=True)
    else:
        print(f"\n[2] Running all questions for selected researchers...")
        results = run_specific_researchers(coordinator, researcher_ids)
    
    # Save program state
    print(f"\n[3] Saving results...")
    coordinator.save_program_state()
    
    # Generate synthesis report
    print(f"\n[4] Generating synthesis report...")
    report = coordinator._generate_synthesis_report()
    
    # Print summary
    print("\n" + "="*70)
    print("RESEARCH COMPLETE")
    print("="*70)
    print(f"Total questions defined: {len(coordinator.all_questions)}")
    print(f"Questions completed: {len(coordinator.results)}")
    print(f"Researchers active: {len(coordinator.researchers)}")
    print(f"\nResults saved to: {coordinator.results_dir}")
    print(f"  - synthesis_report.json")
    print(f"  - program_state.json")
    print(f"  - Individual results: researcher_*_*.json")
    print(f"  - Knowledge base: knowledge_base.json")
    
    # Print results by researcher
    print("\nResults by researcher:")
    for rid, researcher in coordinator.researchers.items():
        r_results = [r for r in results.values() if r.researcher_id == rid]
        if r_results:
            avg_conf = sum(r.confidence for r in r_results) / len(r_results)
            print(f"  {researcher.name}: {len(r_results)} completed, avg confidence={avg_conf:.1%}")
    
    print(f"\nEnd time: {datetime.now(timezone.utc).isoformat()}")
    
    return 0


if __name__ == "__main__":
    try:
        exit_code = main()
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\n\n[Interrupted]")
        sys.exit(130)
    except Exception as e:
        print(f"\n[ERROR] {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
