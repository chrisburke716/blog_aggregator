import logging
import threading
from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from blog_aggregator.clients.decisions import DecisionClient, DecisionError
from blog_aggregator.models import Document, Rater, Rating
from blog_aggregator.repos.rating import PromptRepo, RatingRepo
from blog_aggregator.services.parallel import map_in_sessions
from blog_aggregator.services.topics import Topic, load_topics

log = logging.getLogger(__name__)

# Automatic scoring covers articles published on or after this date (Q-13); older: `make score`.
CUTOFF = datetime(2022, 11, 1, tzinfo=UTC)
INPUT_CHARS = 8000


class ScoringService:
    """Topic relevance: one Decisions call per article, one predicate question per topic."""

    def __init__(
        self, session: Session, client: DecisionClient, topics: list[Topic] | None = None
    ) -> None:
        self.session = session
        self.client = client
        self.topics = load_topics() if topics is None else topics

    def pending(
        self,
        topics: Sequence[Topic] | None = None,
        *,
        since: datetime | None = CUTOFF,
        outdated: bool = False,
    ) -> list[Document]:
        current = {t.dimension: t.prompt_hash for t in topics or self.topics}
        return RatingRepo(self.session).needing(current, since=since, outdated=outdated)

    def questions(
        self, document: Document, topics: Sequence[Topic] | None = None, *, outdated: bool = False
    ) -> list[Topic]:
        """The topics `document` still needs: no LLM rating yet, or (with `outdated`) a latest
        rating made with an older prompt. Topics already current are never asked again."""
        latest = RatingRepo(self.session).latest(document.id)
        return _missing(latest, topics or self.topics, outdated)

    def score(
        self,
        documents: Sequence[Document],
        topics: Sequence[Topic] | None = None,
        stop: threading.Event | None = None,
        *,
        outdated: bool = False,
    ) -> int:
        """Scores `documents` on the `topics` (default: all) each one still needs, each article
        committed on its own. Returns how many succeeded; a failed article is logged and left as it
        was, so the next pass retries it."""
        topics = list(topics or self.topics)
        prompts = PromptRepo(self.session)
        for t in topics:
            prompts.ensure(t.prompt_hash, t.dimension, t.instructions)
        self.session.commit()
        ids = [d.id for d in documents]
        results = map_in_sessions(
            self.session, ids, lambda s, i: self._score_one(s, i, topics, outdated), stop
        )
        self.session.expire_all()
        return sum(results)

    def refresh_priorities(self) -> int:
        """Recomputes `priority` from stored ratings (no API call), so a topic removed from the file
        stops counting. Returns how many changed."""
        latest = RatingRepo(self.session).latest_by_document([t.dimension for t in self.topics])
        changed = 0
        for document in self.session.scalars(
            select(Document).where(Document.priority.is_not(None))
        ):
            priority = _priority(latest.get(document.id, {}), self.topics)
            if priority != document.priority:
                document.priority = priority
                changed += 1
        self.session.commit()
        return changed

    def score_pending(self, stop: threading.Event | None = None) -> int:
        self.refresh_priorities()
        documents = self.pending()
        if not documents:
            return 0
        scored = self.score(documents, stop=stop)
        log.info("scored %d of %d pending articles", scored, len(documents))
        return scored

    def _score_one(
        self, session: Session, document_id: int, topics: list[Topic], outdated: bool
    ) -> bool:
        document = session.get_one(Document, document_id)
        repo = RatingRepo(session)
        ask = _missing(repo.latest(document_id), topics, outdated)
        if ask:
            try:
                # shortcut: a refused topic gets no row, so it is asked again (alone) every pass
                # with no backoff; record refusals if that shows up in the logs.
                scores = self.client.predicates(
                    article_input(document), {t.key: t.instructions for t in ask}
                )
            except DecisionError as exc:
                log.warning("scoring document %d failed: %s", document_id, exc)
                return False
            for t in ask:
                if t.key in scores:
                    repo.add(
                        Rating(
                            document_id=document_id,
                            dimension=t.dimension,
                            score=scores[t.key],
                            scale="prob",
                            rater=Rater.LLM,
                            model=self.client.model,
                            prompt_hash=t.prompt_hash,
                        )
                    )
        document.priority = _priority(repo.latest(document_id), self.topics)
        session.commit()
        return True


def _missing(latest: dict[str, Rating], topics: Sequence[Topic], outdated: bool) -> list[Topic]:
    return [
        t
        for t in topics
        if (r := latest.get(t.dimension)) is None or (outdated and r.prompt_hash != t.prompt_hash)
    ]


def _priority(latest: dict[str, Rating], topics: Sequence[Topic]) -> float | None:
    return max((latest[t.dimension].score for t in topics if t.dimension in latest), default=None)


def article_input(document: Document) -> str:
    body = (document.content_text or document.excerpt or "")[:INPUT_CHARS]
    return f"{document.title or ''}\n\n{body}".strip()
