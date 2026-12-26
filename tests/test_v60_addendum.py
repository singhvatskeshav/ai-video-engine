#!/usr/bin/env python3
"""Strictly headless unit tests for Engine 1 v6.0 Unified Addendum (NO Playwright/Chromium/FFmpeg)."""

from __future__ import annotations

import base64
import json
import os
import subprocess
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
import html_compositor as hc
import qa_gate as qg
import render as rd


class FakeResp:
    def __init__(self, status_code: int, payload: object = None, text: str = ""):
        self.status_code = status_code
        self.ok = 200 <= status_code < 300
        self._payload = payload
        self.text = text

    def json(self) -> object:
        return self._payload


class TestPersonaIsolationAndWorkerRouting(unittest.TestCase):
    def test_niche_personas_json_single_source_and_strict_isolation(self) -> None:
        cfg_path = ROOT / "config" / "niche_personas.json"
        self.assertTrue(cfg_path.exists())
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        self.assertEqual(set(cfg["niches"].keys()), {"automation_edge", "capital_code", "hidden_library"})

        music_sets = {}
        for nid, p in cfg["niches"].items():
            for field in (
                "persona_name", "worldview", "tone_rules", "hinglish_cadence",
                "forbidden_cliches", "visual_world", "allowed_formats",
                "allowed_music_tracks", "baseline_voice",
            ):
                self.assertIn(field, p, f"missing {field} in {nid}")
            music_sets[nid] = set(p["allowed_music_tracks"])

        # Zero music pool overlap across niches (zero cross-bleed!)
        self.assertEqual(music_sets["automation_edge"] & music_sets["capital_code"], set())
        self.assertEqual(music_sets["capital_code"] & music_sets["hidden_library"], set())
        self.assertEqual(music_sets["automation_edge"] & music_sets["hidden_library"], set())

        # Python loaders read the exact same config
        self.assertEqual(dr.get_niche_persona("capital_code")["persona_name"], "Shadow Auditor")
        self.assertEqual(rd.get_niche_persona("hidden_library")["persona_name"], "Midnight Archivist")
        self.assertEqual(di._load_niche_persona("automation_edge")["persona_name"], "Glitch Witness")

        # Isolated prompt never mentions other niches' personas
        cc_prompt = dr.format_isolated_persona_prompt("capital_code")
        self.assertIn("Shadow Auditor", cc_prompt)
        self.assertNotIn("Midnight Archivist", cc_prompt)
        self.assertNotIn("Glitch Witness", cc_prompt)

    def test_per_niche_format_rotation_from_persona_memory(self) -> None:
        mem_cc = {"niche_id": "capital_code", "recent_formats": ["who_paid_for_this"]}
        next_cc = dr.select_format_archetype("capital_code", mem_cc)
        self.assertNotEqual(next_cc, "who_paid_for_this")
        self.assertEqual(next_cc, "what_they_say_vs_mean")
        # Independent niche memory does not bleed across
        mem_hl = {"niche_id": "hidden_library", "recent_formats": []}
        self.assertEqual(dr.select_format_archetype("hidden_library", mem_hl), "myth_flip")

    def test_worker_js_kv_memory_on_demand_routing_and_minimal_book_meta(self) -> None:
        node_code = r"""
const fs = require('fs');
const vm = require('vm');
const path = require('path');
const root = process.argv[1];
const personas = JSON.parse(fs.readFileSync(path.join(root, 'config', 'niche_personas.json'), 'utf8'));
let src = fs.readFileSync(path.join(root, 'worker.js'), 'utf8');
src = src.replace(/^\s*import\s+NICHE_PERSONAS_CFG\s+from\s+["']\.\/config\/niche_personas\.json["'];?\s*$/m, '');
src = src.replace(/export\s+default\s*\{/, 'const __default_export__ = {');
src = src.replace(/^\s*export\s+(async\s+)?function\s+/gm, '$1function ');
src = src.replace(/^\s*export\s+const\s+/gm, 'const ');

const kvStore = new Map();
const fakeEnv = {
  VIDEO_DRAFTS: {
    get: async (k) => kvStore.has(k) ? kvStore.get(k) : null,
    put: async (k, v) => { kvStore.set(k, String(v)); },
  },
};

const sandbox = {
  NICHE_PERSONAS_CFG: personas,
  console, URL, URLSearchParams, TextEncoder, TextDecoder, Uint8Array, ArrayBuffer,
  Date, Math, JSON, RegExp, Object, Array, String, Number, Boolean, Error, Map, Set,
  Intl, encodeURIComponent, decodeURIComponent, isNaN, isFinite, parseInt, parseFloat,
  crypto: require('crypto').webcrypto,
  btoa: (s) => Buffer.from(s, 'binary').toString('base64'),
  atob: (s) => Buffer.from(s, 'binary').toString('binary'),
  setTimeout, clearTimeout,
};
vm.createContext(sandbox);
vm.runInContext(src, sandbox, { filename: 'worker.js' });
const __exports__ = vm.runInContext('({ NICHES, SPEC_VERSION })', sandbox);

(async () => {
  // 1. On-demand slash + natural-language routing
  const c1 = sandbox.quickCommandMatch('/automation AI agent routing latency');
  const c2 = sandbox.quickCommandMatch('/capital RBI liquidity rules');
  const c3 = sandbox.quickCommandMatch('/library Propaganda chapter 3');
  const c4 = sandbox.quickCommandMatch('/library 9:16 reel Edward Bernays');
  const c5 = sandbox.quickCommandMatch('Make a Capital Code reel on NBFC debt loops');
  const c6 = sandbox.quickCommandMatch('Automation Edge video on MCP servers');
  const c7 = sandbox.quickCommandMatch('Hidden Library video on Robert Greene power laws');

  // 2. Per-niche rolling KV memory (max 5, zero cross-bleed)
  for (const f of ['f1', 'f2', 'f3', 'f4', 'f5', 'f6']) {
    await sandbox.appendPersonaMemory(fakeEnv, 'capital_code', { format_archetype: f, hook_style: 'h', music_track: 'doc_cello_tension' });
  }
  const memCC = await sandbox.loadPersonaMemory(fakeEnv, 'capital_code');
  const memAE = await sandbox.loadPersonaMemory(fakeEnv, 'automation_edge');

  // 3. Music zero cross-bleed (asking for tech track on hidden_library is rejected)
  const musicHL = sandbox.selectMusicTrack('hidden_library', 'crisis war', 'tech_pulse_clean', null);

  // 4. Minimal Pillar 3 book_chapter social_metadata stripping
  const bookDraft = sandbox.normalizeDraft({
    content_kind: 'book_chapter',
    book_id: 'propaganda',
    book_title: 'Propaganda',
    book_author: 'Edward Bernays',
    chapter_number: 3,
    chapter_title: 'The New Propagandists',
    editorial: { headline: 'The New Propagandists', summary: 'Summary' },
    social_metadata: { caption: 'REMOVE ME', pinned_comment: 'REMOVE COMMENT?', tags: ['viral', 'books'] },
    video_script: [1, 2, 3, 4, 5].map((n) => ({
      scene: n, spoken_display: 'Line ' + n + ' archival story.', tts_script: 'Line ' + n,
      voice_cue: n === 1 ? 'dark_hook' : (n === 5 ? 'leverage_punch' : 'origin_reveal'),
      on_screen_text: 'B' + n,
    })),
  }, [], { pillarId: null, niche: 'hidden_library', creationMode: 'book_chapter' });

  // 5. Voice cue preservation on Reel
  const reelDraft = sandbox.normalizeDraft({
    content_kind: 'reel', pillar_id: 2, niche: 'capital_code',
    editorial: { headline: 'Test' },
    video_script: [1, 2, 3, 4, 5, 6].map((n) => ({
      scene: n, spoken_display: 'S' + n, tts_script: 'S' + n,
      voice_cue: n === 1 ? 'tension_drop' : (n === 6 ? 'debate_cta' : 'proof_cold'),
      on_screen_text: 'T' + n,
    })),
  }, [], { pillarId: 2, niche: 'capital_code', creationMode: 'topic' });

  console.log(JSON.stringify({
    c1, c2, c3, c4, c5, c6, c7,
    memCC, memAE, musicHL,
    bookSocial: bookDraft.social_metadata,
    bookMaxSec: __exports__.NICHES.hidden_library.max_duration_sec,
    reelCues: reelDraft.video_script.map((s) => s.voice_cue),
    spec: __exports__.SPEC_VERSION,
  }));
})().catch((e) => { console.error(e); process.exit(1); });
"""
        proc = subprocess.run(["node", "-e", node_code, str(ROOT)], check=True, text=True, capture_output=True)
        out = json.loads(proc.stdout.strip())
        self.assertEqual(out["c1"]["niche"], "automation_edge")
        self.assertEqual(out["c2"]["niche"], "capital_code")
        self.assertEqual(out["c3"]["niche"], "hidden_library")
        self.assertEqual(out["c3"]["content_kind"], "book_chapter")
        self.assertTrue(out["c4"]["force_reel"])
        self.assertEqual(out["c4"]["content_kind"], "reel")
        self.assertEqual(out["c5"]["niche"], "capital_code")
        self.assertEqual(out["c6"]["niche"], "automation_edge")
        self.assertEqual(out["c7"]["niche"], "hidden_library")

        self.assertEqual(len(out["memCC"]["recent_formats"]), 5)
        self.assertEqual(out["memCC"]["recent_formats"], ["f2", "f3", "f4", "f5", "f6"])
        self.assertEqual(out["memAE"]["recent_formats"], [])
        self.assertIn(out["musicHL"]["music_track"], {"warm_cinema_ambient", "philosophical_minimal"})
        self.assertEqual(out["bookSocial"]["caption"], "")
        self.assertEqual(out["bookSocial"]["pinned_comment"], "")
        self.assertEqual(out["bookSocial"]["tags"], [])
        self.assertEqual(out["bookMaxSec"], 285)
        self.assertEqual(out["reelCues"][0], "tension_drop")
        self.assertEqual(out["reelCues"][-1], "debate_cta")


