#!/usr/bin/env python3
"""Unit & regression tests for Engine 1 v6.0 ('Verified Dark Systems')."""

from __future__ import annotations

import json
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import data_inspector as di
import deep_research as dr
import html_compositor as hc
import qa_gate as qg
import render as rd


class FakeResp:
    def __init__(self, status_code: int, payload: dict | None = None, text: str = ""):
        self.status_code = status_code
        self.ok = 200 <= status_code < 300
        self._payload = payload or {}
        self.text = text or json.dumps(self._payload)

    def json(self) -> dict:
        return self._payload


class TestIdentitiesAndFiveFormats(unittest.TestCase):
    def test_three_distinct_niche_identities_in_themes_json(self) -> None:
        cfg = hc.load_themes_config()
        themes = cfg["themes"]
        t1 = themes["infra_tech"]
        t2 = themes["markets_capital"]
        t3 = themes["mindset_agency"]

        self.assertEqual(t1["bg_start"], "#070B10")
        self.assertEqual(t1["accent"], "#38BDF8")
        self.assertEqual(t1["accent_secondary"], "#00E5FF")
        self.assertEqual(t1["persona_name"], "The System Architect")
        self.assertEqual(t1["header_tag"], "SYS // CASE FILE")
        self.assertEqual(t1["chrome_style"], "terminal_cyan")

        self.assertEqual(t2["bg_start"], "#0D0F12")
        self.assertEqual(t2["accent"], "#EAB308")
        self.assertEqual(t2["accent_secondary"], "#D4AF37")
        self.assertEqual(t2["risk_accent"], "#EF4444")
        self.assertEqual(t2["persona_name"], "The Forensic Auditor")
        self.assertEqual(t2["header_tag"], "DOSSIER // FOLLOW THE CAPITAL")
        self.assertEqual(t2["chrome_style"], "dossier_gold")

        self.assertEqual(t3["bg_start"], "#0E0A08")
        self.assertEqual(t3["ink"], "#F5EFE2")
        self.assertEqual(t3["risk_accent"], "#991B1B")
        self.assertEqual(t3["accent"], "#C8A252")
        self.assertEqual(t3["persona_name"], "The Midnight Archivist")
        self.assertEqual(t3["header_tag"], "ARCHIVE // CHAPTER & LAW")
        self.assertEqual(t3["chrome_style"], "archival_noir")

    def test_five_formats_auto_rotate_without_repeating_per_pillar(self) -> None:
        expected_set = {"villains_playbook", "who_paid_for_this", "then_vs_now", "what_they_say_vs_mean", "myth_flip"}
        self.assertEqual(set(dr.FORMAT_ARCHETYPES.keys()), expected_set)

        for niche in ("automation_edge", "capital_code", "hidden_library"):
            seen: list[str] = []
            history: list[dict] = []
            for _ in range(5):
                picked = dr.select_format_archetype(niche, history)
                if seen:
                    self.assertNotEqual(picked, seen[-1], f"{niche} repeated {picked}")
                seen.append(picked)
                history.append({"niche": niche, "format_archetype": picked})
            self.assertEqual(set(seen), expected_set, f"{niche} must rotate through all 5 formats")

    def test_all_five_format_html_cards_and_distinct_chrome_render(self) -> None:
        theme_arch = hc.resolve_theme("infra_tech", pillar_id=1)
        theme_aud = hc.resolve_theme("markets_capital", pillar_id=2)
        theme_lib = hc.resolve_theme("mindset_agency", pillar_id=3)

        cards = [
            ({"type": "money_trail", "title": "Who Pays", "nodes": [{"role": "HABIT", "actor": "User"}, {"role": "PROFIT", "actor": "Platform"}]}, "money_trail", "mt-node"),
            ({"type": "then_vs_now", "title": "1928 vs 2026", "then_label": "1928", "then_text": "Print ads", "now_label": "2026", "now_text": "Algo feed", "delta_badge": "REAL-TIME"}, "then_vs_now", "tvn-grid"),
            ({"type": "what_they_say_vs_mean", "title": "PR Decoded", "say_text": "Efficiency upgrade", "mean_text": "Fewer obedient roles"}, "what_they_say_vs_mean", "wt-wipe-bar"),
            ({"type": "myth_flip", "title": "Flip", "myth_text": "Free means charity", "record_text": "Free locks distribution", "source": "SEC 10-K"}, "myth_flip", "mf-record"),
            ({"type": "playbook_steps", "title": "Blueprint", "steps": [{"label": "STEP 01", "detail": "Standardize"}, {"label": "HOW TO BREAK IT", "detail": "Own leverage"}]}, "playbook_steps", "pb-lever"),
        ]
        for payload, exp_type, marker in cards:
            markup, got_type = hc._render_explainer_html(payload, theme_aud)
            self.assertEqual(got_type, exp_type)
            self.assertIn(marker, markup)

        # Verify 10-scene Reel chrome zero-padding ("10/10", not "010/010") and distinct niche chrome classes
        brand = {"name": "INTEGRATED", "handle": "@integrate.ais", "watermark_opacity": 0.45}
        with tempfile.TemporaryDirectory() as tmp:
            for th, niche, expect_cls, expect_hdr in (
                (theme_arch, "automation_edge", "chrome-terminal_cyan", "SYS // CASE FILE"),
                (theme_aud, "capital_code", "chrome-dossier_gold", "DOSSIER // FOLLOW THE CAPITAL"),
                (theme_lib, "hidden_library", "chrome-archival_noir", "ARCHIVE // CHAPTER & LAW"),
            ):
                sc = {"niche": niche, "pillar_id": 1 if niche == "automation_edge" else 2, "on_screen_text": "TEST BEAT", "spoken_display": "System test line here.", "format_archetype": "what_they_say_vs_mean"}
                pdir = hc.prepare_scene_composition_dir(
                    Path(tmp) / niche,
                    scene=sc, scene_index=10, total_scenes=12, duration=6.0, global_offset=50.0, total_duration=72.0,
                    theme=th, brand=brand, timings=[{"word": "System", "start": 0.0, "end": 0.4}, {"word": "test", "start": 0.4, "end": 0.8}],
                    bg_path=None, is_video_bg=False, cap_meta=None,
                )
                html_txt = (pdir / "index.html").read_text(encoding="utf-8")
                self.assertIn(expect_cls, html_txt)
                self.assertIn(expect_hdr, html_txt)
                self.assertIn("10/12", html_txt)
                self.assertNotIn("010/012", html_txt)


