#!/usr/bin/env python3
"""Comprehensive headless unit tests for Engine 1 v7.0 Master Rebuild (Parts 2-7).

STRICTLY HEADLESS: zero Chromium, zero Playwright, zero HyperFrames browser, zero FFmpeg renders.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pymupdf

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import data_inspector as di
import deep_research as dr
import hyperframes_compositor as hfc


class FakeHttpResp:
    def __init__(self, status_code: int, payload: dict | None = None, text: str = ""):
        self.status_code = status_code
        self.ok = 200 <= status_code < 300
        self._p = payload or {}
        self.text = text or json.dumps(self._p)

    def json(self) -> dict:
        return self._p


def _run_worker_node(script_body: str) -> dict:
    harness = r"""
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
const sentMessages = [];
const dispatchedJobs = [];
let nextGithubStatus = 204;

const fakeEnv = {
  TELEGRAM_BOT_TOKEN: 'test_bot_tok',
  TELEGRAM_CHAT_ID: '99999',
  GITHUB_PAT: 'ghp_test',
  GITHUB_OWNER: 'singhvatskeshav',
  GITHUB_REPO: 'ai-video-engine',
  WORKER_ORIGIN: 'https://video.peacefulife0.workers.dev',
  ADMIN_SECRET: 'adm_test_secret',
  VIDEO_DRAFTS: {
    get: async (k) => kvStore.has(k) ? kvStore.get(k) : null,
    put: async (k, v) => { kvStore.set(k, String(v)); },
    delete: async (k) => { kvStore.delete(k); },
  },
};

const fakeFetch = async (url, init = {}) => {
  const u = String(url);
  if (u.includes('api.telegram.org')) {
    const body = init.body ? JSON.parse(init.body) : {};
    sentMessages.push({ endpoint: u.split('/').pop(), body });
    return { ok: true, status: 200, json: async () => ({ ok: true, result: {} }), text: async () => '{}' };
  }
  if (u.includes('api.github.com/repos/') && u.endsWith('/dispatches')) {
    const payload = init.body ? JSON.parse(init.body) : {};
    dispatchedJobs.push({ status: nextGithubStatus, payload });
    return { ok: nextGithubStatus >= 200 && nextGithubStatus < 300, status: nextGithubStatus, json: async () => ({}), text: async () => '' };
  }
  throw new Error('Unexpected fetch in headless test: ' + u);
};

const sandbox = {
  NICHE_PERSONAS_CFG: personas,
  console, URL, URLSearchParams, TextEncoder, TextDecoder, Uint8Array, ArrayBuffer,
  Date, Math, JSON, RegExp, Object, Array, String, Number, Boolean, Error, Map, Set,
  Intl, encodeURIComponent, decodeURIComponent, isNaN, isFinite, parseInt, parseFloat,
  crypto: require('crypto').webcrypto,
  btoa: (s) => Buffer.from(s, 'binary').toString('base64'),
  atob: (s) => Buffer.from(s, 'binary').toString('binary'),
  setTimeout, clearTimeout, structuredClone,
  fetch: fakeFetch,
  Response: class Response {
    constructor(body, init = {}) { this.body = body; this.status = init.status || 200; this.headers = init.headers || {}; }
    async text() { return String(this.body || ''); }
    async json() { return JSON.parse(this.body || '{}'); }
  },
};
vm.createContext(sandbox);
vm.runInContext(src, sandbox, { filename: 'worker.js' });
const __worker__ = vm.runInContext('__default_export__', sandbox);

function sendMsg(text, updateId) {
  return sandbox.handleTelegramUpdate({
    update_id: updateId,
    message: { chat: { id: 99999 }, text },
  }, fakeEnv, 'https://video.peacefulife0.workers.dev');
}

