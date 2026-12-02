#!/usr/bin/env python3
"""
hobbuy-blog.github.io ポータル側の index.html に追加された公開リンクを検出し、
既存の sitemap-portal.xml に追記するスクリプト。
（/hobbuying/ 配下は別リポジトリの sitemap.xml で管理するため除外）
"""

import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse, urljoin

ROOT_DIR = Path(__file__).resolve().parent.parent
BASE_URL = "https://hobbuy-blog.github.io"
INDEX_HTML_PATH = ROOT_DIR / "index.html"
SITEMAP_PATH = ROOT_DIR / "sitemap-portal.xml"

JST = timezone(timedelta(hours=9))

EXCLUDE_PATHS = {
    "",
    "index.html",
}


class LinkExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            for k, v in attrs:
                if k == "href" and v:
                    self.hrefs.append(v.strip())


def xml_escape(s: str) -> str:
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )


def load_existing_sitemap():
    entries = {}
    if not SITEMAP_PATH.exists():
        # 初回実行時はトップページをデフォルト登録
        entries[f"{BASE_URL}/"] = {
            "lastmod": datetime.now(JST).strftime("%Y-%m-%d"),
            "changefreq": "weekly",
            "priority": "1.0000",
        }
        return entries

    tree = ET.parse(SITEMAP_PATH)
    root = tree.getroot()
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}

    for url_elem in root.findall("sm:url", ns):
        loc_elem = url_elem.find("sm:loc", ns)
        if loc_elem is None or not loc_elem.text:
            continue
        loc = loc_elem.text.strip()
        lastmod_elem = url_elem.find("sm:lastmod", ns)
        changefreq_elem = url_elem.find("sm:changefreq", ns)
        priority_elem = url_elem.find("sm:priority", ns)

        entries[loc] = {
            "lastmod": (lastmod_elem.text or "").strip() if lastmod_elem is not None else "",
            "changefreq": (changefreq_elem.text or "").strip() if changefreq_elem is not None else "monthly",
            "priority": (priority_elem.text or "").strip() if priority_elem is not None else "0.8000",
        }
    return entries


def extract_portal_links():
    if not INDEX_HTML_PATH.exists():
        return []

    html_text = INDEX_HTML_PATH.read_text(encoding="utf-8", errors="ignore")
    extractor = LinkExtractor()
    extractor.feed(html_text)

    rel_paths = []
    seen = set()
    base_with_slash = BASE_URL.rstrip("/") + "/"

    for href in extractor.hrefs:
        if href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        full_url = urljoin(base_with_slash, href)
        parsed = urlparse(full_url)

        if parsed.scheme != "https" or parsed.netloc != "hobbuy-blog.github.io":
            continue

        rel_path = parsed.path.lstrip("/")
        # サブプロジェクト（hobbuying/ 等）はそれぞれのサイトマップに任せるため除外
        if rel_path.startswith("hobbuying/") or rel_path == "hobbuying":
            continue
        if rel_path in EXCLUDE_PATHS or not rel_path.endswith(".html"):
            continue

        if not (ROOT_DIR / rel_path).exists():
            continue

        if rel_path not in seen:
            seen.add(rel_path)
            rel_paths.append(rel_path)

    return rel_paths


def save_sitemap(entries: dict):
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for loc, meta in entries.items():
        lines.append("  <url>")
        lines.append(f"    <loc>{xml_escape(loc)}</loc>")
        if meta.get("lastmod"):
            lines.append(f"    <lastmod>{xml_escape(meta['lastmod'])}</lastmod>")
        if meta.get("changefreq"):
            lines.append(f"    <changefreq>{xml_escape(meta['changefreq'])}</changefreq>")
        if meta.get("priority"):
            lines.append(f"    <priority>{xml_escape(meta['priority'])}</priority>")
        lines.append("  </url>")
    lines.append("</urlset>")
    SITEMAP_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    entries = load_existing_sitemap()
    portal_links = extract_portal_links()
    today_iso = datetime.now(JST).strftime("%Y-%m-%d")

    added = 0
    for rel_path in portal_links:
        loc = f"{BASE_URL}/{rel_path}"
        if loc not in entries:
            entries[loc] = {
                "lastmod": today_iso,
                "changefreq": "monthly",
                "priority": "0.8000",
            }
            added += 1
            print(f"[ADD] {loc}")

    save_sitemap(entries)
    print(f"[OK] sitemap-portal.xml を更新しました（新規: {added} 件 / 全 {len(entries)} URL）")


if __name__ == "__main__":
    main()