class TestDynamicDepthAndBitrate(unittest.TestCase):
    def test_dynamic_tiers_and_148s_ceiling_and_bitrate_budget(self) -> None:
        tier = dr.select_duration_tier("Full history and architecture of central bank liquidity", source_count=10)
        self.assertEqual(tier["tier"], "full_architecture")
        self.assertGreaterEqual(tier["max_scenes"], 10)
        self.assertGreaterEqual(tier["max_words"], 300)
        self.assertLessEqual(tier["max_s"], 148)
        self.assertEqual(qg.MAX_REEL_DURATION, 148.0)
        self.assertLessEqual(rd.MAX_REEL_SECONDS + rd.END_STAMP_TAIL_SEC, 148.0)

        # At 145s, bitrate budget must stay <= 42.0 MB (safely below 44.0 MB Telegram cap!)
        kbps_145 = rd.compute_safe_video_bitrate_kbps(145.0, audio_kbps=192)
        est_mb = ((kbps_145 + 192) * 145.0) / 8192.0
        self.assertGreaterEqual(kbps_145, 1600)
        self.assertLessEqual(kbps_145, 7000)
        self.assertLessEqual(est_mb, 42.0)

        # Short 35s Reel clamps cleanly at 7000 kbps
        self.assertEqual(rd.compute_safe_video_bitrate_kbps(35.0, audio_kbps=192), 7000)

    def test_worker_js_supports_v60_and_never_confuses_6_scene_reel_with_book(self) -> None:
        w = (ROOT / "worker.js").read_text(encoding="utf-8")
        self.assertIn('SPEC_VERSION = "2026-12-26-engine1-v7.0.1"', w)
        self.assertIn('engine: "Engine 1 v7.0.1 — Custom Faceless Personas & Sarvam Pace Lock"', w)
        self.assertIn("rawIncoming.slice(0, 12)", w)
        self.assertIn("max_tokens: 4000", w)
        self.assertNotIn("video_script.length === 6", w)
        self.assertNotIn("groq/compound", w)


