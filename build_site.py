#!/usr/bin/env python3
"""Build the deployable site into _site with clean directory URLs.

Authored pages stay where they are (chim/installation.html). The build writes each one to a clean
directory index (_site/chim/installation/index.html), rewrites internal href/src values to
root-relative clean paths, adds canonical and link-preview tags and leaves a small page at the old .html
path that forwards to the clean URL with its query and hash. It also writes sitemap.xml and robots.txt.
Standard library only.

    python build_site.py               build into ./_site
    python build_site.py --out DIR     build somewhere else (DIR must be empty or a previous build)
"""

import argparse
import html
import hashlib
import json
import os
import posixpath
import re
import shutil
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qsl, quote, unquote, urlencode, urlsplit, urlunsplit

import build_mod_catalog

ROOT = Path(__file__).resolve().parent
ENTRIES = [
    "c3", "chim", "css", "custom-mods", "data", "dialectic", "dwemerdistro", "echoes", "font", "img", "js",
    "lorkhan", "other-projects", "reign", "stobe",
    "index.html", "404.html", "styles.css", "CNAME", ".nojekyll", "THIRD_PARTY_NOTICES.md",
]
# Pages that moved: the old address keeps a page that forwards to the new one, at both its clean URL and its .html path.
MOVED = {
    "chim/" + name + ".html": "chim/legacy/" + name + ".html"
    for name in (
        "background-life", "configuration", "faq", "ingame-settings", "installation", "itt", "linux-setup-guide", "llm",
        "local-llm-guide", "log-files-and-debugging", "modders-guide", "plugin-guide", "plugins",
        "remote-hosting-guide", "roleplay-settings", "stt", "tts",
    )
}
MARKER = ".dwemer-site-build"
ORIGIN = "https://" + (ROOT / "CNAME").read_text(encoding="utf-8").strip()
# GitHub Pages serves this file for every missing path, so it stays at the root and is never indexed.
NOT_FOUND = "404.html"

# Link-preview images per guide folder; other pages fall back to the square logo.
SHARE_IMAGES = {
    "c3": "img/c3/banner.jpg", "chim": "img/chim_home_tile.jpg", "custom-mods": "img/kagrenac_home_tile.jpg",
    "dialectic": "img/dialectic_home_tile.jpg", "echoes": "img/echoes/banner.webp",
    "lorkhan": "img/lorkhan_home_tile.jpg", "reign": "img/reign/banner.webp", "stobe": "img/stobe_home_tile.jpg",
}
DEFAULT_SHARE_IMAGE = "img/dd_logo.png"

URL_ATTR = re.compile(r'(\s(?:href|src|action)\s*=\s*)"([^"]*)"', re.IGNORECASE)
SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")

# Explicit index.html visits share the clean directory's file; tidy the address bar in place (no reload, so no loop).
NORMALIZE_SCRIPT = (
    '<script>(function(l){var p=l.pathname.replace(/\\/index\\.html$/,"/");'
    'if(p!==l.pathname&&history.replaceState){history.replaceState(null,"",p+l.search+l.hash);}})(location);</script>'
)

LEGACY_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="robots" content="noindex">
    <title>{title}</title>
    <link rel="canonical" href="{canonical}">
    <script>location.replace({target_js} + location.search + location.hash);</script>
    <noscript><meta http-equiv="refresh" content="0; url={target}"></noscript>
</head>
<body>
    <p>This page has moved to <a href="{target}">{canonical}</a>.</p>
