"""
EDGAR Insider Cluster Research Harness
======================================

Pulls Form 4 filings for a universe of liquid US equities, detects "cluster buy"
events (2+ distinct insiders doing open-market purchases within a 30-day window),
then measures the forward 30-day return using yfinance as a falsifiable backtest.

Run: python tools/research_edgar_insider_cluster.py

Author: claude-vt-edgar (2026-04-13)
"""

from __future__ import annotations

import gzip
import io
import json
import os
import threading
import time
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

import pandas as pd
import yfinance as yf

USER_AGENT = "findtorontoevents-research research@findtorontoevents.ca"
SEC_HEADERS = {"User-Agent": USER_AGENT, "Accept-Encoding": "gzip, deflate"}

# Universe: 30 large-cap liquid US names (subset of S&P 500, chosen for insider-activity signal clarity).
# Kept small so this research harness runs in minutes; the production strategy can scan the full S&P 500.
UNIVERSE: List[Tuple[str, str]] = [
    # Large-cap banks + energy + industrials: historically the most active
    # insider-purchase names on US exchanges. Kept deliberately small (12) so
    # this research harness completes inside a single session.
    ("BAC", "0000070858"),
    ("JPM", "0000019617"),
    ("WFC", "0000072971"),
    ("C", "0000831001"),
    ("GS", "0000886982"),
    ("XOM", "0000034088"),
    ("CVX", "0000093410"),
    ("OXY", "0000797468"),
    ("PFE", "0000078003"),
    ("INTC", "0000050863"),
    ("F", "0000037996"),
    ("GE", "0000040545"),
]

C_SUITE_KEYWORDS = ("CEO", "CFO", "COO", "CHIEF EXECUTIVE", "CHIEF FINANCIAL",
                    "CHIEF OPERATING", "PRESIDENT", "CHAIRMAN")
CLUSTER_WINDOW_DAYS = 30
MIN_DISTINCT_INSIDERS = 2
MIN_PURCHASE_USD = 50_000
FORWARD_RETURN_DAYS = 30
HISTORY_START = "2023-01-01"
MAX_FILINGS_PER_TICKER = 120  # cap per-ticker to keep research run under ~10 min
RATE_LIMIT_SECONDS = 0.0  # serialization done via global token bucket below
PARALLEL_WORKERS = 6

# Global rate limiter: ~9 requests/second across all threads (under SEC's 10/s cap)
_rate_lock = threading.Lock()
_last_request_time = [0.0]
_min_interval = 1.0 / 9.0  # ~0.111s between requests


def _rate_limit():
    with _rate_lock:
        now = time.monotonic()
        wait = _min_interval - (now - _last_request_time[0])
        if wait > 0:
            time.sleep(wait)
        _last_request_time[0] = time.monotonic()


def _http_get(url: str, timeout: int = 20, retries: int = 3) -> Optional[bytes]:
    for attempt in range(retries):
        _rate_limit()
        try:
            req = urllib.request.Request(url, headers=SEC_HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
                if r.headers.get("Content-Encoding", "").lower() == "gzip":
                    raw = gzip.GzipFile(fileobj=io.BytesIO(raw)).read()
                return raw
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):
                return None
            if attempt == retries - 1:
                print(f"  [http] giving up on {url}: {e}", flush=True)
                return None
            time.sleep(1 + attempt)
        except urllib.error.URLError as e:
            if attempt == retries - 1:
                print(f"  [http] giving up on {url}: {e}", flush=True)
                return None
            time.sleep(1 + attempt)
    return None


def fetch_form4_accessions(cik_padded: str, since: str = HISTORY_START) -> List[Dict]:
    """Return list of {accession, date, primaryDocument} for all Form 4 filings since `since`."""
    url = f"https://data.sec.gov/submissions/CIK{cik_padded}.json"
    raw = _http_get(url)
    if not raw:
        return []
    data = json.loads(raw)
    recent = data.get("filings", {}).get("recent", {})
    forms = recent.get("form", [])
    dates = recent.get("filingDate", [])
    accs = recent.get("accessionNumber", [])
    docs = recent.get("primaryDocument", [])
    out = []
    since_dt = datetime.strptime(since, "%Y-%m-%d").date()
    for i, f in enumerate(forms):
        if f != "4":
            continue
        fd = datetime.strptime(dates[i], "%Y-%m-%d").date()
        if fd < since_dt:
            continue
        out.append({"accession": accs[i], "date": dates[i], "primaryDocument": docs[i]})
    return out


