#!/usr/bin/env python3
"""Headless unit tests for surgical Book Studio routing, cursor controls, Dark-Systems depth & PDF citations/wrap.

STRICTLY HEADLESS: zero FFmpeg, zero Playwright/Chromium, zero video/PDF rendering binaries.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import deep_research as dr
import html_compositor as hc
import qa_gate as qg
import render as rd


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

const fakeEnv = {
  TELEGRAM_BOT_TOKEN: 'test_bot_tok',
  TELEGRAM_CHAT_ID: '99999',
  GITHUB_PAT: 'ghp_test',
  GITHUB_OWNER: 'singhvatskeshav',
  GITHUB_REPO: 'ai-video-engine',
  WORKER_ORIGIN: 'https://video.peacefulife0.workers.dev',
  VIDEO_DRAFTS: {
    get: async (k) => kvStore.has(k) ? kvStore.get(k) : null,
    put: async (k, v) => { kvStore.set(k, String(v)); },
  },
};

const fakeFetch = async (url, init = {}) => {
  const u = String(url);
  if (u.includes('api.telegram.org')) {
    const body = init.body ? JSON.parse(init.body) : {};
    sentMessages.push({ endpoint: u.rsplit ? u : u.split('/').pop(), body });
    return { ok: true, status: 200, json: async () => ({ ok: true, result: {} }), text: async () => '{}' };
  }
  if (u.includes('api.github.com/repos/') && u.endsWith('/dispatches')) {
    const payload = init.body ? JSON.parse(init.body) : {};
    dispatchedJobs.push(payload);
    return { ok: true, status: 204, json: async () => ({}), text: async () => '' };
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

function sendMsg(text, updateId) {
  return sandbox.handleTelegramUpdate({
    update_id: updateId,
    message: { chat: { id: 99999 }, text },
  }, fakeEnv, 'https://video.peacefulife0.workers.dev');
}

function sendCb(data, updateId) {
  return sandbox.handleTelegramUpdate({
    update_id: updateId,
    callback_query: { id: 'cq_' + updateId, data, message: { chat: { id: 99999 } } },
  }, fakeEnv, 'https://video.peacefulife0.workers.dev');
}

(async () => {
""" + script_body + r"""
})().catch((e) => { console.error(e); process.exit(1); });
"""
    proc = subprocess.run(["node", "-e", harness, str(ROOT)], check=True, text=True, capture_output=True)
    return json.loads(proc.stdout.strip())