(async () => {
""" + script_body + r"""
})().catch((e) => { console.error(e); process.exit(1); });
"""
    proc = subprocess.run(["node", "-e", harness, str(ROOT)], check=True, text=True, capture_output=True)
    return json.loads(proc.stdout.strip().splitlines()[-1])


class TestPart2FreeTierResearchAndLLMRouter(unittest.TestCase):
    def test_exa_jina_sambanova_and_storm_brief_with_fallbacks(self) -> None:
        # 1. Exa unset -> graceful fallback signal
        res_empty, used_empty = dr.fetch_exa_search("AI lock-in", api_key="")
        self.assertEqual(res_empty, [])
        self.assertFalse(used_empty)

        # 2. Exa active -> normalized primary results
        def fake_exa_post(url, json=None, headers=None, timeout=20):
            self.assertIn("api.exa.ai/search", url)
            self.assertEqual(headers["x-api-key"], "exa_test")
            return FakeHttpResp(200, {"results": [{"title": "RBI Report", "url": "https://www.rbi.org.in/2026", "publishedDate": "2026-12-01", "highlights": ["Capital buffer raised."], "text": "Full body text " * 30}]})

        hits, used = dr.fetch_exa_search("RBI buffer", api_key="exa_test", http_post=fake_exa_post)
        self.assertTrue(used)
        self.assertEqual(hits[0]["discovery_engine"], "exa")
        self.assertEqual(hits[0]["publisher"], "rbi.org.in")

        # 3. Jina Reader extracts markdown cleanly
        md = dr.fetch_jina_reader_markdown(
            "https://www.rbi.org.in/2026",
            api_key="",
            http_get=lambda u, headers=None, timeout=18: FakeHttpResp(200, text="# RBI Circular\n\n" + ("Detailed policy text. " * 20)),
        )
        self.assertTrue(md.startswith("# RBI Circular"))

        # 4. SambaNova HTTP 429 -> seamless fallback to Gemini API
        calls: list[str] = []

        def fake_critic_post(url, headers=None, json=None, timeout=35):
            calls.append(url)
            if "api.sambanova.ai" in url:
                return FakeHttpResp(429, text="rate limited")
            if "generativelanguage.googleapis.com" in url:
                return FakeHttpResp(200, {"candidates": [{"content": {"parts": [{"text": '{"hidden_plumbing":"Fee spread shifts silently.","cold_asymmetric_lever":"Audit invoice breakdown."}'}]}}]})
            raise AssertionError(url)

        parsed, model = dr.call_sambanova_depth_critic("Deepen", api_key="sn_test", gemini_api_key="gm_test", http_post=fake_critic_post)
        self.assertTrue(model.startswith("gemini_fallback:"))
        self.assertEqual(parsed["hidden_plumbing"], "Fee spread shifts silently.")
        self.assertTrue(any("sambanova" in c for c in calls))

        # 5. 3-perspective STORM brief
        storm = dr.build_storm_brief("No-Cost EMI Traps", "capital_code", {"strongest_counterpoint": "Lower defaults"})
        self.assertEqual(len(storm["perspectives"]), 3)
        for k in ("surface_cliche", "hidden_plumbing", "silent_beneficiary_and_payer", "cold_asymmetric_lever"):
            self.assertTrue(storm[k])


class TestPart3FourGateAdversarialInspector(unittest.TestCase):
    def test_four_gates_and_sambanova_depth_critic_hook(self) -> None:
        bad_draft = {
            "niche": "automation_edge",
            "editorial": {"headline": "Legacy DB Crash", "summary": "Tavily report notes 1,700 firms."},
            "cover_spec": {"focal_subject": "", "hook_headline": "1 SYS //", "layout_archetype": "macro_focal_object"},
            "video_script": [
                {"scene": 1, "visual_query": "vintage boat", "metric_badge": "1 SYS //", "spoken_display": "OLTP deterministic race conditions hit 1,700 firms without safety locks."},
                {"scene": 2, "visual_query": "dinosaur fossil", "on_screen_text": "7 LEVER //", "spoken_display": "Reply OBEY or BUILD right now."},
            ],
            "social_metadata": {"pinned_comment": "BUILD"},
        }
        sources = [{"source_id": "1", "title": "Reuters", "publisher": "reuters.com", "url": "https://www.reuters.com/tech/db", "excerpt": "1,700 firms operate legacy nodes."}]

        r_eval = di.evaluate_plain_hinglish_readability(bad_draft)
        self.assertFalse(r_eval["ok"])
        self.assertIn("oltp", r_eval["jargon_found"])
        self.assertTrue(r_eval["cta_generic_obey_build"])

        h_eval = di.evaluate_visual_and_leak_hygiene(bad_draft)
        self.assertFalse(h_eval["visual_hygiene_pass"])
        joined_h = " ".join(h_eval["issues"]).lower()
        self.assertIn("vintage boat", joined_h)
        self.assertIn("dinosaur", joined_h)
        self.assertIn("1 sys //", joined_h)
        self.assertIn("tavily", joined_h)

        # Claim binding catches unbound / mismatched URL
        bad_draft["verification"] = {"verified_claim_sources": [{"claim": "1,700 firms", "url": "https://fake.example/missing"}]}
        self.assertTrue(di.evaluate_claim_source_binding(bad_draft, sources))

        # Full run_inspection emits `gates` & invokes SambaNova depth critic when depth < 8.0
        def fake_post(url, headers=None, json=None, data=None, timeout=45):
            if "api.sambanova.ai" in url:
                return FakeHttpResp(200, {"choices": [{"message": {"content": '{"hidden_plumbing":"Retry compute spikes cloud bills while engineers debug deadlocks.","silent_beneficiary_and_payer":"Cloud vendor bills retries while operators absorb downtime.","cold_asymmetric_lever":"Route billing writes through one append-only ledger queue."}'}}]})
            if "api.groq.com" in url:
                if json and json.get("tools"):
                    return FakeHttpResp(200, {"choices": [{"message": {"content": "Verified: 1,700 firms operate legacy nodes."}}]})
                return FakeHttpResp(200, {"choices": [{"message": {"content": '{"score":8.8,"insight_depth_score":8.2,"verdict":"PASS","verified_claims_count":1,"flagged_issues":[],"weak_domains_to_strip":[],"pinned_comment_patch":"Will you keep shared writes or switch ledgers: TRUST or LOCK?","summary_verdict":"Checked."}'}}]})
            return FakeHttpResp(500)

        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict("os.environ", {"SAMBANOVA_API_KEY": "sn_test"}):
                _, _, report = di.run_inspection(
                    bad_draft, sources, groq_api_key="gsk_test", http_post=fake_post, report_path=Path(tmp) / "r.json", retry_delay=0.0,
                )
        for gk in ("gate1_factual", "gate2_depth", "gate3_readability", "gate4_visual_hygiene"):
            self.assertIn(gk, report["gates"])
        self.assertEqual(report["depth_critic_model"], "sambanova:gpt-oss-120b")
        self.assertFalse(report["visual_hygiene_pass"])
        self.assertFalse(report["all_gates_passed"])


class TestPart4HyperFramesMmsAndPersonasV2(unittest.TestCase):
    def test_niche_personas_v2_isolation(self) -> None:
        cfg = json.loads((ROOT / "config" / "niche_personas.json").read_text(encoding="utf-8"))
        self.assertEqual(cfg["version"], "2.0")
        self.assertEqual(cfg["spec_version"], "2026-12-26-engine1-v7.0.1")
        music_seen: set[str] = set()
        accents_seen: set[str] = set()
        for nid in ("automation_edge", "capital_code", "hidden_library"):
            p = cfg["niches"][nid]
            for req in ("narrative_mode", "character_profile", "pacing_beats", "voice_baseline", "voice_cues", "visual_world", "allowed_formats", "allowed_music_tracks"):
                self.assertIn(req, p, f"{nid} missing {req}")
            self.assertIn(p["character_profile"]["avatar_style"], ("faceless_silhouette", "stylized_editorial_cutout", "none"))
            for m in p["allowed_music_tracks"]:
                self.assertNotIn(m, music_seen, f"Cross-bleed music track {m}")
                music_seen.add(m)
            acc = p["visual_world"]["palette"]["accent"]
            self.assertNotIn(acc, accents_seen, f"Cross-bleed accent {acc}")
            accents_seen.add(acc)

    def test_hyperframes_spec_and_zero_bare_scene_numbers(self) -> None:
        book_draft = {
            "content_kind": "book_chapter",
            "niche": "hidden_library",
            "book_author": "Edward Bernays",
            "book_title": "Propaganda",
            "chapter_number": 2,
            "aspect": "16:9",
            "video_script": [
                {"scene": 1, "metric_badge": "1 SYS //", "on_screen_text": "HIDDEN CONSENT", "voice_cue": "dark_hook"},
                {"scene": 2, "metric_badge": "95% -> 65%", "on_screen_text": "PROOF SHIFT", "explainer": {"type": "svg_trend_chart"}, "voice_cue": "proof_cold"},
            ],
        }
        spec = hfc.build_hyperframes_composition_spec(book_draft)
        self.assertTrue(spec["faceless"])
        self.assertEqual((spec["width"], spec["height"]), (1920, 1080))
        self.assertEqual(spec["chrome"]["top_left"], "EDWARD BERNAYS")
        self.assertEqual(spec["chrome"]["top_right"], "PROPAGANDA · CH. 02")
        self.assertEqual(spec["chrome"]["duration_badge_clearance_px"], {"width": 330, "height": 165})
        self.assertNotIn("1 SYS //", spec["scenes"][0]["hero_text"])
        self.assertEqual(spec["scenes"][1]["visual_module"], "animated_svg_trend_chart")
        self.assertEqual(spec["ken_burns_range"], [1.0, 1.07])
        self.assertIn("-14.5", spec["audio_mix_filter"])
        self.assertIn("vignette=", spec["postfx_vf"])

    def test_align_captions_mjs_sanitizes_digits_and_symbols(self) -> None:
        js = r"""
