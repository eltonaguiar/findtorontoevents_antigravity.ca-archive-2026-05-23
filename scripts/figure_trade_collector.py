#!/usr/bin/env python3
"""Collect public trade disclosures for politicians, insiders, and ticker-linked figures.

Sources, in priority order:
1. Capitol Trades for politician pages and trade listings.
2. OpenInsider for SEC Form 4 insider activity.
3. SEC EDGAR submissions/Form 4 XML for ticker- or CIK-linked enrichment.
4. Scrapling as an optional failover when plain HTTP fetches get blocked.

The script normalizes all records into one schema and writes JSON and CSV outputs.
"""

from __future__ import annotations

import argparse
import csv
import json
import logging
import random
import re
import time
import xml.etree.ElementTree as ET
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus, urljoin

import requests

try:
    from bs4 import BeautifulSoup
except ImportError:
    BeautifulSoup = None

try:
    from scrapling.fetchers import Fetcher
    SCRAPLING_AVAILABLE = True
except Exception:
    try:
        from scrapling import Fetcher
        SCRAPLING_AVAILABLE = True
    except Exception:
        Fetcher = None
        SCRAPLING_AVAILABLE = False


USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36"
)
HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept-Language": "en-US,en;q=0.9",
}
SEC_HEADERS = {
    "User-Agent": "FindTorontoEvents figure-trade-collector contact@findtorontoevents.ca",
    "Accept": "application/json, application/xml, text/xml, text/html, */*",
    "Accept-Encoding": "gzip, deflate",
}
REQUEST_TIMEOUT = 25
ROOT = Path(__file__).resolve().parent.parent
DEFAULT_JSON_OUT = ROOT / "data_lake" / "feature_store" / "signals" / "public_figure_trades.json"
DEFAULT_CSV_OUT = ROOT / "data_lake" / "feature_store" / "signals" / "public_figure_trades.csv"

DEFAULT_TARGETS = [
    {"name": "Donald Trump", "kind": "politician"},
    {"name": "Donald Trump Jr.", "kind": "insider"},
    {"name": "Nancy Pelosi", "kind": "politician"},
    {"name": "Josh Gottheimer", "kind": "politician"},
    {"ticker": "DJT", "kind": "ticker"},
]

DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}/\d{1,2}/\d{4}\b")
TICKER_RE = re.compile(r"\b[A-Z][A-Z0-9.\-]{0,7}\b")

log = logging.getLogger("figure_trade_collector")


@dataclass
class TradeRecord:
    source: str
    figure_name: str
    figure_type: str
    issuer: str | None = None
    ticker: str | None = None
    asset_type: str | None = None
    trade_type: str | None = None
    trade_date: str | None = None
    filing_date: str | None = None
    amount_range: str | None = None
    shares: str | None = None
    price: str | None = None
    value_usd: str | None = None
    link: str | None = None
    notes: str | None = None


class ResilientHTTP:
    def __init__(self) -> None:
        self.session = requests.Session()
        self.session.headers.update(HEADERS)

    def get_text(
        self,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        retries: int = 2,
        sleep_range: tuple[float, float] = (1.0, 2.5),
    ) -> str:
        merged_headers = dict(HEADERS)
        if headers:
            merged_headers.update(headers)
        last_error: Exception | None = None

        for attempt in range(retries + 1):
            try:
                resp = self.session.get(url, headers=merged_headers, timeout=REQUEST_TIMEOUT)
                resp.raise_for_status()
                return resp.text
            except Exception as exc:
                last_error = exc
                if attempt < retries:
                    time.sleep(random.uniform(*sleep_range))

        if SCRAPLING_AVAILABLE and Fetcher is not None:
            try:
                fetcher = Fetcher(auto_match=True)
                page = fetcher.get(url, stealthy_headers=True)
                return getattr(page, "html", "") or ""
            except Exception as exc:
                last_error = exc

        raise RuntimeError(f"Failed to fetch {url}: {last_error}")

    def get_json(self, url: str, *, headers: dict[str, str] | None = None) -> Any:
        text = self.get_text(url, headers=headers)
        return json.loads(text)


