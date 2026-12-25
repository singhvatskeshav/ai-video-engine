#!/usr/bin/env python3
"""Unit & regression tests for Engine 1 v5.4.1 + Official Domain Routing Addendum."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import data_inspector as di
import deep_research as dr


class FakeResponse:
    def __init__(self, status_code: int, payload: dict | None = None, text: str = ""):
        self.status_code = status_code
        self.ok = 200 <= status_code < 300
        self._payload = payload or {}
        self.text = text or json.dumps(self._payload)

    def json(self) -> dict:
        return self._payload


def _sample_run19_draft() -> dict:
    return {
        "niche": "capital_code",
        "domain": "THE CAPITAL CODE",
        "pillar_id": 2,
        "editorial": {
            "headline": "Indian IT Profits Stay Steady While Fresher Hiring Shrinks",
            "summary": "Indian IT firms report steady profits and heavy AI spending while fresher hiring falls.",
            "why_it_matters": "Entry-level roles are shrinking as automation absorbs routine work.",
            "future_outlook": "Track FY27 campus intake and AI revenue disclosures.",
        },
        "event": {"entities": ["TCS", "Infosys", "ICRIER", "Naukri"]},
        "narrative_trap": "",
        "signal": "",
        "untangled_reality": "",
        "tactical_teaching": None,
        "execution_move_24h": "",
        "comparison_rows": [],
        "viewer_takeaway_6_12m": "",
        "cross_domain_chain": [
            "Global clients demand AI-first delivery.",
            "Routine coding and testing get automated.",
            "Companies protect margins with smaller fresher intakes.",
        ],
        "verification": {
            "verified_claims": [
                "ICRIER survey of 651 IT firms found 65% reported hiring shifts after AI adoption.",
                "Naukri Job Speak index showed AI/ML roles growing 20% YoY while IT services fell 5%.",
            ],
            "contradictions": [],
            "limitations_and_uncertainty": ["Survey reflects management expectations."],
        },
        "verified_excerpts": [
            {
                "publisher": "youtube.com",
                "published_date": "29 Nov 2026",
                "url": "https://www.youtube.com/watch?v=VyrIpmx04Hk",
                "highlight_quote": "Fresher hiring fell",
                "highlight_phrase": "hiring fell",
            },
            {
                "publisher": "dev.to",
                "published_date": "13 Dec 2026",
                "url": "https://dev.to/shamuddin/ai-hiring-flat-1d6a",
                "highlight_quote": "AI/ML hiring up 20%",
                "highlight_phrase": "up 20%",
            },
            {
                "publisher": "reuters.com",
                "published_date": "20 Dec 2026",
                "url": "https://www.reuters.com/technology/india-it-ai-2026",
                "highlight_quote": "Indian IT firms balance AI capex with cautious hiring.",
                "highlight_phrase": "cautious hiring",
            },
        ],
        "video_script": [
            {
                "scene": 1,
                "spoken_display": "Indian IT companies profit kama rahi hain, par fresher jobs kam kyun hain?",
                "spoken_text": "Indian IT companies profit kama rahi hain, par fresher jobs kam kyun hain?",
                "article_cutout": {
                    "show": True,
                    "source_id": "1",
                    "publisher": "youtube.com",
                    "url": "https://www.youtube.com/watch?v=VyrIpmx04Hk",
                    "highlight_quote": "bad cutout",
                },
            },
            {
                "scene": 2,
                "spoken_display": "ICRIER survey mein 65% firms ne AI ke baad hiring shift dikhaya.",
                "spoken_text": "ICRIER survey mein 65% firms ne AI ke baad hiring shift dikhaya.",
                "article_cutout": {
                    "show": True,
                    "source_id": "3",
                    "publisher": "reuters.com",
                    "url": "https://www.reuters.com/technology/india-it-ai-2026",
                    "highlight_quote": "Indian IT firms balance AI capex with cautious hiring.",
                },
            },
            {
                "scene": 3,
                "spoken_display": "Routine coding automation se entry-level pipeline patla ho gaya hai.",
                "spoken_text": "Routine coding automation se entry-level pipeline patla ho gaya hai.",
                "article_cutout": {
                    "show": True,
                    "source_id": "2",
                    "publisher": "dev.to",
                    "url": "https://dev.to/shamuddin/ai-hiring-flat-1d6a",
                    "highlight_quote": "dev cutout",
                },
            },
            {
                "scene": 4,
                "spoken_display": "Aapko AI workflow skills pe shift hona chahiye.",
                "spoken_text": "Aapko AI workflow skills pe shift hona chahiye.",
                "article_cutout": {"show": False},
            },
            {
                "scene": 5,
                "spoken_display": "Aap kya choose karoge — 'SAFE' ya 'BUILD'?",
                "spoken_text": "Aap kya choose karoge — 'SAFE' ya 'BUILD'?",
                "article_cutout": {"show": False},
            },
        ],
        "social_metadata": {"pinned_comment": "BUILD"},
    }


def _sample_sources() -> list[dict]:
    return [
        {
            "source_id": "1",
            "source_kind": "VIDEO",
            "publisher": "youtube.com",
            "title": "YT recap",
            "url": "https://www.youtube.com/watch?v=VyrIpmx04Hk",
            "published_date": "29 Nov 2026",
            "authority_score": -8,
            "excerpt": "YT video snippet",
        },
        {
            "source_id": "2",
            "source_kind": "NEWS",
            "publisher": "dev.to",
            "title": "Dev.to blog",
            "url": "https://dev.to/shamuddin/ai-hiring-flat-1d6a",
            "published_date": "13 Dec 2026",
            "authority_score": -8,
            "excerpt": "AI/ML hiring up 20%",
        },
        {
            "source_id": "3",
            "source_kind": "NEWS",
            "publisher": "reuters.com",
            "title": "India IT AI spending vs hiring",
            "url": "https://www.reuters.com/technology/india-it-ai-2026",
            "published_date": "20 Dec 2026",
            "authority_score": 5,
            "excerpt": "Indian IT firms balance AI capex with cautious hiring.",
        },
    ]


class TestTavilyRoutingAndDomainResolver(unittest.TestCase):
    def test_query1_forces_tier1_include_domains_and_query2_expands_excludes(self) -> None:
        calls: list[tuple[str, dict]] = []

        def fake_call_worker(origin, token, step, payload, timeout=120):
            calls.append((step, payload))
            if step == "gemini":
                return {
                    "ok": True,
                    "parsed": {
                        "query_1_current": "Indian IT AI spending profit 2026 fresher hiring",
                        "query_2_counter": "Indian IT layoffs 2023 2025 baseline counter evidence",
                        "target_official_domains": [],
                    },
                }
            if step == "tavily-search":
                # Return a mix of weak scrapers + 2 Tier-1 hits so Credit 3 fallback isn't needed
                if len([c for c in calls if c[0] == "tavily-search"]) == 1:
                    return {
                        "ok": True,
                        "usage_credits": 1,
                        "results": [
                            {"title": "Scraper", "url": "https://murtimall.com/it", "published_date": "2026-12-01", "excerpt": "x" * 700},
                            {"title": "YT", "url": "https://www.youtube.com/watch?v=abc12345678", "published_date": "2026-12-02", "excerpt": "x" * 700},
                            {"title": "Reuters IT", "url": "https://www.reuters.com/tech/india-it", "published_date": "2026-12-10", "excerpt": "r" * 700},
                            {"title": "ET IT", "url": "https://economictimes.indiatimes.com/it/ai-2026", "published_date": "2026-12-12", "excerpt": "e" * 700},
                        ],
                    }
                return {
                    "ok": True,
                    "usage_credits": 1,
                    "results": [
                        {"title": "Dev.to", "url": "https://dev.to/post", "published_date": "2025-05-01", "excerpt": "d"},
                        {"title": "Satpuda", "url": "https://satpudametro.com/post", "published_date": "2025-04-01", "excerpt": "s"},
                        {"title": "Mint Baseline", "url": "https://www.livemint.com/tech/baseline-2024", "published_date": "2024-08-01", "excerpt": "m" * 700},
                    ],
                }
            raise AssertionError(f"Unexpected step: {step}")

        job = {"creation_mode": "guided", "topic": "Indian IT AI spending 2026 fresher hiring", "source_urls": []}
        recency = {"mode": "news", "tavily_topic": "news", "filter_by_published_date": True, "label": "News"}

        with (
            patch.object(dr, "call_worker", side_effect=fake_call_worker),
            patch.object(dr, "extract_verified_source_date", side_effect=lambda it, **kw: {**it, "publisher": it.get("publisher") or dr._normalize_domain(it.get("url", "")), "date_status": "verified", "date_layer": "tavily_metadata", "source_kind": "NEWS", "date_updated": ""}),
        ):
            sources, credits, official = dr.gather_multiplatform_sources("https://x.workers.dev", "tok", job, dr.PILLARS[2], recency)

        self.assertLessEqual(credits, 3)
        self.assertEqual(credits, 2)
        t_calls = [p for step, p in calls if step == "tavily-search"]
        self.assertEqual(len(t_calls), 2)

        q1_inc = set(t_calls[0]["include_domains"])
        self.assertLessEqual(len(t_calls[0]["include_domains"]), 100)
        for required in (
            "reuters.com", "bloomberg.com", "ft.com", "cnbc.com",
            "economictimes.indiatimes.com", "livemint.com", "moneycontrol.com",
            "business-standard.com", "thehindubusinessline.com", "gartner.com",
            "mckinsey.com", "nasscom.in", "rbi.org.in", "sebi.gov.in",
            "sec.gov", "techcrunch.com", "theverge.com", "wired.com",
        ):
            self.assertIn(required, q1_inc)

        q2_payload = t_calls[1]
        self.assertNotIn("include_domains", q2_payload)
        q2_exc = set(q2_payload["exclude_domains"])
        for banned in (
            "youtube.com", "youtu.be", "dev.to", "linkedin.com", "reddit.com",
            "quora.com", "medium.com", "github.io", "plainenglish.io",
            "facebook.com", "instagram.com", "x.com", "twitter.com",
        ):
            self.assertIn(banned, q2_exc)

        urls = [s["url"] for s in sources]
        self.assertTrue(any("reuters.com" in u for u in urls))
        self.assertTrue(any("economictimes.indiatimes.com" in u for u in urls))
        self.assertTrue(any("livemint.com" in u for u in urls))
        for bad_host in ("murtimall.com", "youtube.com", "dev.to", "satpudametro.com"):
            self.assertFalse(any(bad_host in u for u in urls), f"{bad_host} should have been blocked")
        self.assertEqual(official, [])

    def test_credit3_triggers_tier1_fallback_query_when_fewer_than_2_tier_sources(self) -> None:
        tavily_calls: list[dict] = []

        def fake_call_worker(origin, token, step, payload, timeout=120):
            if step == "gemini":
                return {"ok": True, "parsed": {"query_1_current": "topic 2026 stats", "query_2_counter": "topic 2024 baseline"}}
            if step == "tavily-search":
                tavily_calls.append(payload)
                if len(tavily_calls) == 1:
                    return {"ok": True, "usage_credits": 1, "results": [{"title": "Scraper", "url": "https://papersadda.com/x", "excerpt": "bad"}]}
                if len(tavily_calls) == 2:
                    return {"ok": True, "usage_credits": 1, "results": [{"title": "LinkedIn", "url": "https://linkedin.com/pulse/x", "excerpt": "bad"}]}
                return {
                    "ok": True,
                    "usage_credits": 1,
                    "results": [
                        {"title": "RBI Report", "url": "https://rbi.org.in/report-2026", "published_date": "2026-10-01", "excerpt": "official data"},
                        {"title": "Bloomberg", "url": "https://www.bloomberg.com/news/2026", "published_date": "2026-11-01", "excerpt": "analysis"},
                    ],
                }
            raise AssertionError(f"Unexpected step: {step}")

        job = {"creation_mode": "guided", "topic": "India banking AI liquidity 2026", "source_urls": []}
        recency = {"mode": "news", "tavily_topic": "news", "filter_by_published_date": True, "label": "News"}
        with (
            patch.object(dr, "call_worker", side_effect=fake_call_worker),
            patch.object(dr, "extract_verified_source_date", side_effect=lambda it, **kw: {**it, "publisher": it.get("publisher") or dr._normalize_domain(it.get("url", "")), "date_status": "verified", "date_layer": "tavily_metadata", "source_kind": "NEWS", "date_updated": ""}),
        ):
            sources, credits, _ = dr.gather_multiplatform_sources("https://x.workers.dev", "tok", job, dr.PILLARS[2], recency)

        self.assertEqual(len(tavily_calls), 3)
        self.assertEqual(credits, 3)
        self.assertIn("include_domains", tavily_calls[2])
        self.assertNotIn("time_range", tavily_calls[2])
        self.assertEqual(len(sources), 2)
        self.assertTrue(any("rbi.org.in" in s["url"] for s in sources))

    def test_known_company_aliases_prepend_official_domains_to_query1(self) -> None:
        cases = [
            ("Google Gemini vs ChatGPT pricing 2026", {"blog.google", "deepmind.google", "abc.xyz", "ai.google", "openai.com"}),
            ("Claude enterprise rollout vs OpenAI", {"anthropic.com", "openai.com"}),
            ("Mahindra EV capex and TCS margins 2026", {"mahindra.com", "tcs.com"}),
        ]
        for topic, expected in cases:
            resolved = set(dr.resolve_official_domains(topic))
            self.assertTrue(expected.issubset(resolved), f"{topic} missing {expected - resolved}")

            inc = dr._build_query1_include_domains(dr.resolve_official_domains(topic))
            self.assertLessEqual(len(inc), 100)
            self.assertTrue(expected.issubset(set(inc[:10])), f"Official domains must be prepended for {topic}")

    def test_unlisted_company_dynamic_passthrough_and_blacklist_rejection(self) -> None:
        captured_q1: dict = {}

        def fake_call_worker(origin, token, step, payload, timeout=120):
            if step == "gemini":
                return {
                    "ok": True,
                    "parsed": {
                        "query_1_current": "Zoho SpaceX 2026 earnings launch",
                        "query_2_counter": "Zoho SpaceX criticism delays 2024 2025",
                        "target_official_domains": ["zoho.com", "spacex.com", "youtube.com", "dev.to", "medium.com"],
                    },
                }
            if step == "tavily-search":
                if not captured_q1:
                    captured_q1.update(payload)
                    return {
                        "ok": True,
                        "usage_credits": 1,
                        "results": [
                            {"title": "Zoho official", "url": "https://www.zoho.com/newsroom/2026.html", "published_date": "2026-12-01", "excerpt": "z" * 700},
                            {"title": "SpaceX", "url": "https://www.spacex.com/updates/2026", "published_date": "2026-12-02", "excerpt": "s" * 700},
                        ],
                    }
                return {"ok": True, "usage_credits": 1, "results": []}
            raise AssertionError(f"Unexpected step: {step}")

        job = {"creation_mode": "guided", "topic": "Zoho and SpaceX global infrastructure 2026", "source_urls": []}
        recency = {"mode": "deep_research", "tavily_topic": "general", "filter_by_published_date": False, "label": "Deep"}
        with (
            patch.object(dr, "call_worker", side_effect=fake_call_worker),
            patch.object(dr, "extract_verified_source_date", side_effect=lambda it, **kw: {**it, "publisher": it.get("publisher") or dr._normalize_domain(it.get("url", "")), "date_status": "verified", "date_layer": "tavily_metadata", "source_kind": "WEB", "date_updated": ""}),
        ):
            sources, _, official = dr.gather_multiplatform_sources("https://x.workers.dev", "tok", job, dr.PILLARS[1], recency)

        self.assertIn("zoho.com", official)
        self.assertIn("spacex.com", official)
        for bad in ("youtube.com", "dev.to", "medium.com"):
            self.assertNotIn(bad, official)
            self.assertNotIn(bad, captured_q1["include_domains"])
        self.assertEqual(captured_q1["include_domains"][:2], ["zoho.com", "spacex.com"])
        self.assertGreaterEqual(sources[0]["authority_score"], 10)
        self.assertGreaterEqual(sources[1]["authority_score"], 10)

    def test_official_domains_get_tier0_score_and_survive_inspector_pruning(self) -> None:
        self.assertGreaterEqual(dr.score_domain_authority("https://openai.com/index/update", official_domains=["openai.com"]), 10)
        self.assertGreaterEqual(dr.score_domain_authority("https://www.bseindia.com/filings/123"), 10)
        self.assertGreaterEqual(dr.score_domain_authority("https://www.nseindia.com/quote"), 10)
        self.assertGreaterEqual(dr.score_domain_authority("https://www.sec.gov/Archives/123"), 10)
        self.assertGreaterEqual(dr.score_domain_authority("https://rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx"), 10)
        self.assertGreaterEqual(dr.score_domain_authority("https://www.sebi.gov.in/legal"), 10)
        self.assertGreaterEqual(dr.score_domain_authority("https://pib.gov.in/PressReleasePage.aspx"), 10)

        draft = _sample_run19_draft()
        draft["target_official_domains"] = ["openai.com", "mahindra.com"]
        sources = [
            {"source_id": "1", "publisher": "openai.com", "url": "https://openai.com/index/2026", "published_date": "10 Dec 2026", "authority_score": 12},
            {"source_id": "2", "publisher": "bseindia.com", "url": "https://www.bseindia.com/filing/mahindra", "published_date": "12 Dec 2026", "authority_score": 11},
            {"source_id": "3", "publisher": "dev.to", "url": "https://dev.to/spam/post", "published_date": "13 Dec 2026", "authority_score": -8},
        ]
        # Even if Step B mistakenly tries to strip openai.com and bseindia.com, Tier-0 protection keeps them!
        clean, notes, stripped = di._apply_inspector_patches(
            draft,
            sources,
            {"weak_domains_to_strip": ["openai.com", "bseindia.com", "dev.to"]},
            official_domains={"openai.com", "mahindra.com"},
            live_verified=True,
        )
        kept_hosts = {di._host_from_url(s["url"]) for s in clean}
        self.assertEqual(kept_hosts, {"openai.com", "bseindia.com"})
        self.assertEqual(stripped, 1)
        self.assertTrue(notes)


class TestSyncPruningAndAmplifiedFields(unittest.TestCase):
    def test_sync_prunes_youtube_and_devto_from_sources_excerpts_and_cutouts(self) -> None:
        draft = _sample_run19_draft()
        sources = _sample_sources()
        clean_sources, _, stripped = di._apply_inspector_patches(
            draft, sources, {}, live_verified=True,
        )
        self.assertEqual(stripped, 2)
        self.assertEqual(len(clean_sources), 1)
        self.assertIn("reuters.com", clean_sources[0]["url"])
        self.assertEqual(clean_sources[0]["source_id"], "1")

        # verified_excerpts must NOT contain youtube.com or dev.to
        exc_urls = [e["url"] for e in draft["verified_excerpts"]]
        self.assertEqual(len(exc_urls), 1)
        self.assertIn("reuters.com", exc_urls[0])
        self.assertFalse(any("youtube.com" in u or "dev.to" in u for u in exc_urls))

        # Scene 1 (youtube.com) & Scene 3 (dev.to) cutouts disabled; Scene 2 (reuters.com) survives & remaps source_id -> "1"
        self.assertFalse(draft["video_script"][0]["article_cutout"]["show"])
        self.assertTrue(draft["video_script"][1]["article_cutout"]["show"])
        self.assertEqual(draft["video_script"][1]["article_cutout"]["source_id"], "1")
        self.assertFalse(draft["video_script"][2]["article_cutout"]["show"])

        # save_research_dossier also filters out any stray youtube.com/dev.to cutout
        draft["video_script"][0]["article_cutout"] = {
            "show": True, "publisher": "youtube.com", "url": "https://www.youtube.com/watch?v=VyrIpmx04Hk", "highlight_quote": "leak"
        }
        with tempfile.TemporaryDirectory() as tmp:
            out_path = dr.save_research_dossier(draft, clean_sources, archive_dir=Path(tmp))
            saved = json.loads(out_path.read_text(encoding="utf-8"))
        saved_exc = [e["url"] for e in saved["verified_excerpts"]]
        self.assertEqual(len(saved_exc), 1)
        self.assertIn("reuters.com", saved_exc[0])
        self.assertEqual(saved["brand"], {"name": "INTEGRATED", "handle": "@integrate.ais"})

    def test_amplified_dossier_fields_never_empty(self) -> None:
        draft = _sample_run19_draft()
        sources = [_sample_sources()[2]]
        with tempfile.TemporaryDirectory() as tmp:
            updated, _, report = di.run_inspection(
                draft, sources,
                tavily_credits_used=2,
                groq_api_key="",
                gemini_api_key="",
                report_path=Path(tmp) / "inspection_report.json",
            )
        for field in ("narrative_trap", "signal", "untangled_reality", "execution_move_24h", "viewer_takeaway_6_12m"):
            self.assertTrue(str(updated.get(field) or "").strip(), f"{field} must not be empty")
        rows = updated.get("comparison_rows") or []
        self.assertGreaterEqual(len(rows), 2)
        for row in rows:
            for k in ("metric", "baseline_or_old", "current_2026", "delta_or_takeaway", "dimension", "baseline_2023_2025", "india_angle", "global_angle"):
                self.assertTrue(str(row.get(k) or "").strip(), f"comparison_row missing {k}")
        # v5.4 CTA & PINNED COMMENT regression checks
        self.assertIn("comment", updated["video_script"][-1]["spoken_display"].lower())
        self.assertIn("?", updated["social_metadata"]["pinned_comment"])
        self.assertGreaterEqual(len(updated["social_metadata"]["pinned_comment"].split()), 6)
        self.assertEqual(report["tavily_credits_used"], 2)


class TestStepAFallbackAndZeroHallucination(unittest.TestCase):
    def test_sign_worker_body_matches_deep_research_base64url(self) -> None:
        raw = '{"hello":"world"}'
        self.assertEqual(di._sign_worker_body("secret-tok", raw), dr.sign_payload("secret-tok", raw))

    def test_step_a_retries_120b_then_20b_then_gemini_grounding_and_sanitizes_errors(self) -> None:
        recorded: list[tuple[str, dict]] = []

        def fake_post(url, headers=None, json=None, data=None, timeout=45):
            body = json if json is not None else __import__("json").loads(data.decode("utf-8"))
            recorded.append((url, body))
            if "api.groq.com" in url:
                model = body["model"]
                self.assertNotIn("response_format", body)
                self.assertEqual(body["tools"], [{"type": "browser_search"}])
                self.assertEqual(body["tool_choice"], "required")
                if model == "openai/gpt-oss-120b":
                    return FakeResponse(500, text="upstream boom gsk_SUPERSECRET123456")
                return FakeResponse(500, text="20b internal error")
            if "generativelanguage.googleapis.com" in url:
                self.assertEqual(body["tools"], [{"google_search": {}}])
                self.assertNotIn("responseMimeType", body.get("generationConfig", {}))
                return FakeResponse(
                    200,
                    payload={"candidates": [{"content": {"parts": [{"text": "- Verified ICRIER 65% shift via Google Search."}]}}]},
                )
            raise AssertionError(f"Unexpected URL: {url}")

        with patch("builtins.print") as mock_print:
            findings, model, live_ok, credits = di._run_step_a_live_verification(
                _sample_run19_draft(),
                "{}",
                groq_api_key="gsk_SUPERSECRET123456",
                gemini_api_key="AIzaFAKEKEY",
                tavily_credits_used=2,
                http_post=fake_post,
                retry_delay=0.0,
            )
        self.assertTrue(live_ok)
        self.assertIn("google_search", model)
        self.assertIn("65%", findings)
        self.assertEqual(credits, 2)
        # 120b attempted twice (initial + 1 retry), 20b once, Gemini grounding once
        groq_models = [b["model"] for u, b in recorded if "api.groq.com" in u]
        self.assertEqual(groq_models, ["openai/gpt-oss-120b", "openai/gpt-oss-120b", "openai/gpt-oss-20b"])
        printed = " ".join(str(c) for c in mock_print.call_args_list)
        self.assertNotIn("gsk_SUPERSECRET123456", printed)

    def test_step_a_falls_back_to_tavily_tier1_when_groq_and_gemini_fail_and_credits_under_3(self) -> None:
        calls: list[str] = []

        def fake_post(url, headers=None, json=None, data=None, timeout=45):
            calls.append(url)
            if "api.groq.com" in url:
                return FakeResponse(500, text="server error")
            if "research-step/gemini" in url:
                return FakeResponse(502, text="gemini unavailable")
            if "research-step/tavily-search" in url:
                payload = __import__("json").loads(data.decode("utf-8"))
                self.assertIn("reuters.com", payload["include_domains"])
                return FakeResponse(
                    200,
                    payload={
                        "ok": True,
                        "usage_credits": 1,
                        "results": [
                            {"publisher": "reuters.com", "published_date": "20 Dec 2026", "title": "IT hiring", "excerpt": "65% shift", "url": "https://www.reuters.com/it"}
                        ],
                    },
                )
            raise AssertionError(f"Unexpected URL: {url}")

        findings, model, live_ok, credits = di._run_step_a_live_verification(
            _sample_run19_draft(),
            "{}",
            groq_api_key="gsk_test",
            worker_origin="https://video.peacefulife0.workers.dev",
            worker_token="tok",
            tavily_credits_used=2,
            http_post=fake_post,
            retry_delay=0.0,
        )
        self.assertTrue(live_ok)
        self.assertEqual(model, "tavily_tier1_verify")
        self.assertEqual(credits, 3)
        self.assertIn("reuters.com", findings)

        # When credits already == 3, Tavily fallback MUST NOT run!
        calls.clear()
        _, model2, live_ok2, credits2 = di._run_step_a_live_verification(
            _sample_run19_draft(),
            "{}",
            groq_api_key="gsk_test",
            worker_origin="https://video.peacefulife0.workers.dev",
            worker_token="tok",
            tavily_credits_used=3,
            http_post=lambda url, **kw: FakeResponse(500, text="fail"),
            retry_delay=0.0,
        )
        self.assertFalse(live_ok2)
        self.assertEqual(credits2, 3)
        self.assertTrue(model2.startswith("unavailable"))

    def test_step_b_zero_hallucination_guard_blocks_invented_40k_when_step_a_fails(self) -> None:
        draft = _sample_run19_draft()
        original_headline = draft["editorial"]["headline"]
        sources = [_sample_sources()[2]]
        step_b_prompts: list[str] = []

        def fake_post(url, headers=None, json=None, data=None, timeout=45):
            if "api.groq.com" in url:
                if json.get("tools"):
                    return FakeResponse(500, text="browser_search 500")
                step_b_prompts.append(json["messages"][0]["content"])
                # Malicious/hallucinating Step B trying to inject "40k Jobs Vanish" & "40,000"
                return FakeResponse(
                    200,
                    payload={
                        "choices": [{
                            "message": {
                                "content": __import__("json").dumps({
                                    "score": 8.5,
                                    "verdict": "PASS",
                                    "verified_claims_count": 2,
                                    "flagged_issues": ["Live check failed"],
                                    "weak_domains_to_strip": [],
                                    "counter_evidence_note": "40,000 tech jobs were lost in 2026 silently.",
                                    "headline_patch": "IT Profits Rise, But 40k Jobs Vanish: The AI Truth",
                                    "scene_patches": [
                                        {"scene": 1, "spoken_display": "40k freshers ko 2026 mein job nahi mili.", "reason": "hallucinated"},
                                        {"scene": 4, "spoken_display": "Aapko practical AI workflow skills build karni chahiye.", "reason": "wording tighten"},
                                    ],
                                    "pinned_comment_patch": "On IT hiring in 2026: are you picking 'SAFE' or 'BUILD' and why?",
                                    "summary_verdict": "Tightened wording.",
                                })
                            }
                        }]
                    },
                )
            return FakeResponse(502, text="worker down")

        with tempfile.TemporaryDirectory() as tmp:
            updated, _, report = di.run_inspection(
                draft,
                sources,
                tavily_credits_used=3,
                groq_api_key="gsk_test",
                worker_origin="https://video.peacefulife0.workers.dev",
                worker_token="tok",
                report_path=Path(tmp) / "report.json",
                http_post=fake_post,
                retry_delay=0.0,
            )

        self.assertFalse(report["step_a_live_verified"])
        self.assertIn("ZERO-HALLUCINATION HARD LOCK", step_b_prompts[0])
        self.assertEqual(updated["editorial"]["headline"], original_headline)
        self.assertNotIn("40k", updated["editorial"]["headline"].lower())
        self.assertFalse(any("40,000" in c or "40k" in c.lower() for c in updated["verification"]["contradictions"]))
        self.assertNotIn("40k", updated["video_script"][0]["spoken_display"].lower())
        # Grounded wording-only patch IS allowed!
        self.assertEqual(updated["video_script"][3]["spoken_display"], "Aapko practical AI workflow skills build karni chahiye.")
        # Score capped honestly when live verification failed
        self.assertLessEqual(report["score"], 6.9)
        self.assertEqual(report["verdict"], "NEEDS_REVIEW")
        self.assertTrue(any("Blocked ungrounded" in p for p in report["patches_applied"]))


if __name__ == "__main__":
    unittest.main()
