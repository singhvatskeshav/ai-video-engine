#!/usr/bin/env python3
"""Zero-credit Official RSS Topic Radar for Engine 1 v4.

Fetches public Indian regulatory/policy feeds gracefully before spending
Tavily discovery credits on scheduled/auto runs:
- PIB Press Releases: https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=1
- SEBI Circulars/Releases/Orders: https://www.sebi.gov.in/sebirss.xml
- RBI feeds: dynamically discovers active XML links from https://rbi.org.in/Scripts/rss.aspx
  (never invents unverified URLs).

Gracefully skips any feed that times out, blocks requests, or returns invalid XML.
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import xml.etree.ElementTree as ET
from typing import Any
from urllib.parse import urljoin, urlparse

import requests

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

STATIC_FEEDS = [
    {
        "source": "PIB",
        "url": "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=1",
        "kind": "NEWS",
    },
    {
        "source": "SEBI",
        "url": "https://www.sebi.gov.in/sebirss.xml",
        "kind": "POLICY",
    },
]
RBI_INDEX_URL = "https://rbi.org.in/Scripts/rss.aspx"

PILLAR_KEYWORDS: dict[int, tuple[str, ...]] = {
    1: (
        "power", "grid", "energy", "semiconductor", "chip", "data centre", "data center",
        "telecom", "spectrum", "satellite", "defence", "infrastructure", "supply chain",
        "policy", "regulation", "circular", "ministry", "ai ", "artificial intelligence",
        "tariff", "export", "import", "port", "logistics", "rail", "solar", "battery", "mineral",
    ),
    2: (
        "bank", "rbi", "sebi", "market", "capital", "credit", "nbfc", "fintech", "ipo",
        "mutual fund", "bond", "liquidity", "inflation", "gdp", "gst", "corporate",
        "insolvency", "margin", "manufacturing", "msme", "investor", "rupee", "forex",
        "repo", "subsidy", "tax", "compliance", "circular", "disclosure",
    ),
    3: (
        "education", "skill", "employment", "research", "study", "digital", "privacy",
        "behaviour", "behavior", "consumer", "survey", "health", "youth", "workforce",
        "productivity", "governance", "transparency", "bias", "decision", "safety",
    ),
}


def _strip_tags(text: str) -> str:
    cleaned = re.sub(r"<[^>]+>", " ", html.unescape(str(text or "")))
    return re.sub(r"\s+", " ", cleaned).strip()


def _parse_rss_xml(xml_bytes: bytes, source_name: str, feed_url: str, max_items: int = 8) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    root = ET.fromstring(xml_bytes)

    # Support both RSS 2.0 (<item>) and Atom (<entry>)
    rss_items = root.findall(".//item")
    if rss_items:
        for el in rss_items[:max_items]:
            title = _strip_tags(el.findtext("title") or "")
            link = (el.findtext("link") or "").strip()
            pub = (el.findtext("pubDate") or "").strip()
            desc = _strip_tags(el.findtext("description") or "")[:360]
            if title and link.startswith("http"):
                items.append({
                    "source": source_name,
                    "feed_url": feed_url,
                    "title": title[:220],
                    "url": link[:800],
                    "published_raw": pub[:80],
                    "summary": desc,
                })
        return items

    ns = {"atom": "http://www.w3.org/2005/Atom"}
    for el in root.findall(".//atom:entry", ns)[:max_items]:
        title = _strip_tags(el.findtext("atom:title", "", ns))
        link_el = el.find("atom:link", ns)
        link = (link_el.get("href") if link_el is not None else "") or ""
        pub = (el.findtext("atom:updated", "", ns) or el.findtext("atom:published", "", ns)).strip()
        desc = _strip_tags(el.findtext("atom:summary", "", ns))[:360]
        if title and link.startswith("http"):
            items.append({
                "source": source_name,
                "feed_url": feed_url,
                "title": title[:220],
                "url": link[:800],
                "published_raw": pub[:80],
                "summary": desc,
            })
    return items


def discover_rbi_rss_links(timeout: int = 8, max_links: int = 2) -> list[dict[str, str]]:
    """Discover active XML RSS links directly from RBI's official RSS index page."""
    try:
        resp = requests.get(
            RBI_INDEX_URL,
            headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml"},
            timeout=timeout,
        )
        if not resp.ok:
            print(f"topic_radar: RBI index skipped (HTTP {resp.status_code})")
            return []
        raw_links = re.findall(r'href=["\']([^"\']*\.xml[^"\']*)["\']', resp.text, flags=re.IGNORECASE)
        feeds: list[dict[str, str]] = []
        seen: set[str] = set()
        for href in raw_links:
            full = urljoin(RBI_INDEX_URL, html.unescape(href.strip()))
            host = urlparse(full).netloc.lower()
            if not host.endswith("rbi.org.in") or full in seen:
                continue
            seen.add(full)
            feeds.append({"source": "RBI", "url": full, "kind": "POLICY"})
            if len(feeds) >= max_links:
                break
        return feeds
    except Exception as exc:
        print(f"topic_radar: RBI discovery skipped ({exc.__class__.__name__})")
        return []