import { sanitizeTranscriptWords, mapAlignedTimingsToDisplay } from './scripts/align_captions.mjs';
const s = sanitizeTranscriptWords('RBI ne ₹33,000 crore, 65% aur 2026 mein 26.3% shift dekha!');
const fakeRaw = s.alignedWords.map((w, i) => ({ word: w, start: 0.2 + i * 0.2, end: 0.35 + i * 0.2, score: 0.9 }));
const mapped = mapAlignedTimingsToDisplay(fakeRaw, s.displayTokens, s.tokenToSpan, 70);
console.log(JSON.stringify({ s, mapped }));
"""
        proc = subprocess.run(["node", "--input-type=module", "-e", js], cwd=str(ROOT), check=True, text=True, capture_output=True)
        out = json.loads(proc.stdout.strip())
        aligned = out["s"]["alignedWords"]
        self.assertTrue(all(not any(ch.isdigit() for ch in w) for w in aligned), f"Digits leaked: {aligned}")
        self.assertTrue(all("₹" not in w and "%" not in w for w in aligned), f"Symbols leaked: {aligned}")
        self.assertIn("thirty", aligned)
        self.assertIn("three", aligned)
        self.assertIn("thousand", aligned)
        self.assertIn("rupees", aligned)
        self.assertIn("percent", aligned)
        # Lead shift -70ms verified
        self.assertAlmostEqual(out["mapped"][0]["start"], 0.13, places=2)


class TestPart7WorkerCursorRepeatAndPdfTruthfulness(unittest.TestCase):
    def test_failed_dispatch_never_skips_and_double_approval_advances_once(self) -> None:
        out = _run_worker_node(r"""
