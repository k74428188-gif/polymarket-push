import os
import logging
from twilio.rest import Client
from detector import SuspiciousAlert

logger = logging.getLogger(__name__)

POLYMARKET_BASE = "https://polymarket.com/event"

ICONS = {
    "LARGE_BET": "💰",
    "NEW_WALLET": "👁️",
    "CLUSTER": "🚨",
}


class TwilioAlerter:
    def __init__(self):
        self.account_sid = os.environ["TWILIO_ACCOUNT_SID"]
        self.auth_token = os.environ["TWILIO_AUTH_TOKEN"]
        self.from_number = os.environ["TWILIO_FROM_NUMBER"]
        self.to_number = os.environ["ALERT_PHONE_NUMBER"]
        self.client = Client(self.account_sid, self.auth_token)

    def send(self, alert: SuspiciousAlert) -> bool:
        icon = ICONS.get(alert.alert_type, "⚠️")
        wallet_short = alert.wallet[:6] + "..." + alert.wallet[-4:] if len(alert.wallet) > 12 else alert.wallet
        market_url = f"{POLYMARKET_BASE}/{alert.market_slug}" if alert.market_slug else "polymarket.com"

        lines = [
            f"{icon} POLYMARKET ALERT — {alert.alert_type.replace('_', ' ')}",
            f"Market: {alert.market_title[:80]}",
            f"Bet: ${alert.usd_value:,.0f} on {alert.direction} @ {alert.current_odds:.0f}%",
            f"Why: {alert.description}",
            f"Wallet: {wallet_short}",
            f"Link: {market_url}",
        ]

        if alert.alert_type == "CLUSTER" and alert.extra.get("cluster_wallets"):
            count = len(alert.extra["cluster_wallets"])
            lines.insert(4, f"Cluster: {count} coordinated new wallets")

        body = "\n".join(lines)

        try:
            message = self.client.messages.create(
                body=body,
                from_=self.from_number,
                to=self.to_number,
            )
            logger.info(f"SMS sent: {message.sid} | {alert.alert_type} | ${alert.usd_value:,.0f}")
            return True
        except Exception as e:
            logger.error(f"SMS failed: {e}")
            return False
