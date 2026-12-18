"""Tests for site/build.py.   python -m unittest discover -s site -p "test_build.py" -v"""

import json
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402

SITE = "https://docs.example.org"
README = """# YaliOS

[![CI](https://example.org/badge.svg)](https://example.org/ci)

Intro paragraph about the kernel.

## Prerequisites

- Rust

## Build and run

```text
cargo bootimage
```

## YaliFS

Small filesystem.

## Brand New Section

Added later to the README.

## Docker and GHCR

Docker intro.

### Run directly

Use `docker run`.

### CI/CD architecture

How CI works.

### Troubleshooting

Fix things.
"""


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.h1 = 0
        self.meta, self.links, self.ld, self.levels = {}, {}, [], []
        self.buttons = []
        self._ld = False
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "h1":
            self.h1 += 1
        if re.fullmatch(r"h[1-6]", tag):
            self.levels.append(int(tag[1]))
        if tag == "meta" and (a.get("name") or a.get("property")):
            self.meta[a.get("name") or a.get("property")] = a.get("content", "")
        elif tag == "link":
            self.links.setdefault(a.get("rel"), []).append(a)
        elif tag == "script" and a.get("type") == "application/ld+json":
            self._ld = True

    def handle_endtag(self, tag):
        if tag == "script":
            self._ld = False

    def handle_data(self, d):
        if self._ld:
            self.ld.append(d)


class BuildTests(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.root = Path(self._t.name) / "repo"
        self.root.mkdir()
        self.out = Path(self._t.name) / "out"
        (self.root / "README.md").write_text(README, encoding="utf-8")
        (self.root / "SECURITY.md").write_text("# Security Policy\n\n## Reporting\n\nMail the owner.\n", encoding="utf-8")
        self.info = build.build(self.root, self.out, SITE, "2026-12-18")

    def tearDown(self):
        self._t.cleanup()

    def read(self, name):
        return (self.out / name).read_text(encoding="utf-8")

    def test_readme_split_into_pages_and_nothing_dropped(self):
        keys = [k for k, _ in self.info["order"]]
        for k in ("index", "getting-started", "yalifs", "docker", "ci-cd", "troubleshooting", "brand-new-section", "security"):
            self.assertIn(k, keys)
        self.assertIn("Added later to the README.", self.read("brand-new-section.html"))
        self.assertIn("docker run", self.read("docker.html"))
        self.assertIn("How CI works.", self.read("ci-cd.html"))
        self.assertIn("Fix things.", self.read("troubleshooting.html"))
        self.assertNotIn("How CI works.", self.read("docker.html"))
        self.assertIn("Intro paragraph", self.read("index.html"))
        self.assertIn("cargo bootimage", self.read("getting-started.html"))

    def test_badges_are_not_rendered(self):
        self.assertNotIn("badge.svg", self.read("index.html"))

    def test_one_h1_and_no_skipped_heading_levels(self):
        for p in self.out.glob("*.html"):
            pg = Page(p.read_text(encoding="utf-8"))
            self.assertEqual(pg.h1, 1, p.name)
            for prev, cur in zip(pg.levels, pg.levels[1:]):
                self.assertLessEqual(cur, prev + 1, f"{p.name}: h{prev} -> h{cur}")

    def test_seo_head_on_every_page(self):
        titles, descs = set(), set()
        for p in self.out.glob("*.html"):
            if p.name == "404.html":
                continue
            pg = Page(p.read_text(encoding="utf-8"))
            url = SITE + "/" + ("" if p.name == "index.html" else p.name)
            self.assertEqual(pg.links["canonical"][0]["href"], url)
            for k in ("description", "og:title", "og:description", "og:url", "og:image", "twitter:card", "robots"):
                self.assertTrue(pg.meta.get(k), f"{p.name} missing {k}")
            self.assertEqual(pg.meta["og:url"], url)
            self.assertLessEqual(len(pg.meta["description"]), 160)
            title = re.search("<title>(.*?)</title>", p.read_text(encoding="utf-8")).group(1)
            self.assertNotIn(title, titles)
            titles.add(title)
            self.assertTrue(pg.ld, p.name)
            for block in pg.ld:
                self.assertEqual(json.loads(block)["@context"], "https://schema.org")
            descs.add(pg.meta["description"])

    def test_404_noindex_and_no_canonical(self):
        pg = Page(self.read("404.html"))
        self.assertIn("noindex", pg.meta["robots"])
        self.assertNotIn("canonical", pg.links)

    def test_sitemap_matches_pages_and_robots(self):
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        locs = {e.text for e in ET.fromstring(self.read("sitemap.xml")).findall("s:url/s:loc", ns)}
        expected = {SITE + "/" + ("" if p.name == "index.html" else p.name) for p in self.out.glob("*.html") if p.name != "404.html"}
        self.assertEqual(locs, expected)
        self.assertIn(f"Sitemap: {SITE}/sitemap.xml", self.read("robots.txt"))

    def test_search_index_covers_every_page(self):
        idx = json.loads(self.read("search-index.json"))
        self.assertEqual({e["url"] for e in idx}, {p.name for p in self.out.glob("*.html") if p.name != "404.html"})
        self.assertTrue(all(e["text"] for e in idx))

    def test_navigation_and_pager_links_resolve(self):
        for p in self.out.glob("*.html"):
            if p.name == "404.html":
                continue
            for href in re.findall(r'href="([^"#:]+\.(?:html|xml|json))"', p.read_text(encoding="utf-8")):
                self.assertTrue((self.out / href).exists(), f"{p.name} -> {href}")
        self.assertIn('aria-current="page"', self.read("yalifs.html"))

    def test_code_blocks_wrapped_for_copy_button(self):
        self.assertIn('<div class="codeblock"><pre>', self.read("getting-started.html"))

    def test_external_links_have_noopener(self):
        (self.root / "README.md").write_text(README + "\nSee [site](https://example.net/x).\n", encoding="utf-8")
        build.build(self.root, self.out, SITE, "2026-12-18")
        self.assertIn('<a href="https://example.net/x" rel="noopener">', self.read("troubleshooting.html"))

    def test_http_site_url_is_upgraded_to_https_except_localhost(self):
        build.build(self.root, self.out, "http://docs.example.org", "2026-12-18")
        self.assertIn('href="https://docs.example.org/"', self.read("index.html"))
        build.build(self.root, self.out, "http://127.0.0.1:8000", "2026-12-18")
        self.assertIn('href="http://127.0.0.1:8000/"', self.read("index.html"))

    def test_refuses_to_clear_unrelated_directory(self):
        other = Path(self._t.name) / "other"
        other.mkdir()
        (other / "keep.txt").write_text("x", encoding="utf-8")
        with self.assertRaises(SystemExit):
            build.build(self.root, other, SITE, "2026-12-18")
        self.assertTrue((other / "keep.txt").exists())

    def test_assets_exist(self):
        for f in ("static/style.css", "static/app.js", "static/favicon.svg", "static/og-image.png", "favicon.ico"):
            self.assertTrue((self.out / f).exists(), f)

    def test_html_in_readme_text_is_not_trusted_in_jsonld(self):
        (self.root / "README.md").write_text(README.replace("Intro paragraph", "<script>alert(1)</script> Intro"), encoding="utf-8")
        build.build(self.root, self.out, SITE, "2026-12-18")
        for block in Page(self.read("index.html")).ld:
            self.assertNotIn("<script>", block)


if __name__ == "__main__":
    unittest.main()
