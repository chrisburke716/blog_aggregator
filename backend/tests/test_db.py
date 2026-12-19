from pathlib import Path

from blog_aggregator.db import create_db_engine


def test_a_file_database_has_no_connection_limit(tmp_path: Path) -> None:
    # Pool workers keep their connection through slow fetches; a poll and a Refresh all overlap.
    engine = create_db_engine(f"sqlite:///{tmp_path / 'app.db'}")
    connections = [engine.connect() for _ in range(25)]
    for connection in connections:
        connection.close()
    engine.dispose()
