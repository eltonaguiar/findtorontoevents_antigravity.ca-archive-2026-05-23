#!/usr/bin/env python3
"""
SHAP Model Explainability Integration

This module provides SHAP (SHapley Additive exPlanations) integration
for explaining ML model predictions in trading strategies.
"""

import logging
from typing import Dict, List, Any, Optional, Union
import pandas as pd
import numpy as np
import json

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SHAPExplainer:
    """
    SHAP-based model explainability for trading ML models.
    
    Provides feature importance analysis and explanation generation
    for model predictions.
    """
    
    def __init__(self, model_type: str = "tree"):
        """
        Initialize SHAP explainer.
        
        Args:
            model_type: Type of model ("tree", "linear", "kernel", "deep")
        """
        try:
            import shap
            self.shap = shap
            self.model_type = model_type
            self.explainer = None
            self.feature_names = None
            logger.info(f"SHAP explainer initialized for {model_type} models")
        except ImportError:
            logger.error("SHAP not installed. Run: pip install shap")
            raise
    
    def fit_explainer(self, model: Any, X_background: Optional[np.ndarray] = None) -> None:
        """
        Fit SHAP explainer to model.
        
        Args:
            model: Trained ML model
            X_background: Background data for explanation (required for some explainers)
        """
        try:
            if self.model_type == "tree":
                self.explainer = self.shap.TreeExplainer(model)
            elif self.model_type == "linear":
                self.explainer = self.shap.LinearExplainer(model, X_background)
            elif self.model_type == "kernel":
                self.explainer = self.shap.KernelExplainer(model.predict, X_background)
            elif self.model_type == "deep":
                self.explainer = self.shap.DeepExplainer(model, X_background)
            else:
                raise ValueError(f"Unsupported model type: {self.model_type}")
            
            logger.info(f"SHAP explainer fitted for {self.model_type} model")
            
        except Exception as e:
            logger.error(f"Error fitting SHAP explainer: {e}")
            raise
    
    def explain_prediction(
        self,
        X: np.ndarray,
        feature_names: Optional[List[str]] = None,
        return_values: bool = True
    ) -> Dict:
        """
        Generate SHAP explanation for predictions.
        
        Args:
            X: Input features to explain
            feature_names: Names of features
            return_values: Whether to return raw SHAP values
            
        Returns:
            Dictionary with explanations
        """
        if self.explainer is None:
            raise ValueError("Explainer not fitted. Call fit_explainer() first.")
        
        try:
            # Calculate SHAP values
            shap_values = self.explainer.shap_values(X)
            
            # Store feature names
            if feature_names is not None:
                self.feature_names = feature_names
            elif hasattr(X, 'columns'):
                self.feature_names = list(X.columns)
            else:
                self.feature_names = [f"feature_{i}" for i in range(X.shape[1])]
            
            # Calculate feature importance
            if isinstance(shap_values, list):
                # Multi-class case
                importance = np.abs(shap_values[0]).mean(axis=0)
            else:
                # Binary or regression case
                importance = np.abs(shap_values).mean(axis=0)
            
            # Create feature importance dictionary
            feature_importance = {
                name: float(imp)
                for name, imp in zip(self.feature_names, importance)
            }
            
            # Sort by importance
            feature_importance = dict(sorted(
                feature_importance.items(),
                key=lambda x: x[1],
                reverse=True
            ))
            
            result = {
                "feature_importance": feature_importance,
                "top_features": list(feature_importance.keys())[:10]
            }
            
            if return_values:
                result["shap_values"] = shap_values
            
            return result
            
        except Exception as e:
            logger.error(f"Error generating SHAP explanation: {e}")
            return {}
    
    def explain_trading_prediction(
        self,
        model: Any,
        X: pd.DataFrame,
        prediction: float,
        symbol: str,
        timestamp: str
    ) -> Dict:
        """
        Generate trading-specific explanation.
        
        Args:
            model: Trained ML model
            X: Feature DataFrame
            prediction: Model prediction
            symbol: Trading symbol
            timestamp: Prediction timestamp
            
        Returns:
            Trading explanation dictionary
        """
        # Fit explainer if not already fitted
        if self.explainer is None:
            self.fit_explainer(model, X.values)
        
        # Generate explanation
        explanation = self.explain_prediction(X.values, list(X.columns))
        
        # Add trading context
        trading_explanation = {
            "symbol": symbol,
            "timestamp": timestamp,
            "prediction": float(prediction),
            "prediction_direction": "BUY" if prediction > 0.5 else "SELL",
            "confidence": abs(prediction - 0.5) * 2,  # Scale to 0-1
            "feature_importance": explanation.get("feature_importance", {}),
            "top_features": explanation.get("top_features", []),
            "explanation_summary": self._generate_summary(explanation, prediction)
        }
        
        return trading_explanation
    
    def _generate_summary(self, explanation: Dict, prediction: float) -> str:
        """Generate human-readable explanation summary."""
        top_features = explanation.get("top_features", [])[:3]
        direction = "BUY" if prediction > 0.5 else "SELL"
        
        summary = f"Model predicts {direction} signal. "
        summary += f"Top influencing features: {', '.join(top_features)}. "
        
        return summary
    
    def save_explanation(
        self,
        explanation: Dict,
        filepath: str,
        format: str = "json"
    ) -> None:
        """
        Save explanation to file.
        
        Args:
            explanation: Explanation dictionary
            filepath: Output file path
            format: Output format ("json", "csv")
        """
        try:
            if format == "json":
                with open(filepath, 'w') as f:
                    json.dump(explanation, f, indent=2, default=str)
            elif format == "csv":
                # Save feature importance as CSV
                importance_df = pd.DataFrame([
                    {"feature": k, "importance": v}
                    for k, v in explanation.get("feature_importance", {}).items()
                ])
                importance_df.to_csv(filepath, index=False)
            
            logger.info(f"Explanation saved to {filepath}")
            
        except Exception as e:
            logger.error(f"Error saving explanation: {e}")
    
    def get_feature_importance_plot(
        self,
        shap_values: np.ndarray,
        X: np.ndarray,
        max_display: int = 20
    ) -> Any:
        """
        Generate SHAP summary plot.
        
        Args:
            shap_values: SHAP values array
            X: Feature values
            max_display: Maximum number of features to display
            
        Returns:
            Matplotlib figure
        """
        try:
            import matplotlib.pyplot as plt
            
            # Create summary plot
            self.shap.summary_plot(
                shap_values,
                X,
                feature_names=self.feature_names,
                max_display=max_display,
                show=False
            )
            
            fig = plt.gcf()
            return fig
            
        except Exception as e:
            logger.error(f"Error generating plot: {e}")
            return None
    
    def batch_explain(
        self,
        model: Any,
        X: pd.DataFrame,
        predictions: np.ndarray,
        symbols: List[str],
        timestamps: List[str]
    ) -> List[Dict]:
        """
        Generate explanations for multiple predictions.
        
        Args:
            model: Trained ML model
            X: Feature DataFrame
            predictions: Array of predictions
            symbols: List of symbols
            timestamps: List of timestamps
            
        Returns:
            List of explanation dictionaries
        """
        explanations = []
        
        for i in range(len(predictions)):
            try:
                explanation = self.explain_trading_prediction(
                    model,
                    X.iloc[i:i+1],
                    predictions[i],
                    symbols[i],
                    timestamps[i]
                )
                explanations.append(explanation)
            except Exception as e:
                logger.warning(f"Failed to explain prediction {i}: {e}")
        
        return explanations