</body>
</html>
"""


def clean_path(page):
    """'index.html' -> '/', 'chim/index.html' -> '/chim/', 'chim/faq.html' -> '/chim/faq/'."""
    if page == "index.html":
        return "/"
    if page.endswith("/index.html"):
        return "/" + page[: -len("index.html")]
    return "/" + page[: -len(".html")] + "/"


def output_file(page):
    return clean_path(page).lstrip("/") + "index.html"


def is_internal(url):
    return bool(url) and not url.startswith("#") and not url.startswith("//") and not SCHEME.match(url)


class TagScanner(HTMLParser):
    """Collects raw start tags with their positions; script and style bodies are skipped by the parser."""

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.tags = []
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        self.tags.append((self.getpos(), self.get_starttag_text(), attrs))
        for name, value in attrs:
            if name in ("id", "name") and value:
                self.ids.add(value)

    handle_startendtag = handle_starttag


def scan(text):
    scanner = TagScanner()
    scanner.feed(text)
    scanner.close()
    return scanner


def rewrite_url(url, page, pages):
    parts = urlsplit(url)
    if not parts.path:
        target = page
    else:
        target = posixpath.normpath(parts.path.lstrip("/") if parts.path.startswith("/")
                                    else posixpath.join(posixpath.dirname(page), parts.path))
    if target == ".." or target.startswith("../"):
        raise ValueError("{}: {!r} points outside the site".format(page, url))
    if target in ("", "."):
        target = "index.html"
    # Accept authored .html links and already-clean links without adding another index.html.
    clean_pages = {clean_path(p): p for p in pages}
    target = clean_pages.get("/" + target.rstrip("/") + "/", target)
    path = clean_path(target) if target in pages else "/" + target
    query = parts.query
    if target in ("js/guide-outline.js", "js/javascript.js", "js/reign-search.js", "css/reign.css", "css/c3.css",
                  "js/mod-browser.js", "css/mod-browser.css"):
        version = hashlib.sha256((ROOT / target).read_bytes()).hexdigest()[:12]
        query = urlencode([(k, v) for k, v in parse_qsl(query, keep_blank_values=True) if k != "v"]
                          + [("v", version)])
    return urlunsplit(("", "", path, query, parts.fragment))


def rewrite_page(text, page, pages):
    lines = text.splitlines(keepends=True)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))

    def fix_attr(match):
        url = html.unescape(match.group(2))
        if not is_internal(url):
            return match.group(0)
        return match.group(1) + '"' + html.escape(rewrite_url(url, page, pages), quote=True) + '"'

    pieces, last = [], 0
    for (line, col), raw, _ in scan(text).tags:
        start = offsets[line - 1] + col
        pieces.append(text[last:start])
        pieces.append(URL_ATTR.sub(fix_attr, raw))
        last = start + len(raw)
    pieces.append(text[last:])
    text = "".join(pieces)

    if page == NOT_FOUND:
        head = '    <meta name="robots" content="noindex">\n</head>'
    else:
        head = '    <link rel="canonical" href="{}">\n{}    {}\n</head>'.format(
            ORIGIN + clean_path(page), share_tags(text, page), NORMALIZE_SCRIPT)
    if text.count("</head>") != 1:
        raise ValueError("{}: expected one </head>".format(page))
    return text.replace("</head>", head, 1)


# Open Graph and Twitter card tags built from the page's own title and description; authored tags win.
def share_tags(text, page):
    title = re.search(r"<title>(.*?)</title>", text, re.S)
    description = re.search(r'<meta\s+name="description"\s+content="([^"]*)"', text)
    image = SHARE_IMAGES.get(page.split("/")[0], DEFAULT_SHARE_IMAGE)
    tags = [
        ("property", "og:type", "website"),
        ("property", "og:site_name", "Dwemer Dynamics"),
        ("property", "og:url", ORIGIN + clean_path(page)),
        ("property", "og:title", html.unescape(" ".join(title.group(1).split())) if title else None),
        ("property", "og:description", html.unescape(description.group(1)) if description else None),
        ("property", "og:image", ORIGIN + "/" + image),
        ("name", "twitter:card", "summary" if image == DEFAULT_SHARE_IMAGE else "summary_large_image"),
    ]
    return "".join(
        '    <meta {}="{}" content="{}">\n'.format(attr, key, html.escape(value, quote=True))
        for attr, key, value in tags
        if value and '{}="{}"'.format(attr, key) not in text
    )


def legacy_page(page, title):
    target = clean_path(page)
    return LEGACY_PAGE.format(
        title=title,
        canonical=html.escape(ORIGIN + target),
        target=html.escape(target),
        target_js='"' + target + '"',
    )


def check_output(out):
    if out.is_symlink():
        sys.exit("Refusing to build into a symlink: {}".format(out))
    resolved = out.resolve()
    if resolved == Path(resolved.anchor) or resolved == Path.home().resolve():
        sys.exit("Refusing to build into {}".format(resolved))
    if resolved == ROOT or resolved in ROOT.parents:
        sys.exit("Refusing to build into the repository or one of its parents: {}".format(resolved))
    for entry in ENTRIES:
        source = ROOT / entry
        if resolved == source or source in resolved.parents:
            sys.exit("Refusing to build inside source path {}".format(source))
    if resolved.exists():
        if not resolved.is_dir():
            sys.exit("Output exists and is not a directory: {}".format(resolved))
        if any(resolved.iterdir()) and not (resolved / MARKER).is_file():
            sys.exit("Output {} is not empty and has no {} marker; refusing to delete it".format(resolved, MARKER))
    return resolved


def collect_files():
    files = []
    for entry in ENTRIES:
        path = ROOT / entry
        if path.is_file():
            files.append(entry)
        elif path.is_dir():
            for dirpath, dirnames, filenames in os.walk(path):
                dirnames[:] = sorted(d for d in dirnames if d != "__pycache__")
                rel_dir = Path(dirpath).relative_to(ROOT).as_posix()
                files.extend(rel_dir + "/" + name for name in sorted(filenames))
        else:
            sys.exit("Missing site entry: {}".format(entry))
    return files


def validate(out):
    """Internal links, assets and form actions must resolve in the built site."""
    ids, links = {}, []
    for built in sorted(out.rglob("*.html")):
        rel = built.relative_to(out).as_posix()
        scanner = scan(built.read_text(encoding="utf-8"))
        ids[rel] = scanner.ids
        for _, _, attrs in scanner.tags:
            for name, value in attrs:
                if name in ("href", "src", "action") and value:
                    links.append((rel, value))

    errors, missing_anchors = [], []
    for rel, value in links:
        if not is_internal(value):
            if value.startswith("#") and len(value) > 1 and unquote(value[1:]) not in ids[rel]:
                missing_anchors.append("{} -> {}".format(rel, value))
            continue
        parts = urlsplit(value)
        if not parts.path.startswith("/") or parts.path.endswith(".html"):
            errors.append("{}: link not rewritten: {}".format(rel, value))
            continue
        target = unquote(parts.path).lstrip("/")
        if target == "" or target.endswith("/"):
            target += "index.html"
        if not (out / target).is_file():
            errors.append("{}: missing target {}".format(rel, value))
        elif parts.fragment and target in ids and unquote(parts.fragment) not in ids[target]:
            missing_anchors.append("{} -> {}".format(rel, value))
    return errors, missing_anchors


class GuideTopics(HTMLParser):
    """Read searchable topic text from the same HTML players read, without a second prose source."""

    def __init__(self):
        super().__init__()
        self.topics = []
        self.topic = None
        self.section_depth = 0
        self.title_tag = None
        self.chapter = []
        self.ids = set()
        self.topic_header = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get("id"):
            if attrs["id"] in self.ids:
                raise ValueError("Duplicate guide ID: " + attrs["id"])
            self.ids.add(attrs["id"])
        if tag == "h1":
            self.title_tag = "h1"
        if tag == "section":
            if self.topic is not None:
                self.section_depth += 1
            elif "topic" in attrs.get("class", "").split():
                self.topic = {"id": attrs["id"], "title": [], "text": [],
                              "preview": attrs.get("data-preview") == "true"}
                self.section_depth = 1
        if self.topic is not None and tag == "h2":
            self.title_tag = "h2"
        if self.topic is not None and tag == "header":
            self.topic_header = True

    def handle_data(self, data):
        if self.title_tag == "h1":
            self.chapter.append(data)
        if self.topic is not None:
            if not self.topic_header:
                self.topic["text"].append(data)
            if self.title_tag == "h2":
                self.topic["title"].append(data)

    def handle_endtag(self, tag):
        if tag == "header":
            self.topic_header = False
        if tag == self.title_tag:
            self.title_tag = None
        if tag == "section" and self.topic is not None:
            self.section_depth -= 1
            if self.section_depth == 0:
                self.topics.append(self.topic)
                self.topic = None


def build_guide_search(out, pages, guide):
    """Generate clean topic URLs and fail the build if aliases or topic IDs have drifted."""
    aliases = json.loads((ROOT / f"data/{guide}-aliases.json").read_text(encoding="utf-8"))
    records, seen = [], set()
    for page in sorted(p for p in pages if p.startswith(guide + "/")):
        parser = GuideTopics()
        parser.feed((ROOT / page).read_text(encoding="utf-8"))
        for topic in parser.topics:
            ident = topic["id"]
            if ident in seen:
                raise ValueError(f"Duplicate {guide} topic: " + ident)
            seen.add(ident)
            names = aliases.get(ident)
            if not isinstance(names, list) or not all(isinstance(name, str) for name in names):
                raise ValueError(f"Missing or invalid {guide} aliases: " + ident)
            records.append({
                "id": ident, "url": clean_path(page) + "#" + quote(ident),
                "title": " ".join(topic["title"]).strip(),
                "chapter": " ".join(parser.chapter).strip(),
                "text": " ".join(" ".join(topic["text"]).split()),
                "aliases": names, "preview": topic["preview"],
            })
    if seen != set(aliases):
        raise ValueError(f"{guide} alias/topic mismatch: " + ", ".join(sorted(set(aliases) ^ seen)))
    (out / f"data/{guide}-search.json").write_text(
        json.dumps(records, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


def check_mod_catalog(out):
    """The Browse mods page reads this generated snapshot; fail the build if it is malformed or its artwork is missing."""
    path = out / "data/custom-mods.generated.json"
    build_mod_catalog.validate_catalog(json.loads(path.read_text(encoding="utf-8")), art_root=out)


def build(out):
    files = collect_files()
    pages = {f for f in files if f.endswith(".html")}
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    (out / MARKER).write_text("Generated by build_site.py; safe to delete.\n", encoding="utf-8")

    for rel in files:
        source = ROOT / rel
        if rel not in pages:
            dest = out / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, dest)
            continue
        text = source.read_text(encoding="utf-8")
        dest = out / (rel if rel == NOT_FOUND else output_file(rel))
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(rewrite_page(text, rel, pages), encoding="utf-8", newline="")
        if rel != NOT_FOUND and output_file(rel) != rel:
            title = re.search(r"<title>(.*?)</title>", text, re.S)
            legacy = out / rel
            legacy.write_text(legacy_page(rel, title.group(1).strip() if title else "Dwemer Dynamics"),
                              encoding="utf-8", newline="")
    for old, new in MOVED.items():
        if old in pages or new not in pages:
            sys.exit("Moved page {} -> {} must not exist at the old path and must exist at the new one".format(old, new))
        title = re.search(r"<title>(.*?)</title>", (ROOT / new).read_text(encoding="utf-8"), re.S)
        forward = legacy_page(new, title.group(1).strip() if title else "Dwemer Dynamics")
        for dest in (out / output_file(old), out / old):
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(forward, encoding="utf-8", newline="")
    urls = "".join("  <url><loc>{}</loc></url>\n".format(html.escape(ORIGIN + clean_path(p)))
                   for p in sorted(pages - {NOT_FOUND}, key=clean_path))
    (out / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + "</urlset>\n", encoding="utf-8")
    (out / "robots.txt").write_text(
        "User-agent: *\nAllow: /\n\nSitemap: {}/sitemap.xml\n".format(ORIGIN), encoding="utf-8")
    build_guide_search(out, pages, "reign")
    build_guide_search(out, pages, "c3")
    check_mod_catalog(out)
    return pages


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(ROOT / "_site"), help="output directory (default: ./_site)")
    args = parser.parse_args()

    out = check_output(Path(args.out))
    pages = build(out)
    errors, missing_anchors = validate(out)
    for anchor in missing_anchors:
        print("warning: missing anchor " + anchor)
    for error in errors:
        print("error: " + error)
    print("Built {} pages into {}".format(len(pages), out))
    if errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
