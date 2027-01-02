from datetime import datetime

from sqlalchemy import ColumnElement, and_, delete, exists, false, or_, select, text
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from blog_aggregator.models import Document, DocumentSource, Feed, FeedStatus, Prompt, Rater, Rating
from blog_aggregator.models.base import utcnow

# `label` is set on labels only, not on my other ratings
_IS_LABEL = and_(Rating.rater == Rater.USER, Rating.label.is_not(None))


class RatingRepo:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, rating: Rating) -> Rating:
        self.session.add(rating)
        self.session.flush()
        return rating

    def latest(self, document_id: int) -> dict[str, Rating]:
        """Newest LLM rating per dimension, whatever prompt version made it."""
        rows = self.session.scalars(
            select(Rating)
            .where(Rating.document_id == document_id, Rating.rater == Rater.LLM)
            .order_by(Rating.id)
        )
        return {r.dimension: r for r in rows}

    def latest_by_document(
        self, dimensions: list[str], document_ids: list[int] | None = None
    ) -> dict[int, dict[str, Rating]]:
        """Newest LLM rating per (document, dimension) for `dimensions`, across all documents
        or only `document_ids`."""
        query = select(Rating).where(Rating.dimension.in_(dimensions), Rating.rater == Rater.LLM)
        if document_ids is not None:
            query = query.where(Rating.document_id.in_(document_ids))
        rows = self.session.scalars(query.order_by(Rating.id))
        latest: dict[int, dict[str, Rating]] = {}
        for r in rows:
            latest.setdefault(r.document_id, {})[r.dimension] = r
        return latest

    def needing(
        self, current: dict[str, str], *, since: datetime | None, outdated: bool = False
    ) -> list[Document]:
        """Documents of non-removed feeds missing an LLM rating for a dimension in `current`.

        With `since`, only documents published on or after it (so never undated ones), except
        linked articles (`source=link`), which count whatever their date; with no `since`, undated
        documents too.

        `current` maps dimension -> current prompt hash. With `outdated`, a document whose latest
        LLM rating for a dimension has a different hash counts as missing too.
        """
        query = (
            select(Document)
            .outerjoin(Feed, Document.feed_id == Feed.id)
            .where(
                Feed.status.is_distinct_from(FeedStatus.REMOVED),
                or_(false(), *(_needs(dim, h, outdated) for dim, h in current.items())),
            )
            .order_by(Document.published_at.desc().nulls_last(), Document.id.desc())
        )
        if since is not None:
            query = query.where(
                or_(Document.published_at >= since, Document.source == DocumentSource.LINK)
            )
        return list(self.session.scalars(query))

    def set_label(self, document_id: int, dimension: str, *, name: str, score: float) -> None:
        values = {"label": name, "score": score, "created_at": utcnow()}
        self.session.execute(
            insert(Rating)
            .values(
                document_id=document_id,
                dimension=dimension,
                scale="binary",
                rater=Rater.USER,
                **values,
            )
            .on_conflict_do_update(
                index_elements=["document_id", "dimension"],
                index_where=text("rater = 'user'"),
                set_=values,
            )
        )

    def delete_label(self, document_id: int, dimension: str) -> None:
        self.session.execute(
            delete(Rating).where(
                Rating.document_id == document_id, Rating.dimension == dimension, _IS_LABEL
            )
        )

    def labels(self, document_id: int) -> list[Rating]:
        query = select(Rating).where(Rating.document_id == document_id, _IS_LABEL)
        # set_label writes past the identity map, so refresh rows already loaded
        return list(self.session.scalars(query.execution_options(populate_existing=True)))

    def label_names(self) -> dict[str, str]:
        """Dimension -> name of every label; the newest row's, if a topic was renamed."""
        query = select(Rating.dimension, Rating.label).where(_IS_LABEL).order_by(Rating.id)
        return {dimension: name or "" for dimension, name in self.session.execute(query)}

    def applied_dimensions(self) -> set[str]:
        """Dimensions I gave score 1 on at least one article."""
        query = select(Rating.dimension).where(_IS_LABEL, Rating.score == 1)
        return set(self.session.scalars(query))


def _needs(dimension: str, prompt_hash: str, outdated: bool) -> ColumnElement[bool]:
    of_dimension = and_(
        Rating.document_id == Document.id,
        Rating.dimension == dimension,
        Rating.rater == Rater.LLM,
    )
    if not outdated:
        return ~exists().where(of_dimension)
    latest_hash = (
        select(Rating.prompt_hash)
        .where(of_dimension)
        .order_by(Rating.id.desc())
        .limit(1)
        .scalar_subquery()
    )
    return latest_hash.is_distinct_from(prompt_hash)


class PromptRepo:
    def __init__(self, session: Session) -> None:
        self.session = session

    def ensure(self, hash: str, name: str, template: str) -> None:
        self.session.execute(
            insert(Prompt)
            .values(hash=hash, name=name, template=template)
            .on_conflict_do_nothing(index_elements=["hash"])
        )

    def get(self, hash: str) -> Prompt | None:
        return self.session.get(Prompt, hash)
