"""Tests for the parts that don't need an API key or the network."""

import pytest
from scraper.fetcher import BlockedError, PoliteFetcher
from scraper.html_utils import extract_links, html_to_text

SAMPLE = """
<html><head><script>var x=1;</script><style>p{}</style></head>
<body><nav>Menu</nav>
<h1>Hello</h1><p>World</p>
<a href="/a">A</a><a href="https://other.com/b">B</a><a href="/a#frag">A again</a>
</body></html>
"""


def test_html_to_text_strips_noise():
    text = html_to_text(SAMPLE)
    assert "Hello" in text and "World" in text
    assert "var x" not in text and "Menu" not in text


def test_extract_links_same_host_and_dedupe():
    links = extract_links(SAMPLE, "https://example.com/")
    assert [l["url"] for l in links] == ["https://example.com/a"]


def test_extract_links_all_hosts():
    links = extract_links(SAMPLE, "https://example.com/", same_host_only=False)
    assert len(links) == 2


def test_block_detection():
    assert PoliteFetcher.looks_blocked(200, '<div class="g-recaptcha"></div>')
    assert PoliteFetcher.looks_blocked(403, "Forbidden")
    assert not PoliteFetcher.looks_blocked(200, "<p>normal page</p>")


def test_robots_disallow(tmp_path):
    f = PoliteFetcher(cache_dir=tmp_path)
    from urllib.robotparser import RobotFileParser

    rp = RobotFileParser()
    rp.parse(["User-agent: *", "Disallow: /private"])
    f._robots["https://example.com"] = rp
    assert f.allowed("https://example.com/public")
    assert not f.allowed("https://example.com/private/page")

def test_page_limit(tmp_path):
    f = PoliteFetcher(cache_dir=tmp_path, max_pages_per_host=2)
    f.allowed = lambda url: True
    f._page_count["example.com"] = 2
    with pytest.raises(BlockedError):
        f.get("https://example.com/page")