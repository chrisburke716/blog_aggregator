from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import Engine
from sqlalchemy.orm import Session

from blog_aggregator.db import create_session_factory

# Feed fetches are network-bound; 8 keeps a big import quick without hammering hosts or SQLite.
WORKERS = 8


def map_in_sessions[T, R](
    session: Session, items: Sequence[T], work: Callable[[Session, T], R]
) -> list[R]:
    """Runs `work(own_session, item)` per item on a thread pool, results in item order.

    Each call gets its own session on `session`'s engine (sessions aren't thread-safe).
    """
    engine = session.get_bind()
    assert isinstance(engine, Engine)
    factory = create_session_factory(engine)

    def run(item: T) -> R:
        with factory() as own:
            return work(own, item)

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        return list(pool.map(run, items))
