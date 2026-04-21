import requests
import logging
from datetime import datetime, timezone
from typing import Optional

GAMMA_API = "https://gamma-api.polymarket.com"
DATA_API = "https://data-api.polymarket.com"

logger = logging.getLogger(__name__)


class PolymarketClient:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({"Accept": "application/json"})

    def get_trump_markets(self) -> list[dict]:
        markets = []
        seen_ids = set()

        for query in ["trump", "Trump"]:
            try:
                resp = self.session.get(
                    f"{GAMMA_API}/markets",
                    params={"q": query, "active": "true", "closed": "false", "limit": 100},
                    timeout=15,
                )
                resp.raise_for_status()
                data = resp.json()
                items = data if isinstance(data, list) else data.get("markets", [])
                for m in items:
                    mid = m.get("conditionId") or m.get("id")
                    if mid and mid not in seen_ids:
                        seen_ids.add(mid)
                        markets.append(m)
            except Exception as e:
                logger.error(f"get_trump_markets query={query}: {e}")

        return markets

    def get_recent_trades(self, condition_id: str, limit: int = 50) -> list[dict]:
        try:
            resp = self.session.get(
                f"{DATA_API}/trades",
                params={"conditionId": condition_id, "limit": limit},
                timeout=15,
            )
            resp.raise_for_status()
            data = resp.json()
            return data if isinstance(data, list) else []
        except Exception as e:
            logger.error(f"get_recent_trades {condition_id}: {e}")
            return []

    def get_wallet_trade_count(self, address: str) -> int:
        try:
            resp = self.session.get(
                f"{DATA_API}/activity",
                params={"user": address, "limit": 100},
                timeout=15,
            )
            resp.raise_for_status()
            data = resp.json()
            trades = data if isinstance(data, list) else []
            return len(trades)
        except Exception as e:
            logger.error(f"get_wallet_trade_count {address}: {e}")
            return 999  # assume experienced on error to avoid false positives

    @staticmethod
    def trade_usd_value(trade: dict) -> float:
        try:
            size = float(trade.get("size", 0))
            price = float(trade.get("price", 0))
            return round(size * price, 2)
        except (TypeError, ValueError):
            return 0.0

    @staticmethod
    def trade_id(trade: dict) -> str:
        return trade.get("transactionHash") or trade.get("id") or ""

    @staticmethod
    def trade_timestamp(trade: dict) -> Optional[datetime]:
        ts = trade.get("timestamp") or trade.get("created_at")
        if not ts:
            return None
        try:
            if isinstance(ts, (int, float)):
                return datetime.fromtimestamp(ts, tz=timezone.utc)
            return datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        except Exception:
            return None
