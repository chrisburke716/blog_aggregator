"""`make score ARGS=...`: score articles on topic relevance (backfill, re-score)."""

import argparse
import sys
from collections.abc import Callable
from datetime import UTC, datetime

from blog_aggregator.clients.decisions import decision_client
from blog_aggregator.config import get_settings
from blog_aggregator.db import create_db_engine, create_session_factory
from blog_aggregator.logging_setup import configure_logging
from blog_aggregator.services.scoring import CUTOFF, ScoringService, article_input

USD_PER_M_INPUT_TOKENS = 0.10  # gpt-6-luna, 2026-12; output is free


def _date(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%d").replace(tzinfo=UTC)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="make score ARGS=...",
        description="Score articles missing a topic relevance score. Asks before calling the API. "
        "Stop `make dev` first: its poller scores the same pending articles.",
    )
    parser.add_argument("--topic", action="append", help="topic key (repeatable; default: all)")
    parser.add_argument(
        "--since", type=_date, help=f"published on/after YYYY-MM-DD (default {CUTOFF:%Y-%m-%d})"
    )
    parser.add_argument(
        "--pre-cutoff", action="store_true", help="allow articles before the cutoff"
    )
    parser.add_argument("--outdated", action="store_true", help="also re-score old prompt versions")
    parser.add_argument("--yes", action="store_true", help="don't ask for confirmation")
    return parser


def run(
    argv: list[str],
    service: ScoringService,
    confirm: Callable[[str], bool],
    out: Callable[[str], None] = print,
) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    by_key = {t.key: t for t in service.topics}
    unknown = set(args.topic or []) - by_key.keys()
    if unknown:
        parser.error(f"unknown topic(s) {sorted(unknown)}; known: {sorted(by_key)}")
    topics = [by_key[k] for k in args.topic] if args.topic else service.topics
    since = args.since if args.since else (None if args.pre_cutoff else CUTOFF)
    if since is not None and since < CUTOFF and not args.pre_cutoff:
        parser.error(f"--since before {CUTOFF:%Y-%m-%d} needs --pre-cutoff")

    documents = service.pending(topics, since=since, outdated=args.outdated)
    chars = 0
    for d in documents:
        asked = service.questions(d, topics, outdated=args.outdated)
        chars += len(article_input(d)) + sum(len(t.instructions) for t in asked)
    tokens = chars // 4  # ~4 chars/token
    noun = "article" if len(documents) == 1 else "articles"
    out(
        f"{len(documents)} {noun} to score on {', '.join(t.key for t in topics)}: "
        f"~{tokens:,} input tokens, ~${tokens * USD_PER_M_INPUT_TOKENS / 1e6:.2f}"
    )
    if not documents or not (args.yes or confirm("Score them? [y/N] ")):
        return 0
    scored = service.score(documents, topics, outdated=args.outdated)
    out(f"scored {scored} of {len(documents)}")
    return 0 if scored == len(documents) else 1


def main() -> None:
    _parser().parse_args()  # --help and bad flags before needing a key
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_dir)
    client = decision_client(settings)
    if client is None:
        sys.exit("BLOG_AGG_OPENAI_API_KEY is not set (backend/.env)")
    engine = create_db_engine(settings.database_url)
    with create_session_factory(engine)() as session:
        status = run(
            sys.argv[1:], ScoringService(session, client), lambda q: input(q).lower() == "y"
        )
    engine.dispose()
    client.close()
    sys.exit(status)


if __name__ == "__main__":
    main()
