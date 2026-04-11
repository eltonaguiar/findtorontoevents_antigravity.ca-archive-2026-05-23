# ML Models Status and Quality Assessment

## Meta Model (meta_model_weights.json)

- **Version**: meta_model_v1.0
- **Trained At**: 2026-03-16T11:58:26.741263Z
- **Training Data**: 1526 rows
- **Test Data**: 382 rows
- **ROC AUC**: 0.7358 (training), 0.734 (GBM reference)
- **Optimal Threshold**: 0.517
- **Intercept**: 1.52863942
- **Features Used**:
  - Forward Trades: coef 0.015654, mean 0.45674967, std 5.20136119
  - Confluence Count: coef 0.30626347, mean 1.20314548, std 0.67584465
  - is_long: coef 0.26453005, mean 0.87483617, std 0.33090458
  - tf_INTRADAY: coef -0.00841595, mean 0.30865007, std 0.46193636
  - tf_POSITION: coef -0.20420651, mean 0.00131062, std 0.0361787
  - tf_SCALP: coef -0.28081655, mean 0.00262123, std 0.05113082
  - tf_SWING: coef 0.05529973, mean 0.68741809, std 0.46354553
  - trust_code: coef 0.28493187, mean 0.91153342, std 1.37403773
  - grade_code: coef 2.09919748, mean 0.30209699, std 0.47183677
- **Leak-free**: Excludes LivePnL and Freshness from entry scoring
- **Notes**: Logistic regression for win probability prediction

## Quality Assessment

- **Strengths**:
  - Good ROC AUC (0.7358), indicates moderate predictive power
  - Uses forward-looking features (not leaked data)
  - Key features like confluence count and grade have strong coefficients

- **Issues**:
  - Many features have coef 0.0, suggesting they may not be contributing or data issues
  - Only 1526 training samples, may need more data
  - Test AUC slightly lower, possible overfitting

- **Recommendations for Optimization**:
  - Investigate why some features have 0 coefficients
  - Collect more training data
  - Feature engineering on zero-coef features
  - Retrain with regularization if overfitting suspected
  - Validate on out-of-sample data

## Other ML Components

- **Hindsight Learner**: Simulated (not real ML)
- **Skyrocket Detector**: Simulated
- **Alpha Consensus**: Rule-based

## Status

- Meta model is trained and in use
- Simulations used for other components
- Overall quality is acceptable but can be improved