#!/usr/bin/env python3
"""
model_failover.py - Circuit Breaker + Exponential Backoff for OpenRouter

Part of TradingAgents integration for findtorontoevents.ca/audit.

Features:
- Smart model chain with currently viable models
- Circuit breaker: 3 consecutive failures → 5-minute cooldown
- Exponential backoff: 2^attempt seconds (max 32s)
- Automatic Windows environment variable bridge when running in WSL
- Graceful fallback to offline simulation when all models fail
"""

import os
import time
import json
import logging
import subprocess
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any, List
from dataclasses import dataclass
from enum import Enum

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("model_failover")


def get_windows_env(name: str) -> Optional[str]:
    """Retrieve env var from Windows when running in WSL."""
    val = os.environ.get(name)
    if val:
        return val
    try:
        result = subprocess.run(
            ["cmd.exe", "/c", f"echo %{name}%"],
            capture_output=True, text=True, timeout=4
        )
        value = result.stdout.strip()
        if value and value != f"%{name}%":
            logger.info(f"Retrieved {name} from Windows environment")
            return value
    except Exception:
        pass
    return None


class ModelStatus(Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    CIRCUIT_OPEN = "circuit_open"


@dataclass
class ModelHealth:
    name: str
    success_count: int = 0
    failure_count: int = 0
    consecutive_failures: int = 0
    last_success: Optional[datetime] = None
    last_failure: Optional[datetime] = None
    avg_latency_ms: float = 0.0
    status: ModelStatus = ModelStatus.HEALTHY
    circuit_open_until: Optional[datetime] = None

    def record_success(self, latency_ms: float):
        self.success_count += 1
        self.consecutive_failures = 0
        self.last_success = datetime.now(timezone.utc)
        self.status = ModelStatus.HEALTHY
        self.circuit_open_until = None
        if self.avg_latency_ms == 0:
            self.avg_latency_ms = latency_ms
        else:
            self.avg_latency_ms = 0.8 * self.avg_latency_ms + 0.2 * latency_ms

    def record_failure(self):
        self.failure_count += 1
        self.consecutive_failures += 1
        self.last_failure = datetime.now(timezone.utc)
        if self.consecutive_failures >= 3:
            self.status = ModelStatus.CIRCUIT_OPEN
            self.circuit_open_until = datetime.now(timezone.utc) + timedelta(minutes=5)
            logger.warning(f"Circuit breaker OPEN for {self.name}")

    def is_available(self) -> bool:
        if self.status != ModelStatus.CIRCUIT_OPEN:
            return True
        if self.circuit_open_until and datetime.now(timezone.utc) > self.circuit_open_until:
            self.status = ModelStatus.HEALTHY
            self.consecutive_failures = 0
            self.circuit_open_until = None
            return True
        return False


class ModelChain:
    """
    Updated model chain (May 2026) — prioritizes models that are still
    reasonably available on OpenRouter. Falls back to openrouter/auto.
    """

    DEFAULT_CHAIN = [
        "meta-llama/llama-3.3-70b-instruct:free",
        "google/gemini-flash-1.5:free",
        "mistralai/mistral-7b-instruct:free",
        "qwen/qwen-2.5-32b-instruct:free",
        "openrouter/auto",           # last resort - lets OpenRouter pick
    ]

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or get_windows_env("OPENROUTER_API_KEY")
        self.models: List[str] = self.DEFAULT_CHAIN.copy()
        self.health: Dict[str, ModelHealth] = {m: ModelHealth(name=m) for m in self.models}
        self.offline_mode = not bool(self.api_key)

        if self.offline_mode:
            logger.warning("No OPENROUTER_API_KEY found — running in offline simulation mode")
        else:
            logger.info(f"OpenRouter key detected — {len(self.models)} models in failover chain")

    def _call_openrouter(self, model: str, prompt: str, system_prompt: str = "") -> Optional[Dict[str, Any]]:
        import requests

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "HTTP-Referer": "https://findtorontoevents.ca",
            "X-Title": "TradingAgents",
            "Content-Type": "application/json",
        }

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": model,
            "messages": messages,
            "max_tokens": 600,
            "temperature": 0.6,
        }

        start = time.time()
        try:
            resp = requests.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers=headers, json=payload, timeout=20
            )
            latency_ms = (time.time() - start) * 1000

            if resp.status_code == 200:
                data = resp.json()
                content = data["choices"][0]["message"]["content"]
                self.health[model].record_success(latency_ms)
                logger.info(f"✓ {model} responded in {latency_ms:.0f}ms")
                return {"raw": content, "model_used": model}
            else:
                logger.warning(f"✗ {model} HTTP {resp.status_code}")
                self.health[model].record_failure()
                return None
        except Exception as e:
            self.health[model].record_failure()
            logger.error(f"✗ {model} failed: {e}")
            return None

    def _simulate_response(self, prompt: str) -> Dict[str, Any]:
        import random
        random.seed(hash(prompt) % 2**32)
        direction = random.choice(["LONG", "SHORT"])
        confidence = round(random.uniform(0.52, 0.78), 4)
        return {
            "direction": direction,
            "confidence": confidence,
            "rationale": "Offline simulation (no working LLM available)",
            "model_used": "simulation_fallback",
        }

    def call_with_failover(self, prompt: str, system_prompt: str = "") -> Dict[str, Any]:
        if self.offline_mode:
            return self._simulate_response(prompt)

        for attempt, model in enumerate(self.models):
            health = self.health[model]
            if not health.is_available():
                continue
            if attempt > 0:
                delay = min(2 ** (attempt - 1), 32)
                time.sleep(delay)

            result = self._call_openrouter(model, prompt, system_prompt)
            if result:
                return result

        logger.warning("All models failed — falling back to simulation")
        return self._simulate_response(prompt)

    def get_health_report(self) -> Dict[str, Any]:
        return {name: {
            "status": h.status.value,
            "success": h.success_count,
            "failures": h.failure_count,
            "consecutive_failures": h.consecutive_failures,
        } for name, h in self.health.items()}


if __name__ == "__main__":
    chain = ModelChain()
    result = chain.call_with_failover("Analyze AAPL. Return JSON with direction, confidence, rationale.")
    print(json.dumps(result, indent=2))