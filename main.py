import os
import time
import logging
from datetime import datetime, timezone, timedelta
from polymarket import PolymarketClient
from detector import SuspiciousTradeDetector
from alerter import TwilioAlerter

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%SZ",
)
logger = logging.getLogger(__name__)

POLL_INTERVAL_SECS = int(os.environ.get("POLL_INTERVAL_SECS", 60))
# Only alert once per trade ID to avoid duplicate SMS
seen_trade_ids: set[str] = set()
# Dedupe: don't re-alert same (trade_id, alert_type) within a session
seen_alerts: set[tuple] = set()


def run():
    client = PolymarketClient()
    detector = SuspiciousTradeDetector(client)
    alerter = TwilioAlerter()

    logger.info("Polymarket Trump tracker started. Polling every %ds.", POLL_INTERVAL_SECS)

    while True:
        try:
            cycle_start = time.monotonic()
            markets = client.get_trump_markets()
            logger.info("Fetched %d active Trump markets.", len(markets))

            for market in markets:
                market_id = market.get("conditionId") or market.get("id")
                if not market_id:
                    continue

                trades = client.get_recent_trades(market_id, limit=50)
                new_trades = [t for t in trades if client.trade_id(t) not in seen_trade_ids]

                for trade in new_trades:
                    trade_id = client.trade_id(trade)
                    if trade_id:
                        seen_trade_ids.add(trade_id)

                    alerts = detector.analyze(trade, market)
                    for alert in alerts:
                        dedup_key = (alert.trade_id, alert.alert_type)
                        if dedup_key in seen_alerts:
                            continue
                        seen_alerts.add(dedup_key)

                        logger.warning(
                            "ALERT %s | %s | $%.0f | %s",
                            alert.alert_type,
                            alert.market_title[:60],
                            alert.usd_value,
                            alert.description,
                        )
                        alerter.send(alert)

            elapsed = time.monotonic() - cycle_start
            sleep_for = max(0, POLL_INTERVAL_SECS - elapsed)
            logger.info("Cycle done in %.1fs. Sleeping %.0fs.", elapsed, sleep_for)
            time.sleep(sleep_for)

        except KeyboardInterrupt:
            logger.info("Tracker stopped.")
            break
        except Exception as e:
            logger.error("Unhandled error: %s — retrying in 30s.", e, exc_info=True)
            time.sleep(30)


if __name__ == "__main__":
    run()
