from dataclasses import dataclass
from datetime import datetime

from sqlalchemy.orm import Session

from blog_aggregator.models import Rating
from blog_aggregator.repos.document import DocumentRepo
from blog_aggregator.repos.rating import RatingRepo
from blog_aggregator.services.document import DocumentNotFoundError
from blog_aggregator.services.topics import Topic, load_topics

_PREFIX = "relevance:"  # as Topic.dimension, so a label lines up if it becomes a topic


@dataclass(frozen=True)
class ArticleLabel:
    key: str
    name: str
    applies: bool
    labelled_at: datetime


@dataclass(frozen=True)
class LabelChoice:
    key: str
    name: str
    is_topic: bool


class LabelService:
    """My own topic ratings, kept beside the LLM's: they never change scores or priority."""

    def __init__(self, session: Session, topics: list[Topic] | None = None) -> None:
        self._session = session
        self._ratings = RatingRepo(session)
        self._documents = DocumentRepo(session)
        self._topics = load_topics() if topics is None else topics

    def set(self, document_id: int, label: str, applies: bool | None) -> None:
        """`label` is a topic's or label's key or name. True: it applies, False: wrong topic,
        None: clear my rating."""
        if self._documents.get(document_id) is None:
            raise DocumentNotFoundError(document_id)
        key, name = self._resolve(label)
        dimension = _PREFIX + key
        if applies is None:
            self._ratings.delete_label(document_id, dimension)
        else:
            self._ratings.set_label(document_id, dimension, name=name, score=float(applies))
        self._session.commit()

    def for_document(self, document_id: int) -> list[ArticleLabel]:
        """Topics first, in topic-file order, then my own labels by name."""
        order = [t.dimension for t in self._topics]
        names = self._names()

        def position(rating: Rating) -> tuple[int, str]:
            d = rating.dimension
            return (order.index(d) if d in order else len(order), names[d].casefold())

        return [
            ArticleLabel(
                r.dimension.removeprefix(_PREFIX), names[r.dimension], r.score == 1, r.created_at
            )
            for r in sorted(self._ratings.labels(document_id), key=position)
        ]

    def choices(self) -> list[LabelChoice]:
        """All current topics, in file order, then my own labels that apply to some article."""
        names = self._names()
        own = [
            LabelChoice(dimension.removeprefix(_PREFIX), names[dimension], is_topic=False)
            for dimension in self._ratings.applied_dimensions()
            - {t.dimension for t in self._topics}
        ]
        return [
            *(LabelChoice(t.key, t.name, is_topic=True) for t in self._topics),
            *sorted(own, key=lambda c: c.name.casefold()),
        ]

    def _names(self) -> dict[str, str]:
        return self._ratings.label_names() | {t.dimension: t.name for t in self._topics}

    def _resolve(self, label: str) -> tuple[str, str]:
        key = _key(label)
        names = self._names()
        # keys before names: a topic's name can equal the key of one of my labels
        if (name := names.get(_PREFIX + key)) is not None:
            return key, name
        for t in self._topics:
            if key == _key(t.name):
                return t.key, t.name
        for dimension, name in names.items():
            if key == _key(name):
                return dimension.removeprefix(_PREFIX), name
        return key, " ".join(label.split())


def _key(text: str) -> str:
    return "_".join(text.casefold().split())
