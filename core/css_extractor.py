"""
core/css_extractor.py
---------------------
Fetches external stylesheets, resolves @import chains, and caches them in memory.
Returns:
    stylesheet_map : { original_href -> "styles.css" }
    combined_css   : all CSS text joined (used for --inline mode)
"""

import re
from pathlib import Path
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from core.session import make_session
from utils.logger import setup_logger

log = setup_logger("css")

_MAX_DEPTH = 3


class CSSExtractor:
    """
    Shared across pages of the same site — already-fetched sheets are
    served from the in-memory cache without re-downloading.
    """

    def __init__(self, css_dir: Path, timeout: int = 15):
        self.css_dir  = css_dir
        self.timeout  = timeout
        self._session = make_session()
        self._fetched: dict[str, tuple[str | None, str]] = {}  # url → (text, combined stylesheet)

    # ── public ──────────────────────────────────────────────────────────────

    def extract_from_html(self, html: str, page_url: str) -> tuple[dict[str, str], str]:
        """
        Process one page's HTML.
        Returns (stylesheet_map, combined_css_text).
        """
        soup    = BeautifulSoup(html, "html.parser")
        css_map = {}
        chunks  = []

        # External <link rel="stylesheet">
        for tag in soup.find_all("link", rel=lambda r: r and "stylesheet" in r):
            href = (tag.get("href") or "").strip()
            if not href or href.startswith("data:"):
                continue
            abs_url = urljoin(page_url, href)
            text, local = self._fetch(abs_url, depth=0)
            if text is not None:
                chunks.append(f"/* === {abs_url} === */\n{text}")
                css_map[href]    = local
                css_map[abs_url] = local

        # Inline <style> blocks
        for tag in soup.find_all("style"):
            t = tag.get_text()
            if t.strip():
                chunks.append(t)

        return css_map, "\n\n".join(chunks)

    # ── internals ───────────────────────────────────────────────────────────

    def _fetch(self, url: str, depth: int) -> tuple[str | None, str]:
        if depth > _MAX_DEPTH:
            return None, ""
        if url in self._fetched:
            return self._fetched[url]

        log.debug(f"  CSS ← {url}")
        try:
            resp = self._session.get(url, timeout=self.timeout)
            resp.raise_for_status()
            resp.encoding = "utf-8"
            text = resp.text
        except Exception as e:
            log.warning(f"  CSS fetch failed {url}: {e}")
            self._fetched[url] = (None, "")
            return None, ""

        text  = self._resolve_imports(text, url, depth + 1)
        text  = self._resolve_urls(text, url)
        local = "styles.css"
        self._fetched[url] = (text, local)
        return text, local

    def _resolve_urls(self, css: str, base: str) -> str:
        """Make relative asset URLs absolute before stylesheets are combined."""
        def _rep(match):
            raw = match.group(1).strip().strip("'\"")
            if not raw or raw.startswith(("data:", "#")):
                return match.group(0)
            return f"url('{urljoin(base, raw)}')"

        return re.sub(r"url\(\s*([^)]+)\s*\)", _rep, css)

    def _resolve_imports(self, css: str, base: str, depth: int) -> str:
        def _rep(m):
            raw = (m.group(1) or m.group(2) or "").strip().strip("'\"")
            if not raw or raw.startswith("data:"):
                return ""
            text, _ = self._fetch(urljoin(base, raw), depth)
            return f"/* @import {raw} */\n{text}" if text else ""
        return re.sub(
            r'@import\s+(?:url\(\s*([^)]+)\s*\)|["\']([^"\']+)["\'])\s*;?',
            _rep, css
        )