def score_item_for_pillar(item: dict[str, Any], pillar_id: int) -> int:
    blob = f" {item.get('title', '')} {item.get('summary', '')} ".lower()
    kws = PILLAR_KEYWORDS.get(pillar_id, PILLAR_KEYWORDS[1])
    score = sum(2 if kw in item.get("title", "").lower() else 1 for kw in kws if kw in blob)
    # Slight boost for crisp institutional filings/circulars/press releases
    if any(t in blob for t in ("circular", "notification", "report", "framework", "guidelines", "press release", "crore", "gw", "mw", "%")):
        score += 2
    return score


def fetch_official_radar(
    pillar_id: int = 1,
    *,
    timeout: int = 8,
    max_items_per_feed: int = 8,
    max_results: int = 10,
    include_rbi: bool = True,
) -> dict[str, Any]:
    """Fetch official RSS items without throwing on network/XML issues."""
    feeds = list(STATIC_FEEDS)
    if include_rbi:
        feeds.extend(discover_rbi_rss_links(timeout=timeout, max_links=2))

    collected: list[dict[str, Any]] = []
    status: list[dict[str, Any]] = []

    for feed in feeds:
        url = feed["url"]
        name = feed["source"]
        try:
            resp = requests.get(
                url,
                headers={"User-Agent": USER_AGENT, "Accept": "application/rss+xml, application/xml, text/xml"},
                timeout=timeout,
            )
            if not resp.ok:
                status.append({"source": name, "url": url, "ok": False, "error": f"HTTP {resp.status_code}"})
                continue
            body = resp.content.lstrip()
            if not body.startswith(b"<"):
                status.append({"source": name, "url": url, "ok": False, "error": "non-XML payload"})
                continue
            parsed = _parse_rss_xml(body, name, url, max_items=max_items_per_feed)
            for it in parsed:
                it["score"] = score_item_for_pillar(it, pillar_id)
            collected.extend(parsed)
            status.append({"source": name, "url": url, "ok": True, "count": len(parsed)})
        except ET.ParseError:
            status.append({"source": name, "url": url, "ok": False, "error": "invalid XML"})
        except Exception as exc:
            status.append({"source": name, "url": url, "ok": False, "error": exc.__class__.__name__})

    seen_urls: set[str] = set()
    unique: list[dict[str, Any]] = []
    for it in sorted(collected, key=lambda x: x.get("score", 0), reverse=True):
        u = str(it.get("url") or "")
        if not u or u in seen_urls:
            continue
        seen_urls.add(u)
        unique.append(it)

    return {
        "fetched_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "pillar_id": pillar_id,
        "feeds_checked": status,
        "items": unique[:max_results],
        "tavily_credits_used": 0,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Zero-credit official RSS topic radar (PIB, SEBI, RBI).")
    parser.add_argument("--pillar", type=int, default=1, choices=[1, 2, 3])
    parser.add_argument("--timeout", type=int, default=8)
    parser.add_argument("--max-results", type=int, default=10)
    parser.add_argument("--no-rbi", action="store_true")
    parser.add_argument("--dry-run", action="store_true", help="Print structured summary without failing on network errors")
    parser.add_argument("--out", type=str, default="")
    args = parser.parse_args()

    result = fetch_official_radar(
        pillar_id=args.pillar,
        timeout=args.timeout,
        max_results=args.max_results,
        include_rbi=not args.no_rbi,
    )
    rendered = json.dumps(result, indent=2, ensure_ascii=False)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(rendered)
    if args.dry_run:
        ok_feeds = sum(1 for f in result["feeds_checked"] if f.get("ok"))
        print(f"topic_radar dry-run: {ok_feeds}/{len(result['feeds_checked'])} feeds reachable | {len(result['items'])} items | 0 Tavily credits")
        for it in result["items"][:5]:
            print(f"  [{it['source']}] (score={it.get('score', 0)}) {it['title'][:90]}")
    else:
        print(rendered)


if __name__ == "__main__":
    main()
