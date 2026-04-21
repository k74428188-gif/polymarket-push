import os
import logging
from twilio.rest import Client
from stock_detector import StockAlert

logger = logging.getLogger(__name__)

SECTOR_ICONS = {
    "oil":     "🛢️",
    "defense": "🪖",
    "finance": "🏦",
    "pharma":  "💊",
    "tech":    "💻",
}

def _score_bar(score: int) -> str:
    filled = min(score, 10)
    return "█" * filled + "░" * (10 - filled)


class StockTwilioAlerter:
    def __init__(self):
        self.account_sid = os.environ["TWILIO_ACCOUNT_SID"]
        self.auth_token = os.environ["TWILIO_AUTH_TOKEN"]
        self.from_number = os.environ["TWILIO_FROM_NUMBER"]
        self.to_number = os.environ["ALERT_PHONE_NUMBER"]
        self.client = Client(self.account_sid, self.auth_token)

    def send(self, alert: StockAlert) -> bool:
        icon = SECTOR_ICONS.get(alert.sector, "📈")
        action = "BOUGHT" if alert.trade_code == "P" else "SOLD"
        signals_str = "\n  • ".join(alert.signals)

        body = (
            f"{icon} SEC INSIDER ALERT — Score {alert.score}/10\n"
            f"{_score_bar(alert.score)}\n\n"
            f"{alert.owner_name}\n"
            f"{alert.officer_title or 'Insider'} @ {alert.company_name} ({alert.ticker})\n\n"
            f"{action} ${alert.usd_value:,.0f}\n"
            f"{alert.shares} shares @ ${alert.price_per_share} on {alert.trade_date}\n"
            f"Sector: {alert.sector.upper()}\n\n"
            f"Signals:\n  • {signals_str}\n\n"
            f"SEC filing: {alert.filing_url}"
        )

        try:
            msg = self.client.messages.create(
                body=body,
                from_=self.from_number,
                to=self.to_number,
            )
            logger.info(
                f"SMS sent {msg.sid} | {alert.ticker} | {alert.trade_code} "
                f"${alert.usd_value:,.0f} | score={alert.score}"
            )
            return True
        except Exception as e:
            logger.error(f"SMS failed: {e}")
            return False
