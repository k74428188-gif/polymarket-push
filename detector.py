"""
Harvard-inspired 5-signal composite scoring for Polymarket insider trading detection.

Signals (each adds to a 0-10 composite score):
  1. Fresh wallet          — wallet has < 10 lifetime trades                (+2)
  2. Bet size anomaly      — single bet > $5k                               (+1), > $20k (+2)
  3. Extreme odds bet      — betting at < 20% odds (strong conviction)      (+1)
  4. Pre-resolution timing — trade within 60 min of market end date         (+2)
  5. Coordinated cluster   — 4+ fresh wallets same direction, 60 min window (+3)

Alert fires when composite score >= ALERT_THRESHOLD (default 3).
"""

import logging
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from typing import Optional
from polymarket import PolymarketClient
from keywords import classify_title

logger = logging.getLogger(__name__)

# --- Thresholds ---
ALERT_THRESHOLD = 3            # minimum composite score to trigger alert
FRESH_WALLET_MAX_TRADES = 10   # wallets with fewer trades are "fresh"
BET_LARGE_USD = 2_000          # +1 signal
BET_VERY_LARGE_USD = 10_000    # +2 signal (replaces large)
EXTREME_ODDS_MAX = 0.20        # price <= 20% = strong directional conviction
PRE_RESOLUTION_MINS = 60       # minutes before market end date
CLUSTER_WINDOW_MINS = 60       # rolling window for cluster detection
CLUSTER_MIN_WALLETS = 4        # minimum fresh wallets to trigger cluster


@dataclass
class SuspiciousAlert:
    score: int
    signals: list[str]
    market_title: str
    market_slug: str
    category: str
    matched_keywords: list[str]
    usd_value: float
    direction: str
    odds_pct: float
    wallet: str
    trade_id: str
    wallet_trade_count: int
    wallet_win_rate: Optional[float]
    extra: dict = field(default_factory=dict)


class SuspiciousTradeDetector:
    def __init__(self, client: PolymarketClient):
        self.client = client
        # cluster buffer: condition_id -> list of (wallet, direction, timestamp)
        self._cluster_buffer: dict[str, list[tuple]] = defaultdict(list)

    def analyze(self, trade: dict) -> Optional[SuspiciousAlert]:
        title = trade.get("title") or trade.get("question") or ""
        if not title:
            return None

        # Only process markets related to insider-tradeable topics
        is_sensitive, category, matched_kws = classify_title(title)
        if not is_sensitive:
            return None

        wallet = trade.get("proxyWallet") or trade.get("maker_address") or "unknown"
        usd = self.client.trade_usd_value(trade)
        price = float(trade.get("price", 0) or 0)
        odds_pct = round(price * 100, 1)
        direction = trade.get("outcome") or ("YES" if trade.get("side") == "BUY" else "NO")
        condition_id = trade.get("conditionId") or ""
        slug = trade.get("slug") or trade.get("eventSlug") or condition_id
        ts = self.client.trade_timestamp(trade) or datetime.now(tz=timezone.utc)
        tid = self.client.trade_id(trade)

        # Skip tiny bets — not worth API overhead
        MIN_BET_TO_ANALYZE = 100
        if usd < MIN_BET_TO_ANALYZE:
            return None

        score = 0
        signals = []
        wallet_trade_count = 999
        wallet_win_rate = None

        # --- Signal 1: Fresh wallet (only fetch profile if bet is meaningful) ---
        profile = self.client.get_wallet_profile(wallet)
        wallet_trade_count = profile["trade_count"]
        wallet_win_rate = profile["win_rate"]

        if wallet_trade_count <= FRESH_WALLET_MAX_TRADES:
            score += 2
            signals.append(f"fresh wallet ({wallet_trade_count} lifetime trades)")

        # --- Signal 2: Bet size anomaly ---
        if usd >= BET_VERY_LARGE_USD:
            score += 2
            signals.append(f"very large bet (${usd:,.0f})")
        elif usd >= BET_LARGE_USD:
            score += 1
            signals.append(f"large bet (${usd:,.0f})")

        # --- Signal 3: Extreme odds (high conviction at long odds) ---
        if 0 < price <= EXTREME_ODDS_MAX:
            score += 1
            signals.append(f"extreme odds bet ({odds_pct:.0f}% probability)")

        # --- Signal 4: Pre-resolution timing ---
        market_meta = self.client.get_market_meta(condition_id) if condition_id else None
        if market_meta:
            end_str = market_meta.get("endDate") or market_meta.get("resolutionTime")
            if end_str:
                try:
                    end_dt = datetime.fromisoformat(str(end_str).replace("Z", "+00:00"))
                    mins_to_close = (end_dt - ts).total_seconds() / 60
                    if 0 < mins_to_close <= PRE_RESOLUTION_MINS:
                        score += 2
                        signals.append(f"pre-resolution trade ({mins_to_close:.0f} min before close)")
                except Exception:
                    pass

        # --- Signal 5: Coordinated cluster of fresh wallets ---
        if wallet_trade_count <= FRESH_WALLET_MAX_TRADES and usd >= BET_LARGE_USD:
            cutoff = datetime.now(tz=timezone.utc) - timedelta(minutes=CLUSTER_WINDOW_MINS)
            self._cluster_buffer[condition_id].append((wallet, direction, ts))
            # prune old entries
            self._cluster_buffer[condition_id] = [
                (w, d, t) for w, d, t in self._cluster_buffer[condition_id] if t >= cutoff
            ]
            direction_wallets: dict[str, set] = defaultdict(set)
            for w, d, _ in self._cluster_buffer[condition_id]:
                direction_wallets[d].add(w)

            for dir_, wallets in direction_wallets.items():
                if len(wallets) >= CLUSTER_MIN_WALLETS:
                    score += 3
                    signals.append(
                        f"coordinated cluster ({len(wallets)} fresh wallets → {dir_} in {CLUSTER_WINDOW_MINS} min)"
                    )
                    break

        # --- Bonus: High historical win rate on political markets ---
        if wallet_win_rate is not None and wallet_win_rate >= 0.80 and wallet_trade_count >= 5:
            score += 1
            signals.append(f"high win rate ({wallet_win_rate*100:.0f}% on {wallet_trade_count} trades)")

        if score < ALERT_THRESHOLD:
            return None

        return SuspiciousAlert(
            score=score,
            signals=signals,
            market_title=title,
            market_slug=slug,
            category=category,
            matched_keywords=matched_kws[:3],
            usd_value=usd,
            direction=direction,
            odds_pct=odds_pct,
            wallet=wallet,
            trade_id=tid,
            wallet_trade_count=wallet_trade_count,
            wallet_win_rate=wallet_win_rate,
        )
