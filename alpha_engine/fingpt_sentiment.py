"""FinGPT-style sentiment feature: single scalar per (symbol, asset_class).

This module exposes ONE feature contract — `fingpt_sentiment(symbol, asset_class)`
returning a float in [-1.0, +1.0] or `None`. It is NOT a platform, pipeline or
training system; it is a read-only feature provider intended to be attached as
a sidecar field on non-crypto picks (equity / forex / commodity).

Scope boundaries (hard):
  * CRYPTO / MEME picks: always return None (covered elsewhere by CryptoPanic).
  * No synthetic / placeholder / rule-based keyword scores. If the real model
    is unavailable and the hosted API is not configured, return None and let
    the pipeline degrade gracefully.
  * No new hard dependencies: `transformers` + `torch` are OPTIONAL; absent →
    return None, never crash.
  * No heavy work at import time: model is lazy-loaded on first scoring call.

Fallback chain (per repo API-failover rule, 3+ levels):
  1. Hosted FinGPT-compatible API  (env: FINGPT_API_URL + FINGPT_API_KEY)
  2. Local FinBERT via transformers (env: FINBERT_MODEL, default ProsusAI/finbert)
  3. Return None (never a synthetic fallback)

News text source fallback chain (real data only, per CLAUDE.md):
  1. NewsAPI.org    (env: NEWSAPIDOTORG or NEWSAPI_KEY)
  2. GNews          (env: GNEWS_API_KEY)
  3. TheNewsAPI     (env: THENEWSAPI)
  4. Mediastack     (env: MEDIASTACK_API_KEY)
  5. None  ->  no text available, feature emits None.

Typical use:
    from alpha_engine.fingpt_sentiment import fingpt_sentiment
    score = fingpt_sentiment("AAPL", asset_class="EQUITY")  # -> 0.42 or None

This file REPLACES a broader, crypto-centric earlier draft. The prior draft
returned rule-based keyword sentiment as a fallback which violates the repo's
"no synthetic / placeholder data" rule (see CLAUDE.md + memory notes).
"""

from __future__ import annotations

import json
import logging
import os
import ssl
import time
import urllib.parse
import urllib.request
from typing import Iterable, Optional

logger = logging.getLogger("alpha_engine.fingpt_sentiment")


# ---------------------------------------------------------------------------
# Config (env-driven; no hard-coded secrets)
# ---------------------------------------------------------------------------

# Asset classes we refuse to score (already covered by CryptoPanic sentiment).
_CRYPTO_CLASSES = {"crypto", "meme", "memecoin", "altcoin"}

# Hosted FinGPT-compatible endpoint (e.g. HF Inference API for a FinGPT model,
# or a self-hosted /analyze endpoint that takes {"text": ...} and returns JSON
# with either {"score": float} or a HF-style classification list).
_FINGPT_API_URL = os.environ.get("FINGPT_API_URL", "").strip()
_FINGPT_API_KEY = os.environ.get("FINGPT_API_KEY", "").strip()

# Local FinBERT model id (downloaded from HF on first call, ~420MB, then cached).
_FINBERT_MODEL = os.environ.get("FINBERT_MODEL", "ProsusAI/finbert").strip()

# News API keys (match naming used elsewhere in repo — see predictions/scrapers/*).
_NEWSAPI_KEY    = os.environ.get("NEWSAPIDOTORG") or os.environ.get("NEWSAPI_KEY", "")
_GNEWS_KEY      = os.environ.get("GNEWS_API_KEY", "")
_THENEWSAPI_KEY = os.environ.get("THENEWSAPI", "")
_MEDIASTACK_KEY = os.environ.get("MEDIASTACK_API_KEY", "")

# Cache TTL for per-symbol scores (seconds). Keeps a batch scan from hammering
# the same endpoint dozens of times for the same ticker.
_CACHE_TTL_SEC = int(os.environ.get("FINGPT_CACHE_TTL_SEC", "3600"))

# Per-symbol in-memory cache: { (symbol_upper, asset_class_lower) : (score, ts) }
_SCORE_CACHE: dict[tuple[str, str], tuple[Optional[float], float]] = {}

