# Multi-Researcher Framework — Academic Deep Learning

A collaborative multi-agent system for comprehensive cryptocurrency prediction research. Each researcher specializes in a different academic deep learning approach, following rigorous scientific methodology.

## Architecture

```
ml_crypto_predictor/researchers/
├── __init__.py           # Package exports
├── base.py               # Abstract Researcher base class
├── coordinator.py        # Orchestrates multi-researcher collaboration
├── config.py             # Centralized configuration
├── example_usage.py      # Example script to run the framework
├── README.md             # This file
│
├── sequence_researcher.py      # LSTM/GRU/CNN temporal models
├── transformer_researcher.py   # Attention-based architectures
├── graph_neural_researcher.py # Graph neural networks
├── contrastive_researcher.py  # Self-supervised learning
├── meta_learning_researcher.py # Few-shot adaptation
├── ensemble_researcher.py     # Stacking/boosting methods
├── regime_researcher.py       # Market regime detection
└── feature_researcher.py      # Automated feature engineering
```

## Researchers

### 1. Sequence Model Researcher (`sequence_models`)
**Specialization:** Temporal deep learning (LSTM, GRU, 1D CNN, CNN-GRU hybrids)

**Key Questions:**
- Which sequence architecture performs best on different timeframes?
- Optimal sequence length for scalping vs swing trading?
- Do CNN-GRU hybrids outperform pure RNNs?
- How do sequence models compare to traditional ML?

**Academic Foundations:**
- Deep Learning for Time Series Analysis (Fawaz et al., 2019)
- CNN-GRU Hybrid for Crypto (MDPI Mathematics, 2025)

---

### 2. Transformer Researcher (`transformers`)
**Specialization:** Attention-based models (Transformer, TFT, Informer)

**Key Questions:**
- Transformers vs LSTM/GRU: which excels at crypto prediction?
- Optimal positional encoding for financial time series?
- Efficient attention mechanisms for long sequences?
- Multi-head attention: how many heads are optimal?

**Academic Foundations:**
- Attention Is All You Need (Vaswani et al., 2017)
- Temporal Fusion Transformers (Lim et al., 2021)
- Informer: Efficient Transformer (Zhou et al., 2021)

---

### 3. Graph Neural Researcher (`graph_neural`)
**Specialization:** GNN, GAT, heterogeneous graphs, temporal GNN

**Key Questions:**
- Static vs dynamic correlation graphs?
- Can GAT learn meaningful attention between coins?
- Do heterogeneous graphs (with on-chain entities) improve predictions?
- Can temporal GNNs capture evolving correlations?

**Academic Foundations:**
- Graph Neural Networks Review (Zhang et al., 2021)
- Graph Attention Networks (Veličković et al., 2018)
- Temporal Graph Networks (Rossi et al., 2020)

---

### 4. Contrastive Learning Researcher (`contrastive`)
**Specialization:** Self-supervised learning (SimCLR, MoCo, Barlow Twins)

**Key Questions:**
- Which augmentations work best for crypto time series?
- Can multi-view contrastive learning (price+volume+orderbook) help?
- Do pretrained representations transfer across pairs?
- Does contrastive learning improve regime detection?

**Academic Foundations:**
- SimCLR (Chen et al., 2020)
- TS-TCC for Time Series (Eldele et al., 2021)
- Barlow Twins (Zbontar et al., 2021)

---

### 5. Meta-Learning Researcher (`meta_learning`)
**Specialization:** Few-shot learning, MAML, Reptile, rapid adaptation

**Key Questions:**
- MAML vs Reptile: which works better for crypto?
- How little data do we need to adapt to a new pair?
- Can we transfer from majors to meme coins?
- Can meta-learning adapt quickly to regime changes?

**Academic Foundations:**
- Model-Agnostic Meta-Learning (Finn et al., 2017)
- Reptile (Nichol et al., 2018)
- Prototypical Networks (Snell et al., 2017)

---

### 6. Ensemble Researcher (`ensemble`)
**Specialization:** Stacking, boosting, dynamic ensemble selection, Bayesian averaging

**Key Questions:**
- Optimal base learner combination for stacking?
- Can dynamic ensemble selection adapt to regimes?
- Multi-level stacking with feature propagation?
- Boosting vs stacking: which paradigm wins?
- Bayesian model averaging for uncertainty quantification?

**Academic Foundations:**
- Stacked Generalization (Wolpert, 1992)
- Super Learner (van der Laan et al., 2007)
- XGBoost (Chen & Guestrin, 2016)

---

### 7. Regime Detection Researcher (`regime_detection`)
**Specialization:** Market regime identification and adaptation

**Key Questions:**
- K-Means vs GMM vs HMM: best regime detection method?
- Can we predict regime changes 1-2 weeks in advance?
- Which model performs best in each regime?
- Volatility regime detection with GARCH?
- Liquidity regime detection?
- Cross-market regime correlation?

**Academic Foundations:**
- Regime Detection in Financial Markets (Ang & Bekaert, 2002)
- Hidden Markov Models (Hamilton, 1989)
- Volatility Regime Switching (Cai, 1994)

---

### 8. Feature Engineering Researcher (`feature_engineering`)
**Specialization:** Automated feature synthesis, selection, importance analysis

**Key Questions:**
- Manual vs automated feature engineering: which wins?
- Minimal feature set that maintains performance?
- Do nonlinear feature interactions matter?
- Which features are robust across regimes?
- Can autoencoders learn better representations?
- Cross-asset feature engineering (lead-lag, correlations)?