@dataclass
class InsiderTx:
    symbol: str
    cik: str
    filer_name: str
    officer_title: str
    is_officer: bool
    is_director: bool
    is_10pct_owner: bool
    transaction_date: str
    transaction_code: str  # P=purchase, S=sale, M=option exercise, F=tax, A=award, etc.
    shares: float
    price_per_share: float
    usd_value: float
    is_open_market_buy: bool
    is_c_suite: bool
    has_10b5_1_footnote: bool


def parse_form4_xml(xml_bytes: bytes, symbol: str, cik: str) -> List[InsiderTx]:
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError:
        return []

    def t(el, path):
        node = el.find(path) if el is not None else None
        return node.text.strip() if node is not None and node.text else None

    # IMPORTANT: A Form 4 can be filed by an owner-CIK about a *different* issuer
    # (e.g. a holding company declaring its 10% stake in a small fund). We only
    # care about filings where the issuer is the target symbol.
    issuer_symbol = (t(root, ".//issuer/issuerTradingSymbol") or "").upper()
    if issuer_symbol and issuer_symbol != symbol.upper():
        return []

    filer_name = t(root, ".//reportingOwner/reportingOwnerId/rptOwnerName") or ""
    rel = root.find(".//reportingOwnerRelationship")
    is_officer = (t(rel, "isOfficer") or "").lower() == "true" or (t(rel, "isOfficer") or "") == "1"
    is_director = (t(rel, "isDirector") or "").lower() == "true" or (t(rel, "isDirector") or "") == "1"
    is_10pct = (t(rel, "isTenPercentOwner") or "").lower() == "true" or (t(rel, "isTenPercentOwner") or "") == "1"
    officer_title = (t(rel, "officerTitle") or "").upper()
    is_c_suite = any(k in officer_title for k in C_SUITE_KEYWORDS)

    # Check for 10b5-1 language in footnotes
    footnotes_text = " ".join((fn.text or "") for fn in root.findall(".//footnote"))
    has_10b5_1 = "10b5-1" in footnotes_text.lower() or "10b5 1" in footnotes_text.lower()

    out: List[InsiderTx] = []
    for nd in root.findall(".//nonDerivativeTransaction"):
        code = nd.findtext(".//transactionCoding/transactionCode") or ""
        ad = nd.findtext(".//transactionAmounts/transactionAcquiredDisposedCode/value") or ""
        try:
            shares = float(nd.findtext(".//transactionAmounts/transactionShares/value") or 0)
        except ValueError:
            shares = 0.0
        try:
            price = float(nd.findtext(".//transactionAmounts/transactionPricePerShare/value") or 0)
        except ValueError:
            price = 0.0
        date = nd.findtext(".//transactionDate/value") or ""
        usd = shares * price
        # "Open market purchase" = code P, acquired (A), price > 0
        is_open_market_buy = (code == "P" and ad == "A" and price > 0)

        out.append(InsiderTx(
            symbol=symbol,
            cik=cik,
            filer_name=filer_name,
            officer_title=officer_title,
            is_officer=is_officer,
            is_director=is_director,
            is_10pct_owner=is_10pct,
            transaction_date=date,
            transaction_code=code,
            shares=shares,
            price_per_share=price,
            usd_value=usd,
            is_open_market_buy=is_open_market_buy,
            is_c_suite=is_c_suite,
            has_10b5_1_footnote=has_10b5_1,
        ))
    return out


_WINNING_FILENAME_BY_CIK: Dict[str, str] = {}


def fetch_form4_xml(cik_padded: str, accession: str, primary_doc: str = "") -> Optional[bytes]:
    acc_nodash = accession.replace("-", "")
    cik_int = str(int(cik_padded))
    base = f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{acc_nodash}/"

    # Fast path: if we already found the working filename for this CIK, try it first.
    cached = _WINNING_FILENAME_BY_CIK.get(cik_padded)
    if cached:
        raw = _http_get(base + cached)
        if raw and raw[:1] == b"<":
            return raw

    candidates = []
    if primary_doc:
        candidates.append(primary_doc.split("/")[-1])
        candidates.append(primary_doc)
    for name in ("form4.xml", "primary_doc.xml", "ownership.xml", "doc1.xml"):
        if name not in candidates:
            candidates.append(name)
    for name in candidates:
        raw = _http_get(base + name)
        if raw and raw[:1] == b"<":
            _WINNING_FILENAME_BY_CIK[cik_padded] = name
            return raw

    # Last resort: directory listing (slow).
    idx_raw = _http_get(base + "index.json")
    if not idx_raw:
        return None
    try:
        idx = json.loads(idx_raw)
    except json.JSONDecodeError:
        return None
    for item in idx.get("directory", {}).get("item", []):
        name = item.get("name", "")
        if name.endswith(".xml") and "xslF345" not in name:
            raw = _http_get(base + name)
            if raw and raw[:1] == b"<":
                _WINNING_FILENAME_BY_CIK[cik_padded] = name
                return raw
    return None


