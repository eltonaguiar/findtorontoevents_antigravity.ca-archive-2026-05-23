#!/usr/bin/env python3
"""OpenBB provider adapter for Antigravity.

This is an optional adapter around the current `openbb` package.
It keeps OpenBB usage isolated behind a small API so the rest of the repo
can consume normalized OHLCV, quotes, news, and company-fact snapshots
without depending on OpenBB internals.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, Dict, Iterable, List, Optional

import logging

import pandas as pd

logger = logging.getLogger(__name__)

_ASSET_ROUTE_PREFIX = {
    "crypto": "crypto",
    "equity": "equity",
    "forex": "currency",
    "currency": "currency",
    "index": "index",
}

_DEFAULT_PROVIDER = {
    "crypto": "yfinance",
    "equity": "yfinance",
    "forex": "yfinance",
    "currency": "yfinance",
    "index": "yfinance",
}

_QUOTE_ROUTE_PREFIX = {
    "equity": "equity",
}

_openbb_provider: "OpenBBDataProvider | None" = None


def _date_to_str(value: date | datetime | str | None) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


class OpenBBDataProvider:
    """Small wrapper around OpenBB's `obb` client."""

    def __init__(self, api_key: str | None = None, obb_client: Any | None = None):
        self.obb = obb_client or self._import_obb()
        self._maybe_login(api_key)

    @staticmethod
    def _import_obb() -> Any:
        try:
            from openbb import obb
        except ImportError as exc:
            raise ImportError(
                "OpenBB is not installed. Install it with `pip install openbb`."
            ) from exc
        return obb

    def _maybe_login(self, api_key: str | None) -> None:
        if not api_key:
            return
        account = getattr(self.obb, "account", None)
        login = getattr(account, "login", None)
        if callable(login):
            try:
                login(pat=api_key)
                logger.info("OpenBB PAT login succeeded")
            except Exception as exc:  # pragma: no cover - depends on OpenBB runtime
                logger.warning("OpenBB PAT login failed: %s", exc)

    @staticmethod
    def _to_df(payload: Any) -> pd.DataFrame:
        if payload is None:
            return pd.DataFrame()
        if isinstance(payload, pd.DataFrame):
            return payload.copy()
        to_df = getattr(payload, "to_df", None)
        if callable(to_df):
            df = to_df()
            return df.copy() if isinstance(df, pd.DataFrame) else pd.DataFrame(df)
        results = getattr(payload, "results", None)
        if isinstance(results, list):
            return pd.DataFrame(results)
        if isinstance(payload, list):
            return pd.DataFrame(payload)
        return pd.DataFrame()

    @staticmethod
    def _to_records(payload: Any) -> List[Dict[str, Any]]:
        results = getattr(payload, "results", None)
        if isinstance(results, list):
            return [dict(row) for row in results if isinstance(row, dict)]

        df = OpenBBDataProvider._to_df(payload)
        if df.empty:
            return []
        return df.where(pd.notna(df), None).to_dict("records")

    def _historical_route(self, asset_type: str) -> Any:
        prefix = _ASSET_ROUTE_PREFIX.get(asset_type.lower())
        if not prefix:
            raise ValueError(f"Unsupported asset type: {asset_type}")
        return getattr(getattr(self.obb, prefix), "price").historical

    def get_ohlcv(
        self,
        symbol: str,
        asset_type: str = "crypto",
        interval: str = "1d",
        start_date: date | datetime | str | None = None,
        end_date: date | datetime | str | None = None,
        limit: int | None = 1000,
        provider: str | None = None,
    ) -> pd.DataFrame:
        """Fetch normalized OHLCV history for one symbol."""
        asset_key = asset_type.lower()
        if start_date is None:
            start_date = datetime.utcnow() - timedelta(days=30)
        if end_date is None:
            end_date = datetime.utcnow()

        kwargs = {
            "symbol": symbol,
            "start_date": _date_to_str(start_date),
            "end_date": _date_to_str(end_date),
            "interval": interval,
        }
        if provider:
            kwargs["provider"] = provider
        elif _DEFAULT_PROVIDER.get(asset_key):
            kwargs["provider"] = _DEFAULT_PROVIDER[asset_key]

        try:
            payload = self._historical_route(asset_key)(**kwargs)
            df = self._to_df(payload)
            if df.empty:
                return df

            if "date" in df.columns:
                df["date"] = pd.to_datetime(df["date"], utc=True, errors="coerce")
                df = df.sort_values("date").set_index("date")
            elif df.index.name == "date":
                df = df.sort_index()

            if limit and len(df) > limit:
                df = df.tail(limit)

            return df
        except Exception as exc:
            logger.error("OpenBB OHLCV fetch failed for %s (%s): %s", symbol, asset_type, exc)
            return pd.DataFrame()

    def get_quote(
        self,
        symbol: str,
        asset_type: str = "equity",
        provider: str | None = None,
    ) -> Dict[str, Any]:
        """Fetch a normalized quote snapshot.

        OpenBB currently exposes a quote endpoint on the equity router.
        Non-equity assets fall back to the latest OHLCV close.
        """
        asset_key = asset_type.lower()
        route_prefix = _QUOTE_ROUTE_PREFIX.get(asset_key)
        if route_prefix:
            kwargs = {"symbol": symbol}
            if provider:
                kwargs["provider"] = provider
            elif _DEFAULT_PROVIDER.get(asset_key):
                kwargs["provider"] = _DEFAULT_PROVIDER[asset_key]

            try:
                payload = getattr(getattr(self.obb, route_prefix), "price").quote(**kwargs)
                records = self._to_records(payload)
                return records[0] if records else {}
            except Exception as exc:
                logger.warning("OpenBB quote fetch failed for %s: %s", symbol, exc)

        latest = self.get_ohlcv(symbol, asset_type=asset_key, limit=1, provider=provider)
        if latest.empty:
            return {}

        row = latest.iloc[-1].to_dict()
        row["symbol"] = symbol
        if latest.index.name:
            row["date"] = latest.index[-1]
        return row

    def get_market_data(
        self,
        symbols: Iterable[str],
        asset_type: str = "crypto",
        fields: List[str] | None = None,
        interval: str = "1d",
        provider: str | None = None,
    ) -> Dict[str, Dict[str, Any]]:
        """Fetch latest market snapshot values for multiple symbols."""
        fields = fields or ["open", "high", "low", "close", "volume"]
        results: Dict[str, Dict[str, Any]] = {}

        for symbol in symbols:
            df = self.get_ohlcv(
                symbol=symbol,
                asset_type=asset_type,
                interval=interval,
                limit=1,
                provider=provider,
            )
            if df.empty:
                continue

            latest = df.iloc[-1].to_dict()
            results[symbol] = {
                field: latest.get(field)
                for field in fields
                if field in latest
            }

        return results

    def get_company_news(
        self,
        symbol: str,
        provider: str = "yfinance",
        limit: int = 20,
        start_date: date | datetime | str | None = None,
        end_date: date | datetime | str | None = None,
    ) -> List[Dict[str, Any]]:
        """Fetch company news via `obb.news.company`."""
        kwargs = {
            "symbol": symbol,
            "limit": limit,
        }
        if provider:
            kwargs["provider"] = provider
        if start_date:
            kwargs["start_date"] = _date_to_str(start_date)
        if end_date:
            kwargs["end_date"] = _date_to_str(end_date)

        try:
            payload = self.obb.news.company(**kwargs)
            return self._to_records(payload)
        except Exception as exc:
            logger.error("OpenBB company news fetch failed for %s: %s", symbol, exc)
            return []

    def get_news_sentiment(
        self,
        symbol: str,
        provider: str = "yfinance",
        limit: int = 20,
    ) -> Dict[str, Any]:
        """Compatibility wrapper returning news metadata plus any provider sentiment labels."""
        records = self.get_company_news(symbol=symbol, provider=provider, limit=limit)
        sentiment_counts: Dict[str, int] = {}

        for row in records:
            label = row.get("sentiment")
            if label:
                key = str(label).lower()
                sentiment_counts[key] = sentiment_counts.get(key, 0) + 1

        return {
            "symbol": symbol,
            "article_count": len(records),
            "sentiment_counts": sentiment_counts,
            "latest_articles": records[:5],
            "summary": (
                f"Found {len(records)} articles for {symbol}"
                + (f" with sentiment labels {sentiment_counts}" if sentiment_counts else "")
            ),
        }

    def get_company_facts(
        self,
        symbols: str | List[str],
        fact: str,
        year: int | None = None,
        provider: str = "sec",
    ) -> List[Dict[str, Any]]:
        """Fetch SEC/company fact comparisons through OpenBB."""
        kwargs: Dict[str, Any] = {
            "symbol": symbols,
            "fact": fact,
            "provider": provider,
        }
        if year is not None:
            kwargs["year"] = year

        try:
            payload = self.obb.equity.compare.company_facts(**kwargs)
            return self._to_records(payload)
        except Exception as exc:
            logger.error("OpenBB company facts fetch failed for %s (%s): %s", symbols, fact, exc)
            return []

    def get_technical_indicators(
        self,
        symbol: str,
        asset_type: str = "crypto",
        indicators: List[str] | None = None,
        period: int = 14,
        provider: str | None = None,
    ) -> Dict[str, float]:
        """Compute a minimal local indicator set on top of OpenBB OHLCV."""
        indicators = indicators or ["rsi"]
        data = self.get_ohlcv(
            symbol=symbol,
            asset_type=asset_type,
            interval="1d",
            limit=max(period * 3, 50),
            provider=provider,
        )
        if data.empty or "close" not in data.columns:
            return {}

        close = pd.to_numeric(data["close"], errors="coerce")
        results: Dict[str, float] = {}

        if "rsi" in indicators:
            delta = close.diff()
            gain = delta.clip(lower=0).rolling(window=period).mean()
            loss = (-delta.clip(upper=0)).rolling(window=period).mean()
            rs = gain / loss.replace(0, pd.NA)
            rsi = 100 - (100 / (1 + rs))
            value = rsi.dropna()
            if not value.empty:
                results["rsi"] = float(value.iloc[-1])

        return results

    def get_multiple_providers(
        self,
        symbol: str,
        asset_type: str = "crypto",
        providers: List[str] | None = None,
        field: str = "close",
    ) -> Dict[str, Any]:
        """Compare the latest field across multiple providers."""
        providers = providers or ["yfinance", "fmp", "tiingo"]
        results: Dict[str, Any] = {}

        for provider in providers:
            df = self.get_ohlcv(
                symbol=symbol,
                asset_type=asset_type,
                interval="1d",
                limit=1,
                provider=provider,
            )
            if not df.empty and field in df.columns:
                results[provider] = df.iloc[-1][field]

        return results


def get_openbb_provider(
    api_key: str | None = None,
    obb_client: Any | None = None,
) -> OpenBBDataProvider:
    """Return the shared OpenBB adapter.

    Tests can inject `obb_client` to bypass the real dependency.
    """
    global _openbb_provider
    if obb_client is not None:
        return OpenBBDataProvider(api_key=api_key, obb_client=obb_client)
    if _openbb_provider is None:
        _openbb_provider = OpenBBDataProvider(api_key=api_key)
    return _openbb_provider


if __name__ == "__main__":  # pragma: no cover - manual smoke path
    try:
        provider = get_openbb_provider()
    except ImportError as exc:
        raise SystemExit(str(exc))

    btc = provider.get_ohlcv("BTCUSD", asset_type="crypto", interval="1d", limit=5)
    print("BTC rows:", len(btc))

    aapl_quote = provider.get_quote("AAPL", asset_type="equity")
    print("AAPL quote keys:", sorted(aapl_quote.keys())[:8])

    news = provider.get_news_sentiment("AAPL", limit=3)
    print("AAPL news articles:", news["article_count"])
