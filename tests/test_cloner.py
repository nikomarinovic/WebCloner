from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from core.cloner import SiteCloner, _url_to_path


class UrlToPathTests(unittest.TestCase):
    def test_query_variants_get_distinct_deterministic_paths(self):
        first_url = "https://example.com/catalog?page=1"
        second_url = "https://example.com/catalog?page=2"

        first_path = _url_to_path(first_url)
        self.assertNotEqual(first_path, _url_to_path(second_url))
        self.assertEqual(first_path, _url_to_path(first_url))

    def test_query_on_root_does_not_replace_index_name(self):
        self.assertTrue(
            _url_to_path("https://example.com/?section=about").startswith("index_")
        )

    def test_www_link_is_rewritten_to_the_crawled_local_page(self):
        pages = [
            (
                "https://example.com/",
                '<html><body><a href="https://www.example.com/about">About</a></body></html>',
                "https://example.com/",
            ),
            (
                "https://example.com/about",
                "<html><body><h1>About</h1></body></html>",
                "https://example.com/about",
            ),
        ]
        crawler = Mock()
        crawler.crawl.return_value = iter(pages)
        crawler.url_aliases = {
            "https://www.example.com/about": "https://example.com/about"
        }

        with TemporaryDirectory() as output_root:
            cloner = SiteCloner(
                "https://example.com",
                output_root=output_root,
                delay=0,
            )
            with patch("core.cloner.Crawler", return_value=crawler):
                self.assertTrue(cloner.run())

            index_html = (Path(output_root) / "example.com" / "index.html").read_text(
                encoding="utf-8"
            )
            self.assertIn('href="about.html"', index_html)
            self.assertEqual(
                cloner.url_to_local["https://www.example.com/about"],
                "about.html",
            )


if __name__ == "__main__":
    unittest.main()
