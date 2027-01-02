"""FastAPI dependency wiring: sessions -> repos -> services."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from blog_aggregator.clients.feed import FeedClient
from blog_aggregator.clients.notes import NotesFolder
from blog_aggregator.db import session_scope
from blog_aggregator.repos.health import HealthRepo
from blog_aggregator.services.document import DocumentService
from blog_aggregator.services.feed import FeedService
from blog_aggregator.services.health import HealthService
from blog_aggregator.services.ingestion import IngestionService
from blog_aggregator.services.label import LabelService
from blog_aggregator.services.note import NoteService


def get_session(request: Request) -> Iterator[Session]:
    yield from session_scope(request.app.state.session_factory)


SessionDep = Annotated[Session, Depends(get_session)]


def get_health_service(session: SessionDep) -> HealthService:
    return HealthService(HealthRepo(session))


HealthServiceDep = Annotated[HealthService, Depends(get_health_service)]


def get_feed_client(request: Request) -> FeedClient:
    return request.app.state.feed_client


FeedClientDep = Annotated[FeedClient, Depends(get_feed_client)]


def get_ingestion_service(session: SessionDep, client: FeedClientDep) -> IngestionService:
    return IngestionService(session, client)


IngestionServiceDep = Annotated[IngestionService, Depends(get_ingestion_service)]


def get_feed_service(session: SessionDep, client: FeedClientDep) -> FeedService:
    return FeedService(session, client)


FeedServiceDep = Annotated[FeedService, Depends(get_feed_service)]


def get_document_service(session: SessionDep) -> DocumentService:
    return DocumentService(session)


DocumentServiceDep = Annotated[DocumentService, Depends(get_document_service)]


def get_label_service(session: SessionDep) -> LabelService:
    return LabelService(session)


LabelServiceDep = Annotated[LabelService, Depends(get_label_service)]


def get_notes_folder(request: Request) -> NotesFolder | None:
    return request.app.state.notes_folder


NotesFolderDep = Annotated[NotesFolder | None, Depends(get_notes_folder)]


def get_note_service(session: SessionDep, notes: NotesFolderDep) -> NoteService:
    return NoteService(session, notes)


NoteServiceDep = Annotated[NoteService, Depends(get_note_service)]