# Lazy-loaded local FinBERT pipeline handles
_FINBERT_TOKENIZER = None
_FINBERT_MODEL_OBJ = None
_FINBERT_LOAD_ATTEMPTED = False


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def fingpt_sentiment(
    symbol: str,
    asset_class: Optional[str] = None,
    *,
    text: Optional[str] = None,
    fetch_news: bool = True,
) -> Optional[float]:
    """Return a single sentiment scalar in [-1, +1] or None.

    Contract:
      * Returns None for crypto/meme asset classes (by design).
      * Returns None when no real text is available for the symbol.
      * Returns None when neither the hosted FinGPT API nor local FinBERT is
        available (graceful degradation — never raise).
      * Never returns a synthetic / keyword-based score.

    Args:
      symbol: Ticker, e.g. 'AAPL', 'EURUSD', 'XAUUSD'. Case-insensitive.
      asset_class: Optional hint ('EQUITY', 'FOREX', 'COMMODITY', 'CRYPTO', ...).
        If crypto-ish, we short-circuit to None.
      text: If provided, score this text directly and skip news fetch. Useful
        for tests and for callers that already have their own headlines.
      fetch_news: If False, only score when `text` is provided.

    Returns:
      float in [-1.0, 1.0] or None.
    """
    sym = (symbol or "").strip().upper()
    cls = (asset_class or "").strip().lower()
    if not sym and text is None:
        return None

    if cls in _CRYPTO_CLASSES:
        # Crypto sentiment is handled by alpha_engine/cryptopanic_feargreed.py.
        return None

    # Direct-text path: no cache, no fetch. Useful for tests + batch callers.
    if text is not None:
        stripped = text.strip()
        if not stripped:
            return None
        return _score_text(stripped)

    # Symbol path: cache + real news fetch.
    cache_key = (sym, cls)
    now = time.time()
    cached = _SCORE_CACHE.get(cache_key)
    if cached is not None and (now - cached[1]) < _CACHE_TTL_SEC:
        return cached[0]

    score: Optional[float] = None
    if fetch_news:
        headlines = _fetch_headlines(sym, cls)
        if headlines:
            # Aggregate per-headline scores with equal weight. We keep the
            # aggregate simple so this stays a "feature contract" and not a
            # scoring platform.
            per_headline: list[float] = []
            for h in headlines:
                s = _score_text(h)
                if s is not None:
                    per_headline.append(s)
            if per_headline:
                score = max(-1.0, min(1.0, sum(per_headline) / len(per_headline)))

    _SCORE_CACHE[cache_key] = (score, now)
    return score


def clear_cache() -> None:
    """Drop the in-memory per-symbol score cache. Used by tests."""
    _SCORE_CACHE.clear()


# ---------------------------------------------------------------------------
# Scoring: hosted API -> local FinBERT -> None
# ---------------------------------------------------------------------------

def _score_text(text: str) -> Optional[float]:
    """Score a single text blob. Fallback chain: API -> local FinBERT -> None.

    Every backend is wrapped in a try/except so a single misbehaving scorer
    can NEVER take down the host pipeline (graceful-degradation contract).
    """
    # 1. Hosted FinGPT-compatible API (only if both url+key configured).
    if _FINGPT_API_URL and _FINGPT_API_KEY:
        try:
            api_score = _score_via_hosted_api(text)
        except Exception as e:
            logger.debug("hosted FinGPT API raised unexpectedly: %s", e)
            api_score = None
        if api_score is not None:
            return api_score

    # 2. Local FinBERT (lazy-loaded; absent deps -> None).
    try:
        local_score = _score_via_finbert(text)
    except Exception as e:
        logger.debug("FinBERT raised unexpectedly: %s", e)
        local_score = None
    if local_score is not None:
        return local_score

    # 3. No synthetic fallback. Degrade gracefully.
    return None