**Academic Foundations:**
- Deep Feature Synthesis (Kumar et al., 2016)
- SHAP (Lundberg & Lee, 2017)
- Stability Selection (Meinshausen & Bühlmann, 2010)

---

## Usage

### Quick Start

```python
from researchers import ResearchCoordinator
from researchers.config import get_active_researchers

# Initialize coordinator
coordinator = ResearchCoordinator(base_dir=Path("ml_crypto_predictor"))

# Register active researchers
from researchers import (
    SequenceModelResearcher, TransformerResearcher, EnsembleResearcher,
    RegimeResearcher, FeatureResearcher
)

for rid in get_active_researchers():
    # Create researcher with config
    researcher = researcher_class(config={"base_dir": base_dir})
    coordinator.register_researcher(researcher)

# Add research questions (or let researchers auto-generate)
# ...

# Run investigations
results = coordinator.run_investigation()

# Get synthesis report
report = coordinator._generate_synthesis_report()
```

### Run Example Script

```bash
# Run all active researchers with default questions
python -m ml_crypto_predictor.researchers.example_usage

# Run single researcher
python -c "from researchers.example_usage import run_single_researcher; run_single_researcher('sequence_models')"
```

### Configuration

Edit `researchers/config.py` to customize:

- Enable/disable researchers: `ACTIVE_RESEARCHERS`
- Resource limits: `RESOURCE_LIMITS`
- Experiment settings: `DEFAULT_EXPERIMENT_CONFIG`
- Data configuration: `DATA_CONFIG`

---

## Research Lifecycle

Each researcher follows a standardized lifecycle:

1. **formulate_questions()** → Define research questions with hypotheses
2. **prepare_data()** → Fetch and preprocess data
3. **conduct_experiment()** → Implement methodology and train models
4. **validate_findings()** → Statistical validation, reproducibility checks
5. **share_knowledge()** → Contribute to shared knowledge base

---

## Knowledge Sharing

Researchers can access each other's findings:

```python
# Get insights from other researchers
insights = researcher.get_relevant_knowledge(topic="attention")
# Returns list of relevant contributions from knowledge base
```

All results are saved to:
- `ml_crypto_predictor/results/research/<researcher_id>_<question_id>.json`
- `ml_crypto_predictor/results/research/coordinator/synthesis_report.json`
- `ml_crypto_predictor/results/research/knowledge_base.json`

---

## Dependencies

Core dependencies (already in project):
- `numpy`, `pandas`, `scikit-learn`
- `torch` (for deep learning researchers)
- `joblib`

Optional dependencies for specific researchers:
- `catboost` (for ensemble researcher)
- `lightgbm` (for ensemble researcher)
- `torch_geometric` (for graph neural researcher)
- `shap` (for feature researcher)

Install optional deps:
```bash
pip install catboost lightgbm shap
# For GNN: pip install torch-geometric
```

---

## Extending the Framework

Create a new researcher:

```python
from researchers.base import Researcher, ResearchQuestion, ResearchResult

class MyResearcher(Researcher):
    researcher_id = "my_researcher"
    name = "My Custom Researcher"
    specialization = "My specialty"
    literature = ["Paper Title (Author, Year)"]
    
    def formulate_questions(self) -> List[ResearchQuestion]:
        return [
            ResearchQuestion(
                id="my_001",
                title="My Research Question",
                description="...",
                hypothesis="...",
                methodology="...",
                success_criteria={...},
                priority=1,
            )
        ]
    
    def prepare_data(self, question: ResearchQuestion) -> Dict[str, Any]:
        # Fetch/process data
        return {"data": ...}
    
    def conduct_experiment(self, question: ResearchQuestion, data: Dict) -> ResearchResult:
        # Run experiment
        return ResearchResult(
            researcher_id=self.researcher_id,
            question_id=question.id,
            timestamp=datetime.now(timezone.utc).isoformat(),
            findings="...",
            metrics={...},
            confidence=0.8,
        )
    
    def validate_findings(self, result: ResearchResult) -> Dict[str, Any]:
        return {
            "confidence": 0.8,
            "reproducible": True,
            "limitations": [],
        }
```

Then register it with the coordinator.

---

## Current Status

**Implemented Researchers:** 8/8
- ✅ Sequence Models (LSTM/GRU/CNN)
- ✅ Transformers
- ✅ Graph Neural Networks
- ✅ Contrastive Learning
- ✅ Meta-Learning
- ✅ Ensemble Methods
- ✅ Regime Detection
- ✅ Feature Engineering

**Implementation Progress:**
- Base infrastructure: ✅ Complete
- Data preparation: ✅ Basic (uses existing `enhanced_models` data fetchers)
- Experiment execution: ⚠️ Partial (skeletons with some working examples)
- Validation: ✅ Framework complete
- Knowledge sharing: ✅ Complete

**Next Steps:**
1. Implement full training pipelines for each researcher
2. Add hyperparameter optimization
3. Enhance validation with statistical tests
4. Add experiment tracking (MLflow/Weights & Biases)
5. Implement parallel execution
6. Add more researchers (reinforcement learning, Bayesian methods)

---

## Academic Rigor

This framework enforces:
- **Reproducibility**: All experiments save code, data versions, random seeds
- **Validation**: Statistical significance testing, overfitting checks
- **Documentation**: Every research question has clear hypothesis and methodology
- **Knowledge sharing**: Results stored in shared knowledge base
- **Transparency**: All findings, limitations, and confidence levels recorded

Inspired by institutional quant research standards and academic best practices.

---

## License

Part of the Antigravity AI research platform.