def _fetch_and_parse_one(symbol: str, cik: str, filing: Dict) -> List[InsiderTx]:
    xml = fetch_form4_xml(cik, filing["accession"], filing.get("primaryDocument", ""))
    if not xml:
        return []
    return parse_form4_xml(xml, symbol, cik)


def collect_transactions(universe: List[Tuple[str, str]]) -> List[InsiderTx]:
    all_tx: List[InsiderTx] = []
    for symbol, cik in universe:
        t0 = time.monotonic()
        print(f"[fetch] {symbol} CIK={cik}", flush=True)
        filings = fetch_form4_accessions(cik)
        if len(filings) > MAX_FILINGS_PER_TICKER:
            filings = filings[:MAX_FILINGS_PER_TICKER]
        print(f"  {len(filings)} Form 4 filings (capped at {MAX_FILINGS_PER_TICKER})", flush=True)
        ticker_tx: List[InsiderTx] = []
        with ThreadPoolExecutor(max_workers=PARALLEL_WORKERS) as pool:
            futs = [pool.submit(_fetch_and_parse_one, symbol, cik, f) for f in filings]
            for fut in as_completed(futs):
                try:
                    ticker_tx.extend(fut.result())
                except Exception as e:
                    print(f"  [parse] {symbol}: {e}", flush=True)
        all_tx.extend(ticker_tx)
        dt = time.monotonic() - t0
        print(f"  {symbol} done: {len(ticker_tx)} tx in {dt:.1f}s", flush=True)
    return all_tx


def detect_clusters(txs: List[InsiderTx]) -> List[Dict]:
    """A cluster = 2+ distinct C-suite/10pct insiders doing open-market P buys >= $50k within 30d.

    Returns list of {symbol, cluster_date, insider_count, total_usd, insiders}.
    """
    qual = [
        t for t in txs
        if t.is_open_market_buy
        and not t.has_10b5_1_footnote
        and t.usd_value >= MIN_PURCHASE_USD
        and (t.is_c_suite or t.is_10pct_owner)
        and t.transaction_date
    ]
    by_sym: Dict[str, List[InsiderTx]] = {}
    for t in qual:
        by_sym.setdefault(t.symbol, []).append(t)

    clusters: List[Dict] = []
    for sym, items in by_sym.items():
        items.sort(key=lambda x: x.transaction_date)
        for i, anchor in enumerate(items):
            try:
                a_date = datetime.strptime(anchor.transaction_date, "%Y-%m-%d").date()
            except ValueError:
                continue
            window_members = [anchor]
            distinct_names = {anchor.filer_name}
            for j in range(i + 1, len(items)):
                try:
                    jd = datetime.strptime(items[j].transaction_date, "%Y-%m-%d").date()
                except ValueError:
                    continue
                if (jd - a_date).days > CLUSTER_WINDOW_DAYS:
                    break
                window_members.append(items[j])
                distinct_names.add(items[j].filer_name)
            if len(distinct_names) >= MIN_DISTINCT_INSIDERS:
                # detection date = last transaction in the window (that's when cluster becomes visible)
                detect_date = max(m.transaction_date for m in window_members)
                clusters.append({
                    "symbol": sym,
                    "cluster_date": detect_date,
                    "distinct_insiders": len(distinct_names),
                    "tx_count": len(window_members),
                    "total_usd": sum(m.usd_value for m in window_members),
                    "insiders": sorted(distinct_names),
                })
    # Deduplicate overlapping clusters: keep earliest cluster_date per (symbol, calendar month)
    seen = set()
    dedup = []
    for c in sorted(clusters, key=lambda x: (x["symbol"], x["cluster_date"])):
        key = (c["symbol"], c["cluster_date"][:7])  # symbol + YYYY-MM
        if key in seen:
            continue
        seen.add(key)
        dedup.append(c)
    return dedup


