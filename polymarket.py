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
        self._market_cache: dict[str, dict] = {}
        self._wallet_cache: dict[str, dict] = {}

    # ------------------------------------------------------------------
    # Global trade feed — ALL markets, no keyword filter
    # ------------------------------------------------------------------
    def get_global_trades(self, since_ts: Optional[int] = None, limit: int = 500) -> list[dict]:
        params: dict = {"limit": limit}
        if since_ts:
            params["startTs"] = since_ts
        try:
            resp = self.session.get(
                f"{DATA_API}/trades",
                params=params,
                timeout=20,
            )
            resp.raise_for_status()
            data = resp.json()
            return data if isinstance(data, list) else []
        except Exception as e:
            logger.error(f"get_global_trades: {e}")
            return []

    # ------------------------------------------------------------------
    # Wallet activity — lifetime trade count + estimated win rate
    # ------------------------------------------------------------------
    def get_wallet_profile(self, address: str) -> dict:
        """Returns {trade_count, win_rate} for a wallet — cached per session."""
        if address in self._wallet_cache:
            return self._wallet_cache[address]
        try:
            resp = self.session.get(
                f"{DATA_API}/activity",
                params={"user": address, "limit": 100},
                timeout=15,
            )
            resp.raise_for_status()
            data = resp.json()
            if not isinstance(data, list):
                return {"trade_count": 999, "win_rate": None}

            trade_count = len(data)
            wins = sum(1 for t in data if float(t.get("profit", 0) or 0) > 0)
            win_rate = round(wins / trade_count, 3) if trade_count > 0 else None
            result = {"trade_count": trade_count, "win_rate": win_rate}
            self._wallet_cache[address] = result
            return result
        except Exception as e:
            logger.error(f"get_wallet_profile {address}: {e}")
            return {"trade_count": 999, "win_rate": None}

    # ------------------------------------------------------------------
    # Market metadata — resolution time, end date
    # ------------------------------------------------------------------
    def get_market_meta(self, condition_id: str) -> Optional[dict]:
        if condition_id in self._market_cache:
            return self._market_cache[condition_id]
        try:
            resp = self.session.get(
                f"{GAMMA_API}/markets",
                params={"conditionId": condition_id},
                timeout=10,
            )
            resp.raise_for_status()
            data = resp.json()
            markets = data if isinstance(data, list) else []
            if markets:
                self._market_cache[condition_id] = markets[0]
                return markets[0]
        except Exception as e:
            logger.error(f"get_market_meta {condition_id}: {e}")
        return None

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def trade_id(trade: dict) -> str:
        return trade.get("transactionHash") or trade.get("id") or ""

    @staticmethod
    def trade_usd_value(trade: dict) -> float:
        try:
            size = float(trade.get("size", 0))
            price = float(trade.get("price", 0))
            return round(size * price, 2)
        except (TypeError, ValueError):
            return 0.0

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