class TestStoryAdaptiveSarvamProsody(unittest.TestCase):
    def test_clamped_prosody_math_for_all_cues(self) -> None:
        p_hook = rd.resolve_scene_sarvam_prosody("hidden_library", "dark_hook", is_book=True)
        self.assertEqual(p_hook["baseline_pace"], 0.93)
        self.assertEqual(p_hook["pitch"], -0.24)  # -0.14 + -0.10
        self.assertEqual(p_hook["pace"], 0.88)    # 0.93 + -0.05
        self.assertEqual(p_hook["temperature"], 0.56)
        self.assertEqual(p_hook["loudness"], 1.00)

        p_origin = rd.resolve_scene_sarvam_prosody("capital_code", "origin_reveal")
        self.assertEqual(p_origin["baseline_pace"], 1.00)
        self.assertEqual(p_origin["pitch"], -0.16)  # -0.10 + -0.06
        self.assertEqual(p_origin["temperature"], 0.68)

        p_cold = rd.resolve_scene_sarvam_prosody("automation_edge", "proof_cold")
        self.assertEqual(p_cold["baseline_pace"], 1.04)
        self.assertEqual(p_cold["pitch"], -0.06)    # -0.04 + -0.02
        self.assertEqual(p_cold["pace"], 1.06)      # 1.04 + 0.02
        self.assertEqual(p_cold["loudness"], 1.02)
        self.assertEqual(p_cold["temperature"], 0.48)

        p_punch = rd.resolve_scene_sarvam_prosody("automation_edge", "leverage_punch")
        self.assertEqual(p_punch["pitch"], 0.01)    # -0.04 + 0.05
        self.assertEqual(p_punch["pace"], 1.08)     # 1.04 + 0.04
        self.assertEqual(p_punch["loudness"], 1.06)

        # Ensure bounds stay strictly clamped across extreme inputs
        for nid in ("automation_edge", "capital_code", "hidden_library"):
            for cue in ("dark_hook", "tension_drop", "origin_reveal", "proof_cold", "leverage_punch", "debate_cta"):
                res = rd.resolve_scene_sarvam_prosody(nid, cue)
                self.assertTrue(-0.25 <= res["pitch"] <= 0.15)
                self.assertTrue(0.85 <= res["pace"] <= 1.15)
                self.assertTrue(0.85 <= res["loudness"] <= 1.20)
                self.assertTrue(0.40 <= res["temperature"] <= 0.85)

    def test_sarvam_http_400_retries_with_safe_baseline_defaults(self) -> None:
        calls: list[dict] = []
        fake_wav = b"RIFF" + b"\x00" * 1200

        def fake_post(url, json=None, headers=None, timeout=45):
            calls.append(dict(json or {}))
            if len(calls) == 1:
                return FakeResp(400, text="unsupported optional prosody param")
            return FakeResp(200, payload={"audios": [base64.b64encode(fake_wav).decode("ascii")]})

        prosody_out: dict = {}
        with tempfile.TemporaryDirectory() as tmp:
            dst = Path(tmp) / "out.wav"
            with (
                patch.dict(os.environ, {"SARVAM_API_KEY": "sk_test_dummy"}),
                patch.object(rd.requests, "post", side_effect=fake_post),
            ):
                ok, label = rd.synthesize_sarvam_tts(
                    "Yeh ek test sentence hai.", "hinglish", dst,
                    is_book=False, niche_id="capital_code", voice_cue="dark_hook", prosody_out=prosody_out,
                )
            self.assertTrue(ok)
            self.assertTrue(label.startswith("sarvam("))
            self.assertEqual(len(calls), 2)
            self.assertIn("loudness", calls[0])
            self.assertIn("temperature", calls[0])
            self.assertNotIn("loudness", calls[1])
            self.assertNotIn("temperature", calls[1])
            self.assertTrue(prosody_out["prosody_fallback"])
            self.assertEqual(prosody_out["pitch"], -0.10)
            self.assertTrue(dst.exists() and dst.stat().st_size > 1000)


