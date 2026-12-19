from sqlalchemy import func, select
from sqlalchemy.orm import Session

from blog_aggregator.models import Document, Feed, FeedStatus
from blog_aggregator.services.seed import MURAT_FEED_URL, SeedService


def test_seeding_twice_leaves_one_murat_feed(session: Session) -> None:
    SeedService(session).seed()
    SeedService(session).seed()

    feeds = list(session.scalars(select(Feed)))
    assert [f.feed_url for f in feeds] == [MURAT_FEED_URL]


def test_seed_fixtures_ingests_every_fixture_feed_without_network(session: Session) -> None:
    SeedService(session).seed_fixtures()
    SeedService(session).seed_fixtures()

    feeds = list(session.scalars(select(Feed).order_by(Feed.feed_url)))
    assert [f.feed_url for f in feeds] == [
        "fixture://hamel_description_rss.xml",
        "fixture://hamel_style_rss.xml",
        "fixture://murat_atom.xml",
    ]
    assert all(f.last_fetch_status == "ok" for f in feeds)
    # paused: startup refresh would otherwise try fixture:// URLs in whatever DB this ran against
    assert {f.status for f in feeds} == {FeedStatus.PAUSED}
    rows = session.execute(select(Document.feed_id, func.count()).group_by(Document.feed_id))
    assert {feed_id: n for feed_id, n in rows} == {feeds[0].id: 5, feeds[1].id: 3, feeds[2].id: 3}
