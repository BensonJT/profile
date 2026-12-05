#!/usr/bin/env python3
"""Build sitemap.xml for the profile site from the HTML files in the repo.

The site is hand-built HTML, so the sitemap is generated from the files themselves:
  - every tracked or staged *.html page is a candidate;
  - skipped: pages marked <meta name="robots" content="noindex">, pages whose canonical points to
    another URL, and the working folders listed in EXCLUDE_DIRS;
  - <loc> is the page's canonical URL when it has one, else BASE + its path (index.html -> folder URL);
  - <lastmod> is today for a page with uncommitted changes (the pre-commit hook runs before the
    commit lands), otherwise the date of the last commit that touched it.

Run by githooks/pre-commit, so every commit (including the nightly pipeline's) keeps it current.
Manual run: python3 scripts/build-sitemap.py [--check]   (--check: exit 1 if sitemap.xml is stale)
Python 3 standard library only.
"""
from __future__ import annotations

import datetime as dt
import os
import re
import subprocess
import sys
from xml.sax.saxutils import escape

BASE = "https://bensonjt.github.io/profile/"
EXCLUDE_DIRS = ("node_modules/", "partials/", "scratch/", "proto/", "slides/", "tools/", "githooks/", ".claude/")
# The repo root from this file's location: inside a git hook, GIT_DIR/GIT_INDEX_FILE are set, and
# `git rev-parse --show-toplevel` run from scripts/ can come back empty.
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

NOINDEX_RE = re.compile(r"<meta\s[^>]*name=[\"']robots[\"'][^>]*content=[\"'][^\"']*noindex", re.I | re.S)
NOINDEX_RE2 = re.compile(r"<meta\s[^>]*content=[\"'][^\"']*noindex[^\"']*[\"'][^>]*name=[\"']robots[\"']", re.I | re.S)
CANON_RE = re.compile(r"<link\s[^>]*rel=[\"']canonical[\"'][^>]*>", re.I | re.S)
HREF_RE = re.compile(r"href=[\"']([^\"']+)[\"']", re.I)


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, cwd=ROOT).stdout


def candidates():
    tracked = set(git("ls-files", "*.html").split())
    staged_new = set(git("diff", "--cached", "--name-only", "--diff-filter=A", "--", "*.html").split())
    return sorted(f for f in tracked | staged_new
                  if not f.startswith(EXCLUDE_DIRS) and os.path.exists(os.path.join(ROOT, f)))


def page_url(path):
    if path == "index.html":
        return BASE
    if path.endswith("/index.html"):
        return BASE + path[: -len("index.html")]
    return BASE + path


def lastmod(path, dirty):
    if path in dirty:
        return dt.date.today().isoformat()
    return git("log", "-1", "--format=%cs", "--", path).strip() or dt.date.today().isoformat()


def build():
    dirty = set(git("diff", "--name-only", "HEAD", "--", "*.html").split()) | \
        set(git("diff", "--cached", "--name-only", "--", "*.html").split())
    entries, skipped = [], []
    for f in candidates():
        with open(os.path.join(ROOT, f), encoding="utf-8", errors="replace") as fh:
            head = fh.read(20000)  # robots meta and canonical live in <head>
        if NOINDEX_RE.search(head) or NOINDEX_RE2.search(head):
            skipped.append((f, "noindex"))
            continue
        url = page_url(f)
        m = CANON_RE.search(head)
        if m and HREF_RE.search(m.group(0)):
            canon = HREF_RE.search(m.group(0)).group(1)
            if canon.rstrip("/") != url.rstrip("/"):
                skipped.append((f, f"canonical -> {canon}"))
                continue
        entries.append((url, lastmod(f, dirty)))
    entries.sort(key=lambda e: (e[0] != BASE, e[0]))
    xml = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    xml += [f"  <url><loc>{escape(u)}</loc><lastmod>{d}</lastmod></url>" for u, d in entries]
    xml.append("</urlset>")
    return "\n".join(xml) + "\n", entries, skipped


def main():
    xml, entries, skipped = build()
    path = os.path.join(ROOT, "sitemap.xml")
    old = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
    if "--check" in sys.argv:
        sys.exit(0 if old == xml else f"sitemap.xml is stale: run python3 scripts/build-sitemap.py")
    if old != xml:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(xml)
    if "-v" in sys.argv or "--verbose" in sys.argv:
        print(f"sitemap.xml: {len(entries)} URLs; skipped {len(skipped)}:")
        for f, why in skipped:
            print(f"  {f}: {why}")


if __name__ == "__main__":
    main()
