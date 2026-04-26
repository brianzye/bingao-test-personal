# Python Web Crawler

A small, dependency-free crawler implemented with the Python standard library.
It starts at an HTTP(S) URL, fetches HTML pages, extracts links, and follows
them breadth-first until it reaches the configured page limit.

## Usage

```bash
python3 crawler.py https://example.com --max-pages 10
```

Print JSON instead of text:

```bash
python3 crawler.py https://example.com --max-pages 10 --json
```

By default, the crawler only follows links on the same hostname as the start
URL. Use `--allow-external` to follow links to other domains.

## Test

```bash
python3 -m unittest discover -s . -p 'test_*.py'
```