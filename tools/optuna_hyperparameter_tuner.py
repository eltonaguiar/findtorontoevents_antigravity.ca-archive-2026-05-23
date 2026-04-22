#!/usr/bin/env python3
"""
Optuna Hyperparameter Optimization Integration

This module provides automated hyperparameter tuning for trading strategies
and ML models using Optuna's Bayesian optimization.
"""

import logging
from typing import Dict, List, Callable, Any, Optional
import pandas as pd
import numpy as np

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class OptunaHyperparameterTuner:
    """
    Hyperparameter optimization using Optuna for trading strategies and ML models.
    """
    
    def __init__(self, study_name: str = "trading_optimization", direction: str = "maximize"):
        """
        Initialize Optuna tuner.
        
        Args:
            study_name: Name of the optimization study
            direction: "maximize" or "minimize" the objective
        """
        try:
            import optuna
            self.optuna = optuna
            self.study_name = study_name
            self.direction = direction
            self.study = None
            logger.info(f"Optuna tuner initialized: {study_name}")
        except ImportError:
            logger.error("Optuna not installed. Run: pip install optuna")
            raise
    
    def create_study(self, storage: Optional[str] = None) -> None:
        """
        Create an Optuna study.
        
        Args:
            storage: Database URL for persistence (e.g., "sqlite:///optuna.db")
        """
        self.study = self.optuna.create_study(
            study_name=self.study_name,
            direction=self.direction,
            storage=storage,
            load_if_exists=True
        )
        logger.info(f"Study created: {self.study_name}")
    
    def optimize_strategy_params(
        self,
        strategy_func: Callable,
        param_space: Dict[str, Any],
        data: pd.DataFrame,
        n_trials: int = 100,
        timeout: Optional[int] = None
    ) -> Dict:
        """
        Optimize strategy parameters.
        
        Args:
            strategy_func: Strategy function that takes params and returns performance metric
            param_space: Dictionary defining parameter search space
            data: Market data for backtesting
            n_trials: Number of optimization trials
            timeout: Maximum time in seconds
            
        Returns:
            Dictionary with best parameters and optimization results
        """
        if self.study is None:
            self.create_study()
        
        def objective(trial):
            # Sample parameters from search space
            params = {}
            for param_name, param_config in param_space.items():
                param_type = param_config.get("type", "int")
                
                if param_type == "int":
                    params[param_name] = trial.suggest_int(
                        param_name,
                        param_config["low"],
                        param_config["high"]
                    )
                elif param_type == "float":
                    params[param_name] = trial.suggest_float(
                        param_name,
                        param_config["low"],
                        param_config["high"],
                        log=param_config.get("log", False)
                    )
                elif param_type == "categorical":
                    params[param_name] = trial.suggest_categorical(
                        param_name,
                        param_config["choices"]
                    )
            
            # Evaluate strategy with these parameters
            try:
                metric = strategy_func(data, params)
                return metric
            except Exception as e:
                logger.warning(f"Trial failed with params {params}: {e}")
                return float('-inf') if self.direction == "maximize" else float('inf')
        
        # Run optimization
        self.study.optimize(objective, n_trials=n_trials, timeout=timeout)
        
        # Return results
        return {
            "best_params": self.study.best_params,
            "best_value": self.study.best_value,
            "n_trials": len(self.study.trials),
            "optimization_history": [
                {"trial": t.number, "value": t.value, "params": t.params}
                for t in self.study.trials if t.value is not None
            ]
        }
    
    def optimize_ml_model(
        self,
        model_class: Any,
        X_train: pd.DataFrame,
        y_train: pd.Series,
        X_val: pd.DataFrame,
        y_val: pd.Series,
        param_space: Dict[str, Any],
        metric_func: Callable,
        n_trials: int = 100
    ) -> Dict:
        """
        Optimize ML model hyperparameters.
        
        Args:
            model_class: ML model class (e.g., XGBClassifier)
            X_train: Training features
            y_train: Training labels
            X_val: Validation features
            y_val: Validation labels
            param_space: Parameter search space
            metric_func: Function to calculate performance metric
            n_trials: Number of optimization trials
            
        Returns:
            Dictionary with best parameters and results
        """
        if self.study is None:
            self.create_study()
        
        def objective(trial):
            # Sample parameters
            params = {}
            for param_name, param_config in param_space.items():
                param_type = param_config.get("type", "int")
                
                if param_type == "int":
                    params[param_name] = trial.suggest_int(
                        param_name,
                        param_config["low"],
                        param_config["high"]
                    )
                elif param_type == "float":
                    params[param_name] = trial.suggest_float(
                        param_name,
                        param_config["low"],
                        param_config["high"],
                        log=param_config.get("log", False)
                    )
                elif param_type == "categorical":
                    params[param_name] = trial.suggest_categorical(
                        param_name,
                        param_config["choices"]
                    )
            
            # Train model and evaluate
            try:
                model = model_class(**params)
                model.fit(X_train, y_train)
                predictions = model.predict(X_val)
                metric = metric_func(y_val, predictions)
                return metric
            except Exception as e:
                logger.warning(f"Trial failed: {e}")
                return float('-inf') if self.direction == "maximize" else float('inf')
        
        # Run optimization
        self.study.optimize(objective, n_trials=n_trials)
        
        return {
            "best_params": self.study.best_params,
            "best_value": self.study.best_value,
            "n_trials": len(self.study.trials)
        }
    
    def get_optimization_report(self) -> str:
        """
        Generate a text report of the optimization results.
        
        Returns:
            Formatted report string
        """
        if self.study is None:
            return "No study has been created yet."
        
        report = []
        report.append("=" * 60)
        report.append("OPTIMIZATION REPORT")
        report.append("=" * 60)
        report.append(f"Study Name: {self.study_name}")
        report.append(f"Direction: {self.direction}")
        report.append(f"Number of Trials: {len(self.study.trials)}")
        report.append(f"Best Value: {self.study.best_value:.4f}")
        report.append("")
        report.append("Best Parameters:")
        for param, value in self.study.best_params.items():
            report.append(f"  {param}: {value}")
        report.append("=" * 60)
        
        return "\n".join(report)


# Example usage
if __name__ == "__main__":
    print("Testing Optuna Hyperparameter Tuner...")
    
    try:
        # Create tuner
        tuner = OptunaHyperparameterTuner(study_name="test_optimization")
        
        # Define a simple strategy function
        def sample_strategy(data, params):
            """Sample strategy that uses parameters."""
            fast_ma = data['close'].rolling(window=params['fast_window']).mean()
            slow_ma = data['close'].rolling(window=params['slow_window']).mean()
            
            # Simple return calculation
            returns = data['close'].pct_change().dropna()
            sharpe = returns.mean() / returns.std() * np.sqrt(252)
            
            return sharpe
        
        # Create sample data
        np.random.seed(42)
        dates = pd.date_range('2024-01-01', periods=252, freq='D')
        prices = 100 + np.random.randn(252).cumsum()
        data = pd.DataFrame({'close': prices}, index=dates)
        
        # Define parameter space
        param_space = {
            "fast_window": {"type": "int", "low": 5, "high": 20},
            "slow_window": {"type": "int", "low": 20, "high": 50}
        }
        
        # Run optimization
        print("Running optimization...")
        results = tuner.optimize_strategy_params(
            sample_strategy,
            param_space,
            data,
            n_trials=20
        )
        
        # Print report
        print(tuner.get_optimization_report())
        
        print("\nOptuna tuner test completed successfully!")
        
    except Exception as e:
        print(f"Test failed: {e}")
        import traceback
        traceback.print_exc()