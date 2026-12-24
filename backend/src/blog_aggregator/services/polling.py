import logging
import threading
from datetime import timedelta

from sqlalchemy.orm import Session, sessionmaker

from blog_aggregator.clients.decisions import DecisionClient
from blog_aggregator.clients.feed import FeedClient
from blog_aggregator.services.ingestion import IngestionService
from blog_aggregator.services.links import LinkService
from blog_aggregator.services.parallel import StoppedError
from blog_aggregator.services.scoring import ScoringService

log = logging.getLogger(__name__)

# Polls more often than the interval: a feed is at most interval + TICK old, and a laptop waking
# from sleep catches up within one tick.
TICK = timedelta(minutes=5)


def poll_feeds(
    session_factory: sessionmaker[Session],
    client: FeedClient,
    interval: timedelta,
    stop: threading.Event,
    decisions: DecisionClient | None = None,
) -> None:
    """Background thread: each tick refreshes feeds older than `interval`, continues unfinished
    backfills, resolves links in new articles, then scores unscored articles if `decisions` is
    set, until `stop` is set. The first tick runs at once."""
    while True:
        try:
            with session_factory() as session:
                service = IngestionService(session, client)
                service.refresh_stale(interval, stop)
                service.backfill_unfinished(stop)
        except StoppedError:
            return
        except Exception:
            log.exception("feed poll failed")
        try:
            with session_factory() as session:
                LinkService(session, client).run(stop)
        except StoppedError:
            return
        except Exception:
            log.exception("link resolution failed")
        if decisions is not None:
            try:
                with session_factory() as session:
                    ScoringService(session, decisions).score_pending(stop)
            except StoppedError:
                return
            except Exception:
                log.exception("scoring failed")
        if stop.wait(TICK.total_seconds()):
            return