await fakeEnv.VIDEO_DRAFTS.put('book_studio_cursor', JSON.stringify({ book_index: 0, chapter_index: 1 }));

// 1. Failed GH Actions dispatch (HTTP 500) must NOT advance cursor!
nextGithubStatus = 500;
await sendMsg('/run_slot 9pm', 1);
const curAfterFail = JSON.parse(kvStore.get('book_studio_cursor'));

// 2. Successful dispatch still leaves cursor at Ch 1 until confirmed approval!
nextGithubStatus = 204;
await sendMsg('/run_slot 9pm', 2);
const curAfterOkDisp = JSON.parse(kvStore.get('book_studio_cursor'));

// 3. Double approval (handleApproveVideo + approve: callback) must advance cursor ONCE only!
const draft = sandbox.normalizeDraft({
  content_kind: 'book_chapter',
  book_id: 'zero_to_one',
  book_title: 'Zero to One',
  book_author: 'Peter Thiel',
  chapter_number: 1,
  advances_cursor: true,
  trigger_source: 'early_slot_9pm',
  news_id: 'bk_idem',
  video_script: [1, 2, 3, 4, 5].map((n) => ({ scene: n, spoken_display: 'Line ' + n })),
}, [], { niche: 'hidden_library', creationMode: 'book_chapter' });
await fakeEnv.VIDEO_DRAFTS.put('current_draft', JSON.stringify(draft));
await sandbox.handleApproveVideo(fakeEnv, draft, 'https://video.peacefulife0.workers.dev');
const curAfterGen = JSON.parse(kvStore.get('book_studio_cursor'));
const storedAfterGen = JSON.parse(kvStore.get('current_draft'));