class TestVoiceCaptionSyncEngine(unittest.TestCase):
    def test_waveform_onset_pause_valley_alignment_and_lead_offset(self) -> None:
        sr = 16000
        # Build synthetic waveform: 260ms silence + 700ms tone + 180ms pause + 800ms tone + 220ms silence
        def _tone(ms: int, amp: float = 0.35) -> list[float]:
            n = int(sr * ms / 1000.0)
            return [amp * math.sin(2.0 * math.pi * 220.0 * i / sr) for i in range(n)]

        def _sil(ms: int) -> list[float]:
            return [0.0] * int(sr * ms / 1000.0)

        samples = _sil(260) + _tone(700) + _sil(180) + _tone(800) + _sil(220)
        wf = rd.analyze_speech_waveform(samples, sample_rate=sr)
        self.assertGreaterEqual(wf["speech_onset_ms"], 240.0)
        self.assertLessEqual(wf["speech_onset_ms"], 280.0)
        self.assertGreaterEqual(len(wf["pause_valleys"]), 1)
        v_start, v_end, _ = wf["pause_valleys"][0]
        self.assertAlmostEqual(v_start, 0.96, delta=0.04)
        self.assertAlmostEqual(v_end, 1.14, delta=0.04)

        # Write to WAV and test sample-accurate leading silence trimming (<=25ms pad)
        with tempfile.TemporaryDirectory() as tmp:
            src_wav = Path(tmp) / "raw.wav"
            dst_wav = Path(tmp) / "trim.wav"
            with wave.open(str(src_wav), "wb") as out_w:
                out_w.setnchannels(1)
                out_w.setsampwidth(2)
                out_w.setframerate(sr)
                pcm = struct.pack(f"<{len(samples)}h", *[int(max(-32767, min(32767, s * 32767))) for s in samples])
                out_w.writeframes(pcm)
            _, post = rd.trim_leading_trailing_silence_wav(src_wav, dst_wav, max_lead_pad_ms=25.0, max_tail_pad_ms=110.0, sample_rate=44100)
            self.assertLessEqual(post["speech_onset_ms"], 45.0)
            self.assertGreater(post["lead_trimmed_ms"], 180.0)

            aligned = rd.align_words_to_waveform_pauses(
                "System jhooth nahi bolta, receipt dekho.",
                post,
                caption_lead_ms=-70,
            )
            self.assertEqual(len(aligned), 6)
            # First word shifted earlier by -70ms and clamped >= 0.0
            self.assertEqual(aligned[0]["start"], 0.0)
            # Phrase boundary ("bolta," -> "receipt") snaps near post-trim pause valley!
            valley_mid_post = post["pause_valleys"][0][2]
            self.assertLess(abs(aligned[4]["start"] - (valley_mid_post - 0.07)), 0.16)

        # Syllable counter handles Hinglish, acronyms, Devanagari, digits
        self.assertEqual(rd.count_syllables_hinglish_devanagari("AI"), 2.0)
        self.assertGreaterEqual(rd.count_syllables_hinglish_devanagari("सिस्टम"), 2.0)
        self.assertGreaterEqual(rd.count_syllables_hinglish_devanagari("infrastructure"), 4.0)

    def test_qa_gate_sync_drift_thresholds(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            # Synthesize a tiny valid 2s MP4 with audio using FFmpeg to test QA drift gates!
            mp4 = Path(tmp) / "sync_test.mp4"
            rd.run([
                "ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=#182430:s=270x480:d=2:r=30",
                "-f", "lavfi", "-i", "anoisesrc=color=pink:a=0.1:d=2",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(mp4),
            ], timeout=30)
            bad = qg.evaluate_video_qa(
                mp4,
                sync_telemetry={"speech_onset_ms": 18.0, "caption_lead_ms": -70.0, "max_scene_av_drift_ms": 52.0, "total_av_drift_ms": 75.0},
            )
            self.assertTrue(any("scene_av_drift_over_45ms" in i for i in bad["issues"]))
            self.assertTrue(any("total_av_drift_over_60ms" in i for i in bad["issues"]))

            good = qg.evaluate_video_qa(
                mp4,
                sync_telemetry={"speech_onset_ms": 18.0, "caption_lead_ms": -70.0, "max_scene_av_drift_ms": 16.0, "total_av_drift_ms": 22.0},
            )
            self.assertFalse(any("av_drift" in i for i in good["issues"]))
            self.assertEqual(good["caption_lead_ms"], -70.0)


class TestInspectorV542AndQuery2Filter(unittest.TestCase):
    def test_zero_topic_bleed_in_prompts_and_word_boundary_truncation(self) -> None:
        di_src = (ROOT / "data_inspector.py").read_text(encoding="utf-8")
        dr_src = (ROOT / "deep_research.py").read_text(encoding="utf-8")
        self.assertNotIn("2026 layoffs", di_src.lower())
        self.assertNotIn("no job loss", di_src.lower())
        self.assertNotIn("baseline layoffs", dr_src.lower())
        self.assertNotIn("40k jobs vanish", di_src.lower())

        long_line = "Verified primary evidence reconciled cleanly and corrected outdated headline phrasing accurately."
        clipped = di._clean_word_truncate(long_line, 40)
        self.assertTrue(clipped.endswith("..."))
        self.assertLessEqual(len(clipped), 40)
        # Never cuts mid-word like "...and correc"
        self.assertIn(clipped[:-3].split()[-1], long_line.split())

    def test_groq_reasoning_low_diagnostics_prepass1_prune_and_high_post_patch_score(self) -> None:
        draft = {
            "niche": "capital_code",
            "target_official_domains": ["rbi.org.in"],
            "editorial": {"headline": "RBI Liquidity Rules Tighten Margin Loops", "summary": "Primary RBI circular alters funding rules.", "why_it_matters": "Borrowers face higher costs."},
            "event": {"entities": ["RBI"]},
            "verification": {"verified_claims": ["RBI circular raised risk weights in primary filing."], "contradictions": []},
            "video_script": [
                {"scene": i, "spoken_display": f"Scene {i} verified fact line." + (" Neeche comment mein 1 word likho — 'LOCK' ya 'MOVE'." if i == 6 else ""), "article_cutout": {"show": True, "url": "https://www.youtube.com/watch?v=bad", "publisher": "youtube.com"} if i == 1 else ({"show": True, "url": "https://rbi.org.in/filing", "publisher": "rbi.org.in", "highlight_quote": "RBI filing quote"} if i == 2 else {"show": False})}
                for i in range(1, 7)
            ],
            "verified_excerpts": [
                {"publisher": "youtube.com", "url": "https://www.youtube.com/watch?v=bad", "highlight_quote": "bad"},
                {"publisher": "rbi.org.in", "url": "https://rbi.org.in/filing", "highlight_quote": "RBI filing quote"},
            ],
            "social_metadata": {"pinned_comment": "Honest call on RBI rules: are you picking 'LOCK' or 'MOVE' and why?"},
        }
        sources = [
            {"source_id": "1", "publisher": "youtube.com", "url": "https://www.youtube.com/watch?v=bad", "authority_score": -8, "published_date": "10 Dec 2026"},
            {"source_id": "2", "publisher": "rbi.org.in", "url": "https://rbi.org.in/filing", "authority_score": 11, "published_date": "15 Dec 2026"},
            {"source_id": "3", "publisher": "reuters.com", "url": "https://www.reuters.com/markets/rbi-2026", "authority_score": 5, "published_date": "16 Dec 2026"},
        ]

        seen_step_a_bodies: list[dict] = []
        seen_step_b_bodies: list[dict] = []

        def fake_post(url, headers=None, json=None, data=None, timeout=45):
            if json and json.get("tools"):
                seen_step_a_bodies.append(json)
                if len(seen_step_a_bodies) == 1:
                    return FakeResp(500, text="transient upstream 500")
                return FakeResp(200, payload={"choices": [{"message": {"content": "- Verified RBI filing and Reuters reporting."}}]})
            if json:
                seen_step_b_bodies.append(json)
                return FakeResp(200, payload={"choices": [{"message": {"content": __import__("json").dumps({
                    "score": 6.2,
                    "verdict": "PATCHED",
                    "verified_claims_count": 2,
                    "flagged_issues": ["Weak blog youtube.com was present"],
                    "weak_domains_to_strip": ["youtube.com"],
                    "counter_evidence_note": "Banks noted manageable near-term credit impact despite tighter risk weights.",
                    "headline_patch": "",
                    "scene_patches": [],
                    "pinned_comment_patch": "",
                    "summary_verdict": "Clean post-patch dossier verified against RBI and Reuters.",
                })}}]})
            raise AssertionError(url)

        with tempfile.TemporaryDirectory() as tmp:
            summary_md = Path(tmp) / "summary.md"
            with patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": str(summary_md)}):
                updated, clean_srcs, report = di.run_inspection(
                    draft, sources,
                    tavily_credits_used=2, groq_api_key="gsk_test",
                    report_path=Path(tmp) / "rep.json", http_post=fake_post, retry_delay=0.0,
                )
            summary_txt = summary_md.read_text(encoding="utf-8")

        # Verify Groq Step A params & diagnostics
        self.assertEqual(seen_step_a_bodies[0]["reasoning_effort"], "low")
        self.assertEqual(seen_step_a_bodies[0]["max_completion_tokens"], 1200)
        self.assertNotIn("response_format", seen_step_a_bodies[0])
        self.assertGreaterEqual(seen_step_b_bodies[0]["max_completion_tokens"], 3500)
        # youtube.com stripped BEFORE Step B Pass 1 even saw sources!
        self.assertNotIn("youtube.com", seen_step_b_bodies[0]["messages"][0]["content"])
        self.assertIn("Step A Fallback Reason", summary_txt)
        self.assertTrue(report["step_a_diagnostics"])
        # Deduplicated patches & post-patch score >= 8.5 (VERIFIED)
        self.assertEqual(len(report["patches_applied"]), len(set(report["patches_applied"])))
        self.assertGreaterEqual(report["score"], 8.5)
        self.assertEqual(report["verdict"], "VERIFIED")
        self.assertEqual(len(clean_srcs), 2)
        self.assertFalse(any("youtube.com" in e["url"] for e in updated["verified_excerpts"]))

    def test_query2_drops_unknown_low_authority_domains_when_tier_sources_exist(self) -> None:
        self.assertEqual(dr.score_domain_authority("https://randomunknownblog.xyz/article"), 0)

        def fake_call_worker(origin, token, step, payload, timeout=120):
            if step == "gemini":
                return {"ok": True, "parsed": {"query_1_current": "RBI policy 2026", "query_2_counter": "RBI baseline scrutiny", "target_official_domains": ["openai.com"]}}
            if step == "tavily-search":
                if "include_domains" in payload:
                    return {
                        "ok": True, "usage_credits": 1,
                        "results": [
                            {"title": "RBI", "url": "https://rbi.org.in/doc", "published_date": "2026-12-01", "excerpt": "r" * 700},
                            {"title": "Reuters", "url": "https://www.reuters.com/doc", "published_date": "2026-12-02", "excerpt": "e" * 700},
                        ],
                    }
                return {
                    "ok": True, "usage_credits": 1,
                    "results": [
                        {"title": "Unknown Blog", "url": "https://randomunknownblog.xyz/post", "published_date": "2025-05-01", "excerpt": "u"},
                        {"title": "OpenAI Official", "url": "https://openai.com/index/policy", "published_date": "2026-11-01", "excerpt": "o"},
                        {"title": "Mint Counter", "url": "https://www.livemint.com/counter", "published_date": "2025-11-01", "excerpt": "m"},
                    ],
                }
            raise AssertionError(step)

        job = {"creation_mode": "guided", "topic": "RBI OpenAI policy 2026", "source_urls": []}
        recency = {"mode": "news", "tavily_topic": "news", "filter_by_published_date": True, "label": "News"}
        with (
            patch.object(dr, "call_worker", side_effect=fake_call_worker),
            patch.object(dr, "extract_verified_source_date", side_effect=lambda it, **kw: {**it, "publisher": dr._normalize_domain(it["url"]), "date_status": "verified", "date_layer": "tavily_metadata", "source_kind": "NEWS", "date_updated": ""}),
        ):
            sources, credits, _ = dr.gather_multiplatform_sources("https://x.workers.dev", "tok", job, dr.PILLARS[2], recency)

        urls = [s["url"] for s in sources]
        self.assertEqual(credits, 2)
        self.assertFalse(any("randomunknownblog.xyz" in u for u in urls))
        self.assertTrue(any("openai.com" in u for u in urls))
        self.assertTrue(any("livemint.com" in u for u in urls))


class TestMultiSceneConcatZeroDrift(unittest.TestCase):
    def test_eight_scene_ffmpeg_concat_and_music_bed_keep_av_drift_under_25ms(self) -> None:
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            self.skipTest("ffmpeg/ffprobe unavailable")
        music = ROOT / "assets" / "music" / "doc_cello_tension.mp3"
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            scenes: list[Path] = []
            for idx in range(1, 9):
                sp = td / f"scene-{idx}.mp4"
                dur = 1.2 + (idx % 3) * 0.2
                subprocess.run([
                    "ffmpeg", "-y", "-loglevel", "error",
                    "-f", "lavfi", "-i", f"color=c=#0d0f12:s=320x180:r=30:d={dur:.4f}",
                    "-f", "lavfi", "-i", f"sine=frequency={220 + idx * 30}:sample_rate=44100:duration={dur:.4f}",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                    "-fps_mode", "cfr", "-r", "30",
                    "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2",
                    "-shortest", str(sp),
                ], check=True)
                scenes.append(sp)
            cat_mp4 = td / "concat.mp4"
            final_mp4 = td / "final.mp4"
            rd.concatenate_scenes(scenes, cat_mp4, td, is_book=False)
            cat_info = qg.probe_media(cat_mp4)
            self.assertLessEqual(
                cat_info["stream_av_drift_ms"], 25.0,
                f"concat drift too high: {cat_info['stream_av_drift_ms']}ms",
            )
            if music.exists():
                rd.apply_ducked_music_bed(cat_mp4, final_mp4, music, is_book=False, target_lufs=-14.5)
                fin_info = qg.probe_media(final_mp4)
                self.assertLessEqual(
                    fin_info["stream_av_drift_ms"], 25.0,
                    f"final music-bed drift too high: {fin_info['stream_av_drift_ms']}ms",
                )


if __name__ == "__main__":
    unittest.main()
