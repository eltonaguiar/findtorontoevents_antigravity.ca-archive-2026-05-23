import json
from datetime import datetime

from enhanced_models.v4_trainer import train_v4_full_suite
from enhanced_models.realistic_backtester import evaluate_model_performance

def check_and_improve(threshold_sharpe=1.5):
    # Load latest results
    with open('results/v4_training_summary.json', 'r') as f:
        summary = json.load(f)
    
    # Check if performance below threshold
    needs_improvement = any(model['mean_sharpe'] < threshold_sharpe for models in summary['results'].values() for model in models.values())
    
    if needs_improvement:
        print("Performance below threshold. Retraining...")
        train_v4_full_suite()
        # Re-evaluate
        evaluate_model_performance()
    else:
        print("Model performance satisfactory.")

if __name__ == "__main__":
    check_and_improve()