class TestBookStudioRoutingAndControls(unittest.TestCase):
    def test_library_routing_bare_syllabus_custom_and_explicit_reel(self) -> None:
        out = _run_worker_node(r"""
// 1. Bare /library -> active cursor Book Studio (book_chapter, 16:9, 180-270s, 0 Tavily)
await sendMsg('/library', 101);
const curAfterBare = JSON.parse(kvStore.get('book_studio_cursor') || '{}');

// 2. /library 4 ch 2 -> exact syllabus book #4 (Shoe Dog), Ch 2, without touching cursor or syllabus
await sendMsg('/library 4 ch 2', 102);

// 3. Custom book outside 50-book syllabus -> ephemeral custom Book Studio without mutating syllabus or cursor
await sendMsg('/library Propaganda by Edward Bernays ch 1', 103);
const syllabusAfterCustom = JSON.parse(kvStore.get('book_syllabus') || '[]');

// 4. Explicit /library reel <topic> and /library 9:16 <topic> -> topic mode (9:16 reel)
const reelCmd1 = sandbox.quickCommandMatch('/library reel Edward Bernays propaganda');
const reelCmd2 = sandbox.quickCommandMatch('/library 9:16 Machiavelli power trap');
// Book title containing "Short" must NOT misroute to 9:16 reel!
const shortTitleBook = sandbox.quickCommandMatch('/library A Short History of Nearly Everything ch 1');

// 5. Dispatched jobs check
const jobBare = dispatchedJobs[0]?.client_payload?.job;
const jobNum = dispatchedJobs[1]?.client_payload?.job;
const jobCustom = dispatchedJobs[2]?.client_payload?.job;

console.log(JSON.stringify({
  dispatchedCount: dispatchedJobs.length,
  jobBare, jobNum, jobCustom,
  syllabusLenAfterCustom: syllabusAfterCustom.length,
  cursorUnsetOrZero: kvStore.has('book_studio_cursor') ? curAfterBare : null,
  reelCmd1, reelCmd2, shortTitleBook,
}));
""")
        self.assertEqual(out["dispatchedCount"], 3)

        # Bare /library
        jb = out["jobBare"]
        self.assertEqual(jb["mode"], "book_chapter")
        self.assertEqual(jb["content_kind"], "book_chapter")
        self.assertEqual(jb["aspect"], "16:9")
        self.assertEqual(jb["tavily_credits_budget"], 0)
        self.assertFalse(jb["force_web_lookup"])
        self.assertEqual(jb["target_duration_sec"]["min"], 180)
        self.assertEqual(jb["target_duration_sec"]["max"], 270)
        self.assertEqual(jb["target_duration_sec"]["hard_cap"], 285)
        self.assertEqual(jb["book"]["reading_sequence"], 1)
        self.assertEqual(jb["chapter_number"], 1)
        self.assertTrue(jb["advances_cursor"])

        # /library 4 ch 2
        jn = out["jobNum"]
        self.assertEqual(jn["mode"], "book_chapter")
        self.assertEqual(jn["aspect"], "16:9")
        self.assertEqual(jn["tavily_credits_budget"], 0)
        self.assertEqual(jn["book"]["reading_sequence"], 4)
        self.assertEqual(jn["book"]["title"], "Shoe Dog")
        self.assertEqual(jn["chapter_number"], 2)
        self.assertFalse(jn["advances_cursor"])

        # Custom book outside 50-book syllabus
        jc = out["jobCustom"]
        self.assertEqual(jc["mode"], "book_chapter")
        self.assertEqual(jc["aspect"], "16:9")
        self.assertEqual(jc["tavily_credits_budget"], 0)
        self.assertEqual(jc["book"]["title"], "Propaganda")
        self.assertEqual(jc["book"]["author"], "Edward Bernays")
        self.assertEqual(jc["chapter_number"], 1)
        self.assertTrue(jc["is_custom_book"])
        self.assertFalse(jc["advances_cursor"])
        self.assertEqual(out["syllabusLenAfterCustom"], 50)
        self.assertIsNone(out["cursorUnsetOrZero"])

        # Explicit reel / 9:16 routes to topic mode (9:16)
        self.assertEqual(out["reelCmd1"]["mode"], "topic")
        self.assertEqual(out["reelCmd1"]["aspect"], "9:16")
        self.assertEqual(out["reelCmd1"]["content_kind"], "reel")
        self.assertTrue(out["reelCmd1"]["force_reel"])
        self.assertEqual(out["reelCmd2"]["mode"], "topic")
        self.assertEqual(out["reelCmd2"]["aspect"], "9:16")
        self.assertTrue(out["reelCmd2"]["force_reel"])
        # Book title containing "Short" stays in book_chapter (16:9)
        self.assertEqual(out["shortTitleBook"]["mode"], "book_chapter")
        self.assertEqual(out["shortTitleBook"]["aspect"], "16:9")
        self.assertFalse(out["shortTitleBook"]["force_reel"])

    def test_cursor_controls_skip_set_books_and_bounds(self) -> None:
        out = _run_worker_node(r"""
// Start at default Book #1 (Zero to One, 14 chapters) Ch 1
await sendMsg('/books', 201);
const msgBooksInit = sentMessages[sentMessages.length - 1].body.text;

// /skip_chapter -> Ch 2
await sendMsg('/skip_chapter', 202);
const curAfterSkipCh = JSON.parse(kvStore.get('book_studio_cursor'));

// /library skip chapter -> Ch 3
await sendMsg('/library skip chapter', 203);
const curAfterLibSkipCh = JSON.parse(kvStore.get('book_studio_cursor'));

// /set_book 1 ch 14 -> Book #1 Ch 14, then /skip_chapter rolls to Book #2 Ch 1!
await sendMsg('/set_book 1 ch 14', 204);
await sendMsg('/skip_chapter', 205);
const curAfterRoll = JSON.parse(kvStore.get('book_studio_cursor'));
const msgRoll = sentMessages[sentMessages.length - 1].body.text;

// /skip_book -> Book #3 Ch 1
await sendMsg('/skip_book', 206);
const curAfterSkipBook = JSON.parse(kvStore.get('book_studio_cursor'));

// /library skip book -> Book #4 Ch 1
await sendMsg('/library skip book', 207);
const curAfterLibSkipBook = JSON.parse(kvStore.get('book_studio_cursor'));

// /set_book Shoe Dog ch 3 -> matches #4 (index 3), ch 3
await sendMsg('/library set Shoe Dog ch 3', 208);
const curAfterSetName = JSON.parse(kvStore.get('book_studio_cursor'));

// /books shows #4 and next 3 (#5, #6, #7)
await sendMsg('/library status', 209);
const msgBooksMid = sentMessages[sentMessages.length - 1].body.text;

// Out-of-bounds /set_book 99 ch 1 rejected cleanly without mutating cursor
await sendMsg('/set_book 99 ch 1', 210);
const curAfterOob = JSON.parse(kvStore.get('book_studio_cursor'));
const msgOob = sentMessages[sentMessages.length - 1].body.text;

// Bounds check at final book #50
await sendMsg('/set_book 50 ch 1', 211);
await sendMsg('/skip_book', 212);
const curAtEnd = JSON.parse(kvStore.get('book_studio_cursor'));

// Approval callback on an on-demand draft does NOT advance cursor; cursor draft DOES advance cursor
await sendMsg('/set_book 2 ch 1', 213);
kvStore.set('current_draft', JSON.stringify({
  news_id: 'ondemand_1', content_kind: 'book_chapter', advances_cursor: false, is_custom_book: true,
  lifecycle: { version: 1 },
}));
await sendCb('approve:ondemand_1:v1', 214);
const curAfterOnDemandApprove = JSON.parse(kvStore.get('book_studio_cursor'));

kvStore.set('current_draft', JSON.stringify({
  news_id: 'sched_1', content_kind: 'book_chapter', advances_cursor: true, is_custom_book: false,
  lifecycle: { version: 1 },
}));
await sendCb('approve:sched_1:v1', 215);
const curAfterSchedApprove = JSON.parse(kvStore.get('book_studio_cursor'));

console.log(JSON.stringify({
  msgBooksInit, curAfterSkipCh, curAfterLibSkipCh, curAfterRoll, msgRoll,
  curAfterSkipBook, curAfterLibSkipBook, curAfterSetName, msgBooksMid,
  curAfterOob, msgOob, curAtEnd, curAfterOnDemandApprove, curAfterSchedApprove,
}));
""")
        self.assertIn("#1", out["msgBooksInit"])
        self.assertIn("Zero to One", out["msgBooksInit"])
        self.assertIn("The Outsiders", out["msgBooksInit"])
        self.assertIn("Business Adventures", out["msgBooksInit"])
        self.assertIn("Shoe Dog", out["msgBooksInit"])

        self.assertEqual(out["curAfterSkipCh"]["book_index"], 0)
        self.assertEqual(out["curAfterSkipCh"]["chapter_index"], 2)
        self.assertEqual(out["curAfterLibSkipCh"]["chapter_index"], 3)

        self.assertEqual(out["curAfterRoll"]["book_index"], 1)
        self.assertEqual(out["curAfterRoll"]["chapter_index"], 1)
        self.assertIn("#2", out["msgRoll"])
        self.assertIn("The Outsiders", out["msgRoll"])

        self.assertEqual(out["curAfterSkipBook"]["book_index"], 2)
        self.assertEqual(out["curAfterSkipBook"]["chapter_index"], 1)
        self.assertEqual(out["curAfterLibSkipBook"]["book_index"], 3)
        self.assertEqual(out["curAfterLibSkipBook"]["chapter_index"], 1)

        self.assertEqual(out["curAfterSetName"]["book_index"], 3)
        self.assertEqual(out["curAfterSetName"]["chapter_index"], 3)
        self.assertIn("#4", out["msgBooksMid"])
        self.assertIn("Shoe Dog", out["msgBooksMid"])
        self.assertIn("Ch 3", out["msgBooksMid"])
        self.assertIn("#5", out["msgBooksMid"])
        self.assertIn("#6", out["msgBooksMid"])
        self.assertIn("#7", out["msgBooksMid"])

        self.assertEqual(out["curAfterOob"]["book_index"], 3)
        self.assertEqual(out["curAfterOob"]["chapter_index"], 3)
        self.assertIn("out of range", out["msgOob"].lower())

        # Stays cleanly inside 50-book bounds (index 49 = Book #50)
        self.assertEqual(out["curAtEnd"]["book_index"], 49)
        self.assertEqual(out["curAtEnd"]["chapter_index"], 1)

        # Approval-gated progression leaves cursor untouched on on-demand drafts
        self.assertEqual(out["curAfterOnDemandApprove"]["book_index"], 1)
        self.assertEqual(out["curAfterOnDemandApprove"]["chapter_index"], 1)
        self.assertEqual(out["curAfterSchedApprove"]["book_index"], 1)
        self.assertEqual(out["curAfterSchedApprove"]["chapter_index"], 2)


