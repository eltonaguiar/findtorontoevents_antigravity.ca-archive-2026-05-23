"""BaseScraper.fetch_page retries transient 429/5xx responses.

scrape-events failed on toronto.com with HTTP 429 (run 50732438034); the base
fetcher used to make one attempt and give up. These tests pin the retry
contract without touching the network.
"""

import requests

from tools.scrapers import base_scraper
from tools.scrapers.base_scraper import BaseScraper


class _Resp:
    def __init__(self, status, text="", headers=None):
        self.status_code = status
        self.text = text
        self.headers = headers or {}

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


class _Session:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.calls = 0

    def get(self, url, timeout=30):
        self.calls += 1
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def _scraper(outcomes, monkeypatch):
    sleeps = []
    monkeypatch.setattr(base_scraper.time, "sleep", lambda s: sleeps.append(s))
    s = BaseScraper()
    s.session = _Session(outcomes)
    return s, sleeps


def test_429_then_200_recovers_and_honors_retry_after(monkeypatch):
    s, sleeps = _scraper([_Resp(429, headers={"Retry-After": "7"}), _Resp(200, "<html>ok</html>")], monkeypatch)
    soup = s.fetch_page("https://www.toronto.com/events/")
    assert soup is not None and "ok" in soup.get_text()
    assert s.session.calls == 2
    assert sleeps == [7.0]


def test_retry_after_is_capped(monkeypatch):
    s, sleeps = _scraper([_Resp(503, headers={"Retry-After": "600"}), _Resp(200, "ok")], monkeypatch)
    assert s.fetch_page("https://example.test/x") is not None
    assert sleeps == [s.RETRY_AFTER_CAP_SECONDS]


def test_persistent_429_gives_up_after_max_attempts(monkeypatch):
    s, sleeps = _scraper([_Resp(429), _Resp(429), _Resp(429), _Resp(429)], monkeypatch)
    assert s.fetch_page("https://example.test/x") is None
    assert s.session.calls == s.FETCH_MAX_ATTEMPTS
    assert sleeps == [2.0, 4.0, 8.0]


def test_non_retryable_404_does_not_retry(monkeypatch):
    s, sleeps = _scraper([_Resp(404)], monkeypatch)
    assert s.fetch_page("https://example.test/missing") is None
    assert s.session.calls == 1
    assert sleeps == []
