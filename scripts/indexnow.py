#!/usr/bin/env python3
"""Tell search engines (Bing, Yandex, Seznam, Naver and the others in IndexNow) which pages changed.

Run by .github/workflows/indexnow.yml after each push to main, once GitHub Pages has published that push.
Which pages changed comes from data/site.json, not from file diffs: a page is sent when its content
fingerprint (content_sha, kept by scripts/build-seo.py) changed between the two commits, when it is new,
or when its index flag flipped (so a page going noindex is recrawled and dropped). Stamping alone never
changes a fingerprint, so a site-wide footer edit does not resubmit every page.

The key (identity.indexnow_key) is public by design: the file <key>.txt at the site root proves the site
is ours. Standard library only.

    python3 scripts/indexnow.py BEFORE AFTER [--dry-run]   # pages changed between two commits
    python3 scripts/indexnow.py --all [--dry-run]           # every indexed page (first submission)
"""
import json
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENDPOINT = "https://api.indexnow.org/indexnow"
ZERO = "0" * 40


def registry(commit=None):
    if commit is None:
        return json.loads((ROOT / "data" / "site.json").read_text(encoding="utf-8"))
    res = subprocess.run(["git", "-C", str(ROOT), "show", commit + ":data/site.json"], capture_output=True, text=True)
    return json.loads(res.stdout) if res.returncode == 0 else {"pages": {}}


def url_of(base, path):
    return base + (path[: -len("index.html")] if path.endswith("index.html") else path)


def changed(before, after):
    old, new = before.get("pages", {}), after.get("pages", {})
    out = []
    for path in sorted(set(old) | set(new)):
        a, b = old.get(path, {}), new.get(path, {})
        was, now = bool(a.get("index")), bool(b.get("index"))
        if (now and a.get("content_sha") != b.get("content_sha")) or was != now or (was and not b):
            out.append(path)
    return out


def submit(site, paths, dry):
    ident = site["identity"]
    base, key = ident["base"], ident["indexnow_key"]
    host = base.split("/")[2]
    urls = [url_of(base, p) for p in paths]
    if not urls:
        print("indexnow: nothing changed")
        return 0
    body = {"host": host, "key": key, "keyLocation": base + key + ".txt", "urlList": urls}
    print("indexnow: %d URL(s)%s" % (len(urls), " (dry run)" if dry else ""))
    for u in urls:
        print("  " + u)
    if dry:
        return 0
    req = urllib.request.Request(ENDPOINT, data=json.dumps(body).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json; charset=utf-8"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            print("indexnow: HTTP %d accepted" % r.status)
            return 0
    except urllib.error.HTTPError as e:
        # 403 key not found or wrong, 422 URL outside the host or key location, 429 too many requests
        print("indexnow: HTTP %d %s" % (e.code, e.read().decode("utf-8", "replace")[:300]), file=sys.stderr)
        return 1


def main(argv):
    dry = "--dry-run" in argv
    args = [a for a in argv if not a.startswith("--")]
    after = registry()
    if "--all" in argv:
        paths = [p for p, v in after["pages"].items() if v.get("index") and v.get("type") != "redirect"]
    elif len(args) == 2:
        before_sha, after_sha = args
        if before_sha == ZERO:
            print("indexnow: first push of the branch; use --all by hand if needed")
            return 0
        paths = changed(registry(before_sha), registry(after_sha))
    else:
        print(__doc__)
        return 2
    return submit(after, paths, dry)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
