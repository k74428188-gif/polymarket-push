import os
import time
import logging
from sec_client import SecClient
from stock_detector import StockInsiderDetector
from stock_alerter import StockTwilioAlerter

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%SZ",
)
logger = logging.getLogger(__name__)

# SEC asks for max 10 requests/sec — we poll every 2 minutes to be respectful
POLL_INTERVAL_SECS = int(os.environ.get("STOCK_POLL_INTERVAL_SECS", 120))

seen_filing_urls: set[str] = set()
seen_alerts: set[tuple] = set()


def run():
    client = SecClient()
    detector = StockInsiderDetector()
    alerter = StockTwilioAlerter()

    logger.info(
        "SEC Form 4 insider tracker started — watching %d companies, polling every %ds.",
        len([k for k in __import__("watchlist").WATCHLIST]),
        POLL_INTERVAL_SECS,
    )

    while True:
        try:
            cycle_start = time.monotonic()
            new_filings = client.get_new_form4_filings(since_days=1)
            logger.info("Found %d new watchlist Form 4 filings.", len(new_filings))

            for filing in new_filings:
                alerts = detector.analyze(filing)
                for alert in alerts:
                    dedup_key = (alert.filing_url, alert.trade_code, alert.usd_value)
                    if dedup_key in seen_alerts:
                        continue
                    seen_alerts.add(dedup_key)

                    logger.warning(
                        "ALERT score=%d | %s | %s $%.0f | %s",
                        alert.score, alert.ticker, alert.trade_code,
                        alert.usd_value, alert.signals,
                    )
                    alerter.send(alert)

            elapsed = time.monotonic() - cycle_start
            sleep_for = max(0, POLL_INTERVAL_SECS - elapsed)
            logger.info("Cycle done in %.1fs. Sleeping %.0fs.", elapsed, sleep_for)
            time.sleep(sleep_for)

        except KeyboardInterrupt:
            logger.info("Stock tracker stopped.")
            break
        except Exception as e:
            logger.error("Unhandled error: %s — retrying in 30s.", e, exc_info=True)
            time.sleep(30)


if __name__ == "__main__":
    run()
