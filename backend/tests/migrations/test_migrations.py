from pathlib import Path

from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import text

from alembic import command
from blog_aggregator.db import create_db_engine
from blog_aggregator.models import Base

BACKEND_DIR = Path(__file__).resolve().parents[2]


def _upgrade_to_head(db_url: str) -> None:
    cfg = Config(BACKEND_DIR / "alembic.ini")
    cfg.cmd_opts = type("Opts", (), {"x": [f"db_url={db_url}"]})()  # type: ignore[assignment]
    command.upgrade(cfg, "head")


def test_models_match_migrations(tmp_path: Path) -> None:
    """Upgrades an empty DB to head, then fails if a model changed without a migration.

    Fix: `uv run alembic revision --autogenerate -m "..."`, then read it.
    """
    db_url = f"sqlite:///{tmp_path / 'm.db'}"
    _upgrade_to_head(db_url)
    engine = create_db_engine(db_url)
    with engine.connect() as conn:
        diffs = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    engine.dispose()
    assert diffs == []


def test_t017_migration_clears_cached_headers_so_feeds_refetch(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'm.db'}"
    cfg = Config(BACKEND_DIR / "alembic.ini")
    cfg.cmd_opts = type("Opts", (), {"x": [f"db_url={db_url}"]})()  # type: ignore[assignment]
    command.upgrade(cfg, "9ff9e03b132e")
    engine = create_db_engine(db_url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO feed (feed_url, adapter, status, etag, last_modified, backfill_state,"
                " extra, created_at, updated_at) VALUES ('https://a.example.com/feed', 'generic',"
                " 'active', '\"v1\"', 'Thu, 17 Dec 2026', '{}', '{}', '2026-12-17', '2026-12-17')"
            )
        )
    command.upgrade(cfg, "head")
    with engine.connect() as conn:
        assert conn.execute(text("SELECT etag, last_modified FROM feed")).one() == (None, None)
    engine.dispose()


def test_year_1_dates_become_null_and_real_dates_stay(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'm.db'}"
    cfg = Config(BACKEND_DIR / "alembic.ini")
    cfg.cmd_opts = type("Opts", (), {"x": [f"db_url={db_url}"]})()  # type: ignore[assignment]
    command.upgrade(cfg, "53a0348f1ae1")
    engine = create_db_engine(db_url)
    year_1 = "0001-01-01 00:00:00.000000"
    year_100 = "0100-01-01 01:00:00.000000"  # feedparser's reading of year 1 at +0100
    real = "2024-01-02 10:00:00.000000"
    with engine.begin() as conn:
        for key, published, updated in [
            ("faq", year_1, year_1),
            ("faq2", year_100, None),
            ("post", real, real),
        ]:
            conn.execute(
                text(
                    "INSERT INTO document (source, dedupe_key, url, published_at,"
                    " source_updated_at, content_status, extra, created_at, updated_at)"
                    " VALUES ('feed', :key,"
                    " 'https://x.example.com/', :published, :updated, 'full', '{}', :real, :real)"
                ),
                {"key": key, "published": published, "updated": updated, "real": real},
            )
    command.upgrade(cfg, "head")
    with engine.connect() as conn:
        rows = conn.execute(
            text("SELECT dedupe_key, published_at, source_updated_at FROM document ORDER BY id")
        ).all()
    engine.dispose()
    assert rows == [("faq", None, None), ("faq2", None, None), ("post", real, real)]


def test_existing_documents_become_new_with_no_state_timestamps(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'm.db'}"
    cfg = Config(BACKEND_DIR / "alembic.ini")
    cfg.cmd_opts = type("Opts", (), {"x": [f"db_url={db_url}"]})()  # type: ignore[assignment]
    command.upgrade(cfg, "28e9910720ff")
    engine = create_db_engine(db_url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO document (source, dedupe_key, url, content_status, extra, created_at,"
                " updated_at) VALUES ('feed', 'k', 'https://x.example.com/', 'full', '{}',"
                " '2026-12-21', '2026-12-21')"
            )
        )
    command.upgrade(cfg, "head")
    with engine.connect() as conn:
        row = conn.execute(
            text("SELECT triage, triaged_at, done_at, opened_at FROM document")
        ).one()
    engine.dispose()
    assert tuple(row) == ("new", None, None, None)


def test_stored_articles_are_recleaned_from_raw_html_to_get_footnote_ids(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'm.db'}"
    cfg = Config(BACKEND_DIR / "alembic.ini")
    cfg.cmd_opts = type("Opts", (), {"x": [f"db_url={db_url}"]})()  # type: ignore[assignment]
    command.upgrade(cfg, "590e9ed3076d")
    engine = create_db_engine(db_url)
    with engine.begin() as conn:
        for key, raw, html in [
            ("fn", '<li id="fn1">Note</li>', "<li>Note</li>"),
            ("no-raw", None, "<p>kept</p>"),
        ]:
            conn.execute(
                text(
                    "INSERT INTO document (source, dedupe_key, url, content_status,"
                    " content_raw_html, content_html, extra, created_at, updated_at)"
                    " VALUES ('feed', :key, 'https://x.example.com/', 'full', :raw, :html, '{}',"
                    " '2026-12-28', '2026-12-28')"
                ),
                {"key": key, "raw": raw, "html": html},
            )
    command.upgrade(cfg, "head")
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT content_html FROM document ORDER BY id")).scalars().all()
    engine.dispose()
    assert rows == ['<li id="fn1">Note</li>', "<p>kept</p>"]


