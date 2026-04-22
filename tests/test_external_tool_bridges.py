import json
from pathlib import Path
from types import SimpleNamespace

import pandas as pd

from data_providers.openbb_provider import OpenBBDataProvider
from tools.platform_signal_exports import export_hummingbot


class _Payload:
    def __init__(self, rows):
        self.results = rows
        self._df = pd.DataFrame(rows)

    def to_df(self):
        return self._df.copy()


class _CallablePayload:
    def __init__(self, rows):
        self.rows = rows
        self.calls = []

    def __call__(self, **kwargs):
        self.calls.append(kwargs)
        return _Payload(self.rows)


def _fake_obb():
    crypto_hist = _CallablePayload(
        [
            {"date": "2026-04-20", "open": 10, "high": 11, "low": 9, "close": 10.5, "volume": 100},
            {"date": "2026-04-21", "open": 11, "high": 12, "low": 10, "close": 11.5, "volume": 110},
            {"date": "2026-04-22", "open": 12, "high": 13, "low": 11, "close": 12.5, "volume": 120},
        ]
    )
    equity_hist = _CallablePayload(
        [
            {"date": "2026-04-21", "open": 200, "high": 202, "low": 198, "close": 201, "volume": 1000},
        ]
    )
    quote = _CallablePayload(
        [
            {"symbol": "AAPL", "last_price": 201.0, "name": "Apple Inc."},
        ]
    )
    news = _CallablePayload(
        [
            {"date": "2026-04-21T10:00:00Z", "title": "Headline 1", "url": "https://example.com/1"},
            {
                "date": "2026-04-21T11:00:00Z",
                "title": "Headline 2",
                "url": "https://example.com/2",
                "sentiment": "positive",
            },
        ]
    )
    facts = _CallablePayload(
        [
            {
                "symbol": "AAPL",
                "name": "Apple Inc.",
                "value": 123.4,
                "reported_date": "2026-01-31",
            }
        ]
    )

    return SimpleNamespace(
        crypto=SimpleNamespace(price=SimpleNamespace(historical=crypto_hist)),
        equity=SimpleNamespace(
            price=SimpleNamespace(historical=equity_hist, quote=quote),
            compare=SimpleNamespace(company_facts=facts),
        ),
        currency=SimpleNamespace(price=SimpleNamespace(historical=_CallablePayload([]))),
        index=SimpleNamespace(price=SimpleNamespace(historical=_CallablePayload([]))),
        news=SimpleNamespace(company=news),
        _stubs=SimpleNamespace(
            crypto_hist=crypto_hist,
            equity_hist=equity_hist,
            quote=quote,
            news=news,
            facts=facts,
        ),
    )


def test_openbb_provider_fetches_ohlcv_and_applies_limit() -> None:
    obb = _fake_obb()
    provider = OpenBBDataProvider(obb_client=obb)

    df = provider.get_ohlcv("BTCUSD", asset_type="crypto", interval="1d", limit=2)

    assert list(df["close"]) == [11.5, 12.5]
    assert obb._stubs.crypto_hist.calls[0]["symbol"] == "BTCUSD"
    assert obb._stubs.crypto_hist.calls[0]["provider"] == "yfinance"


def test_openbb_provider_fetches_quote_news_and_company_facts() -> None:
    obb = _fake_obb()
    provider = OpenBBDataProvider(obb_client=obb)

    quote = provider.get_quote("AAPL", asset_type="equity")
    news = provider.get_news_sentiment("AAPL", limit=2)
    facts = provider.get_company_facts("AAPL", fact="RevenueFromContractWithCustomerExcludingAssessedTax")

    assert quote["symbol"] == "AAPL"
    assert news["article_count"] == 2
    assert news["sentiment_counts"] == {"positive": 1}
    assert facts[0]["symbol"] == "AAPL"
    assert obb._stubs.news.calls[0]["symbol"] == "AAPL"
    assert obb._stubs.facts.calls[0]["fact"] == "RevenueFromContractWithCustomerExcludingAssessedTax"


def test_hummingbot_export_writes_controller_candidates(tmp_path: Path) -> None:
    active = [
        {
            "symbol": "BTCUSDT",
            "direction": "LONG",
            "confidence": 0.81,
            "entry_price": 100.0,
            "take_profit": 110.0,
            "stop_loss": 95.0,
            "strategy": "alpha_breakout",
            "source_system": "alpha_engine",
        },
        {
            "symbol": "SPY",
            "direction": "LONG",
            "confidence": 0.92,
        },
    ]

    result = export_hummingbot(active, tmp_path)
    payload = json.loads((tmp_path / "hummingbot_candidates.json").read_text(encoding="utf-8"))

    assert result["candidates"] == 1
    assert payload["controller_hint"] == "directional_trading"
    assert payload["candidates"][0]["trading_pair"] == "BTC-USDT"
    assert payload["candidates"][0]["risk_reward"] == 2.0
