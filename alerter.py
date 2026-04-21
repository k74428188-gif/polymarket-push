import os
import logging
from twilio.rest import Client
from detector import SuspiciousAlert

logger = logging.getLogger(__name__)

POLYMARKET_BASE = "https://polymarket.com/event"


def _score_bar(score: int) -> str:
    filled = min(score, 10)
    return "█" * filled + "░" * (10 - filled)


class TwilioAlerter:
    def __init__(self):
        self.account_sid = os.environ["TWILIO_ACCOUNT_SID"]
        self.auth_token = os.environ["TWILIO_AUTH_TOKEN"]
        self.from_number = os.environ["TWILIO_FROM_NUMBER"]
        self.to_number = os.environ["ALERT_PHONE_NUMBER"]
        self.client = Client(self.account_sid, self.auth_token)

    def send(self, alert: SuspiciousAlert) -> bool:
        wallet_short = (
            alert.wallet[:6] + "..." + alert.wallet[-4:]
            if len(alert.wallet) > 12 else alert.wallet
        )
        win_rate_str = (
            f"{alert.wallet_win_rate*100:.0f}%" if alert.wallet_win_rate is not None else "n/a"
        )
        keywords_str = ", ".join(alert.matched_keywords) if alert.matched_keywords else "—"
        signals_str = "\n  • ".join(alert.signals)
        market_url = f"{POLYMARKET_BASE}/{alert.market_slug}" if alert.market_slug else "polymarket.com"

        body = (
            f"🚨 INSIDER SIGNAL — Score {alert.score}/10\n"
            f"{_score_bar(alert.score)}\n\n"
            f"Market: {alert.market_title[:80]}\n"
            f"Category: {alert.category}\n"
            f"Keywords: {keywords_str}\n\n"
            f"Bet: ${alert.usd_value:,.0f} on {alert.direction} @ {alert.odds_pct:.0f}%\n"
            f"Wallet: {wallet_short} "
            f"({alert.wallet_trade_count} trades, {win_rate_str} win rate)\n\n"
            f"Signals triggered:\n  • {signals_str}\n\n"
            f"{market_url}"
        )

        try:
            message = self.client.messages.create(
                body=body,
                from_=self.from_number,
                to=self.to_number,
            )
            logger.info(
                f"SMS sent {message.sid} | score={alert.score} | "
                f"${alert.usd_value:,.0f} | {alert.market_title[:50]}"
            )
            return True
        except Exception as e:
            logger.error(f"SMS failed: {e}")
            return False
