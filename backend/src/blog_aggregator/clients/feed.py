from dataclasses import dataclass

import httpx2 as httpx


class FeedFetchError(Exception):
    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status  # HTTP status, None for a network error


@dataclass(frozen=True)
class FetchResult:
    content: bytes | None
    etag: str | None = None
    last_modified: str | None = None
    url: str | None = None  # after redirects

    @property
    def not_modified(self) -> bool:
        return self.content is None


def default_http_client() -> httpx.Client:
    return httpx.Client(
        timeout=30, follow_redirects=True, headers={"User-Agent": "blog-aggregator/0.1"}
    )


class FeedClient:
    def __init__(self, http: httpx.Client) -> None:
        self._http = http

    def close(self) -> None:
        self._http.close()

    def fetch(
        self, url: str, etag: str | None = None, last_modified: str | None = None
    ) -> FetchResult:
        headers = {}
        if etag:
            headers["If-None-Match"] = etag
        if last_modified:
            headers["If-Modified-Since"] = last_modified
        try:
            response = self._http.get(url, headers=headers)
        # InvalidURL and UnicodeError (an over-long host label) aren't HTTPError subclasses.
        except (httpx.HTTPError, httpx.InvalidURL, UnicodeError) as exc:
            raise FeedFetchError(f"{type(exc).__name__}: {exc}") from exc
        if response.status_code == 304:
            return FetchResult(content=None, etag=etag, last_modified=last_modified)
        if not response.is_success:
            raise FeedFetchError(f"HTTP {response.status_code}", response.status_code)
        return FetchResult(
            content=response.content,
            etag=response.headers.get("ETag"),
            last_modified=response.headers.get("Last-Modified"),
            url=str(response.url),
        )
