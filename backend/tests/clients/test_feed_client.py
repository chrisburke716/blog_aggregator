import httpx2 as httpx
import pytest

from blog_aggregator.clients.feed import FeedClient, FeedFetchError

URL = "https://blog.example.com/feed.xml"


def _client(handler: httpx.MockTransport) -> FeedClient:
    return FeedClient(httpx.Client(transport=handler))


def test_sends_conditional_headers_when_given() -> None:
    seen: dict[str, str | None] = {}

    def handle(request: httpx.Request) -> httpx.Response:
        seen["etag"] = request.headers.get("If-None-Match")
        seen["modified"] = request.headers.get("If-Modified-Since")
        return httpx.Response(304)

    _client(httpx.MockTransport(handle)).fetch(URL, etag='"abc"', last_modified="Mon, 01 Dec 2026")
    assert seen == {"etag": '"abc"', "modified": "Mon, 01 Dec 2026"}


def test_omits_conditional_headers_on_first_fetch() -> None:
    seen: dict[str, bool] = {}

    def handle(request: httpx.Request) -> httpx.Response:
        seen["any"] = "If-None-Match" in request.headers or "If-Modified-Since" in request.headers
        return httpx.Response(200, content=b"<feed/>")

    _client(httpx.MockTransport(handle)).fetch(URL)
    assert seen == {"any": False}


def test_304_is_not_modified_with_no_content() -> None:
    result = _client(httpx.MockTransport(lambda _: httpx.Response(304))).fetch(URL, etag='"abc"')
    assert result.not_modified
    assert result.content is None


def test_200_returns_body_and_caching_headers() -> None:
    def handle(_: httpx.Request) -> httpx.Response:
        headers = {"ETag": '"new"', "Last-Modified": "Tue, 02 Dec 2026"}
        return httpx.Response(200, content=b"<feed/>", headers=headers)

    result = _client(httpx.MockTransport(handle)).fetch(URL)
    assert not result.not_modified
    assert result.content == b"<feed/>"
    assert (result.etag, result.last_modified) == ('"new"', "Tue, 02 Dec 2026")


def test_server_error_raises_fetch_error() -> None:
    with pytest.raises(FeedFetchError, match="500"):
        _client(httpx.MockTransport(lambda _: httpx.Response(500))).fetch(URL)


def test_connection_error_raises_fetch_error() -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    with pytest.raises(FeedFetchError, match="refused"):
        _client(httpx.MockTransport(handle)).fetch(URL)


@pytest.mark.parametrize(
    "url", ["http://exa\x00mple.com/feed", f"http://{'a' * 70}.com/feed"], ids=["nul", "long-label"]
)
def test_malformed_url_raises_fetch_error(url: str) -> None:
    with pytest.raises(FeedFetchError):
        FeedClient(httpx.Client()).fetch(url)


def test_result_carries_the_final_url_after_redirects() -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.host == "old.example.com":
            return httpx.Response(301, headers={"Location": "https://new.example.com/blog/"})
        return httpx.Response(200, content=b"<html/>")

    http = httpx.Client(transport=httpx.MockTransport(handle), follow_redirects=True)
    assert FeedClient(http).fetch("https://old.example.com/").url == "https://new.example.com/blog/"
