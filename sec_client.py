import re
import time
import logging
import requests
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from typing import Optional
from watchlist import WATCHLIST

EDGAR_BASE = "https://www.sec.gov"
DATA_SEC   = "https://data.sec.gov"
HEADERS    = {"User-Agent": "polymarket-insider-tracker research@example.com"}

logger = logging.getLogger(__name__)


class SecClient:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(HEADERS)
        # Track last-seen accession per CIK to avoid re-processing
        self._seen_accessions: set[str] = set()

    # ------------------------------------------------------------------
    # Poll all watchlist companies for new Form 4 filings
    # ------------------------------------------------------------------
    def get_new_form4_filings(self, since_days: int = 1) -> list[dict]:
        """
        Returns parsed Form 4 dicts for any new filings across all watchlist companies
        filed within the last `since_days` days.
        """
        cutoff = (datetime.now(tz=timezone.utc) - timedelta(days=since_days)).date().isoformat()
        new_filings = []

        for cik, company in WATCHLIST.items():
            try:
                filings = self._get_company_form4s(cik, cutoff)
                for acc, filing_date in filings:
                    if acc in self._seen_accessions:
                        continue
                    self._seen_accessions.add(acc)

                    logger.info("New Form 4: %s (%s) filed %s", company["ticker"], acc, filing_date)
                    parsed = self._parse_accession(cik, acc)
                    if parsed:
                        parsed["company_meta"] = company
                        new_filings.append(parsed)

                time.sleep(0.12)  # ~8 req/sec — SEC limit is 10/sec
            except Exception as e:
                logger.error("Error polling %s: %s", company["ticker"], e)

        return new_filings

    def _get_company_form4s(self, cik: str, since_date: str) -> list[tuple[str, str]]:
        """Returns list of (accession_number, filing_date) for Form 4s since cutoff."""
        url = f"{DATA_SEC}/submissions/CIK{cik}.json"
        resp = self.session.get(url, timeout=15)
        resp.raise_for_status()
        data = resp.json()

        recent = data.get("filings", {}).get("recent", {})
        forms       = recent.get("form", [])
        dates       = recent.get("filingDate", [])
        accessions  = recent.get("accessionNumber", [])

        return [
            (acc, d)
            for acc, d, f in zip(accessions, dates, forms)
            if f == "4" and d >= since_date
        ]

    # ------------------------------------------------------------------
    # Download + parse a specific Form 4 filing
    # ------------------------------------------------------------------
    def _parse_accession(self, cik: str, accession: str) -> Optional[dict]:
        # Build index URL: accession with dashes removed for path
        acc_nodash = accession.replace("-", "")
        cik_nodash = cik.lstrip("0")
        index_url = f"{EDGAR_BASE}/Archives/edgar/data/{cik_nodash}/{acc_nodash}/{accession}-index.htm"

        try:
            resp = self.session.get(index_url, timeout=15)
            if not resp.ok:
                # Try alternate index URL format
                index_url = f"{EDGAR_BASE}/cgi-bin/browse-edgar?action=getcompany&CIK={cik}&type=4&dateb=&owner=include&count=1"
                return None

            xml_links = re.findall(r'href="(/Archives/[^"]+\.xml)"', resp.text)
            if not xml_links:
                return None

            # Use the shortest XML link (primary document, not stylesheet)
            xml_links_sorted = sorted(xml_links, key=lambda x: len(x))
            xml_url = EDGAR_BASE + xml_links_sorted[0]
            return self._parse_xml(xml_url, index_url)
        except Exception as e:
            logger.error("_parse_accession %s/%s: %s", cik, accession, e)
            return None

    def _parse_xml(self, xml_url: str, filing_url: str) -> Optional[dict]:
        try:
            resp = self.session.get(xml_url, timeout=15)
            resp.raise_for_status()
            root = ET.fromstring(resp.text)

            def val(tag: str) -> Optional[str]:
                for el in root.iter(tag):
                    if el.text and el.text.strip():
                        return el.text.strip()
                return None

            issuer_cik    = val("issuerCik") or ""
            issuer_name   = val("issuerName") or ""
            issuer_ticker = val("issuerTradingSymbol") or ""
            owner_name    = val("rptOwnerName") or ""
            is_officer    = val("isOfficer") == "1"
            is_director   = val("isDirector") == "1"
            is_10pct      = val("isTenPercentOwner") == "1"
            officer_title = val("officerTitle") or ""

            trades = []
            for tx in root.findall(".//nonDerivativeTransaction"):
                def txval(tag: str) -> Optional[str]:
                    """Get value from <tag><value>X</value></tag> pattern."""
                    el = tx.find(".//" + tag)
                    if el is None:
                        return None
                    v = el.find("value")
                    if v is not None and v.text:
                        return v.text.strip()
                    # Some tags have direct text (no <value> wrapper)
                    return el.text.strip() if el.text else None

                # transactionCode: P=purchase, S=sale, A=grant, M=exercise
                # It lives inside <transactionCoding> and has NO <value> wrapper
                code_el = tx.find(".//transactionCoding/transactionCode")
                code = code_el.text.strip() if code_el is not None and code_el.text else None

                shares_s = txval("transactionShares")
                price_s  = txval("transactionPricePerShare")
                date_s   = txval("transactionDate")
                security = txval("securityTitle") or "Common Stock"

                try:
                    shares = float(shares_s) if shares_s else 0
                    price  = float(price_s)  if price_s  else 0
                    usd    = round(shares * price, 2)
                except (TypeError, ValueError):
                    usd = 0

                trades.append({
                    "code": code, "shares": shares_s, "price": price_s,
                    "usd_value": usd, "date": date_s, "security": security,
                })

            return {
                "issuer_cik": issuer_cik,
                "issuer_name": issuer_name,
                "issuer_ticker": issuer_ticker,
                "owner_name": owner_name,
                "is_officer": is_officer,
                "is_director": is_director,
                "is_10pct": is_10pct,
                "officer_title": officer_title,
                "trades": trades,
                "filing_url": filing_url,
                "xml_url": xml_url,
            }
        except Exception as e:
            logger.error("_parse_xml %s: %s", xml_url, e)
            return None
