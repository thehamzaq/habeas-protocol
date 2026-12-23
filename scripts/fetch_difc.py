#!/usr/bin/env python3
"""Download DIFC Courts judgments to data/raw/judgments/.

The DIFC site was rebuilt in 2026. Its old listing and the
/rules-decisions/judgments-orders/... addresses are gone, so this script reads
the sitemap and takes the newest orders. Consequences:

  - It does not rebuild the April 2026 pull behind the 32 scored entries.
    `link` in data/judgments.json has a working address for 30 of them (24 on
    the live site, 6 at the Internet Archive).
  - New addresses end in an id that says nothing about the case, so files are
    named <date>_<id>.html.

Files already on disk are skipped. Exits 1 if the sitemap lists no orders or
any download fails.

Usage: python3 scripts/fetch_difc.py [how_many, default 40]
"""
import re
import sys
import time
import urllib.request
from pathlib import Path

UA = "Mozilla/5.0 (compatible; habeas-spike/0.1)"
SITEMAP = "https://www.difccourts.ae/sitemap.xml"
OUT = Path(__file__).resolve().parent.parent / "data" / "raw" / "judgments"
ORDER = re.compile(
    r"<loc>(https://www\.difccourts\.ae/rules-and-decisions/judgements-orders"
    r"/(\d{4})/(\d{2})/(\d{2})/([A-Za-z0-9-]+))/?</loc>"
)


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def newest_orders(sitemap, limit):
    """[(url, filename)], newest first."""
    found = {(y, m, d, slug): url for url, y, m, d, slug in ORDER.findall(sitemap)}
    return [(found[k], f"{'-'.join(k[:3])}_{k[3]}.html")
            for k in sorted(found, reverse=True)[:limit]]


def main():
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    orders = newest_orders(get(SITEMAP).decode("utf-8"), limit)
    if not orders:
        sys.exit(f"No orders found in {SITEMAP}: the site layout has changed again.")
    OUT.mkdir(parents=True, exist_ok=True)
    failed = 0
    for url, name in orders:
        dest = OUT / name
        if dest.exists():
            continue
        try:
            data = get(url)
        except OSError as e:
            failed += 1
            print(f"FAIL {url}: {e}", file=sys.stderr)
            continue
        tmp = dest.with_suffix(".tmp")
        tmp.write_bytes(data)
        tmp.replace(dest)
        print(f"saved {name}")
        time.sleep(0.5)
    if failed:
        sys.exit(f"{failed} of {len(orders)} downloads failed; run again to retry them.")


if __name__ == "__main__":
    main()
