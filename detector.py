import logging
from collections import defaultdict
from datetime import datetime, timezone, timedelta
from dataclasses import dataclass, field
from typing import Optional
from polymarket import PolymarketClient

logger = logging.getLogger(__name__)

# --- Thresholds ---
LARGE_BET_USD = 10_000       # single trade value that triggers alert
NEW_WALLET_BET_USD = 2_000   # bet size threshold for new-wallet alert
NEW_WALLET_MAX_TRADES = 5    # wallet with fewer trades than this is "new"
CLUSTER_WINDOW_MINS = 60     # minutes to look back for cluster detection
CLUSTER_MIN_WALLETS = 4      # minimum new wallets betting same direction


@dataclass
class SuspiciousAlert:
    alert_type: str          # "LARGE_BET" | "NEW_WALLET" | "CLUSTER"
    market_title: str
    market_slug: str
    usd_value: float
    direction: str           # "YES" or "NO"
    current_odds: float      # 0-100
    wallet: str
    trade_id: str
    description: str
    extra: dict = field(default_factory=dict)


class SuspiciousTradeDetector:
    def __init__(self, client: PolymarketClient):
        self.client = client
        # cluster tracking: market_id -> list of (wallet, direction, timestamp)
        self._cluster_buffer: dict[str, list[tuple]] = defaultdict(list)

    def analyze(self, trade: dict, market: dict) -> list[SuspiciousAlert]:
        alerts = []
        trade_id = self.client.trade_id(trade)
        wallet = trade.get("proxyWallet") or trade.get("maker_address") or "unknown"
        usd = self.client.trade_usd_value(trade)
        direction = self._get_direction(trade, market)
        odds = self._get_odds(trade, market)
        title = market.get("question") or market.get("title") or "Unknown market"
        slug = market.get("slug") or market.get("conditionId") or ""
        ts = self.client.trade_timestamp(trade) or datetime.now(tz=timezone.utc)

        if usd <= 0:
            return alerts

        # Rule 1: Large single bet
        if usd >= LARGE_BET_USD:
            alerts.append(SuspiciousAlert(
                alert_type="LARGE_BET",
                market_title=title,
                market_slug=slug,
                usd_value=usd,
                direction=direction,
                current_odds=odds,
                wallet=wallet,
                trade_id=trade_id,
                description=f"Single bet of ${usd:,.0f} — {LARGE_BET_USD/1000:.0f}k+ threshold triggered",
            ))

        # Rule 2: New wallet making a significant bet
        if usd >= NEW_WALLET_BET_USD:
            try:
                trade_count = self.client.get_wallet_trade_count(wallet)
                if trade_count <= NEW_WALLET_MAX_TRADES:
                    alerts.append(SuspiciousAlert(
                        alert_type="NEW_WALLET",
                        market_title=title,
                        market_slug=slug,
                        usd_value=usd,
                        direction=direction,
                        current_odds=odds,
                        wallet=wallet,
                        trade_id=trade_id,
                        description=f"New wallet (only {trade_count} prior trades) bet ${usd:,.0f}",
                        extra={"prior_trade_count": trade_count},
                    ))
            except Exception as e:
                logger.warning(f"Could not check wallet history for {wallet}: {e}")

        # Rule 3: Cluster of new wallets on same market/direction
        if usd >= NEW_WALLET_BET_USD:
            try:
                trade_count = self.client.get_wallet_trade_count(wallet)
                if trade_count <= NEW_WALLET_MAX_TRADES:
                    market_id = market.get("conditionId") or market.get("id", "")
                    self._cluster_buffer[market_id].append((wallet, direction, ts))

                    cutoff = datetime.now(tz=timezone.utc) - timedelta(minutes=CLUSTER_WINDOW_MINS)
                    recent = [
                        (w, d, t) for w, d, t in self._cluster_buffer[market_id]
                        if t >= cutoff
                    ]
                    self._cluster_buffer[market_id] = recent

                    # count unique wallets per direction
                    direction_wallets = defaultdict(set)
                    for w, d, _ in recent:
                        direction_wallets[d].add(w)

                    for dir_, wallets in direction_wallets.items():
                        if len(wallets) >= CLUSTER_MIN_WALLETS:
                            alerts.append(SuspiciousAlert(
                                alert_type="CLUSTER",
                                market_title=title,
                                market_slug=slug,
                                usd_value=usd,
                                direction=dir_,
                                current_odds=odds,
                                wallet=wallet,
                                trade_id=trade_id,
                                description=(
                                    f"{len(wallets)} new wallets all bet {dir_} "
                                    f"within {CLUSTER_WINDOW_MINS} mins"
                                ),
                                extra={"cluster_wallets": list(wallets)},
                            ))
            except Exception as e:
                logger.warning(f"Cluster check failed: {e}")

        return alerts

    @staticmethod
    def _get_direction(trade: dict, market: dict) -> str:
        # Data API provides outcome directly
        outcome = trade.get("outcome")
        if outcome:
            return str(outcome)

        side = str(trade.get("side", "")).upper()
        outcome_index = trade.get("outcomeIndex") or trade.get("outcome_index")
        outcomes = market.get("outcomes", [])

        if outcomes and outcome_index is not None:
            try:
                return str(outcomes[int(outcome_index)])
            except (IndexError, TypeError, ValueError):
                pass

        return "YES" if side == "BUY" else "NO" if side == "SELL" else side or "?"

    @staticmethod
    def _get_odds(trade: dict, market: dict) -> float:
        try:
            price = float(trade.get("price", 0))
            return round(price * 100, 1)
        except (TypeError, ValueError):
            return 0.0
