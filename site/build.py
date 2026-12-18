#!/usr/bin/env python3
"""Build the YaliOS documentation site from README.md and SECURITY.md.

The README is the single source of truth: it is split at its headings into pages, so editing the README
updates the site. A heading that is not listed in PAGES gets its own page automatically (nothing is dropped).

    python site/build.py
    python site/build.py --out _site --site-url https://yalios.w4nn4d13.in
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape as xml_escape

import markdown

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MARKER = ".yalios-site-build"
NAME = "YaliOS"
REPO = os.environ.get("GITHUB_REPOSITORY", "0x5t4l1n/YaliOS")
TAGLINE = "A minimal no_std Rust x86_64 operating system"
AUTHOR = "Stalin S"

# Order is the navigation order. key -> (slug, nav title, README headings that belong to the page).
# An H3 that is not listed stays with its H2 parent. "@intro" is the text before the first H2.
PAGES = [
    ("index", "Overview", ["@intro", "What exists in this first version"]),
    ("getting-started", "Getting started", ["Prerequisites", "Build and run"]),
    ("install-and-persistence", "Install and persistence test", ["Install and persistence test"]),
    ("yalifs", "YaliFS", ["YaliFS"]),
    ("accounts-and-permissions", "Accounts and permissions", ["Accounts and permissions"]),
    ("hardware-discovery", "Hardware discovery", ["Hardware discovery milestone"]),
    ("docker", "Docker and GHCR", ["Docker and GHCR"]),
    ("ci-cd", "CI/CD", ["CI/CD architecture"]),
    ("troubleshooting", "Troubleshooting", ["Troubleshooting"]),
    ("community", "Community", ["Community"]),
]
H3_TO_PAGE = {"CI/CD architecture": "ci-cd", "Troubleshooting": "troubleshooting"}
SECURITY = ("security", "Security policy")

_H_RE = re.compile(r"^(#{1,3})\s+(.*?)\s*$")


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def plain(s: str) -> str:
    s = re.sub(r"`([^`]*)`", r"\1", s)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"[*_>#]", "", s)
    return " ".join(s.split())


def slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-") or "page"


def fill(template: str, values: dict) -> str:
    return re.sub(r"\{\{(\w+)\}\}", lambda m: str(values.get(m.group(1), "")), template)


def git_date(root: Path, rel: str) -> str:
    try:
        r = subprocess.run(["git", "-C", str(root), "log", "-1", "--format=%cs", "--", rel],
                           capture_output=True, text=True, timeout=30)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


# ------------------------------------------------------------------ README splitting


def split_readme(text: str) -> tuple[str, list[dict]]:
    """Return (title, sections). Sections are {level, title, body} in document order; '@intro' first."""
    lines = text.splitlines()
    title = NAME
    sections: list[dict] = [{"level": 2, "title": "@intro", "lines": []}]
    in_code = False
    seen_title = False
    for line in lines:
        if line.lstrip().startswith("```"):
            in_code = not in_code
        m = None if in_code else _H_RE.match(line)
        if m and len(m.group(1)) == 1 and not seen_title:
            title, seen_title = m.group(2), True
            continue
        if m and len(m.group(1)) in (2, 3):
            sections.append({"level": len(m.group(1)), "title": m.group(2), "lines": []})
            continue
        sections[-1]["lines"].append(line)
    for s in sections:
        s["body"] = "\n".join(s.pop("lines")).strip("\n")
    return title, sections


def assign_pages(sections: list[dict]) -> dict[str, list[dict]]:
    """Map each section to a page key. Unknown H2 headings become pages of their own."""
    by_heading = {h: key for key, _, heads in PAGES for h in heads}
    pages: dict[str, list[dict]] = {key: [] for key, _, _ in PAGES}
    extra: list[tuple[str, str]] = []
    current = "index"
    for s in sections:
        t = s["title"]
        if s["level"] == 2:
            key = by_heading.get(t)
            if key is None:
                key = slugify(t)
                if key not in pages:
                    pages[key] = []
                    extra.append((key, t))
            current = key
        else:
            key = H3_TO_PAGE.get(t, current)
            if key not in pages:
                pages[key] = []
            current = current if t not in H3_TO_PAGE else current
        pages[key].append(s)
    pages["@extra"] = extra  # type: ignore[assignment]
    return pages


def clean_markup(text: str) -> str:
    """Drop badge-only lines (build status images); they are decoration and live on GitHub."""
    return "\n".join(l for l in text.splitlines() if not re.match(r"^\s*\[!\[", l))


def render(text: str) -> tuple[str, list[tuple[str, str]]]:
    md = markdown.Markdown(extensions=["tables", "fenced_code", "sane_lists", "toc", "attr_list"],
                           extension_configs={"toc": {"toc_depth": "2-3", "permalink": False}})
    out = md.convert(clean_markup(text))
    flat = []
    for t in md.toc_tokens:
        flat.append((t["id"], t["name"]))
        flat.extend((c["id"], c["name"]) for c in t.get("children", []))
    return out, flat


_LINK_RE = re.compile(r'<a href="(https?://[^"]+)"')


def external_links(page_html: str) -> str:
    """Open links to other sites with rel=noopener (same tab; the reader decides)."""
    return _LINK_RE.sub(lambda m: f'<a href="{m.group(1)}" rel="noopener"', page_html)


def wrap_pre(page_html: str) -> str:
    """Wrap code blocks so the copy button can sit above them without touching the code."""
    return re.sub(r"<pre>", '<div class="codeblock"><pre>', page_html).replace("</pre>", "</pre></div>")


# ------------------------------------------------------------------ site assembly


def build(root: Path, out: Path, site_url: str, built: str) -> dict:
    readme = (root / "README.md").read_text(encoding="utf-8")
    security = (root / "SECURITY.md").read_text(encoding="utf-8") if (root / "SECURITY.md").exists() else ""
    title, sections = split_readme(readme)
    grouped = assign_pages(sections)
    extra = grouped.pop("@extra")  # type: ignore[assignment]

    order: list[tuple[str, str]] = [(k, t) for k, t, _ in PAGES] + list(extra)  # type: ignore[arg-type]
    order = [(k, t) for k, t in order if grouped.get(k)]
    if security.strip():
        order.append(SECURITY)
    nav_titles = dict(order)

    if out.exists():
        if not (out / MARKER).exists() and any(out.iterdir()):
            raise SystemExit(f"Refusing to clear {out}: not a previous site build.")
        shutil.rmtree(out)
    out.mkdir(parents=True)
    (out / MARKER).write_text("generated by site/build.py\n", encoding="utf-8")
    shutil.copytree(HERE / "static", out / "static")
    shutil.copy2(HERE / "static" / "favicon.ico", out / "favicon.ico")

    template = (HERE / "template.html").read_text(encoding="utf-8")
    site_url = site_url.rstrip("/")
    # GitHub reports an http:// base URL until HTTPS is enforced; public pages are always served over https.
    if site_url.startswith("http://") and not re.match(r"http://(localhost|127\.|\[::1\])", site_url):
        site_url = "https://" + site_url[len("http://"):]
    repo_url = f"https://github.com/{REPO}"
    search_index = []
    sitemap = []
    pages_out = {}

    def href(k: str) -> str:
        return "index.html" if k == "index" else f"{k}.html"

    def url(key: str) -> str:
        return site_url + "/" + ("" if key == "index" else f"{key}.html")

    for i, (key, ptitle) in enumerate(order):
        if key == "security":
            body_md, headings = security, None
            body_md = re.sub(r"\A\s*#\s+.*\n", "", body_md)
            lead = ""
            md_text = body_md
        else:
            secs = grouped[key]
            h2s = [x for x in secs if x["level"] == 2 and x["title"] != "@intro"]
            skip_first = bool(secs) and secs[0]["title"] != "@intro" and (secs[0]["level"] == 3 or len(h2s) == 1)
            promote = 1 if skip_first and secs[0]["level"] == 2 and any(x["level"] == 3 for x in secs[1:]) else 0
            md_text = ""
            for n, sec in enumerate(secs):
                if sec["title"] == "@intro" or (n == 0 and skip_first):
                    md_text += sec["body"] + "\n\n"
                else:
                    lvl = max(2, sec["level"] - promote)
                    md_text += ("#" * lvl) + " " + sec["title"] + "\n\n" + sec["body"] + "\n\n"
        body_html, toc = render(md_text)
        body_html = wrap_pre(external_links(body_html))
        first_p = re.search(r"<p>(.*?)</p>", body_html, re.S)
        desc = plain(html.unescape(re.sub(r"<[^>]+>", "", first_p.group(1)))) if first_p else TAGLINE
        if key == "index":
            desc = f"{NAME}: {TAGLINE}. Build it, boot it in QEMU, run it in Docker, and read how YaliFS, accounts and hardware discovery work."
        if len(desc) > 158:
            desc = desc[:157].rsplit(" ", 1)[0] + "\u2026"
        page_title = f"{NAME} documentation" if key == "index" else f"{ptitle} | {NAME} docs"
        h1 = f"{NAME} documentation" if key == "index" else ptitle

        nav = "".join(
            f'<li><a href="{href(k)}"' + (' aria-current="page"' if k == key else "") + f'>{esc(t)}</a></li>'
            for k, t in order
        )
        toc_html = ""
        if len(toc) > 1:
            toc_html = ('<nav class="toc" aria-label="On this page"><h2>On this page</h2><ul>'
                        + "".join(f'<li><a href="#{esc(i_)}">{esc(n)}</a></li>' for i_, n in toc if n != ptitle)
                        + "</ul></nav>")
        prev_next = ""
        links = []
        if i > 0:
            pk, pt = order[i - 1]
            links.append(f'<a class="prev" href="{href(pk)}">&larr; {esc(pt)}</a>')
        if i < len(order) - 1:
            nk, nt = order[i + 1]
            links.append(f'<a class="next" href="{href(nk)}">{esc(nt)} &rarr;</a>')
        if links:
            prev_next = f'<nav class="pager" aria-label="Pages">{"".join(links)}</nav>'

        head_extra = seo_head(site_url, key, page_title, desc, url(key), repo_url, ptitle, i == 0, built)
        page = fill(template, {
            "title": esc(page_title), "description": esc(desc), "head_extra": head_extra, "nav": nav,
            "h1": esc(h1), "toc": toc_html,
            "body": body_html, "pager": prev_next, "repo_url": esc(repo_url), "built": built,
            "edit": esc(f"{repo_url}/edit/main/{'SECURITY.md' if key == 'security' else 'README.md'}"),
            "root": "",
        })
        fname = "index.html" if key == "index" else f"{key}.html"
        (out / fname).write_text(page, encoding="utf-8", newline="\n")
        pages_out[key] = fname
        text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", body_html))).strip()
        search_index.append({"title": h1 if key != "index" else "Overview", "url": fname, "text": text})
        lm = git_date(root, "SECURITY.md" if key == "security" else "README.md")
        sitemap.append((url(key), lm))

    # 404
    nav404 = "".join(f'<li><a href="{site_url}/{"" if k == "index" else k + ".html"}">{esc(t)}</a></li>' for k, t in order)
    not_found = fill(template, {
        "title": f"Page not found | {NAME} docs", "description": "Page not found.",
        "head_extra": '<meta name="robots" content="noindex,follow">', "nav": nav404, "h1": "Page not found",
        "toc": "", "body": f'<p>That page does not exist. <a href="{site_url}/">Go to the documentation home</a>.</p>',
        "pager": "", "repo_url": esc(repo_url), "built": built, "edit": esc(repo_url), "root": site_url + "/",
    })
    (out / "404.html").write_text(not_found, encoding="utf-8", newline="\n")

    (out / "search-index.json").write_text(json.dumps(search_index, ensure_ascii=False), encoding="utf-8", newline="\n")
    urls = "".join(f"<url><loc>{xml_escape(u)}</loc>{f'<lastmod>{d}</lastmod>' if d else ''}</url>" for u, d in sitemap)
    (out / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + urls + "</urlset>\n",
        encoding="utf-8", newline="\n")
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {site_url}/sitemap.xml\n", encoding="utf-8", newline="\n")
    return {"pages": pages_out, "order": order}


def ld(obj: dict) -> str:
    data = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    data = data.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return f'<script type="application/ld+json">{data}</script>'


def seo_head(site_url, key, title, desc, canonical, repo_url, ptitle, is_home, built) -> str:
    image = f"{site_url}/static/og-image.png"
    tags = [
        f'<link rel="canonical" href="{esc(canonical)}">',
        '<meta name="robots" content="index,follow,max-image-preview:large">',
        f'<meta name="author" content="{AUTHOR}">',
        '<meta name="theme-color" content="#14212b">',
        f'<meta property="og:site_name" content="{NAME} docs">',
        '<meta property="og:locale" content="en_US">',
        f'<meta property="og:type" content="{"website" if key == "index" else "article"}">',
        f'<meta property="og:title" content="{esc(title)}">',
        f'<meta property="og:description" content="{esc(desc)}">',
        f'<meta property="og:url" content="{esc(canonical)}">',
        f'<meta property="og:image" content="{esc(image)}">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        f'<meta property="og:image:alt" content="{NAME}: {TAGLINE}">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{esc(title)}">',
        f'<meta name="twitter:description" content="{esc(desc)}">',
        f'<meta name="twitter:image" content="{esc(image)}">',
    ]
    person = {"@type": "Person", "name": AUTHOR, "url": f"https://github.com/{REPO.split('/')[0]}"}
    if key == "index":
        tags.append(ld({"@context": "https://schema.org", "@type": "SoftwareSourceCode", "name": NAME,
                        "description": f"{TAGLINE}.", "codeRepository": repo_url, "programmingLanguage": "Rust",
                        "license": "https://spdx.org/licenses/GPL-2.0-only.html", "author": person, "url": canonical}))
    else:
        tags.append(ld({"@context": "https://schema.org", "@type": "TechArticle", "headline": ptitle[:110],
                        "description": desc, "url": canonical, "inLanguage": "en", "author": person,
                        "image": image, "isPartOf": {"@type": "WebSite", "name": f"{NAME} documentation", "url": site_url + "/"}}))
        tags.append(ld({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": f"{NAME} documentation", "item": site_url + "/"},
            {"@type": "ListItem", "position": 2, "name": ptitle, "item": canonical}]}))
    return "\n".join(tags)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--root", type=Path, default=ROOT)
    p.add_argument("--out", type=Path, default=None)
    p.add_argument("--site-url", default=os.environ.get("SITE_URL", "https://yalios.w4nn4d13.in"))
    args = p.parse_args(argv)
    built = os.environ.get("BUILD_DATE") or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    info = build(args.root, args.out or (args.root / "_site"), args.site_url, built)
    print(f"Built {len(info['pages'])} pages in {args.out or args.root / '_site'}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