class TestHistoricalArchiveAdapters(unittest.TestCase):
    def test_loc_gov_and_world_bank_parsing_and_tier0_authority(self) -> None:
        def fake_loc_get(url, params=None, headers=None, timeout=10):
            return FakeResp(200, payload={
                "results": [{
                    "title": "Public Relations Newspaper Archive 1928",
                    "id": "https://www.loc.gov/item/sn83030214-1928-01-01/",
                    "date": "1928-01-01",
                    "description": ["Historical newspaper scan discussing press campaigns."],
                    "image_url": ["https://tile.loc.gov/image-services/iiif/sample/full/800,/0/default.jpg"],
                }]
            })

        def fake_wb_get(url, params=None, headers=None, timeout=10):
            return FakeResp(200, payload=[
                {"page": 1},
                [
                    {"indicator": {"id": "NY.GDP.MKTP.KD.ZG", "value": "GDP growth (annual %)"}, "country": {"id": "IND"}, "date": "1990", "value": 5.53},
                    {"indicator": {"id": "NY.GDP.MKTP.KD.ZG", "value": "GDP growth (annual %)"}, "country": {"id": "IND"}, "date": "2024", "value": 6.48},
                    {"indicator": {"id": "NY.GDP.MKTP.KD.ZG", "value": "GDP growth (annual %)"}, "country": {"id": "IND"}, "date": "2025", "value": None},
                ],
            ])

        loc_hits = dr.fetch_loc_historical_archives("Edward Bernays 1928", http_get=fake_loc_get)
        self.assertEqual(len(loc_hits), 1)
        self.assertEqual(loc_hits[0]["source_kind"], "ARCHIVAL_SCAN")
        self.assertGreaterEqual(loc_hits[0]["authority_score"], 10)
        self.assertTrue(loc_hits[0]["archival_image_url"].startswith("https://tile.loc.gov/"))
        self.assertGreaterEqual(dr.score_domain_authority(loc_hits[0]["url"]), 10)

        wb = dr.fetch_world_bank_indicator("NY.GDP.MKTP.KD.ZG", http_get=fake_wb_get)
        self.assertIsNotNone(wb)
        assert wb is not None
        self.assertEqual(wb["source_kind"], "OPEN_DATA")
        self.assertGreaterEqual(wb["authority_score"], 10)
        self.assertEqual(len(wb["series"]), 2)
        self.assertGreaterEqual(dr.score_domain_authority(wb["url"]), 10)
        self.assertGreaterEqual(dr.score_domain_authority(wb["api_url"]), 10)