def test_documents_with_noscript_markup_get_their_content_rederived(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'm.db'}"
    cfg = Config(BACKEND_DIR / "alembic.ini")
    cfg.cmd_opts = type("Opts", (), {"x": [f"db_url={db_url}"]})()  # type: ignore[assignment]
    command.upgrade(cfg, "ade97528fe2a")
    engine = create_db_engine(db_url)
    gtm = '<noscript><iframe src="https://www.googletagmanager.com/ns.html"></iframe></noscript>'
    code = "<pre>&lt;iframe&gt;</pre>"
    with engine.begin() as conn:
        for key, raw, excerpt in [
            ("gtm", gtm + "<p>Background on evals.</p>", '<iframe src="x"></iframe> Background'),
            ("code", code, "kept excerpt"),
            ("summary", gtm + "<p>Body text.</p>", "Summary from the feed."),
        ]:
            conn.execute(
                text(
                    "INSERT INTO document (source, dedupe_key, url, content_status, excerpt,"
                    " content_raw_html, content_html, content_text, word_count, extra,"
                    " created_at, updated_at)"
                    " VALUES ('feed', :key, 'https://x.example.com/', 'full', :excerpt, :raw,"
                    " 'old html', 'old text', 99, '{}', '2026-12-29', '2026-12-29')"
                ),
                {"key": key, "raw": raw, "excerpt": excerpt},
            )
    command.upgrade(cfg, "head")
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT excerpt, content_html, content_text, word_count, content_status"
                " FROM document ORDER BY id"
            )
        ).all()
    engine.dispose()
    assert [tuple(r) for r in rows] == [
        (
            "Background on evals.",
            "<p>Background on evals.</p>",
            "Background on evals.",
            3,
            "full",
        ),
        ("kept excerpt", "old html", "old text", 99, "full"),
        ("Summary from the feed.", "<p>Body text.</p>", "Body text.", 2, "full"),
    ]


def test_feeds_marked_no_sitemap_are_reset_to_try_the_archive(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'm.db'}"
    cfg = Config(BACKEND_DIR / "alembic.ini")
    cfg.cmd_opts = type("Opts", (), {"x": [f"db_url={db_url}"]})()  # type: ignore[assignment]
    command.upgrade(cfg, "f87666f492bc")
    engine = create_db_engine(db_url)
    states = ['{"done": true, "no_sitemap": true}', '{"pending": [], "done": true}']
    with engine.begin() as conn:
        for i, state in enumerate(states):
            conn.execute(
                text(
                    "INSERT INTO feed (feed_url, adapter, status, backfill_state, extra,"
                    " created_at, updated_at) VALUES (:url, 'generic', 'active', :state, '{}',"
                    " '2026-12-29', '2026-12-29')"
                ),
                {"url": f"https://f{i}.example.com/feed", "state": state},
            )
    command.upgrade(cfg, "head")
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT backfill_state FROM feed ORDER BY id")).scalars().all()
    engine.dispose()
    assert rows == ["{}", '{"pending": [], "done": true}']


def test_skipped_links_to_stored_documents_are_repointed(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'm.db'}"
    cfg = Config(BACKEND_DIR / "alembic.ini")
    cfg.cmd_opts = type("Opts", (), {"x": [f"db_url={db_url}"]})()  # type: ignore[assignment]
    command.upgrade(cfg, "f87666f492bc")
    engine = create_db_engine(db_url)
    with engine.begin() as conn:
        for url in ("https://a.com/p/1/", "https://a.com/p/2"):
            conn.execute(
                text(
                    "INSERT INTO document (url, source, dedupe_key, content_status, extra,"
                    " created_at, updated_at) VALUES (:url, 'link', :url, 'extracted', '{}',"
                    " '2026-12-29', '2026-12-29')"
                ),
                {"url": url},
            )
        for source, url in (
            (2, "https://a.com/p/1"),
            (2, "https://a.com/p/2"),
            (1, "https://a.com/x"),
        ):
            conn.execute(
                text(
                    "INSERT INTO document_link (from_document_id, url, status, created_at,"
                    " updated_at) VALUES (:source, :url, 'skipped', '2026-12-29', '2026-12-29')"
                ),
                {"source": source, "url": url},
            )
    command.upgrade(cfg, "head")
    with engine.connect() as conn:
        rows = conn.execute(
            text("SELECT url, status, target_document_id FROM document_link ORDER BY id")
        ).all()
    engine.dispose()
    assert [tuple(r) for r in rows] == [
        ("https://a.com/p/1", "article", 1),
        ("https://a.com/p/2", "skipped", None),
        ("https://a.com/x", "skipped", None),
    ]


def test_adding_labels_keeps_existing_ratings(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'm.db'}"
    cfg = Config(BACKEND_DIR / "alembic.ini")
    cfg.cmd_opts = type("Opts", (), {"x": [f"db_url={db_url}"]})()  # type: ignore[assignment]
    command.upgrade(cfg, "87c9cdc80bc7")
    engine = create_db_engine(db_url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO document (url, source, dedupe_key, content_status, extra,"
                " created_at, updated_at) VALUES ('u', 'link', 'u', 'extracted', '{}',"
                " '2026-12-29', '2026-12-29')"
            )
        )
        for score in (0.2, 0.9):
            conn.execute(
                text(
                    "INSERT INTO rating (document_id, dimension, score, scale, rater, created_at)"
                    " VALUES (1, 'relevance:a', :score, 'prob', 'llm', '2026-12-29')"
                ),
                {"score": score},
            )
    command.upgrade(cfg, "head")
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT score, label FROM rating ORDER BY id")).all()
    engine.dispose()
    assert [tuple(r) for r in rows] == [(0.2, None), (0.9, None)]
