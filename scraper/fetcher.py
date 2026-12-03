"""Polite HTTP fetcher.

Everything an LLM agent needs to *read* the web lives here, and none of it
involves an LLM. Keeping this layer boring and well-behaved is the point:

* obeys robots.txt (per host, cached)
* waits between requests to the same host (base delay + random jitter)
* backs off exponentially on 429 / 503 and honours Retry-After
* caches responses on disk so re-runs don't re-hit the site
* identifies itself honestly with a User-Agent that includes a contact URL
* detects CAPTCHA / bot-wall pages and refuses to continue on them
"""

from __future__ import annotations

import hashlib
import json
import logging
import random
import time
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import requests

DEFAULT_UA = "PoliteLLMScraper/0.1 (+https://github.com/renewed-git/python-starter)"
log = logging.getLogger(__name__)

# Strings that show up on challenge / CAPTCHA pages. If we see one, we stop.
BLOCK_MARKERS = (
    "g-recaptcha",
    "h-captcha",
    "cf-challenge",
    "cf-turnstile",
    "captcha",
    "are you a robot",
    "unusual traffic",
    "verify you are human",
)


class BlockedError(Exception):
    """Raised when a page is a CAPTCHA / bot wall, or robots.txt disallows it."""


@dataclass
class Page:
    url: str
    status: int
    html: str
    from_cache: bool = False


@dataclass
class PoliteFetcher:
    user_agent: str = DEFAULT_UA
    min_delay: float = 3.0          # seconds between hits to the same host
    jitter: float = 2.0             # extra random 0..jitter seconds
    max_retries: int = 4
    timeout: float = 20.0
    max_pages_per_host: int = 50
    cache_dir: Path | None = Path(".cache")
    pause_on_block: bool = False    # True = wait for you to look at it manually
    _last_hit: dict[str, float] = field(default_factory=dict, repr=False)
    _page_count: dict[str, int] = field(default_factory=dict, repr=False)
    _robots: dict[str, RobotFileParser] = field(default_factory=dict, repr=False)
    _session: requests.Session = field(default_factory=requests.Session, repr=False)

    def __post_init__(self) -> None:
        self._session.headers["User-Agent"] = self.user_agent
        if self.cache_dir:
            self.cache_dir.mkdir(parents=True, exist_ok=True)

    # ---------- robots.txt ----------
    def allowed(self, url: str) -> bool:
        parts = urlparse(url)
        root = f"{parts.scheme}://{parts.netloc}"
        rp = self._robots.get(root)
        if rp is None:
            rp = RobotFileParser()
            try:
                resp = self._session.get(f"{root}/robots.txt", timeout=self.timeout)
                rp.parse(resp.text.splitlines() if resp.ok else [])
            except requests.RequestException:
                rp.parse([])  # unreachable robots.txt -> treat as allow-all
            self._robots[root] = rp
            # honour Crawl-delay if the site asks for more than our default
            crawl_delay = rp.crawl_delay(self.user_agent)
            if crawl_delay and float(crawl_delay) > self.min_delay:
                self.min_delay = float(crawl_delay)
        return rp.can_fetch(self.user_agent, url)

    # ---------- rate limiting ----------
    def _wait_turn(self, host: str) -> None:
        last = self._last_hit.get(host)
        if last is not None:
            gap = self.min_delay + random.uniform(0, self.jitter)
            sleep_for = last + gap - time.monotonic()
            if sleep_for > 0:
                log.info(f"Waiting {sleep_for:.1f}s before hitting {host}")
                time.sleep(sleep_for)
        self._last_hit[host] = time.monotonic()

    # ---------- cache ----------
    def _cache_path(self, url: str) -> Path | None:
        if not self.cache_dir:
            return None
        return self.cache_dir / (hashlib.sha256(url.encode()).hexdigest() + ".json")

    def _read_cache(self, url: str) -> Page | None:
        path = self._cache_path(url)
        if path and path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            return Page(url=url, status=data["status"], html=data["html"], from_cache=True)
        return None

    def _write_cache(self, page: Page) -> None:
        path = self._cache_path(page.url)
        if path:
            path.write_text(json.dumps({"status": page.status, "html": page.html}), encoding="utf-8")

    # ---------- block detection ----------
    @staticmethod
    def looks_blocked(status: int, html: str) -> bool:
        if status in (401, 403):
            return True
        lowered = html[:20000].lower()
        return any(marker in lowered for marker in BLOCK_MARKERS)

    def _handle_block(self, url: str) -> None:
        if self.pause_on_block:
            input(f"\n[blocked] {url}\nOpen it in your browser if you want, then press Enter to skip it... ")
        raise BlockedError(f"Blocked or CAPTCHA page, skipping: {url}")

    # ---------- main entry ----------
    def get(self, url: str) -> Page:
        cached = self._read_cache(url)
        if cached:
            log.info(f"cache hit {url}")
            return cached

        if not self.allowed(url):
            raise BlockedError(f"robots.txt disallows: {url}")

        host = urlparse(url).netloc
        count = self._page_count.get(host, 0)
        if count >= self.max_pages_per_host:
            raise BlockedError(f"Page limit reached for {host}")
        self._page_count[host] = count + 1
        backoff = 5.0
        for attempt in range(self.max_retries + 1):
            self._wait_turn(host)
            resp = self._session.get(url, timeout=self.timeout)
            log.info(f"{resp.status_code} {url}")

            if resp.status_code in (429, 503) and attempt < self.max_retries:
                retry_after = resp.headers.get("Retry-After", "")
                wait = float(retry_after) if retry_after.isdigit() else backoff
                time.sleep(wait)
                backoff *= 2
                continue

            if self.looks_blocked(resp.status_code, resp.text):
                self._handle_block(url)

            resp.raise_for_status()
            page = Page(url=url, status=resp.status_code, html=resp.text)
            self._write_cache(page)
            return page

        raise BlockedError(f"Gave up after {self.max_retries} retries: {url}")
