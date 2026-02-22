"""
FastAPI Inference Server — REST API for Predictions
===================================================

Optional: Run predictions as a REST API service.

Usage:
  uvicorn ml_crypto_predictor.inference.api:app --host 0.0.0.0 --port 8000

Endpoints:
  GET /health              - Health check
  GET /predict/{pair}      - Predict single pair
  POST /predict/all        - Batch predict all pairs
  GET /top-picks           - Get top N picks
  GET /regime              - Current market regime
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
import sys
from pathlib import Path

# Add project root
PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from ml_crypto_predictor.inference.predictor import WorldClassPredictor

app = FastAPI(
    title="Antigravity Crypto Prediction API",
    description="World-class crypto prediction service using multi-researcher ML framework",
    version="1.0.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global predictor (lazy init)
_predictor = None


def get_predictor():
    """Get or initialize predictor singleton."""
    global _predictor
    if _predictor is None:
        _predictor = WorldClassPredictor()
    return _predictor


class PredictionRequest(BaseModel):
    pair: str
    timeframe: str = "1h"
    min_confidence: float = 30.0


class BatchPredictionRequest(BaseModel):
    pairs: List[str]
    timeframes: List[str] = ["1h"]
    min_confidence: float = 30.0


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "healthy", "timestamp": datetime.now(timezone.utc).isoformat()}


@app.get("/predict/{pair}")
async def predict_single(pair: str, timeframe: str = "1h"):
    """Predict for a single pair."""
    predictor = get_predictor()
    result = predictor.predict_single(pair.upper(), timeframe)
    
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    
    return result


@app.post("/predict/all")
async def predict_all(request: BatchPredictionRequest):
    """Batch predict for multiple pairs."""
    predictor = get_predictor()
    result = predictor.predict_all(
        [p.upper() for p in request.pairs],
        timeframes=request.timeframes,
        min_confidence=request.min_confidence
    )
    return result


@app.get("/top-picks")
async def get_top_picks(n: int = 6, timeframe: str = "1h"):
    """Get top N picks across all pairs."""
    predictor = get_predictor()
    result = predictor.predict_all(
        CRYPTO_PAIRS,
        timeframes=[timeframe],
        min_confidence=0  # Get all, then sort
    )
    top_picks = predictor.get_top_picks(result, n)
    return {"top_picks": top_picks, "count": len(top_picks)}


@app.get("/regime")
async def get_regime(pair: str = "BTCUSDT", timeframe: str = "1d"):
    """Get current market regime."""
    predictor = get_predictor()
    if predictor.regime_detector.model:
        from ml_crypto_predictor.enhanced_models.data_fetcher import fetch_klines
        from ml_crypto_predictor.enhanced_models.config import TIMEFRAMES
        
        df = fetch_klines(pair, TIMEFRAMES[timeframe]["interval"], 100)
        if df.empty:
            raise HTTPException(status_code=400, detail="Failed to fetch data")
        
        regime = predictor.regime_detector.detect_current_regime(df)
        return regime
    else:
        raise HTTPException(status_code=503, detail="Regime detector not available")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
