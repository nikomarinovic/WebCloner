import unittest
from unittest.mock import Mock

from core.crawler import Crawler


class CrawlerTests(unittest.TestCase):
    def test_extract_links_accepts_www_alias_but_not_other_hosts(self):
        crawler = Crawler("https://example.com", delay=0)

        links = crawler._extract_links(
            '<a href="https://www.example.com/about">About</a>'
            '<a href="https://shop.example.com/products">Shop</a>',
            "https://example.com/",
        )

        self.assertEqual(links, ["https://www.example.com/about"])

    def test_crawl_deduplicates_www_aliases_and_records_link_aliases(self):
        crawler = Crawler("https://example.com", delay=0)
        crawler._fetcher.fetch = Mock(
            side_effect=[
                (
                    '<a href="https://www.example.com/about">About</a>'
                    '<a href="https://example.com/about">About</a>',
                    "https://example.com/",
                ),
                ("<main>About</main>", "https://www.example.com/about"),
            ]
        )

        pages = list(crawler.crawl())

        self.assertEqual(len(pages), 2)
        self.assertEqual(crawler._fetcher.fetch.call_count, 2)
        self.assertEqual(
            crawler.url_aliases["https://example.com/about"],
            "https://www.example.com/about",
        )

    def test_invalid_port_link_is_ignored(self):
        crawler = Crawler("https://example.com", delay=0)

        links = crawler._extract_links(
            '<a href="https://example.com:invalid/about">Bad port</a>',
            "https://example.com/",
        )

        self.assertEqual(links, [])

    def test_redirect_to_already_queued_page_is_not_saved_twice(self):
        crawler = Crawler("https://example.com", delay=0)
        crawler._fetcher.fetch = Mock(
            side_effect=[
                (
                    '<a href="/old">Old</a><a href="/about">About</a>',
                    "https://example.com/",
                ),
                ("<main>Redirected</main>", "https://example.com/about"),
                ("<main>About</main>", "https://example.com/about"),
            ]
        )

        pages = list(crawler.crawl())

        self.assertEqual(len(pages), 2)
        self.assertEqual(crawler.url_aliases["https://example.com/old"], "https://example.com/about")


if __name__ == "__main__":
    unittest.main()
