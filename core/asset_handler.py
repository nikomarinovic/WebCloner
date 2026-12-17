"""
core/asset_handler.py
---------------------
Downloads publicly visible images into images/ and embeds fonts referenced
in CSS, returning a mapping { original_url -> local_path_or_data_uri }.

Image files are shared across pages to keep the output compact.
"""

import base64
import hashlib
import mimetypes
import re
from pathlib import Path
from urllib.parse import urljoin, urlparse, unquote

from core.session import make_session
from utils.logger import setup_logger

log = setup_logger("assets")

# Images are stored under images/; fonts are embedded in the stylesheet.
_IMAGE_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".ico", ".avif", ".bmp",
}
_FONT_EXTENSIONS = {
    ".woff", ".woff2", ".ttf", ".otf", ".eot",
}

_MAX_BYTES = 10 * 1024 * 1024   # 10 MB per asset cap


def _rel_tokens(value):
    if value is None:
        return []
    if isinstance(value, str):
        return value.lower().split()
    return [str(part).lower() for part in value if part]


def _rel_has_any(value, *candidates):
    tokens = _rel_tokens(value)
    return any(
        any(candidate == token or candidate in token for token in tokens)
        for candidate in candidates
    )


class AssetHandler:
    """
    Fetches and tracks image and font assets for a site clone.
    A single instance should be reused across all pages of the same site
    so each asset is only fetched once.

    Parameters
    ----------
    assets_dir  : Path to output/<site>/
    timeout     : per-request timeout (seconds)
    base_url    : site origin, used to resolve relative URLs
    """

    def __init__(self, assets_dir: Path, timeout: int = 15, base_url: str = ""):
        self.assets_dir = assets_dir
        self.timeout    = timeout
        self.base_url   = base_url
        self._session   = make_session()
        # Global maps shared across all pages
        self.asset_map:  dict[str, str] = {}   # original_url → local path or data URI
        self._downloaded: set[str]      = set()

    # ── public ──────────────────────────────────────────────────────────────

    def process_html(self, html: str, page_url: str) -> list[str]:
        """
        Scan HTML for asset URLs and queue them for download.
        Returns the list of discovered absolute asset URLs.
        """
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(html, "html.parser")
        urls = set()

        # Images, including responsive and common lazy-loading attributes.
        for tag in soup.find_all(("img", "source")):
            for attr in ("src", "data-src", "data-lazy-src", "data-original"):
                if tag.get(attr):
                    urls.add(urljoin(page_url, tag[attr]))
            for attr in ("srcset", "data-srcset", "data-lazy-srcset"):
                for part in (tag.get(attr) or "").split(","):
                    candidate = part.strip().split()
                    if candidate:
                        urls.add(urljoin(page_url, candidate[0]))

        # Icons are retained; stylesheets and their assets are processed separately.
        for tag in soup.find_all("link"):
            href = tag.get("href", "")
            if href and _rel_has_any(tag.get("rel"), "icon", "apple-touch", "mask-icon"):
                urls.add(urljoin(page_url, href))

        # Inline style url()
        for tag in soup.find_all(style=True):
            for m in re.finditer(r'url\(["\']?([^)"\']+)["\']?\)', tag["style"]):
                raw = m.group(1)
                if not raw.startswith("data:"):
                    urls.add(urljoin(page_url, raw))

        for tag in soup.find_all("video"):
            raw = tag.get("poster") or tag.get("data-poster")
            if raw:
                urls.add(urljoin(page_url, raw))

        valid = [u for u in urls if u.startswith(("http://", "https://"))]
        for u in valid:
            self.download(u)
        return valid

    def download(self, url: str) -> str | None:
        """
        Download an image to images/ or embed a font as a data URI.
        Returns its local path or data URI, or None on failure.
        """
        if url in self._downloaded:
            return self.asset_map.get(url)
        self._downloaded.add(url)

        parsed  = urlparse(url)
        ext     = Path(unquote(parsed.path)).suffix.lower()
        try:
            resp    = self._session.get(url, timeout=self.timeout, stream=True)
            resp.raise_for_status()
            content = bytearray()
            for chunk in resp.iter_content(8192):
                content.extend(chunk)
                if len(content) > _MAX_BYTES:
                    log.warning(f"  Skipping oversized: {url}")
                    return None
            mime_type = resp.headers.get("Content-Type", "").split(";", 1)[0].strip()
            if not mime_type or mime_type == "application/octet-stream":
                mime_type = mimetypes.guess_type(parsed.path)[0] or "application/octet-stream"
            if ext in _IMAGE_EXTENSIONS or mime_type.startswith("image/"):
                image_path = self._write_image(url, ext, mime_type, bytes(content))
                self.asset_map[url] = image_path
                log.debug(f"  Saved {image_path}  ({len(content):,} B)")
                return image_path
            if ext in _FONT_EXTENSIONS:
                data_uri = f"data:{mime_type};base64,{base64.b64encode(content).decode('ascii')}"
                self.asset_map[url] = data_uri
                log.debug(f"  Embedded font {url}  ({len(content):,} B)")
                return data_uri
            log.debug(f"  Skipping unsupported asset type: {url}")
            return None
        except Exception as e:
            log.warning(f"  ✗ {url}: {e}")
            return None

    def rewrite_css_urls(self, css_text: str, css_base_url: str) -> str:
        """Rewrite CSS assets to local image paths or embedded font data."""
        def _rep(m):
            raw = m.group(1).strip("'\"")
            if raw.startswith("data:"):
                return m.group(0)
            local = self.download(urljoin(css_base_url, raw))
            if not local:
                return m.group(0)
            return f"url('{local}')"
        return re.sub(r'url\(\s*([^)]+)\s*\)', _rep, css_text)

    def _write_image(
        self, url: str, ext: str, mime_type: str, content: bytes
    ) -> str:
        if ext not in _IMAGE_EXTENSIONS and mime_type:
            ext = mimetypes.guess_extension(mime_type) or ".img"
            if ext == ".jpe":
                ext = ".jpg"

        name = Path(unquote(urlparse(url).path)).name
        name = re.sub(r"[^\w.\-]", "_", name)[:80]
        if not name or Path(name).suffix.lower() not in _IMAGE_EXTENSIONS:
            name = f"image{ext}"
        filename = f"{hashlib.sha256(url.encode()).hexdigest()[:10]}_{name}"

        image_dir = self.assets_dir / "images"
        image_dir.mkdir(parents=True, exist_ok=True)
        destination = image_dir / filename
        destination.write_bytes(content)
        return f"images/{filename}"
