"""
core/crawler.py
---------------
Crawls an entire website by following internal links breadth-first.

Rules:
  - Only follows links on the same domain (no external sites)
  - Respects an optional max_pages cap
  - Skips binary files, feeds, sitemaps, mailto/tel links
  - Returns an ordered list of (url, html, final_url) tuples
"""

import re
import time
from collections import deque
from urllib.parse import urljoin, urlparse, urldefrag

from bs4 import BeautifulSoup
from utils.logger import setup_logger

log = setup_logger("crawler")

# URL patterns to skip — not useful pages to clone
_SKIP_EXT = re.compile(
    r'\.(pdf|zip|gz|tar|rar|7z|exe|dmg|pkg|mp4|mp3|avi|mov|wmv|'
    r'jpg|jpeg|png|gif|webp|svg|ico|avif|bmp|woff|woff2|ttf|otf|eot|'
    r'css|js|xml|json|rss|atom)(\?.*)?$',
    re.I
)
_SKIP_SCHEME = re.compile(r'^(mailto|tel|javascript|#)', re.I)


class Crawler:
    """
    Breadth-first internal link crawler.

    Parameters
    ----------
    start_url     : the URL to begin crawling from
    max_pages     : stop after this many pages (0 = unlimited)
    delay         : seconds to wait between requests (be polite)
    use_playwright: use headless browser for JS-heavy sites
    timeout       : per-request timeout in seconds
    """

    def __init__(
        self,
        start_url: str,
        max_pages: int = 0,
        delay: float = 0.5,
        use_playwright: bool = False,
        timeout: int = 15,
    ):
        self.start_url      = start_url
        self.max_pages      = max_pages
        self.delay          = delay
        self.use_playwright = use_playwright
        self.timeout        = timeout

        parsed           = urlparse(start_url)
        self._site_key   = self._host_key(parsed)
        self.domain      = parsed.netloc
        self.scheme      = parsed.scheme
        self.base_origin = f"{parsed.scheme}://{parsed.netloc}"
        self.url_aliases: dict[str, str] = {}

        # Choose fetcher
        if use_playwright:
            from core.fetcher import DynamicFetcher
            self._fetcher = DynamicFetcher(timeout=timeout)
        else:
            from core.fetcher import StaticFetcher
            self._fetcher = StaticFetcher(timeout=timeout)

    # ── public ──────────────────────────────────────────────────────────────

    def crawl(self):
        """
        Generator — yields (page_url, html, final_url) for every crawled page.
        Caller decides what to do with each page.
        """
        queue   = deque([self.start_url])
        visited = set()
        scheduled = {self._crawl_key(self.start_url): self.start_url}
        count   = 0
        attempts = 0

        while queue:
            url = queue.popleft()

            # Normalise (strip fragment)
            url, _ = urldefrag(url)
            key = self._crawl_key(url)
            if key in visited:
                continue
            visited.add(key)
            self.url_aliases.setdefault(url, url)

            # Respect max_pages cap
            if self.max_pages and count >= self.max_pages:
                log.info(f"  Reached max_pages={self.max_pages}, stopping crawl.")
                break

            # Fetch the page
            attempts += 1
            log.info(f"[{attempts}] Crawling: {url}")
            html, final_url = self._fetcher.fetch(url)

            if not html:
                log.warning(f"  Skipped (fetch failed): {url}")
                continue

            final_url, _ = urldefrag(final_url)
            final_key = self._crawl_key(final_url)
            representative = scheduled.get(final_key)
            if final_key != key and representative is not None and representative != url:
                self.url_aliases[url] = representative
                self.url_aliases[final_url] = representative
                continue
            visited.add(final_key)
            scheduled.setdefault(final_key, url)
            self.url_aliases[final_url] = url
            count += 1
            yield url, html, final_url

            # Parse outgoing links and enqueue internal ones
            new_links = self._extract_links(html, final_url)
            added = 0
            for link in new_links:
                norm, _ = urldefrag(link)
                link_key = self._crawl_key(norm)
                representative = scheduled.get(link_key)
                if representative is not None:
                    self.url_aliases[norm] = representative
                    continue
                scheduled[link_key] = norm
                self.url_aliases[norm] = norm
                queue.append(norm)
                added += 1
            if added:
                log.info(f"  Found {added} new internal links (queue={len(queue)})")

            # Polite delay between requests
            if self.delay > 0:
                time.sleep(self.delay)

        log.info(f"Crawl complete — {count} pages visited.")

    # ── internals ───────────────────────────────────────────────────────────

    def _extract_links(self, html: str, base_url: str) -> list[str]:
        """Extract all internal links from a page's HTML."""
        soup  = BeautifulSoup(html, "html.parser")
        links = []

        for tag in soup.find_all("a", href=True):
            raw = tag["href"].strip()

            # Skip non-navigable schemes
            if _SKIP_SCHEME.match(raw):
                continue

            # Resolve to absolute URL
            abs_url = urljoin(base_url, raw)
            parsed  = urlparse(abs_url)

            # Only follow same-domain http(s) links
            if parsed.scheme not in ("http", "https"):
                continue
            if self._host_key(parsed) != self._site_key:
                continue

            # Skip binary/asset extensions
            if _SKIP_EXT.search(parsed.path):
                continue

            links.append(abs_url)

        return links

    @staticmethod
    def _host_key(parsed) -> tuple[str, int | None] | None:
        """Treat www aliases and default HTTP(S) ports as the same site."""
        hostname = (parsed.hostname or "").lower().rstrip(".")
        if hostname.startswith("www."):
            hostname = hostname[4:]
        if not hostname:
            return None
        try:
            port = parsed.port
        except ValueError:
            return None
        if port in (80, 443):
            port = None
        return hostname, port

    @classmethod
    def _crawl_key(cls, url: str) -> tuple[str, int | None, str, str]:
        """Deduplicate host aliases without collapsing distinct query pages."""
        parsed = urlparse(url)
        host_key = cls._host_key(parsed) or ("", None)
        return (*host_key, parsed.path or "/", parsed.query)