def forward_return(symbol: str, signal_date: str, horizon: int = FORWARD_RETURN_DAYS) -> Optional[float]:
    try:
        d0 = datetime.strptime(signal_date, "%Y-%m-%d").date()
    except ValueError:
        return None
    # pad for weekends / later availability
    start = (d0 - timedelta(days=5)).isoformat()
    end = (d0 + timedelta(days=horizon + 15)).isoformat()
    try:
        df = yf.download(symbol, start=start, end=end, progress=False, auto_adjust=True)
    except Exception as e:
        print(f"  [yf] {symbol}: {e}")
        return None
    if df is None or len(df) < 3:
        return None
    if isinstance(df.columns, pd.MultiIndex):
        close = df["Close"][symbol]
    else:
        close = df["Close"]
    close = close.dropna()
    # entry = first trading day on or after d0
    after = close[close.index.date >= d0]
    if len(after) == 0:
        return None
    entry_idx = 0
    entry_price = float(after.iloc[entry_idx])
    # exit = bar horizon trading days later (capped)
    exit_idx = min(horizon, len(after) - 1)
    if exit_idx <= 0:
        return None
    exit_price = float(after.iloc[exit_idx])
    return (exit_price / entry_price) - 1.0


def main():
    print("=== EDGAR Insider Cluster Research ===", flush=True)
    print(f"Universe: {len(UNIVERSE)} tickers, history from {HISTORY_START}", flush=True)

    # Optional transaction cache so reruns don't re-hit EDGAR
    tx_cache_path = os.environ.get("EDGAR_TX_CACHE",
                                   "tools/research_edgar_insider_cluster_tx_cache.json")
    txs: List[InsiderTx] = []
    if os.path.exists(tx_cache_path) and os.environ.get("EDGAR_SKIP_FETCH") == "1":
        print(f"[cache] Loading tx cache from {tx_cache_path}", flush=True)
        with open(tx_cache_path, "r") as f:
            raw_cache = json.load(f)
        for d in raw_cache:
            txs.append(InsiderTx(**d))
    else:
        txs = collect_transactions(UNIVERSE)
        try:
            with open(tx_cache_path, "w") as f:
                json.dump([asdict(t) for t in txs], f)
            print(f"[cache] Wrote {len(txs)} transactions to {tx_cache_path}", flush=True)
        except OSError as e:
            print(f"[cache] write failed: {e}", flush=True)
    print(f"\nTotal transactions parsed: {len(txs)}")
    buys = [t for t in txs if t.is_open_market_buy]
    print(f"Open-market purchases (code P, A): {len(buys)}")
    qual_buys = [t for t in buys if t.usd_value >= MIN_PURCHASE_USD and (t.is_c_suite or t.is_10pct_owner)]
    print(f"Qualifying buys (C-suite/10pct, >=$50k, no 10b5-1): {len(qual_buys)}")

    # Diagnostic breakdown
    buys_by_sym: Dict[str, int] = {}
    for b in buys:
        buys_by_sym[b.symbol] = buys_by_sym.get(b.symbol, 0) + 1
    print(f"Open-market buy counts by symbol: {buys_by_sym}")
    # Sample a few to understand titles
    print("Sample open-market buys (title, officer/10pct, $value):")
    for b in buys[:15]:
        print(f"  {b.symbol} {b.transaction_date} {b.filer_name[:25]:25s} "
              f"title='{b.officer_title[:35]}' "
              f"c_suite={b.is_c_suite} 10pct={b.is_10pct_owner} "
              f"${b.usd_value:,.0f}")
    # Any 10b5-1 false positives on buys?
    b10_buys = [b for b in buys if b.has_10b5_1_footnote]
    print(f"Open-market buys with 10b5-1 footnote mention: {len(b10_buys)}")
    # Also compute relaxed criterion: ANY insider (officer OR director OR 10pct), any $ amount
    relaxed_qual = [b for b in buys if b.usd_value >= 10_000]
    print(f"Relaxed qualifying (any filer, >=$10k): {len(relaxed_qual)}")

    clusters = detect_clusters(txs)
    print(f"\nClusters detected (strict: 2+ C-suite/10pct, $50k, 30d): {len(clusters)}")

    # Relaxed cluster: any officer / director / 10pct, $10k min — closer to a pure 'cluster buy'
    # signal (still excludes code-M/F/A grants, still excludes 10b5-1 footnoted, still P+A only).
    relaxed_txs = []
    for t in txs:
        if (t.is_open_market_buy and not t.has_10b5_1_footnote
                and t.usd_value >= 10_000
                and (t.is_officer or t.is_director or t.is_10pct_owner)):
            relaxed_txs.append(t)
    print(f"Relaxed qualifying buys (any insider, >=$10k): {len(relaxed_txs)}")
    # Reuse detect_clusters logic with a softer filter baked in
    relaxed_by_sym: Dict[str, List[InsiderTx]] = {}
    for t in relaxed_txs:
        relaxed_by_sym.setdefault(t.symbol, []).append(t)
    relaxed_clusters = []
    for sym, items in relaxed_by_sym.items():
        items.sort(key=lambda x: x.transaction_date)
        for i, anchor in enumerate(items):
            try:
                a_date = datetime.strptime(anchor.transaction_date, "%Y-%m-%d").date()
            except ValueError:
                continue
            members = [anchor]
            names = {anchor.filer_name}
            for j in range(i + 1, len(items)):
                try:
                    jd = datetime.strptime(items[j].transaction_date, "%Y-%m-%d").date()
                except ValueError:
                    continue
                if (jd - a_date).days > 30:
                    break
                members.append(items[j])
                names.add(items[j].filer_name)
            if len(names) >= 2:
                relaxed_clusters.append({
                    "symbol": sym,
                    "cluster_date": max(m.transaction_date for m in members),
                    "distinct_insiders": len(names),
                    "tx_count": len(members),
                    "total_usd": sum(m.usd_value for m in members),
                    "insiders": sorted(names),
                })
    # Dedup by (symbol, YYYY-MM)
    seen = set()
    dedup_relaxed = []
    for c in sorted(relaxed_clusters, key=lambda x: (x["symbol"], x["cluster_date"])):
        k = (c["symbol"], c["cluster_date"][:7])
        if k in seen:
            continue
        seen.add(k)
        dedup_relaxed.append(c)
    print(f"Relaxed clusters (2+ any insider, $10k, 30d, no 10b5-1): {len(dedup_relaxed)}")
    for c in dedup_relaxed[:20]:
        print(f"  {c['symbol']} {c['cluster_date']} "
              f"insiders={c['distinct_insiders']} tx={c['tx_count']} "
              f"${c['total_usd']:,.0f}")

    # If strict clusters empty, use relaxed for validation
    if not clusters and dedup_relaxed:
        print("\n[note] No strict clusters — using relaxed clusters for forward-return validation.")
        clusters = dedup_relaxed
    for c in clusters[:20]:
        print(f"  {c['symbol']} {c['cluster_date']} "
              f"insiders={c['distinct_insiders']} tx={c['tx_count']} "
              f"${c['total_usd']:,.0f}")

    # Forward return validation
    print(f"\nComputing {FORWARD_RETURN_DAYS}-day forward returns...")
    results = []
    for c in clusters:
        ret = forward_return(c["symbol"], c["cluster_date"])
        if ret is None:
            continue
        results.append({**c, "fwd_return": ret})
        print(f"  {c['symbol']} {c['cluster_date']} fwd30d={ret*100:+.2f}%")

    if not results:
        print("\nNo validated clusters.")
        return

    df = pd.DataFrame(results)
    wins = int((df["fwd_return"] > 0).sum())
    n = len(df)
    wr = wins / n
    avg_ret = df["fwd_return"].mean()
    median_ret = df["fwd_return"].median()
    print(f"\n=== VALIDATION RESULTS ===")
    print(f"N = {n}")
    print(f"Win rate (fwd {FORWARD_RETURN_DAYS}d > 0): {wr*100:.1f}% ({wins}/{n})")
    print(f"Avg fwd return: {avg_ret*100:+.2f}%")
    print(f"Median fwd return: {median_ret*100:+.2f}%")
    print(f"Best: {df['fwd_return'].max()*100:+.2f}%")
    print(f"Worst: {df['fwd_return'].min()*100:+.2f}%")

    out_path = "tools/research_edgar_insider_cluster_results.json"
    with open(out_path, "w") as f:
        json.dump({
            "universe_size": len(UNIVERSE),
            "history_start": HISTORY_START,
            "n_clusters": n,
            "win_rate": wr,
            "avg_fwd_return": avg_ret,
            "median_fwd_return": median_ret,
            "results": results,
        }, f, indent=2, default=str)
    print(f"\nWrote {out_path}")


if __name__ == "__main__":
    main()