// Now fire approve: callback on the SAME draft (stale double-approval)
await sandbox.handleCallbackQuery({ id: 'cq_dup', data: 'approve:' + draft.news_id + ':v1', message: { chat: { id: 99999 } } }, fakeEnv, 'https://video.peacefulife0.workers.dev');
const curAfterDupCb = JSON.parse(kvStore.get('book_studio_cursor'));

// 4. /repeat_chapter re-drafts last_book_draft with advances_cursor: false!
await fakeEnv.VIDEO_DRAFTS.put('last_book_draft', JSON.stringify({
  content_kind: 'book_chapter', book_id: 'shoe_dog', book_title: 'Shoe Dog', book_author: 'Phil Knight', chapter_number: 4, reading_sequence: 4,
}));
await sendMsg('/repeat_chapter', 3);
const repJob = dispatchedJobs[dispatchedJobs.length - 1].payload.client_payload.job;
const curAfterRepeat = JSON.parse(kvStore.get('book_studio_cursor'));

console.log(JSON.stringify({ curAfterFail, curAfterOkDisp, curAfterGen, storedAfterGen, curAfterDupCb, repJob, curAfterRepeat }));
""")
        self.assertEqual(out["curAfterFail"]["chapter_index"], 1)
        self.assertEqual(out["curAfterOkDisp"]["chapter_index"], 1)
        self.assertEqual(out["curAfterGen"]["chapter_index"], 2)
        self.assertTrue(out["storedAfterGen"]["cursor_advanced"])
        self.assertEqual(out["curAfterDupCb"]["chapter_index"], 2)
        self.assertEqual(out["repJob"]["book"]["title"], "Shoe Dog")
        self.assertEqual(out["repJob"]["chapter_number"], 4)
        self.assertFalse(out["repJob"]["advances_cursor"])
        self.assertEqual(out["repJob"]["trigger_source"], "repeat_chapter")
        self.assertEqual(out["curAfterRepeat"]["chapter_index"], 2)

    def test_pdf_truthful_status_preserves_prose_and_renders_rupee_and_accents(self) -> None:
        out = _run_worker_node(r"""
