#!/usr/bin/env python3
"""Engine 1 -> Engine 2 Long-Form Documentary Outline Builder.

Consumes 2-5 archived text-only JSON dossiers from `research_archive/`
sharing a theme and emits a structured 8-12 minute YouTube documentary
outline, merged chronological timeline, stakeholder synthesis, and
deduplicated primary source list — with ZERO extra API credits.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
from pathlib import Path
from typing import Any


def _date_sort_key(item: dict[str, Any]) -> tuple[int, str]:
    iso = str(item.get("date_iso") or item.get("published_date_iso") or "")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", iso):
        return (0, iso)
    if re.fullmatch(r"\d{4}-\d{2}", iso):
        return (1, f"{iso}-01")
    if re.fullmatch(r"\d{4}", iso):
        return (2, f"{iso}-01-01")
    raw = str(item.get("date") or item.get("published_date") or "")
    m = re.search(r"\b(19\d{2}|20\d{2})\b", raw)
    if m:
        return (3, f"{m.group(1)}-01-01")
    return (9, "9999-99-99")


def build_outline(dossiers: list[dict[str, Any]], theme_title: str = "") -> dict[str, Any]:
    if not dossiers:
        raise ValueError("Provide at least 1 dossier JSON file (recommended: 2-5).")

    headlines = [str(d.get("headline") or "").strip() for d in dossiers if d.get("headline")]
    title = theme_title.strip() or (
        f"Deep Dive: {headlines[0]}" if len(headlines) == 1 else f"Connecting the Dots: {headlines[0][:60]} (+{len(headlines) - 1} more)"
    )

    # Deduplicated source ledger across all dossiers
    sources_map: dict[str, dict[str, Any]] = {}
    timeline_events: list[dict[str, Any]] = []
    all_claims: list[str] = []
    all_cutouts: list[dict[str, Any]] = []
    all_chains: list[str] = []
    all_limitations: list[str] = []
    tags: list[str] = []
    entities: list[str] = []

    for d in dossiers:
        nid = str(d.get("news_id") or "")
        for s in d.get("sources") or []:
            u = str(s.get("url") or "").strip()
            if not u:
                continue
            if u not in sources_map:
                sources_map[u] = {
                    "publisher": s.get("publisher", ""),
                    "title": s.get("title", ""),
                    "url": u,
                    "source_kind": s.get("source_kind", "WEB"),
                    "published_date": s.get("published_date") or s.get("date") or "Date unverified",
                    "published_date_iso": s.get("published_date_iso", ""),
                    "date_updated": s.get("date_updated", ""),
                    "from_dossiers": [nid] if nid else [],
                }
            elif nid and nid not in sources_map[u]["from_dossiers"]:
                sources_map[u]["from_dossiers"].append(nid)

            if s.get("published_date_iso") or (s.get("published_date") and "unverified" not in str(s.get("published_date")).lower()):
                timeline_events.append({
                    "date": s.get("published_date") or s.get("date") or "Date unverified",
                    "date_iso": s.get("published_date_iso", ""),
                    "event": s.get("title", "")[:140],
                    "source": s.get("publisher", ""),
                    "url": u,
                    "kind": s.get("source_kind", "WEB"),
                })

        for c in d.get("verified_claims") or d.get("claims") or []:
            txt = str(c).strip()
            if txt and txt not in all_claims:
                all_claims.append(txt)
        for q in d.get("cutout_quotes") or []:
            if isinstance(q, dict) and q.get("highlight_quote"):
                all_cutouts.append(q)
        for ch in d.get("cross_domain_chain") or []:
            txt = str(ch).strip()
            if txt and txt not in all_chains:
                all_chains.append(txt)
        for lim in d.get("limitations") or []:
            txt = str(lim).strip()
            if txt and txt not in all_limitations:
                all_limitations.append(txt)
        for tg in d.get("tags") or []:
            txt = str(tg).strip()
            if txt and txt not in tags:
                tags.append(txt)
        for en in d.get("entities") or []:
            txt = str(en).strip()
            if txt and txt not in entities:
                entities.append(txt)

    # Dedupe & sort chronological timeline
    seen_tl: set[tuple[str, str]] = set()
    timeline: list[dict[str, Any]] = []
    for ev in sorted(timeline_events, key=_date_sort_key):
        key = (ev["date"], ev["event"][:60].lower())
        if key in seen_tl:
            continue
        seen_tl.add(key)
        timeline.append(ev)

    # Build 6-act 8-12 minute documentary structure
    chapters = [
        {
            "act": 1,
            "time_range": "0:00–1:10",
            "title": "Cold Open — The Contradiction",
            "purpose": "Zeigarnik open loop connecting the sharpest verified anomaly across all dossiers.",
            "suggested_beats": headlines[:2] + all_claims[:2],
            "visual_template": "editorial_hook + comparison_bars",
        },
        {
            "act": 2,
            "time_range": "1:10–3:15",
            "title": "How We Got Here — Chronological Trail",
            "purpose": "Walk viewers through foundational reports vs recent updates with exact dates.",
            "suggested_beats": [f"{ev['date']}: {ev['event']} ({ev['source']})" for ev in timeline[:5]],
            "visual_template": "case_timeline + primary_cutouts",
        },
        {
            "act": 3,
            "time_range": "3:15–5:45",
            "title": "The Physical / Legal / Structural Mechanism",
            "purpose": "Second-order breakdown tracing Trigger -> Constraint -> Shift -> Outcome.",
            "suggested_beats": all_chains[:6] or all_claims[2:6],
            "visual_template": "flowchart + real_pdf_cutouts",
        },
        {
            "act": 4,
            "time_range": "5:45–8:00",
            "title": "Incentives & Power Map",
            "purpose": "Who bears the cost, who controls the bottleneck, who captures margin/pricing power.",
            "suggested_beats": [f"Key entities: {', '.join(entities[:8])}"] + all_claims[4:8],
            "visual_template": "stakeholder_map",
        },
        {
            "act": 5,
            "time_range": "8:00–9:45",
            "title": "Counter-Evidence, Caveats & What Could Break the Thesis",
            "purpose": "Honest epistemic humility separating actuals from forecasts and single-source claims.",
            "suggested_beats": all_limitations[:5] or ["Verify primary disclosures against updated regulatory filings."],
            "visual_template": "analogy_card + risk_callout",
        },
        {
            "act": 6,
            "time_range": "9:45–11:15",
            "title": "Operator Leverage & Closing Question",
            "purpose": "Actionable mental model + thought-provoking debate prompt driving comments.",
            "suggested_beats": [
                f"Synthesized across {len(dossiers)} Engine 1 dossier(s) and {len(sources_map)} unique source(s).",
                "Invite viewers to inspect linked primary PDFs/filings in the description.",
            ],
            "visual_template": "closing_stamp",
        },
    ]

    return {
        "schema": "engine2_outline_v1",
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "working_title": title,
        "target_duration": "9–11 minutes (16:9 long-form documentary)",
        "tavily_extra_credits_used": 0,
        "input_dossiers": [
            {
                "news_id": d.get("news_id", ""),
                "headline": d.get("headline", ""),
                "pillar_id": d.get("pillar_id"),
                "visual_theme": d.get("visual_theme", ""),
            }
            for d in dossiers
        ],
        "entities": entities[:20],
        "tags": tags[:15],
        "chapters": chapters,
        "merged_timeline": timeline[:20],
        "key_cutout_quotes": all_cutouts[:10],
        "verified_claims": all_claims[:24],
        "caveats_and_limitations": all_limitations[:12],
        "sources": list(sources_map.values()),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build an 8-12 min Engine 2 documentary outline from 2-5 archived JSON dossiers.")
    parser.add_argument("dossiers", nargs="+", type=Path, help="Paths to research_archive/*.json files")
    parser.add_argument("--title", type=str, default="", help="Optional working title")
    parser.add_argument("--output", type=Path, default=None, help="Write JSON outline to path (default stdout)")
    args = parser.parse_args()

    loaded = [json.loads(p.read_text(encoding="utf-8")) for p in args.dossiers[:5]]
    outline = build_outline(loaded, theme_title=args.title)
    text = json.dumps(outline, indent=2, ensure_ascii=False)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
        print(f"Wrote Engine 2 outline ({len(outline['chapters'])} acts, {len(outline['sources'])} sources, 0 extra credits) -> {args.output}")
    else:
        print(text)


if __name__ == "__main__":
    main()