class FigureTradeCollector:
    def __init__(self, max_sec_filings: int = 8) -> None:
        self.http = ResilientHTTP()
        self.max_sec_filings = max_sec_filings
        self._ticker_cik_map: dict[str, str] | None = None

    @staticmethod
    def normalize_whitespace(text: str | None) -> str:
        return re.sub(r"\s+", " ", str(text or "")).strip()

    @staticmethod
    def slugify_name(name: str) -> str:
        slug = name.lower().strip()
        slug = re.sub(r"[^\w\s-]", "", slug)
        slug = re.sub(r"\s+", "-", slug)
        return slug

    @staticmethod
    def _clean_cell(text: str | None) -> str:
        value = str(text or "").strip()
        value = value.replace("\xa0", " ")
        return re.sub(r"\s+", " ", value)

    @staticmethod
    def _amount_to_str(value: float | None) -> str | None:
        if value is None:
            return None
        return f"{value:.2f}"

    @staticmethod
    def dedupe_records(records: list[TradeRecord]) -> list[TradeRecord]:
        seen = set()
        output: list[TradeRecord] = []
        for record in records:
            key = (
                record.source,
                record.figure_name,
                record.figure_type,
                record.issuer,
                record.ticker,
                record.trade_type,
                record.trade_date,
                record.filing_date,
                record.amount_range,
                record.value_usd,
                record.link,
            )
            if key in seen:
                continue
            seen.add(key)
            output.append(record)
        return output

    @staticmethod
    def _looks_like_name_match(candidate: str, target_name: str) -> bool:
        cand = FigureTradeCollector.normalize_whitespace(candidate).lower()
        target = FigureTradeCollector.normalize_whitespace(target_name).lower()
        return bool(cand and target and target in cand)

    @staticmethod
    def _find_dates(values: list[str]) -> list[str]:
        dates: list[str] = []
        for value in values:
            for match in DATE_RE.findall(value):
                dates.append(match)
        return dates

    @staticmethod
    def _extract_currency_like(values: list[str]) -> tuple[str | None, str | None, str | None]:
        amount_range = None
        price = None
        value_usd = None
        for value in values:
            cleaned = value.replace(",", "")
            if "$" in value and "-" in value and amount_range is None:
                amount_range = value
            if value_usd is None and "$" in value and re.search(r"\$\s*\d", value):
                value_usd = value
            if price is None and re.fullmatch(r"\$?\d+(?:\.\d+)?", cleaned):
                price = value
        return amount_range, price, value_usd

    def _extract_next_data(self, html: str) -> Any | None:
        match = re.search(
            r'<script[^>]+id=["\']__NEXT_DATA__["\'][^>]*>(.*?)</script>',
            html,
            flags=re.DOTALL | re.IGNORECASE,
        )
        if not match:
            return None
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            return None

    def _walk_objects(self, value: Any):
        if isinstance(value, dict):
            yield value
            for child in value.values():
                yield from self._walk_objects(child)
        elif isinstance(value, list):
            for child in value:
                yield from self._walk_objects(child)

    def _capitol_object_to_record(self, obj: dict[str, Any], page_url: str, target_name: str) -> TradeRecord | None:
        strings = {k: self.normalize_whitespace(v) for k, v in obj.items() if isinstance(v, str)}
        if not any(self._looks_like_name_match(v, target_name) for v in strings.values()):
            return None

        issuer = (
            strings.get("issuer")
            or strings.get("asset")
            or strings.get("assetName")
            or strings.get("security")
            or strings.get("company")
        )
        ticker = strings.get("ticker") or strings.get("symbol")
        trade_type = (
            strings.get("transaction")
            or strings.get("transactionType")
            or strings.get("type")
            or strings.get("action")
        )
        trade_date = (
            strings.get("transactionDate")
            or strings.get("tradedAt")
            or strings.get("date")
            or strings.get("transacted")
        )
        filing_date = strings.get("disclosureDate") or strings.get("publishedAt") or strings.get("filedAt")
        amount_range = strings.get("amount") or strings.get("range") or strings.get("value")
        figure_name = (
            strings.get("politician")
            or strings.get("member")
            or strings.get("name")
            or target_name
        )

        if not any([issuer, ticker, trade_type, trade_date, amount_range]):
            return None

        return TradeRecord(
            source="Capitol Trades",
            figure_name=figure_name,
            figure_type="politician",
            issuer=issuer,
            ticker=ticker,
            trade_type=trade_type.lower() if trade_type else None,
            trade_date=trade_date,
            filing_date=filing_date,
            amount_range=amount_range,
            link=page_url,
            notes="Extracted from Capitol Trades Next.js payload",
        )

    def search_capitol_trades_politician(self, name: str) -> list[TradeRecord]:
        results: list[TradeRecord] = []
        urls = [
            f"https://www.capitoltrades.com/politicians/{self.slugify_name(name)}",
            "https://www.capitoltrades.com/politicians",
            "https://www.capitoltrades.com/trades",
        ]

        for url in urls:
            try:
                html = self.http.get_text(url)
            except Exception as exc:
                log.debug("Capitol Trades fetch failed for %s: %s", url, exc)
                continue
            parsed = self._parse_capitol_trades_html(html, target_name=name, page_url=url)
            results.extend(parsed)
            if results:
                break

        return self.dedupe_records(results)

    def _parse_capitol_trades_html(self, html: str, target_name: str, page_url: str) -> list[TradeRecord]:
        records: list[TradeRecord] = []
        next_data = self._extract_next_data(html)
        if next_data is not None:
            for obj in self._walk_objects(next_data):
                record = self._capitol_object_to_record(obj, page_url, target_name)
                if record is not None:
                    records.append(record)

        text = self.normalize_whitespace(self._html_text(html))
        if target_name.lower() in text.lower() and not records:
            pattern = re.compile(
                rf"({re.escape(target_name)})\s+.*?\s+([A-Z][A-Za-z0-9&.,' /-]{{1,80}})\s+"
                rf"(buy|sell|exchange|received|spouse buy|spouse sell)",
                re.IGNORECASE,
            )
            for match in pattern.finditer(text):
                records.append(
                    TradeRecord(
                        source="Capitol Trades",
                        figure_name=target_name,
                        figure_type="politician",
                        issuer=self.normalize_whitespace(match.group(2)),
                        trade_type=self.normalize_whitespace(match.group(3)).lower(),
                        link=page_url,
                        notes="Parsed from Capitol Trades page text",
                    )
                )

        if target_name.lower() in text.lower() and not records:
            records.append(
                TradeRecord(
                    source="Capitol Trades",
                    figure_name=target_name,
                    figure_type="politician",
                    link=page_url,
                    notes="Figure found on Capitol Trades, but page structure prevented detailed extraction",
                )
            )

        return records

    def search_openinsider_by_name(self, name: str) -> list[TradeRecord]:
        url = f"http://openinsider.com/search?q={quote_plus(name)}"
        html = self.http.get_text(url)
        return self._parse_openinsider_html(html, page_url=url, search_name=name)

    def search_openinsider_by_ticker(self, ticker: str) -> list[TradeRecord]:
        ticker = ticker.upper().strip()
        urls = [
            f"http://openinsider.com/{ticker}",
            f"http://openinsider.com/search?q={quote_plus(ticker)}",
        ]
        records: list[TradeRecord] = []
        for url in urls:
            try:
                html = self.http.get_text(url)
            except Exception as exc:
                log.debug("OpenInsider fetch failed for %s: %s", url, exc)
                continue
            records.extend(self._parse_openinsider_html(html, page_url=url, ticker=ticker))
            if records:
                break
        return self.dedupe_records(records)

    def _parse_openinsider_html(
        self,
        html: str,
        *,
        page_url: str,
        search_name: str | None = None,
        ticker: str | None = None,
    ) -> list[TradeRecord]:
        if BeautifulSoup is None:
            return self._parse_openinsider_text_only(html, page_url=page_url, search_name=search_name, ticker=ticker)

        soup = BeautifulSoup(html, "html.parser")
        records: list[TradeRecord] = []
        for table in soup.find_all("table"):
            rows = table.find_all("tr")
            if len(rows) < 2:
                continue
            for row in rows[1:]:
                cells = [self._clean_cell(cell.get_text(" ", strip=True)) for cell in row.find_all(["td", "th"])]
                if len(cells) < 5:
                    continue
                row_text = " | ".join(cells)
                if search_name and not self._looks_like_name_match(row_text, search_name):
                    continue
                if ticker and ticker.upper() not in row_text.upper():
                    continue

                dates = self._find_dates(cells)
                amount_range, price, value_usd = self._extract_currency_like(cells)
                matched_ticker = ticker or self._guess_ticker_from_cells(cells)
                insider_name = search_name or self._guess_insider_name(cells, matched_ticker)
                title = self._guess_title(cells)
                trade_type = self._guess_trade_type(row_text)
                shares = self._guess_shares(cells)
                link = page_url
                anchor = row.find("a", href=True)
                if anchor is not None:
                    link = urljoin(page_url, anchor["href"])

                records.append(
                    TradeRecord(
                        source="OpenInsider",
                        figure_name=insider_name or matched_ticker or (search_name or ticker or "unknown"),
                        figure_type="insider" if insider_name else "issuer",
                        issuer=self._guess_issuer(cells, matched_ticker, insider_name),
                        ticker=matched_ticker,
                        trade_type=trade_type,
                        trade_date=dates[1] if len(dates) > 1 else (dates[0] if dates else None),
                        filing_date=dates[0] if dates else None,
                        shares=shares,
                        price=price,
                        value_usd=value_usd,
                        link=link,
                        notes=f"OpenInsider row parse{f'; title={title}' if title else ''}",
                    )
                )

        if records:
            return self.dedupe_records(records)
        return self._parse_openinsider_text_only(html, page_url=page_url, search_name=search_name, ticker=ticker)

    def _parse_openinsider_text_only(
        self,
        html: str,
        *,
        page_url: str,
        search_name: str | None = None,
        ticker: str | None = None,
    ) -> list[TradeRecord]:
        text = self.normalize_whitespace(self._html_text(html))
        target = search_name or ticker or ""
        if not target or target.lower() not in text.lower():
            return []
        return [
            TradeRecord(
                source="OpenInsider",
                figure_name=search_name or ticker or "unknown",
                figure_type="insider" if search_name else "issuer",
                ticker=ticker,
                link=page_url,
                notes="Matched OpenInsider page text; detailed HTML row extraction unavailable",
            )
        ]

    @staticmethod
    def _guess_ticker_from_cells(cells: list[str]) -> str | None:
        for cell in cells:
            if TICKER_RE.fullmatch(cell.strip().upper()):
                return cell.strip().upper()
        return None

    @staticmethod
    def _guess_trade_type(text: str) -> str | None:
        lowered = text.lower()
        if "purchase" in lowered or re.search(r"\bp\b", lowered):
            return "purchase"
        if "sale" in lowered or re.search(r"\bs\b", lowered):
            return "sale"
        return None

    @staticmethod
    def _guess_title(cells: list[str]) -> str | None:
        for cell in cells:
            lowered = cell.lower()
            if any(token in lowered for token in ("ceo", "cfo", "director", "president", "officer", "chairman", "owner")):
                return cell
        return None

    @staticmethod
    def _guess_insider_name(cells: list[str], ticker: str | None) -> str | None:
        for cell in cells:
            stripped = cell.strip()
            if not stripped:
                continue
            if ticker and stripped.upper() == ticker.upper():
                continue
            if any(ch.islower() for ch in stripped) and "@" not in stripped and len(stripped.split()) >= 2:
                return stripped
        return None

    @staticmethod
    def _guess_issuer(cells: list[str], ticker: str | None, insider_name: str | None) -> str | None:
        for cell in cells:
            stripped = cell.strip()
            if not stripped:
                continue
            if ticker and stripped.upper() == ticker.upper():
                continue
            if insider_name and stripped == insider_name:
                continue
            if len(stripped) > 3 and stripped.lower() not in {"purchase", "sale"}:
                return stripped
        return None

    @staticmethod
    def _guess_shares(cells: list[str]) -> str | None:
        for cell in cells:
            cleaned = cell.replace(",", "")
            if re.fullmatch(r"\d+(?:\.\d+)?", cleaned):
                return cell
        return None

    @staticmethod
    def _html_text(html: str) -> str:
        if BeautifulSoup is not None:
            return BeautifulSoup(html, "html.parser").get_text(" ", strip=True)
        return re.sub(r"<[^>]+>", " ", html)

    def get_ticker_cik_map(self) -> dict[str, str]:
        if self._ticker_cik_map is not None:
            return self._ticker_cik_map
        data = self.http.get_json("https://www.sec.gov/files/company_tickers.json", headers=SEC_HEADERS)
        mapping: dict[str, str] = {}
        if isinstance(data, dict):
            for entry in data.values():
                if not isinstance(entry, dict):
                    continue
                ticker = str(entry.get("ticker") or "").upper().strip()
                cik = str(entry.get("cik_str") or "").strip()
                if ticker and cik:
                    mapping[ticker] = cik.zfill(10)
        self._ticker_cik_map = mapping
        return mapping

    def get_sec_submissions(self, cik: str) -> dict[str, Any]:
        padded = str(cik).strip().zfill(10)
        url = f"https://data.sec.gov/submissions/CIK{padded}.json"
        data = self.http.get_json(url, headers=SEC_HEADERS)
        return data if isinstance(data, dict) else {}

    def extract_recent_form4_refs(self, submissions_json: dict[str, Any]) -> list[dict[str, str]]:
        recent = submissions_json.get("filings", {}).get("recent", {}) if isinstance(submissions_json, dict) else {}
        forms = recent.get("form", [])
        accessions = recent.get("accessionNumber", [])
        filing_dates = recent.get("filingDate", [])
        primary_docs = recent.get("primaryDocument", [])
        cik = str(submissions_json.get("cik") or "").zfill(10)

        refs: list[dict[str, str]] = []
        for form, accession, filing_date, primary_doc in zip(forms, accessions, filing_dates, primary_docs):
            if form != "4":
                continue
            accession_nodash = str(accession).replace("-", "")
            filing_url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession_nodash}/{primary_doc}"
            refs.append(
                {
                    "form": str(form),
                    "filing_date": str(filing_date),
                    "accession": str(accession),
                    "url": filing_url,
                }
            )
            if len(refs) >= self.max_sec_filings:
                break
        return refs

    def fetch_sec_form4_records(
        self,
        *,
        cik: str,
        ticker: str | None = None,
        issuer: str | None = None,
        insider_name: str | None = None,
    ) -> list[TradeRecord]:
        submissions = self.get_sec_submissions(cik)
        refs = self.extract_recent_form4_refs(submissions)
        records: list[TradeRecord] = []

        for ref in refs:
            try:
                raw = self.http.get_text(ref["url"], headers=SEC_HEADERS)
            except Exception as exc:
                log.debug("SEC Form 4 fetch failed for %s: %s", ref["url"], exc)
                continue
            xml_text = self._extract_ownership_xml(raw)
            if not xml_text:
                continue
            records.extend(
                self._parse_form4_xml(
                    xml_text,
                    filing_date=ref.get("filing_date"),
                    filing_url=ref.get("url"),
                    ticker=ticker,
                    issuer=issuer,
                    insider_name=insider_name,
                )
            )

        return self.dedupe_records(records)

    @staticmethod
    def _extract_ownership_xml(raw_text: str) -> str | None:
        if "<ownershipDocument" in raw_text:
            start = raw_text.find("<ownershipDocument")
            end = raw_text.rfind("</ownershipDocument>")
            if start >= 0 and end >= 0:
                return raw_text[start:end + len("</ownershipDocument>")]
        xml_blocks = re.findall(r"<XML>(.*?)</XML>", raw_text, flags=re.DOTALL | re.IGNORECASE)
        for block in xml_blocks:
            if "<ownershipDocument" in block:
                return block
        return None

    def _parse_form4_xml(
        self,
        xml_text: str,
        *,
        filing_date: str | None,
        filing_url: str | None,
        ticker: str | None,
        issuer: str | None,
        insider_name: str | None,
    ) -> list[TradeRecord]:
        try:
            root = ET.fromstring(xml_text)
        except ET.ParseError:
            return []

        issuer_name = issuer
        issuer_trading_symbol = ticker
        for child in root.iter():
            tag = child.tag.split("}")[-1]
            if tag == "issuerName" and child.text:
                issuer_name = child.text.strip()
            elif tag == "issuerTradingSymbol" and child.text:
                issuer_trading_symbol = child.text.strip().upper()

        owners = self._extract_reporting_owners(root)
        records: list[TradeRecord] = []
        for owner in owners:
            if insider_name and not self._looks_like_name_match(owner["name"], insider_name):
                continue
            for txn in root.iter():
                tag = txn.tag.split("}")[-1]
                if tag not in {"nonDerivativeTransaction", "derivativeTransaction"}:
                    continue
                txn_data = self._extract_transaction_data(txn)
                if not txn_data.get("transaction_date"):
                    continue
                value = None
                if txn_data.get("shares") is not None and txn_data.get("price") is not None:
                    value = txn_data["shares"] * txn_data["price"]
                records.append(
                    TradeRecord(
                        source="SEC EDGAR",
                        figure_name=owner["name"],
                        figure_type="insider",
                        issuer=issuer_name,
                        ticker=issuer_trading_symbol,
                        asset_type="Form 4",
                        trade_type=txn_data.get("transaction_code"),
                        trade_date=txn_data.get("transaction_date"),
                        filing_date=filing_date,
                        shares=(f"{txn_data['shares']:.4f}" if txn_data.get("shares") is not None else None),
                        price=(f"{txn_data['price']:.4f}" if txn_data.get("price") is not None else None),
                        value_usd=self._amount_to_str(value),
                        link=filing_url,
                        notes=owner["title"] or None,
                    )
                )
        return records

    @staticmethod
    def _extract_reporting_owners(root: ET.Element) -> list[dict[str, str]]:
        owners: list[dict[str, str]] = []
        for owner in root.iter():
            if owner.tag.split("}")[-1] != "reportingOwner":
                continue
            name = ""
            title = ""
            for child in owner.iter():
                tag = child.tag.split("}")[-1]
                if tag == "rptOwnerName" and child.text:
                    name = child.text.strip()
                elif tag == "officerTitle" and child.text:
                    title = child.text.strip()
            if name:
                owners.append({"name": name, "title": title})
        return owners

    @staticmethod
    def _extract_transaction_data(txn: ET.Element) -> dict[str, Any]:
        data: dict[str, Any] = {
            "transaction_date": None,
            "transaction_code": None,
            "shares": None,
            "price": None,
        }
        for child in txn.iter():
            tag = child.tag.split("}")[-1]
            if tag == "transactionCode" and child.text:
                data["transaction_code"] = child.text.strip().upper()
            elif tag == "transactionDate":
                for sub in child.iter():
                    if sub.tag.split("}")[-1] == "value" and sub.text:
                        data["transaction_date"] = sub.text.strip()
            elif tag == "transactionShares":
                for sub in child.iter():
                    if sub.tag.split("}")[-1] == "value" and sub.text:
                        try:
                            data["shares"] = float(sub.text.strip())
                        except ValueError:
                            pass
            elif tag == "transactionPricePerShare":
                for sub in child.iter():
                    if sub.tag.split("}")[-1] == "value" and sub.text:
                        try:
                            data["price"] = float(sub.text.strip())
                        except ValueError:
                            pass
        return data

    def collect_for_target(self, target: dict[str, Any]) -> list[TradeRecord]:
        all_records: list[TradeRecord] = []
        kind = str(target.get("kind") or "").lower().strip()
        name = self.normalize_whitespace(target.get("name"))
        ticker = self.normalize_whitespace(target.get("ticker")).upper() or None
        cik = self.normalize_whitespace(target.get("cik")) or None

        if kind == "politician":
            if name:
                all_records.extend(self.search_capitol_trades_politician(name))
        elif kind == "insider":
            if name:
                all_records.extend(self.search_openinsider_by_name(name))
        elif kind == "ticker":
            if ticker:
                all_records.extend(self.search_openinsider_by_ticker(ticker))
        else:
            if name:
                all_records.extend(self.search_capitol_trades_politician(name))
                all_records.extend(self.search_openinsider_by_name(name))
            if ticker:
                all_records.extend(self.search_openinsider_by_ticker(ticker))

        if ticker and not cik:
            cik = self.get_ticker_cik_map().get(ticker)
        if cik:
            all_records.extend(
                self.fetch_sec_form4_records(
                    cik=cik,
                    ticker=ticker,
                    issuer=target.get("issuer"),
                    insider_name=name if kind == "insider" else None,
                )
            )

        return self.dedupe_records(all_records)

    def collect_many(self, targets: list[dict[str, Any]]) -> list[TradeRecord]:
        combined: list[TradeRecord] = []
        for target in targets:
            try:
                combined.extend(self.collect_for_target(target))
            except Exception as exc:
                combined.append(
                    TradeRecord(
                        source="error",
                        figure_name=str(target.get("name") or target.get("ticker") or "unknown"),
                        figure_type=str(target.get("kind") or "unknown"),
                        notes=str(exc),
                    )
                )
        return self.dedupe_records(combined)


