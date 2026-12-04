#!/usr/bin/env python3
"""year-in-posts: scrape your own posts and turn a year of them into a slideshow.

  python yip.py scrape threads --handle yourname
  python yip.py scrape linkedin --handle your-profile-slug
  python yip.py scrape x --handle yourname
  python yip.py import linkedin ~/Downloads/Shares.csv
  python yip.py wrap threads --year 2026 --name "Your Name"
  python yip.py wrap threads linkedin x --year 2026
  python yip.py demo
"""

import argparse
import sys
import webbrowser
from datetime import datetime, timezone

from dotenv import load_dotenv

load_dotenv(override=True)  # a key in .env wins over a stale one in your shell

PLATFORMS = ["threads", "linkedin", "x"]


def cmd_scrape(a):
    from playwright.sync_api import sync_playwright

    from scrapers import linkedin, threads, x
    from scrapers.common import open_browser, save_posts

    mod = {"threads": threads, "linkedin": linkedin, "x": x}[a.platform]
    since = int(datetime(a.since, 1, 1, tzinfo=timezone.utc).timestamp()) if a.since else 0
    with sync_playwright() as pw:
        ctx, page = open_browser(pw, a.platform)
        try:
            posts = mod.scrape(page, a.handle, since_ts=since)
        finally:
            ctx.close()
    if not posts:
        sys.exit("No posts collected. Check the handle, and that you finished logging in.")
    save_posts(a.platform, posts)


def cmd_import(a):
    from importer import import_file
    from scrapers.common import save_posts

    save_posts(a.platform, import_file(a.platform, a.file))


def cmd_wrap(a):
    from wrap import build

    path = build(a.platforms, a.year, name=a.name, use_ai=not a.no_ai, out=a.out)
    if not a.no_open:
        webbrowser.open(path.resolve().as_uri())


def cmd_demo(a):
    """Build the slideshow from a made-up year, without touching data/."""
    import json
    from pathlib import Path

    from importer import import_file
    from wrap import build

    ex = Path(__file__).resolve().parent / "examples"
    posts = import_file("threads", ex / "sample-2026.csv")
    story = json.loads((ex / "sample-2026-story.json").read_text())
    path = build(["threads"], 2026, name="Asha Menon", posts=posts, story=story,
                 out=a.out or str(Path(__file__).resolve().parent / "output" / "demo-2026.html"))
    if not a.no_open:
        webbrowser.open(path.resolve().as_uri())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("scrape", help="collect your posts from a platform (opens a browser)")
    s.add_argument("platform", choices=PLATFORMS)
    s.add_argument("--handle", required=True,
                   help="your username (Threads/X) or profile slug from linkedin.com/in/<slug>")
    s.add_argument("--since", type=int, metavar="YEAR", help="stop once posts are older than this year")
    s.set_defaults(fn=cmd_scrape)

    i = sub.add_parser("import", help="load posts from a CSV/Excel file you already have")
    i.add_argument("platform", choices=PLATFORMS)
    i.add_argument("file")
    i.set_defaults(fn=cmd_import)

    w = sub.add_parser("wrap", help="build the slideshow")
    w.add_argument("platforms", nargs="+", choices=PLATFORMS)
    w.add_argument("--year", type=int, default=datetime.now().year)
    w.add_argument("--name", default="", help="shown on the opening slide")
    w.add_argument("--no-ai", action="store_true", help="pick posts by engagement instead of asking Claude")
    w.add_argument("--out", help="where to write the HTML file")
    w.add_argument("--no-open", action="store_true", help="don't open it in the browser")
    w.set_defaults(fn=cmd_wrap)

    d = sub.add_parser("demo", help="see a slideshow built from a made-up year")
    d.add_argument("--out", help="where to write the HTML file")
    d.add_argument("--no-open", action="store_true")
    d.set_defaults(fn=cmd_demo)

    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
