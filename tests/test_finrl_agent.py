"""Unit tests for alpha_engine.finrl_agent.

Tests cover:
  - TradingEnv: reset, step (buy/sell/hold), done flag, performance metrics
  - RLFeatureEngineer: output shape and dtype
  - RLAgent: rule-based fallback, predict returns valid action, train returns metrics
  - Edge cases: features=None, short price array
  - Gym wrapper (when gymnasium available)
"""

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from alpha_engine.finrl_agent import (  # noqa: E402
    TradingEnv,
    RLAgent,
    RLFeatureEngineer,
    _SB3_AVAILABLE,
    _GYM_AVAILABLE,
)


def _make_prices(n: int = 500, seed: int = 42) -> np.ndarray:
    """Create synthetic price series for testing."""
    np.random.seed(seed)
    return 100.0 + np.cumsum(np.random.randn(n) * 0.1)


class TestTradingEnv(unittest.TestCase):
    """Tests for the gym-style trading environment."""

    def test_trading_env_reset(self):
        """env.reset() returns observation of correct shape."""
        prices = _make_prices(500)
        eng = RLFeatureEngineer()
        features = eng.build_features(prices)
        env = TradingEnv(prices, features, lookback_window=20)
        obs = env.reset()
        # obs_shape = (lookback, n_features + 2)
        self.assertEqual(obs.shape[0], 20)  # lookback
        self.assertEqual(obs.shape[1], 8 + 2)  # 8 features + position + unrealized_pnl
        self.assertEqual(obs.dtype, np.float32)

    def test_trading_env_step_buy(self):
        """Step with BUY action → position increases."""
        prices = _make_prices(500)
        env = TradingEnv(prices, lookback_window=20)
        env.reset()
        obs, reward, done, info = env.step(TradingEnv.ACTION_BUY)
        self.assertGreater(env.position, 0)

    def test_trading_env_step_sell(self):
        """Step with SELL action → position decreases."""
        prices = _make_prices(500)
        env = TradingEnv(prices, lookback_window=20)
        env.reset()
        obs, reward, done, info = env.step(TradingEnv.ACTION_SELL)
        self.assertLess(env.position, 0)

    def test_trading_env_done_flag(self):
        """Episode ends after all steps."""
        prices = _make_prices(50)  # Short series
        env = TradingEnv(prices, lookback_window=5)
        env.reset()
        done = False
        steps = 0
        while not done and steps < 100:
            _, _, done, _ = env.step(TradingEnv.ACTION_HOLD)
            steps += 1
        self.assertTrue(done)

    def test_trading_env_performance_metrics(self):
        """get_performance_metrics() returns dict with expected keys."""
        prices = _make_prices(500)
        env = TradingEnv(prices, lookback_window=20)
        env.reset()
        for _ in range(50):
            _, _, done, _ = env.step(np.random.randint(0, 5))
            if done:
                break
        metrics = env.get_performance_metrics()
        self.assertIn("total_pnl", metrics)
        self.assertIn("sharpe_ratio", metrics)
        self.assertIn("total_trades", metrics)


class TestRLFeatureEngineer(unittest.TestCase):
    """Tests for RL feature engineering."""

    def test_feature_engineer_output(self):
        """build_features(prices) returns 2D array with 8 features."""
        prices = _make_prices(500)
        eng = RLFeatureEngineer()
        features = eng.build_features(prices)
        self.assertEqual(features.ndim, 2)
        self.assertEqual(features.shape[0], len(prices))
        self.assertEqual(features.shape[1], 8)

    def test_features_are_finite(self):
        """Feature values should be finite (no NaN/Inf)."""
        prices = _make_prices(500)
        eng = RLFeatureEngineer()
        features = eng.build_features(prices)
        self.assertTrue(np.all(np.isfinite(features)))


class TestRLAgent(unittest.TestCase):
    """Tests for the RL agent (rule-based fallback when SB3 unavailable).

    Note: predict() and train() tests work without SB3 because the
    rule-based fallback is always active. When SB3 is installed,
    the agent delegates to it; otherwise the fallback handles it.
    """

    def test_rl_agent_rule_based_fallback(self):
        """Without SB3 → uses rule-based agent."""
        prices = _make_prices(200)
        eng = RLFeatureEngineer()
        features = eng.build_features(prices)
        env = TradingEnv(prices, features)
        agent = RLAgent(env, algorithm="ppo")
        if not _SB3_AVAILABLE:
            self.assertIsNone(agent._model)

    def test_rl_agent_predict_returns_action(self):
        """agent.predict(obs) returns action in range [0, 4]."""
        prices = _make_prices(200)
        eng = RLFeatureEngineer()
        features = eng.build_features(prices)
        env = TradingEnv(prices, features)
        agent = RLAgent(env, algorithm="ppo")
        obs = env.reset()
        action, info = agent.predict(obs)
        self.assertGreaterEqual(action, 0)
        self.assertLessEqual(action, 4)
        self.assertIn("source", info)

    def test_rl_agent_train_returns_metrics(self):
        """agent.train(100) returns dict with training metrics."""
        prices = _make_prices(200)
        eng = RLFeatureEngineer()
        features = eng.build_features(prices)
        env = TradingEnv(prices, features)
        agent = RLAgent(env, algorithm="ppo")
        metrics = agent.train(total_timesteps=100)
        self.assertIsInstance(metrics, dict)
        self.assertIn("algorithm", metrics)
        self.assertIn("total_timesteps", metrics)

    def test_numpy_none_check(self):
        """features=None → creates zeros (not numpy truth-value ValueError)."""
        prices = _make_prices(200)
        # This used to crash with "ValueError: The truth value of an array is ambiguous"
        env = TradingEnv(prices, features=None)
        self.assertEqual(env.features.shape, (len(prices), 1))
        self.assertTrue(np.all(env.features == 0))

    def test_short_price_array(self):
        """Prices array of length 1 → env handles gracefully."""
        prices = np.array([100.0])
        env = TradingEnv(prices, lookback_window=1)
        obs = env.reset()
        # Should immediately be done or very close
        self.assertIsNotNone(obs)


if __name__ == "__main__":
    unittest.main()
