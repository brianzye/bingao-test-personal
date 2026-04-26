import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from crawler import crawl, normalize_url, parse_links


class TestCrawlerHelpers(unittest.TestCase):
    def test_normalize_url_resolves_relative_links_and_removes_fragments(self):
        self.assertEqual(
            normalize_url("https://example.com/docs/index.html", "../about#team"),
            "https://example.com/about",
        )

    def test_normalize_url_ignores_non_http_links(self):
        self.assertIsNone(normalize_url("https://example.com", "mailto:test@example.com"))

    def test_parse_links_extracts_title_and_absolute_links(self):
        title, links = parse_links(
            "https://example.com",
            b"<html><title>Home</title><a href='/about'>About</a></html>",
        )

        self.assertEqual(title, "Home")
        self.assertEqual(links, ["https://example.com/about"])


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        pages = {
            "/": b"<title>Root</title><a href='/about'>About</a><a href='https://outside.test/'>Outside</a>",
            "/about": b"<title>About</title><a href='/'>Home</a>",
        }
        body = pages.get(self.path)
        if body is None:
            self.send_response(404)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("content-type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, _format, *_args):
        return


class TestCrawl(unittest.TestCase):
    def test_crawl_stays_on_start_domain_by_default(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.shutdown)
        self.addCleanup(server.server_close)

        start_url = f"http://127.0.0.1:{server.server_port}/"
        results = crawl(start_url, max_pages=5, timeout=2)

        self.assertEqual([page.title for page in results], ["Root", "About"])
        self.assertTrue(all(page.error is None for page in results))


if __name__ == "__main__":
    unittest.main()