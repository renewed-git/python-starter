"""Turn raw HTML into something an LLM can read cheaply."""

from __future__ import annotations

from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

NOISE_TAGS = ("script", "style", "noscript", "svg", "iframe", "header", "footer", "nav", "form")


def html_to_text(html: str, max_chars: int = 12000) -> str:
    """Strip markup and boilerplate. Truncate so we don't blow the token budget."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(NOISE_TAGS):
        tag.decompose()
    text = soup.get_text(separator="\n")
    lines = [line.strip() for line in text.splitlines()]
    cleaned = "\n".join(line for line in lines if line)
    return cleaned[:max_chars]


def extract_links(html: str, base_url: str, same_host_only: bool = True, limit: int = 60) -> list[dict]:
    """Return [{'text': ..., 'url': ...}] for links on the page."""
    soup = BeautifulSoup(html, "html.parser")
    base_host = urlparse(base_url).netloc
    seen: set[str] = set()
    links: list[dict] = []
    for a in soup.find_all("a", href=True):
        url = urljoin(base_url, a["href"]).split("#")[0]
        if not url.startswith(("http://", "https://")) or url in seen:
            continue
        if same_host_only and urlparse(url).netloc != base_host:
            continue
        seen.add(url)
        links.append({"text": a.get_text(strip=True)[:80], "url": url})
        if len(links) >= limit:
            break
    return links
