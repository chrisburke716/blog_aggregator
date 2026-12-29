from blog_aggregator.ingestion.content import from_html, process
from blog_aggregator.ingestion.types import EntryData
from blog_aggregator.models import ContentStatus

HTML = (
    "<h1>Evals</h1><p>Write <b>evals</b> first.</p><script>alert(1)</script>"
    '<p onclick="x()">Then iterate.</p>'
)


def _entry(**overrides: object) -> EntryData:
    fields: dict[str, object] = {"guid": "g", "url": "https://x.example.com/p", **overrides}
    return EntryData(**fields)  # type: ignore[arg-type]


def test_full_content_is_sanitized_kept_raw_and_marked_full() -> None:
    result = process(_entry(content_html=HTML))
    assert result.status is ContentStatus.FULL
    assert result.raw_html == HTML
    assert result.html is not None
    assert "<script" not in result.html and "onclick" not in result.html
    assert "<b>evals</b>" in result.html


def test_plain_text_and_word_count_from_content() -> None:
    result = process(_entry(content_html=HTML))
    assert result.text == "Evals\nWrite evals first.\nThen iterate."
    assert result.word_count == 6


def test_summary_only_entry_is_a_stub_with_summary_as_excerpt() -> None:
    result = process(_entry(summary_html="Slides from a <i>talk</i>."))
    assert result.status is ContentStatus.STUB
    assert result.excerpt == "Slides from a talk."
    assert result.html is None and result.text is None


def test_excerpt_is_short_plain_text_for_full_posts() -> None:
    result = process(_entry(content_html=HTML, summary_html="<p>" + "word " * 200 + "</p>"))
    assert result.excerpt is not None
    assert len(result.excerpt) <= 300
    assert "<" not in result.excerpt


def test_long_description_without_content_is_full() -> None:
    summary = "<p>" + "word " * 150 + "</p><pre>code</pre>"
    result = process(_entry(summary_html=summary))
    assert result.status is ContentStatus.FULL
    assert result.raw_html == summary
    assert result.html == "<p>" + "word " * 150 + "</p><pre>code</pre>"
    assert result.word_count == 151
    assert result.excerpt is not None and len(result.excerpt) <= 300


def test_description_just_under_the_threshold_is_a_stub() -> None:
    result = process(_entry(summary_html="word " * 149))
    assert result.status is ContentStatus.STUB


def test_content_encoded_wins_over_a_long_description() -> None:
    result = process(_entry(content_html=HTML, summary_html="<p>" + "word " * 200 + "</p>"))
    assert result.raw_html == HTML
    assert result.word_count == 6


def test_footnote_targets_keep_their_ids_so_in_page_links_jump() -> None:
    raw = (
        '<p>Claim<sup><a href="#fn:1" id="fnref:1">1</a></sup>.</p>'
        '<ol><li id="fn:1">Source. <a href="#fnref:1">↩</a></li></ol>'
        '<div id="footnote-1" onclick="x()">Substack note</div><a name="more"></a>'
        '<abbr title="HyperText" lang="en">HTML</abbr>'
    )
    html = from_html(raw, ContentStatus.FULL).html
    assert html is not None
    for kept in (
        'id="fn:1"',
        'id="fnref:1"',
        'href="#fn:1"',
        'id="footnote-1"',
        'name="more"',
        'title="HyperText"',
        'lang="en"',
    ):
        assert kept in html
    assert "onclick" not in html


# Google Tag Manager's no-JS snippet, as it appears in hamel.dev's <description> HTML.
GTM_NOSCRIPT = (
    '<noscript><iframe height="0" src="https://www.googletagmanager.com/ns.html?id=GTM-X"'
    ' style="display:none;visibility:hidden" width="0"></iframe></noscript>'
)


def test_noscript_tracker_snippet_never_shows_as_text_in_full_posts() -> None:
    result = process(_entry(summary_html=GTM_NOSCRIPT + "<p>Background " + "word " * 150 + "</p>"))
    assert result.status is ContentStatus.FULL
    for field in (result.excerpt, result.text, result.html):
        assert field is not None
        assert "iframe" not in field and "googletagmanager" not in field
    assert result.excerpt is not None and result.excerpt.startswith("Background word")


def test_noscript_tracker_snippet_never_shows_in_stub_excerpts() -> None:
    result = process(_entry(summary_html=GTM_NOSCRIPT + "<p>Slides from a talk.</p>"))
    assert result.excerpt == "Slides from a talk."


def test_escaped_markup_in_code_still_shows_as_text() -> None:
    result = from_html("<pre>&lt;iframe src=&quot;x&quot;&gt;</pre>", ContentStatus.FULL)
    assert result.text == '<iframe src="x">'