const sources = [
  { source_id: '1', publisher: 'rbi.org.in', title: 'RBI Report', url: 'https://www.rbi.org.in/a', published_date: '15 Dec 2026', excerpt: 'Cost rose by ₹33,000 crore in café résumé naïve study.' },
  { source_id: '2', publisher: 'reuters.com', title: 'Reuters', url: 'https://www.reuters.com/b', published_date: '16 Dec 2026', excerpt: 'An inspector noted AI-generated reports shifted into strict audit mode without a cutout.' },
];
const base = {
  content_kind: 'reel',
  pillar_id: 2,
  niche: 'capital_code',
  editorial: {
    headline: '₹33,000 Crore Audit Study',
    summary: 'An inspector confirmed AI-generated claims shifted operating mode with a clean cutout café résumé naïve.',
  },
  video_script: [1, 2, 3, 4, 5, 6].map((n) => ({ scene: n, spoken_display: 'Line ' + n, tts_script: 'Line ' + n })),
};
const pendingDraft = sandbox.normalizeDraft({
  ...base,
  review_required: true,
  inspector_audit: { score: 6.8, verdict: 'NEEDS_REVIEW' },
}, sources, { pillarId: 2, niche: 'capital_code' });

const verifiedDraft = sandbox.normalizeDraft({
  ...base,
  review_required: false,
  inspector_audit: { score: 9.1, verdict: 'VERIFIED', all_gates_passed: true },
}, sources, { pillarId: 2, niche: 'capital_code' });

const extract = (bytes) => {
  const txt = Buffer.from(bytes).toString('latin1');
  return [...txt.matchAll(/\(([^()\\]*(?:\\.[^()\\]*)*)\)\s*Tj/g)].map((m) => m[1].replace(/\\([()\\])/g, '$1')).join(' ');
};
console.log(JSON.stringify({
  pendingText: extract(sandbox.buildBriefPdf(pendingDraft)),
  verifiedText: extract(sandbox.buildBriefPdf(verifiedDraft)),
  sanitized: sandbox.sanitizePdfText('₹33,000 café résumé naïve'),
}));
""")
        # Truthfulness
        self.assertIn("WORKING RESEARCH BRIEF - EDITORIAL VERIFICATION PENDING", out["pendingText"])
        self.assertNotIn("PRIMARY-SOURCE VERIFIED", out["pendingText"])
        self.assertIn("PRIMARY-SOURCE VERIFIED", out["verifiedText"])
        # Body prose words MUST NOT be word-blanked!
        for prose_word in ("inspector", "AI-generated", "mode", "cutout"):
            self.assertIn(prose_word, out["verifiedText"], f"Body prose word deleted: {prose_word}")
        # Currency & NFKD accent folding
        self.assertEqual(out["sanitized"], "Rs 33,000 cafe resume naive")
        self.assertIn("Rs 33,000", out["verifiedText"])
        self.assertIn("cafe resume naive", out["verifiedText"])


class TestPart5V7ArchitectureDocs(unittest.TestCase):
    def test_v7_docs_valid_multi_page(self) -> None:
        d = ROOT / "docs"
        html_p = d / "ENGINE1_V7_ARCHITECTURE.html"
        md_p = d / "ENGINE1_V7_ARCHITECTURE.md"
        pdf_p = d / "ENGINE1_V7_ARCHITECTURE.pdf"
        for p in (html_p, md_p, pdf_p):
            self.assertTrue(p.exists(), f"Missing {p}")
            self.assertGreater(p.stat().st_size, 2500)
        self.assertIn("<svg", html_p.read_text(encoding="utf-8"))
        self.assertIn("```mermaid", md_p.read_text(encoding="utf-8"))
        doc = pymupdf.open(pdf_p)
        self.assertGreaterEqual(len(doc), 2)
        doc.close()


if __name__ == "__main__":
    unittest.main()