class TestBookStudioDarkSystemsPromptAndValidation(unittest.TestCase):
    def test_stage_c_prompt_loads_hidden_library_persona_depth_and_voice_cues(self) -> None:
        prompt = dr.build_book_studio_stage_c_prompt(
            title="Propaganda",
            author="Edward Bernays",
            book_id="custom_propaganda",
            chapter_num=1,
            resolved_ch_title="Organizing Chaos",
            book_domain="Hidden Shelf — uncommon and high-leverage knowledge",
            resolved_theme="mindset_agency",
            visual_look_override="",
            special_instructions="",
            raw_context="",
            language="hinglish",
            loc_book_hits=[],
            deconstruction={"author_arguments": ["Invisible government shapes consent"]},
        )
        # Persona & worldview from config/niche_personas.json["hidden_library"]
        self.assertIn("The Midnight Archivist", prompt)
        self.assertIn("THE HIDDEN LIBRARY", prompt)
        self.assertIn("cold, analytical", prompt)
        self.assertIn("ZERO generic self-help fluff", prompt)
        # Length, words, scenes, and 5-Beat Masterclass flow
        self.assertIn("180-270 seconds", prompt)
        self.assertIn("<= 285.0s", prompt)
        self.assertIn("420-650 Hinglish words", prompt)
        self.assertIn("8-12 scenes", prompt)
        self.assertIn("Beat 1 — Chapter Title Plate (0-6s", prompt)
        self.assertIn("Beat 2 — Core Problem / Illusion", prompt)
        self.assertIn("Beat 3 — Deep Mechanism & Historical Origin", prompt)
        self.assertIn("Beat 4 — Modern System Application", prompt)
        self.assertIn("Beat 5 — Chapter Lock-In Law", prompt)
        # All 4 Sarvam story-adaptive voice cues
        for cue in ("dark_hook", "origin_reveal", "proof_cold", "leverage_punch"):
            self.assertIn(cue, prompt)
        # Persistent chrome & anti-fluff rules
        self.assertIn("Edward Bernays", prompt)
        self.assertIn("Propaganda · CH. 01", prompt)
        self.assertIn("NO social captions", prompt)
        self.assertIn("NO hashtags", prompt)
        self.assertIn("NEVER", prompt)
        self.assertNotIn("The System Architect", prompt)
        self.assertNotIn("The Forensic Auditor", prompt)

    def test_book_validator_and_8_to_12_scene_chrome(self) -> None:
        words_55 = " ".join(["system"] * 55)
        draft_ok = {
            "content_kind": "book_chapter",
            "video_script": [
                {
                    "scene": i + 1,
                    "spoken_display": words_55,
                    "voice_cue": ["dark_hook", "origin_reveal", "proof_cold", "leverage_punch"][i % 4],
                }
                for i in range(9)
            ],
        }
        res_ok = dr.validate_book_chapter_draft(draft_ok)
        self.assertTrue(res_ok["ok"], res_ok)
        self.assertEqual(res_ok["scene_count"], 9)
        self.assertEqual(res_ok["word_count"], 495)
        self.assertLessEqual(res_ok["est_duration_sec"], 285.0)
        self.assertGreaterEqual(res_ok["est_duration_sec"], 180.0)

        draft_bad = {
            "content_kind": "book_chapter",
            "video_script": [{"scene": i + 1, "spoken_display": "short line", "voice_cue": ""} for i in range(5)],
        }
        res_bad = dr.validate_book_chapter_draft(draft_bad)
        self.assertFalse(res_bad["ok"])
        self.assertEqual(len(res_bad["missing_voice_cues"]), 5)

        # Ensure html_compositor renders proportional beat labels cleanly across 10 scenes
        theme = hc.resolve_theme("mindset_agency", 3)
        brand = hc.get_brand_config()
        with tempfile.TemporaryDirectory() as tmp:
            comp_dir = hc.prepare_scene_composition_dir(
                Path(tmp) / "bk10",
                scene={"scene": 6, "spoken_display": "Deep mechanism archival test.", "on_screen_text": "HIDDEN ENGINE"},
                scene_index=6, total_scenes=10, duration=20.0, global_offset=100.0, total_duration=210.0,
                theme=theme, brand=brand, timings=[{"word": "Deep", "start": 0.1, "end": 0.4}],
                bg_path=None, is_video_bg=False, cap_meta=None, is_closing=False,
                content_kind="book_chapter",
                book_meta={"title": "Propaganda", "author": "Edward Bernays", "chapter_number": 1, "chapter_title": "Organizing Chaos"},
            )
            html_txt = (comp_dir / "index.html").read_text(encoding="utf-8")
        self.assertIn("MECHANISM &amp; ORIGIN", html_txt)
        self.assertIn('id="book-top-left">EDWARD BERNAYS<', html_txt)
        self.assertIn('id="book-top-right">PROPAGANDA · CH. 01<', html_txt)

        # Confirm render.py no longer hardcodes n_scenes != 6
        rd_src = (ROOT / "render.py").read_text(encoding="utf-8")
        self.assertNotIn("if is_book and n_scenes != 6:", rd_src)
        self.assertEqual(qg.MAX_BOOK_DURATION, 285.0)
        self.assertEqual(rd.MAX_BOOK_SECONDS, 285.0)


