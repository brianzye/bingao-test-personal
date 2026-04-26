#!/usr/bin/env python3
"""A small, dependency-free Python web crawler.

The crawler starts from one URL, fetches HTML pages, extracts links, and follows
them breadth-first until it reaches the configured page limit.
"""

from __future__ import annotations

import argparse
import json
from collections import deque
from dataclasses import asdict, dataclass
from html.parser import HTMLParser
from typing import Iterable
from urllib.error import HTTPError, URLError
from urllib.parse import urldefrag, urljoin, urlparse
from urllib.request import Request, urlopen


DEFAULT_USER_AGENT = "python-web-crawler/1.0"


class LinkExtractor(HTMLParser):
    """Extract links and a page title from an HTML document."""

    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []
        self.title = ""
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "a":
            href = dict(attrs).get("href")
            if href:
                self.links.append(href)
        elif tag.lower() == "title":
            self._in_title = True

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data.strip()


@dataclass(frozen=True)
class PageResult:
    """Result for a fetched page."""

    url: str
    status: int | None
    content_type: str
    title: str
    links: list[str]
    error: str | None = None


def normalize_url(base_url: str, href: str) -> str | None:
    """Turn a page link into an absolute HTTP(S) URL without a fragment."""

    absolute = urljoin(base_url, href.strip())
    absolute, _fragment = urldefrag(absolute)
    parsed = urlparse(absolute)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None
    return absolute


def same_domain(url: str, start_url: str) -> bool:
    """Return whether two URLs share the same hostname."""

    return urlparse(url).hostname == urlparse(start_url).hostname


def fetch_page(url: str, timeout: float, user_agent: str) -> tuple[int, str, bytes]:
    """Fetch a URL and return status, content type, and body bytes."""

    request = Request(url, headers={"User-Agent": user_agent})
    with urlopen(request, timeout=timeout) as response:  # noqa: S310 - CLI tool fetches user-supplied URLs.
        status = getattr(response, "status", response.getcode())
        content_type = response.headers.get("content-type", "")
        return status, content_type, response.read()


def parse_links(url: str, body: bytes) -> tuple[str, list[str]]:
    """Parse HTML bytes and return the title plus normalized links."""

    html = body.decode("utf-8", errors="replace")
    parser = LinkExtractor()
    parser.feed(html)
    links = [link for href in parser.links if (link := normalize_url(url, href))]
    return parser.title, links


def crawl(
    start_url: str,
    max_pages: int = 25,
    timeout: float = 10.0,
    stay_on_domain: bool = True,
    user_agent: str = DEFAULT_USER_AGENT,
) -> list[PageResult]:
    """Crawl pages breadth-first from ``start_url``.

    Only HTTP(S) URLs are crawled. By default, discovered URLs are limited to the
    same hostname as the start URL.
    """

    normalized_start = normalize_url(start_url, start_url)
    if not normalized_start:
        raise ValueError("start_url must be an absolute HTTP or HTTPS URL")
    if max_pages < 1:
        raise ValueError("max_pages must be at least 1")

    queue: deque[str] = deque([normalized_start])
    queued_or_seen = {normalized_start}
    results: list[PageResult] = []

    while queue and len(results) < max_pages:
        url = queue.popleft()
        try:
            status, content_type, body = fetch_page(url, timeout, user_agent)
            title, links = ("", [])
            if "html" in content_type.lower():
                title, links = parse_links(url, body)
                for link in links:
                    if stay_on_domain and not same_domain(link, normalized_start):
                        continue
                    if link not in queued_or_seen:
                        queued_or_seen.add(link)
                        queue.append(link)
            results.append(PageResult(url, status, content_type, title, links))
        except (HTTPError, URLError, TimeoutError, OSError) as exc:
            status = exc.code if isinstance(exc, HTTPError) else None
            results.append(PageResult(url, status, "", "", [], str(exc)))

    return results


def _print_text(results: Iterable[PageResult]) -> None:
    for page in results:
        status = page.status if page.status is not None else "ERR"
        title = f" - {page.title}" if page.title else ""
        print(f"[{status}] {page.url}{title}")
        if page.error:
            print(f"  error: {page.error}")
        for link in page.links:
            print(f"  -> {link}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Crawl a website and list discovered links.")
    parser.add_argument("start_url", help="Absolute HTTP(S) URL to start crawling from.")
    parser.add_argument("--max-pages", type=int, default=25, help="Maximum pages to fetch.")
    parser.add_argument("--timeout", type=float, default=10.0, help="Request timeout in seconds.")
    parser.add_argument("--user-agent", default=DEFAULT_USER_AGENT, help="User-Agent header to send.")
    parser.add_argument("--allow-external", action="store_true", help="Follow links on other domains.")
    parser.add_argument("--json", action="store_true", help="Print crawl results as JSON.")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    results = crawl(
        args.start_url,
        max_pages=args.max_pages,
        timeout=args.timeout,
        stay_on_domain=not args.allow_external,
        user_agent=args.user_agent,
    )
    if args.json:
        print(json.dumps([asdict(page) for page in results], indent=2))
    else:
        _print_text(results)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())