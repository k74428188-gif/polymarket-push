"""
Harvard-inspired scoring for SEC Form 4 insider trades.

Signals:
  1. Trade size       — $500k+ (+1), $2M+ (+2), $5M+ (+3)
  2. Role weight      — CEO/CFO/President (+2), Director/Officer (+1)
  3. Open market buy  — transaction code P (not a grant/award) (+1)
  4. Sensitive sector — oil, defense (+1 each, stacks)
  5. Cluster          — 3+ insiders same company buying same direction in 14 days (+3)
  6. Conviction sell  — large SELL before geopolitical trigger matches Polymarket signal (+2, future)

Alert fires when score >= ALERT_THRESHOLD.
"""

import logging
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from typing import Optional
from watchlist import lookup_cik

logger = logging.getLogger(__name__)

ALERT_THRESHOLD = 3
BUY_LARGE_USD    = 500_000
BUY_VERY_LARGE   = 2_000_000
BUY_HUGE         = 5_000_000
CLUSTER_DAYS     = 14
CLUSTER_MIN      = 3

SENIOR_TITLES = {"ceo", "cfo", "president", "chairman", "chief executive",
                 "chief financial", "chief operating", "coo", "executive vice president"}


@dataclass
class StockAlert:
    score: int
    signals: list[str]
    ticker: str
    company_name: str
    sector: str
    owner_name: str
    officer_title: str
    trade_code: str       # P=purchase, S=sale
    usd_value: float
    shares: str
    price_per_share: str
    trade_date: str
    filing_url: str
    extra: dict = field(default_factory=dict)


class StockInsiderDetector:
    def __init__(self):
        # cluster buffer: ticker -> list of (owner, code, usd_value, datetime)
        self._cluster_buffer: dict[str, list[tuple]] = defaultdict(list)

    def analyze(self, filing: dict) -> list[StockAlert]:
        issuer_cik = filing.get("issuer_cik", "")
        company = lookup_cik(issuer_cik)
        if not company:
            return []

        ticker = company["ticker"]
        sector = company["sector"]
        company_name = company["name"]
        owner = filing.get("owner_name", "Unknown")
        title = filing.get("officer_title", "").lower()
        is_officer = filing.get("is_officer", False)
        is_director = filing.get("is_director", False)
        filing_url = filing.get("filing_url", "")
        alerts = []

        for trade in filing.get("trades", []):
            code = (trade.get("code") or "").upper()
            usd = trade.get("usd_value", 0)

            # Only care about open-market purchases (P) and sales (S)
            if code not in ("P", "S"):
                continue
            if usd <= 0:
                continue

            score = 0
            signals = []

            # --- Signal 1: Trade size ---
            if usd >= BUY_HUGE:
                score += 3
                signals.append(f"huge {'purchase' if code=='P' else 'sale'} (${usd:,.0f})")
            elif usd >= BUY_VERY_LARGE:
                score += 2
                signals.append(f"very large {'purchase' if code=='P' else 'sale'} (${usd:,.0f})")
            elif usd >= BUY_LARGE_USD:
                score += 1
                signals.append(f"large {'purchase' if code=='P' else 'sale'} (${usd:,.0f})")
            else:
                continue  # below threshold — not worth alerting

            # --- Signal 2: Role weight ---
            if any(t in title for t in SENIOR_TITLES):
                score += 2
                signals.append(f"senior executive ({filing.get('officer_title', 'officer')})")
            elif is_officer or is_director:
                score += 1
                signals.append("officer/director")

            # --- Signal 3: Open market purchase (not award) ---
            if code == "P":
                score += 1
                signals.append("open-market purchase (not grant/award)")

            # --- Signal 4: Sensitive sector ---
            if sector == "oil":
                score += 1
                signals.append("oil & gas sector (geopolitical exposure)")
            elif sector == "defense":
                score += 1
                signals.append("defense sector (military action exposure)")

            # --- Signal 5: Cluster of insiders same company same direction ---
            now = datetime.now(tz=timezone.utc)
            cutoff = now - timedelta(days=CLUSTER_DAYS)
            self._cluster_buffer[ticker].append((owner, code, usd, now))
            self._cluster_buffer[ticker] = [
                (o, c, u, t) for o, c, u, t in self._cluster_buffer[ticker] if t >= cutoff
            ]
            direction_owners: dict[str, set] = defaultdict(set)
            for o, c, _, _ in self._cluster_buffer[ticker]:
                direction_owners[c].add(o)
            for dir_, owners in direction_owners.items():
                if len(owners) >= CLUSTER_MIN and dir_ == code:
                    score += 3
                    signals.append(
                        f"cluster: {len(owners)} insiders all {'buying' if code=='P' else 'selling'} "
                        f"{ticker} in {CLUSTER_DAYS} days"
                    )
                    break

            if score < ALERT_THRESHOLD:
                continue

            alerts.append(StockAlert(
                score=score,
                signals=signals,
                ticker=ticker,
                company_name=company_name,
                sector=sector,
                owner_name=owner,
                officer_title=filing.get("officer_title", ""),
                trade_code=code,
                usd_value=usd,
                shares=trade.get("shares", "?"),
                price_per_share=trade.get("price", "?"),
                trade_date=trade.get("date", "?"),
                filing_url=filing_url,
            ))

        return alerts