class TestHtmlTemplatesAndPillar3Masterclass(unittest.TestCase):
    def test_svg_trend_chart_and_archival_scan_cutout_html(self) -> None:
        theme = hc.resolve_theme("markets_capital", 2)
        markup_line, etype = hc._render_explainer_html({
            "type": "svg_trend_chart",
            "chart_mode": "line",
            "kicker": "WORLD BANK SERIES",
            "title": "India GDP Growth 1990-2024",
            "unit": "%",
            "delta_badge": "+0.95 pp",
            "points": [{"year": "1990", "value": 5.5}, {"year": "2010", "value": 8.5}, {"year": "2024", "value": 6.5}],
            "source": "World Bank Open Data",
        }, theme)
        self.assertEqual(etype, "svg_trend_chart")
        self.assertIn('id="tc-line-path"', markup_line)
        self.assertIn('data-chart-mode="line"', markup_line)
        self.assertIn("World Bank Open Data", markup_line)

        markup_bar, etype_b = hc._render_explainer_html({
            "type": "svg_trend_chart",
            "chart_mode": "bar",
            "title": "Decade Comparison",
            "points": [{"year": "2000", "value": 4.0}, {"year": "2024", "value": 6.5}],
        }, theme)
        self.assertEqual(etype_b, "svg_trend_chart")
        self.assertIn('class="tc-bar"', markup_bar)

        scan_html, hl_cnt = hc._build_cutout_html(
            "assets/scan.jpg",
            {"mode": "archival_scan", "publisher": "Library of Congress", "published_date": "1928-01-01"},
            {"article_cutout": {"highlight_phrase": "manufacturing consent", "archival_image_url": "https://tile.loc.gov/x.jpg"}},
            theme,
        )
        self.assertEqual(hl_cnt, 1)
        self.assertIn('data-mode="archival_scan"', scan_html)
        self.assertIn('id="archival-kb-img"', scan_html)
        self.assertIn("archival-grain-overlay", scan_html)
        self.assertIn("manufacturing consent", scan_html)

    def test_pillar3_archival_chrome_no_cta_and_180_285s_bounds(self) -> None:
        self.assertEqual(rd.MAX_BOOK_SECONDS, 285.0)
        self.assertEqual(qg.MAX_BOOK_DURATION, 285.0)
        book_kbps = rd.compute_safe_video_bitrate_kbps(285.0, is_book=True)
        est_mb = ((book_kbps + 192) * 285.0) / 8192.0
        self.assertLessEqual(est_mb, 44.0)

        theme = hc.resolve_theme("mindset_agency", 3)
        brand = hc.get_brand_config()
        with tempfile.TemporaryDirectory() as tmp:
            comp_dir = hc.prepare_scene_composition_dir(
                Path(tmp) / "bk_ch3",
                scene={
                    "scene": 5, "spoken_display": "Quiet lock-in reflection leading to next chapter.",
                    "on_screen_text": "OWN THE FRAME",
                    "explainer": {"type": "law_card", "name": "FRAME CONTROL", "rule": "Whoever names the frame owns the debate."},
                    "is_historical": True,
                },
                scene_index=5, total_scenes=5, duration=30.0, global_offset=180.0, total_duration=210.0,
                theme=theme, brand=brand,
                timings=[{"word": "Quiet", "start": 0.1, "end": 0.5}],
                bg_path=None, is_video_bg=False, cap_meta=None, is_closing=True,
                content_kind="book_chapter",
                book_meta={"title": "Propaganda", "author": "Edward Bernays", "chapter_number": 3, "chapter_title": "The New Propagandists"},
            )
            html_txt = (comp_dir / "index.html").read_text(encoding="utf-8")
        # Fixed Top-Left Author Name & Top-Right Book Title + Chapter #
        self.assertIn('id="book-top-left">EDWARD BERNAYS<', html_txt)
        self.assertIn('id="book-top-right">PROPAGANDA · CH. 03<', html_txt)
        self.assertIn('id="book-brand-watermark">@INTEGRATE.AIS<', html_txt)
        self.assertIn("CHAPTER 03 LOCK-IN", html_txt)
        # NO comment CTAs, NO YES/NO pills in rendered DOM!
        self.assertNotIn("COMMENT 1 WORD BELOW", html_txt)
        self.assertNotIn('class="bk-cta-pills"', html_txt)
        self.assertNotIn('id="cta-pills"', html_txt)

    def test_minimal_slot3_telegram_delivery_strips_captions_hashtags_ctas(self) -> None:
        draft = {
            "content_kind": "book_chapter",
            "book_title": "Propaganda",
            "chapter_number": 3,
            "chapter_title": "The New Propagandists",
            "editorial": {"headline": "The New Propagandists"},
            "social_metadata": {"caption": "#viral Neeche comment mein 1 word likho", "pinned_comment": "Pick A or B?", "tags": ["books"]},
        }
        pack = rd.build_book_publishing_pack(draft, False)
        self.assertEqual(pack, "Propaganda — Ch. 03: The New Propagandists")
        self.assertNotIn("#", pack)
        self.assertNotIn("comment", pack.lower())
        self.assertNotIn("pinned", pack.lower())

        sent_calls: list[tuple[str, dict]] = []

        def fake_post(url, json=None, data=None, files=None, timeout=30):
            endpoint = url.rsplit("/", 1)[-1]
            sent_calls.append((endpoint, dict(json or data or {})))
            return FakeResp(200, payload={"ok": True})

        with tempfile.TemporaryDirectory() as tmp:
            vid = Path(tmp) / "ch3.mp4"
            cov = Path(tmp) / "ch3.png"
            vid.write_bytes(b"\x00" * 4096)
            cov.write_bytes(b"\x89PNG" + b"\x00" * 1024)
            with (
                patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "tok", "TELEGRAM_CHAT_ID": "123"}),
                patch.object(rd.requests, "post", side_effect=fake_post),
            ):
                ok = rd.upload_three_part_telegram_pack(vid, cov, draft, 210.0, False)
        self.assertTrue(ok)
        endpoints = [c[0] for c in sent_calls]
        self.assertEqual(endpoints, ["sendMessage", "sendPhoto", "sendVideo"])
        # Title only — NO hashtags, NO comment CTA, NO pinned comment!
        all_text = " ".join(str(c[1].get("text") or c[1].get("caption") or "") for c in sent_calls)
        self.assertNotIn("#", all_text)
        self.assertNotIn("comment", all_text.lower())
        self.assertNotIn("pinned", all_text.lower())
        self.assertIn("Propaganda — Ch. 03: The New Propagandists", all_text)


if __name__ == "__main__":
    unittest.main()
