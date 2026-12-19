import xml.etree.ElementTree as ET


class OpmlParseError(Exception):
    pass


def feed_urls(text: str) -> list[str]:
    """The `xmlUrl` of every `<outline>` at any depth, stripped and de-duplicated, in file order.

    Untrusted input: the stdlib parser (expat >= 2.4.1) refuses entity-expansion bombs and never loads
    external entities, so no defusedxml.
    """
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise OpmlParseError(f"Not valid XML: {exc}") from None
    if root.tag != "opml":
        raise OpmlParseError("Not an OPML file")
    urls = dict.fromkeys(
        url for o in root.iter("outline") if (url := (o.get("xmlUrl") or "").strip())
    )
    if not urls:
        raise OpmlParseError("No feeds in the OPML file")
    return list(urls)
