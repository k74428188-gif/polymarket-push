import os
import time
import logging
from datetime import timezone, datetime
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

seen_trade_ids: set[str] = set()
seen_alerts: set[tuple] = set()


def run():
    client = PolymarketClient()
    detector = SuspiciousTradeDetector(client)
    alerter = TwilioAlerter()

    logger.info(
        "Polymarket insider tracker started — monitoring ALL sensitive markets, "
        "polling every %ds.", POLL_INTERVAL_SECS
    )

    # Bootstrap: start from 2 minutes ago so we don't miss anything on first run
    last_poll_ts = int(time.time()) - 120

    while True:
        try:
            cycle_start = time.monotonic()
            poll_ts = int(time.time())

            # Fetch only trades since last poll (with 10s overlap buffer)
            trades = client.get_global_trades(since_ts=last_poll_ts - 10, limit=500)
            new_trades = [t for t in trades if client.trade_id(t) not in seen_trade_ids]
            last_poll_ts = poll_ts

            logger.info("Fetched %d trades since last poll, %d new.", len(trades), len(new_trades))

            for trade in new_trades:
                tid = client.trade_id(trade)
                if tid:
                    seen_trade_ids.add(tid)

                alert = detector.analyze(trade)
                if alert is None:
                    continue

                dedup_key = (alert.trade_id, alert.score)
                if dedup_key in seen_alerts:
                    continue
                seen_alerts.add(dedup_key)

                logger.warning(
                    "ALERT score=%d | %s | $%.0f | %s | signals=%s",
                    alert.score,
                    alert.market_title[:60],
                    alert.usd_value,
                    alert.category,
                    alert.signals,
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
