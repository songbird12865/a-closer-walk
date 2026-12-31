#!/usr/bin/env python3
"""Restore distinct Jamestown routes in the A Closer Walk website."""
import hashlib
import os
import re
import shutil
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(__file__).resolve().parent / "jamestown-routing-data"
BASE = "https://acloserwalk.org/jamestown/"
PAGES = [
    ("marketing.html", "jamestown/index.html", "The Jamestown Mysteries", BASE),
    ("app-support.html", "jamestown/support/index.html", "App Support", BASE+"support/"),
    ("privacy-policy.html", "jamestown/privacy/index.html", "Privacy Policy", BASE+"privacy/"),
]

class Page(HTMLParser):
    def __init__(self, raw):
        super().__init__(convert_charrefs=True)
        self.headings = []; self.current = None; self.canonical = []; self.links = []
        self.feed(raw.decode("utf-8-sig"))
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "h1": self.current = []
        if tag == "link" and attrs.get("rel") == "canonical": self.canonical.append(attrs.get("href"))
        if tag == "a": self.links.append(attrs.get("href"))
    def handle_data(self, data):
        if self.current is not None: self.current.append(data)
    def handle_endtag(self, tag):
        if tag == "h1" and self.current is not None:
            self.headings.append(" ".join("".join(self.current).split())); self.current = None

def valid(raw, heading, url):
    try:
        p = Page(raw)
        return p.headings == [heading] and p.canonical == [url] and all(
            link in p.links for link in ("/jamestown/", "/jamestown/support/", "/jamestown/privacy/"))
    except (UnicodeError, ValueError):
        return False

def atomic(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tjm-")
    try:
        with os.fdopen(fd, "wb") as f: f.write(content)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def main():
    if not (ROOT/"apps.html").is_file() or not (ROOT/"index.html").is_file():
        raise ValueError("Extract the entire ZIP into the A-Closer-Walk WEBSITE project (the folder containing apps.html and index.html), not the game project.")
    plan = {}
    for source, target, heading, url in PAGES:
        raw = (DATA/source).read_bytes()
        if not valid(raw, heading, url): raise ValueError("Invalid repair source: " + source)
        dest = ROOT/target
        # Install the intended home page. Keep valid support/privacy pages and any user edits.
        if source == "marketing.html" or not dest.is_file() or not valid(dest.read_bytes(), heading, url):
            plan[dest] = raw
    for source in [DATA/"style.css", *sorted((DATA/"images").glob("*.webp"))]:
        rel = source.relative_to(DATA)
        dest = ROOT/"jamestown"/rel
        # Preserve live styling and image edits, but reinstall absent assets.
        if not dest.is_file() or dest.stat().st_size == 0: plan[dest] = source.read_bytes()
    # Correct only the specific Explore link if its href differs.
    apps = ROOT/"apps.html"
    raw_apps = apps.read_bytes()
    apps_text = raw_apps.decode("utf-8")
    pattern = re.compile(r'(<a\b[^>]*?\bhref\s*=\s*)(["\'])([^"\']*)\2([^>]*>\s*Explore\s+The\s+Jamestown\s+Mysteries\b[^<]*</a>)', re.I)
    found = list(pattern.finditer(apps_text))
    if len(found) != 1:
        raise ValueError("Could not identify exactly one Explore The Jamestown Mysteries link in apps.html. No files changed.")
    fixed = pattern.sub(lambda m: m[1]+m[2]+"/jamestown/"+m[2]+m[4], apps_text)
    if fixed != apps_text: plan[apps] = fixed.encode("utf-8")
    planned = [(p, p.read_bytes() if p.is_file() else None, raw) for p, raw in plan.items()]
    planned = [(p, old, raw) for p, old, raw in planned if old != raw]
    backup = ROOT/".tjm-site-routing-repair-backup"
    if planned: atomic(backup/".gitignore", b"*\n")
    for p, old, _ in planned:
        if old is not None:
            b = backup / p.relative_to(ROOT)
            b = b.with_name(b.name+"."+hashlib.sha256(old).hexdigest()[:16]+".bak")
            if b.exists() and b.read_bytes() != old: raise ValueError("Backup conflict")
            if not b.exists(): atomic(b, old)
    applied = []
    try:
        for p, old, raw in planned:
            if (p.read_bytes() if p.is_file() else None) != old: raise ValueError("File changed during repair: "+str(p))
            atomic(p, raw); applied.append((p, old))
        for _, target, heading, url in PAGES:
            if not valid((ROOT/target).read_bytes(), heading, url): raise ValueError("Verification failed: "+target)
            print(f"Verified {target}: {heading} -> {url}")
        assert pattern.search(apps.read_text(encoding="utf-8"))[3] == "/jamestown/"
    except BaseException:
        for p, old in reversed(applied):
            if old is None: p.unlink()
            else: atomic(p, old)
        raise
    print(f"SUCCESS: {len(planned)} files repaired. Explore link verified.")
    print("Commit and push the changes in the A-Closer-Walk website project, then verify the live URLs.")
    if planned: print("Backups:", backup)

if __name__ == "__main__":
    try: main()
    except (OSError, ValueError, UnicodeError, AssertionError) as exc:
        print("Repair stopped:", exc); sys.exit(1)