def _score_via_hosted_api(text: str) -> Optional[float]:
    """POST to a hosted FinGPT/FinBERT endpoint. Accepts two response shapes.

    Expected JSON response shapes:
      * {"score": <float in [-1, 1]>}                              (preferred)
      * HF Inference API classification: a list of [{"label": "...",
        "score": ...}, ...] where labels include positive/negative/neutral.
    """
    try:
        ctx = ssl.create_default_context()
        payload = json.dumps({"text": text, "inputs": text}).encode("utf-8")
        req = urllib.request.Request(
            _FINGPT_API_URL,
            data=payload,
            headers={
                "Authorization": f"Bearer {_FINGPT_API_KEY}",
                "Content-Type": "application/json",
                "User-Agent": "AlphaEngine/fingpt_sentiment",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10, context=ctx) as resp:
            raw = resp.read()
        data = json.loads(raw)
    except Exception as e:
        logger.debug("hosted FinGPT API failed: %s", e)
        return None

    # Shape 1: flat score
    if isinstance(data, dict) and "score" in data:
        try:
            s = float(data["score"])
            return max(-1.0, min(1.0, s))
        except (TypeError, ValueError):
            return None

    # Shape 2: HF-style list of {label, score}
    items: Iterable = ()
    if isinstance(data, list):
        # HF Inference sometimes wraps in outer list
        if data and isinstance(data[0], list):
            items = data[0]
        else:
            items = data
    if items:
        pos = neg = 0.0
        for item in items:
            if not isinstance(item, dict):
                continue
            label = str(item.get("label", "")).lower()
            try:
                sc = float(item.get("score", 0.0))
            except (TypeError, ValueError):
                continue
            if "pos" in label:
                pos = sc
            elif "neg" in label:
                neg = sc
        if pos or neg:
            return max(-1.0, min(1.0, pos - neg))

    return None


def _score_via_finbert(text: str) -> Optional[float]:
    """Local ProsusAI/finbert inference. None if transformers/torch unavailable."""
    global _FINBERT_TOKENIZER, _FINBERT_MODEL_OBJ, _FINBERT_LOAD_ATTEMPTED

    if _FINBERT_TOKENIZER is None:
        if _FINBERT_LOAD_ATTEMPTED:
            return None
        _FINBERT_LOAD_ATTEMPTED = True
        try:
            from transformers import (  # type: ignore
                AutoModelForSequenceClassification,
                AutoTokenizer,
            )
            _FINBERT_TOKENIZER = AutoTokenizer.from_pretrained(_FINBERT_MODEL)
            _FINBERT_MODEL_OBJ = AutoModelForSequenceClassification.from_pretrained(
                _FINBERT_MODEL
            )
            _FINBERT_MODEL_OBJ.eval()
            logger.info("FinBERT loaded: %s", _FINBERT_MODEL)
        except Exception as e:
            logger.info("FinBERT unavailable (%s); fingpt_sentiment will emit None", e)
            _FINBERT_TOKENIZER = None
            _FINBERT_MODEL_OBJ = None
            return None

    try:
        import torch  # type: ignore
        inputs = _FINBERT_TOKENIZER(
            text, return_tensors="pt", truncation=True, max_length=512, padding=True
        )
        with torch.no_grad():
            logits = _FINBERT_MODEL_OBJ(**inputs).logits
        probs = torch.softmax(logits, dim=-1)[0].tolist()
    except Exception as e:
        logger.debug("FinBERT inference failed: %s", e)
        return None

    # Resolve label indices robustly — ProsusAI/finbert uses positive/negative/neutral
    # but the ordering can vary across fine-tunes, so always read id2label.
    id2label = {}
    try:
        id2label = getattr(_FINBERT_MODEL_OBJ.config, "id2label", {}) or {}
    except Exception:
        pass
    pos = neg = 0.0
    for idx, prob in enumerate(probs):
        label = str(id2label.get(idx, id2label.get(str(idx), ""))).lower()
        if "pos" in label:
            pos = float(prob)
        elif "neg" in label:
            neg = float(prob)
    if pos == 0.0 and neg == 0.0 and len(probs) >= 2:
        # Fallback to canonical ProsusAI ordering if id2label was empty.
        pos, neg = float(probs[0]), float(probs[1])

    return max(-1.0, min(1.0, pos - neg))


# ---------------------------------------------------------------------------
# Real news fetch (NewsAPI -> GNews -> TheNewsAPI -> Mediastack -> none)
# ---------------------------------------------------------------------------

def _fetch_headlines(symbol: str, asset_class: str) -> list[str]:
    """Fetch recent headlines for the symbol. Tries real endpoints in order.

    Returns a list of title strings (possibly empty). Never returns fake text.
    """
    query = _build_query(symbol, asset_class)
    for fetcher in (_fetch_newsapi, _fetch_gnews, _fetch_thenewsapi, _fetch_mediastack):
        try:
            items = fetcher(query)
        except Exception as e:
            logger.debug("%s failed for %s: %s", fetcher.__name__, symbol, e)
            continue
        if items:
            return items
    return []


def _build_query(symbol: str, asset_class: str) -> str:
    """Build a query string appropriate for the asset class."""
    sym = symbol.upper()
    if asset_class == "forex":
        # Split 6-char FX pair into base/quote for more relevant matches.
        if len(sym) == 6 and sym.isalpha():
            return f"{sym[:3]}/{sym[3:]} OR {sym}"
        return sym
    if asset_class == "commodity":
        return f"{sym} commodity OR {sym} futures"
    # Default (equity/stock/etf/penny): ticker + fallback "stock".
    return f"{sym} stock OR {sym} shares"


def _http_get_json(url: str, timeout: int = 10) -> Optional[dict]:
    ctx = ssl.create_default_context()
    req = urllib.request.Request(url, headers={"User-Agent": "AlphaEngine/fingpt_sentiment"})
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
        return json.loads(resp.read())


def _fetch_newsapi(query: str) -> list[str]:
    if not _NEWSAPI_KEY:
        return []
    params = urllib.parse.urlencode({
        "q": query,
        "language": "en",
        "sortBy": "publishedAt",
        "pageSize": 20,
        "apiKey": _NEWSAPI_KEY,
    })
    url = f"https://newsapi.org/v2/everything?{params}"
    data = _http_get_json(url)
    if not data:
        return []
    return [a.get("title", "") for a in data.get("articles", []) if a.get("title")]


def _fetch_gnews(query: str) -> list[str]:
    if not _GNEWS_KEY:
        return []
    params = urllib.parse.urlencode({
        "q": query,
        "lang": "en",
        "max": 20,
        "apikey": _GNEWS_KEY,
    })
    url = f"https://gnews.io/api/v4/search?{params}"
    data = _http_get_json(url)
    if not data:
        return []
    return [a.get("title", "") for a in data.get("articles", []) if a.get("title")]


def _fetch_thenewsapi(query: str) -> list[str]:
    if not _THENEWSAPI_KEY:
        return []
    params = urllib.parse.urlencode({
        "api_token": _THENEWSAPI_KEY,
        "search": query,
        "language": "en",
        "limit": 20,
    })
    url = f"https://api.thenewsapi.com/v1/news/all?{params}"
    data = _http_get_json(url)
    if not data:
        return []
    return [a.get("title", "") for a in data.get("data", []) if a.get("title")]


def _fetch_mediastack(query: str) -> list[str]:
    if not _MEDIASTACK_KEY:
        return []
    params = urllib.parse.urlencode({
        "access_key": _MEDIASTACK_KEY,
        "keywords": query,
        "languages": "en",
        "limit": 20,
    })
    url = f"http://api.mediastack.com/v1/news?{params}"
    data = _http_get_json(url)
    if not data:
        return []
    return [a.get("title", "") for a in data.get("data", []) if a.get("title")]


# ---------------------------------------------------------------------------
# CLI (quick smoke test; does NOT run in CI)
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    sym = sys.argv[1] if len(sys.argv) > 1 else "AAPL"
    cls = sys.argv[2] if len(sys.argv) > 2 else "EQUITY"
    s = fingpt_sentiment(sym, cls)
    print(f"fingpt_sentiment({sym}, {cls}) = {s}")
