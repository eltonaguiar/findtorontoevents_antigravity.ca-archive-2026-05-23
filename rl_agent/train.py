"""
Train PPO agent on historical crypto data.

Usage:
    python -m rl_agent.train --pair BTCUSDT --episodes 100
"""
import os
import sys
import argparse
import numpy as np
import logging

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from rl_agent.trading_env import CryptoTradingEnv
from rl_agent.ppo_agent import SimplePPOAgent

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def generate_synthetic_prices(n: int = 5000, mu: float = 0.0001, sigma: float = 0.02) -> np.ndarray:
    """Generate synthetic GBM price series for testing."""
    returns = np.random.normal(mu, sigma, n)
    prices = 60000 * np.exp(np.cumsum(returns))
    return prices


def train(
    prices: np.ndarray,
    n_episodes: int = 100,
    sharpe_penalty: float = 0.1,
) -> dict:
    """
    Train PPO agent on price data.

    Returns training summary.
    """
    env = CryptoTradingEnv(prices, sharpe_penalty=sharpe_penalty)
    agent = SimplePPOAgent(obs_dim=env.observation_dim, n_actions=env.n_actions)

    best_sharpe = -np.inf
    history = []

    for episode in range(n_episodes):
        obs = env.reset()

        observations, actions, rewards, log_probs, values, dones = [], [], [], [], [], []

        while not env.done:
            action, log_prob, value = agent.act(obs)
            next_obs, reward, done, info = env.step(action)

            observations.append(obs)
            actions.append(action)
            rewards.append(reward)
            log_probs.append(log_prob)
            values.append(value)
            dones.append(done)

            obs = next_obs

        # PPO update
        agent.update(observations, actions, rewards, log_probs, values, dones)

        stats = env.get_episode_stats()
        history.append(stats)

        if stats["sharpe"] > best_sharpe:
            best_sharpe = stats["sharpe"]

        if (episode + 1) % 10 == 0:
            logger.info(
                "Episode %d/%d: return=%.2f%%, sharpe=%.2f, max_dd=%.1f%%, best_sharpe=%.2f",
                episode + 1, n_episodes,
                stats["total_return"] * 100,
                stats["sharpe"],
                stats["max_drawdown"] * 100,
                best_sharpe,
            )

    return {
        "n_episodes": n_episodes,
        "best_sharpe": float(best_sharpe),
        "final_return": float(history[-1]["total_return"]),
        "final_sharpe": float(history[-1]["sharpe"]),
        "history": history,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train PPO Trading Agent")
    parser.add_argument("--episodes", type=int, default=50)
    parser.add_argument("--sharpe-penalty", type=float, default=0.1)
    args = parser.parse_args()

    logger.info("Generating synthetic price data for training...")
    prices = generate_synthetic_prices(5000)

    logger.info("Training PPO agent for %d episodes...", args.episodes)
    results = train(prices, n_episodes=args.episodes, sharpe_penalty=args.sharpe_penalty)

    logger.info("Training complete!")
    logger.info("Best Sharpe: %.2f", results["best_sharpe"])
    logger.info("Final Return: %.2f%%", results["final_return"] * 100)