def parse_target_arg(raw: str) -> dict[str, str]:
    if ":" not in raw:
        raise ValueError(f"Invalid target '{raw}'. Use kind:value, e.g. politician:Nancy Pelosi")
    kind, value = raw.split(":", 1)
    kind = kind.strip().lower()
    value = value.strip()
    if kind == "ticker":
        return {"kind": kind, "ticker": value.upper()}
    if kind == "cik":
        return {"kind": kind, "cik": value}
    return {"kind": kind, "name": value}


def load_targets(args: argparse.Namespace) -> list[dict[str, Any]]:
    targets: list[dict[str, Any]] = []
    if args.targets_file:
        payload = json.loads(Path(args.targets_file).read_text(encoding="utf-8"))
        if not isinstance(payload, list):
            raise ValueError("Targets file must be a JSON list")
        for entry in payload:
            if isinstance(entry, dict):
                targets.append(entry)
    if args.target:
        for raw in args.target:
            targets.append(parse_target_arg(raw))
    if not targets:
        targets = list(DEFAULT_TARGETS)
    return targets


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def write_csv(path: Path, records: list[TradeRecord]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(asdict(records[0]).keys()) if records else list(asdict(TradeRecord("", "", "")).keys())
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for record in records:
            writer.writerow(asdict(record))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Collect public figure trade disclosures from multiple sources")
    parser.add_argument(
        "--target",
        action="append",
        help="Target in kind:value form, e.g. politician:Nancy Pelosi, insider:Donald Trump Jr., ticker:DJT",
    )
    parser.add_argument("--targets-file", help="Path to a JSON file containing a list of target objects")
    parser.add_argument("--json-out", default=str(DEFAULT_JSON_OUT), help="Path for normalized JSON output")
    parser.add_argument("--csv-out", default=str(DEFAULT_CSV_OUT), help="Path for normalized CSV output")
    parser.add_argument("--max-sec-filings", type=int, default=8, help="Max recent Form 4 filings to inspect per CIK")
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    targets = load_targets(args)
    collector = FigureTradeCollector(max_sec_filings=args.max_sec_filings)
    records = collector.collect_many(targets)

    payload = {
        "targets": targets,
        "count": len(records),
        "records": [asdict(record) for record in records],
    }
    json_out = Path(args.json_out)
    csv_out = Path(args.csv_out)
    write_json(json_out, payload)
    write_csv(csv_out, records)

    print(f"Collected {len(records)} normalized records")
    print(f"JSON: {json_out}")
    print(f"CSV:  {csv_out}")
    for record in records[:10]:
        ticker = f" ({record.ticker})" if record.ticker else ""
        trade_type = f" {record.trade_type}" if record.trade_type else ""
        issuer = f" -> {record.issuer}" if record.issuer else ""
        print(f"- {record.source}: {record.figure_name}{ticker}{trade_type}{issuer}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())