class TestPdfLedgerCitationsAndAuditWrap(unittest.TestCase):
    def test_python_claim_source_matching_never_defaults_to_first_source(self) -> None:
        sources = [
            {"source_id": "1", "publisher": "reuters.com", "url": "https://www.reuters.com/tech/alpha", "published_date": "10 Dec 2026"},
            {"source_id": "2", "publisher": "rbi.org.in", "url": "https://www.rbi.org.in/circulars/beta", "published_date": "15 Dec 2026"},
            {"source_id": "3", "publisher": "worldbank.org", "url": "https://data.worldbank.org/indicator/gamma", "published_date": "2025"},
        ]
        draft = {
            "verification": {
                "verified_claims": [
                    "RBI tightened NBFC risk weights per official notification.",
                    "India GDP growth benchmark recorded in World Bank series.",
                    "Unattributed generic claim with zero matching domain or audit link.",
                ],
            },
        }
        audit = {
            "verified_facts": [
                {"fact": "RBI tightened NBFC risk weights per official notification.", "source_id": "2"},
                {"fact": "India GDP growth benchmark recorded in World Bank series.", "source_id": "3"},
            ],
        }
        mappings = dr.attach_verified_claim_sources(draft, sources, audit=audit)
        self.assertEqual(mappings[0]["url"], "https://www.rbi.org.in/circulars/beta")
        self.assertEqual(mappings[1]["url"], "https://data.worldbank.org/indicator/gamma")
        # Claim 3 must remain unlinked — NEVER defaults to sources[0] (reuters.com)!
        self.assertEqual(mappings[2]["url"], "")
        self.assertEqual(mappings[2]["publisher"], "")

    def test_worker_pdf_ledger_exact_refs_and_unclipped_section7_summary(self) -> None:
        out = _run_worker_node(r"""
const longVerdict = "Independent multi-source audit verified RBI circular figures and Reuters capital-flow commentary cleanly while stripping weak blog citations so the complete sentence renders without clipping anywhere near the bottom edge of page two.";
const sources = [
  // Deliberately unsorted: general web first, Tier 1 primary second — sortSourcesByAuthority WILL reorder!
  { source_id: '1', publisher: 'techcrunch.com', title: 'Alpha piece', url: 'https://techcrunch.com/2026/alpha', published_date: '10 Dec 2026', excerpt: 'Alpha excerpt' },
  { source_id: '2', publisher: 'rbi.org.in', title: 'RBI Liquidity Circular', url: 'https://www.rbi.org.in/circulars/liq-2026', published_date: '15 Dec 2026', excerpt: 'RBI circular excerpt' },
  { source_id: '3', publisher: 'reuters.com', title: 'Reuters Markets Brief', url: 'https://www.reuters.com/markets/ind-2026', published_date: '16 Dec 2026', excerpt: 'Reuters excerpt' },
];
const draft = sandbox.normalizeDraft({
  content_kind: 'reel',
  pillar_id: 2,
  niche: 'capital_code',
  editorial: { headline: 'RBI Liquidity Shift', summary: 'Primary filing analysis.' },
  verification: {
    verified_claims: [
      'RBI tightened risk weights in the 2026 circular.',
      'Market desks repriced credit spreads according to reuters.com coverage.',
      'Unlinked commentary note without any matched reference.',
    ],
    verified_claim_sources: [
      { claim: 'RBI tightened risk weights in the 2026 circular.', source_id: '2', publisher: 'rbi.org.in', url: 'https://www.rbi.org.in/circulars/liq-2026', published_date: '15 Dec 2026' },
    ],
  },
  inspector_audit: {
    score: 8.8,
    verdict: 'VERIFIED',
    step_a_model: 'openai/gpt-oss-120b',
    step_b_model: 'qwen/qwen3.8-27b',
    verified_claims_count: 2,
    patches_count: 1,
    weak_blogs_stripped: 1,
    summary_verdict: longVerdict,
  },
  video_script: [1, 2, 3, 4, 5, 6].map((n) => ({
    scene: n, spoken_display: 'Line ' + n + ' test.', tts_script: 'Line ' + n,
    on_screen_text: 'S' + n, voice_cue: n === 1 ? 'dark_hook' : (n === 6 ? 'debate_cta' : 'proof_cold'),
  })),
}, sources, { pillarId: 2, niche: 'capital_code', creationMode: 'topic' });

const pdfBytes = sandbox.buildBriefPdf(draft);
const pdfText = Buffer.from(pdfBytes).toString('latin1');
// Extract every Tj string literal from PDF streams and unescape parentheses/backslashes
const literals = [...pdfText.matchAll(/\(([^()\\]*(?:\\.[^()\\]*)*)\)\s*Tj/g)].map((m) => m[1].replace(/\\([()\\])/g, '$1'));
const joined = literals.join(' ');
console.log(JSON.stringify({ literals, joined, longVerdict, byteLen: pdfBytes.length, triggerAccepts10Scenes: (() => {
  const compact = { content_kind: 'book_chapter', video_script: Array.from({ length: 10 }, (_, i) => ({ scene: i + 1 })) };
  return compact.video_script.length >= 5 && compact.video_script.length <= 12;
})() }));
""")
        joined = out["joined"]
        # After authority sorting: Ref #1 = rbi.org.in, Ref #2 = reuters.com, Ref #3 = techcrunch.com
        self.assertIn("[1] RBI tightened risk weights in the 2026 circular.", joined)
        self.assertIn("[Ref #1: rbi.org.in (15 Dec 2026)]", joined)
        self.assertIn("[2] Market desks repriced credit spreads according to reuters.com coverage.", joined)
        self.assertIn("[Ref #3: reuters.com (16 Dec 2026)]", joined)
        # Claim 3 must say Source unlinked — NOT Ref #1 or techcrunch.com!
        self.assertIn("[3] Unlinked commentary note without any matched reference.", joined)
        self.assertIn("[Source unlinked]", joined)
        # Verify the ENTIRE long summary_verdict survived across wrapped lines without .slice(0, 96) truncation!
        self.assertIn("Independent multi-source audit verified RBI circular figures", joined)
        self.assertIn("without clipping anywhere near the bottom edge of page two.", joined)
        # Ensure we didn't regress into a single hard-truncated 96-char fragment
        self.assertNotIn("sources[Math.min(i,", (ROOT / "worker.js").read_text(encoding="utf-8"))
        self.assertNotIn(".slice(0, 96);\n    stream += pdfText", (ROOT / "worker.js").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