# Example usage
if __name__ == "__main__":
    print("Testing SHAP Explainer...")
    
    try:
        from sklearn.ensemble import RandomForestClassifier
        from sklearn.datasets import make_classification
        
        # Create sample data
        X, y = make_classification(n_samples=100, n_features=10, random_state=42)
        feature_names = [f"feature_{i}" for i in range(X.shape[1])]
        X_df = pd.DataFrame(X, columns=feature_names)
        
        # Train a simple model
        model = RandomForestClassifier(n_estimators=10, random_state=42)
        model.fit(X, y)
        
        # Create SHAP explainer
        explainer = SHAPExplainer(model_type="tree")
        explainer.fit_explainer(model)
        
        # Generate explanation for a single prediction
        prediction = model.predict_proba(X[0:1])[0][1]
        explanation = explainer.explain_trading_prediction(
            model,
            X_df.iloc[0:1],
            prediction,
            "BTCUSDT",
            "2024-01-01T00:00:00"
        )
        
        print("\nExplanation Results:")
        print(f"Symbol: {explanation['symbol']}")
        print(f"Prediction: {explanation['prediction']:.4f}")
        print(f"Direction: {explanation['prediction_direction']}")
        print(f"Top Features: {explanation['top_features'][:5]}")
        print(f"Summary: {explanation['explanation_summary']}")
        
        # Save explanation
        explainer.save_explanation(explanation, "test_explanation.json")
        print("\nExplanation saved to test_explanation.json")
        
        print("\nSHAP explainer test completed successfully!")
        
    except Exception as e:
        print(f"Test failed: {e}")
        import traceback
        traceback.print_exc()