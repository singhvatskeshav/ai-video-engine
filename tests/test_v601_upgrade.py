#!/usr/bin/env python3
"""Headless unit tests for Engine 1 v6.0.1 + Public PDF, Jargon/Visual Guards & Dynamic Cover Engine.

STRICTLY HEADLESS: zero Chromium, zero Playwright, zero FFmpeg video renders.
"""

from __future__ import annotations

import json
import os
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
import html_compositor as hc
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
const __worker__ = vm.runInContext('__default_export__', sandbox);

function sendMsg(text, updateId) {
  return sandbox.handleTelegramUpdate({
    update_id: updateId,
    message: { chat: { id: 99999 }, text },
  }, fakeEnv, 'https://video.peacefulife0.workers.dev');
}

async function fireCron(utcIso) {
  const waits = [];
  await __worker__.scheduled(
    { scheduledTime: new Date(utcIso).getTime() },
    fakeEnv,
    { waitUntil: (p) => waits.push(p) },
  );
  await Promise.all(waits);
}

(async () => {
""" + script_body + r"""
})().catch((e) => { console.error(e); process.exit(1); });
"""
    proc = subprocess.run(["node", "-e", harness, str(ROOT)], check=True, text=True, capture_output=True)
    return json.loads(proc.stdout.strip().splitlines()[-1])


class TestPart1EarlySlotAndCronAutoCancel(unittest.TestCase):
    def test_run_slot_auto_cancels_cron_cancel_uncancel_and_ondemand_separate(self) -> None:
        out = _run_worker_node(r"""
const dateIst = sandbox.formatIstDateKey(new Date('2026-12-26T10:00:00Z'));

// 1. Extra on-demand commands do NOT touch cron_slot_done
await sendMsg('/automation AI agent lock-in', 1);
await sendMsg('/capital RBI liquidity circular', 2);
await sendMsg('/library 4 ch 2', 3);
const locksAfterOnDemand = {
  s1: await sandbox.readSlotLock(fakeEnv, 'slot_1_9am', dateIst),
  s2: await sandbox.readSlotLock(fakeEnv, 'slot_2_3pm', dateIst),
  s3: await sandbox.readSlotLock(fakeEnv, 'slot_3_9pm', dateIst),
};

// 2. /run_slot 9pm triggers slot early & writes cron_slot_done lock
await sendMsg('/run_slot 9pm', 4);
const msgRun9pm = sentMessages[sentMessages.length - 1].body.text;
const lock9pm = await sandbox.readSlotLock(fakeEnv, 'slot_3_9pm', dateIst);
const dispBeforeCron = dispatchedJobs.length;

// 3. Simulated 9:00 PM IST cron (15:30 UTC) auto-skips cleanly without dispatching!
await fireCron('2026-12-26T15:30:00Z');
const dispAfterCronSkip = dispatchedJobs.length;
const msgCronSkip = sentMessages[sentMessages.length - 1].body.text;

// 4. /cancel_slot 3pm & /uncancel_slot 3pm + /slots
await sendMsg('/cancel_slot 3pm', 5);
const lock3pmCancelled = await sandbox.readSlotLock(fakeEnv, 'slot_2_3pm', dateIst);
await sendMsg('/slots', 6);
const msgSlots = sentMessages[sentMessages.length - 1].body.text;
await sendMsg('/uncancel_slot 3pm', 7);
const lock3pmRestored = await sandbox.readSlotLock(fakeEnv, 'slot_2_3pm', dateIst);

// 5. Natural phrasing "run 9am slot now"
const natCmd = sandbox.quickCommandMatch('run 9am slot now');

console.log(JSON.stringify({
  locksAfterOnDemand, msgRun9pm, lock9pm,
  dispBeforeCron, dispAfterCronSkip, msgCronSkip,
  lock3pmCancelled, msgSlots, lock3pmRestored, natCmd,
}));
""")
        self.assertIsNone(out["locksAfterOnDemand"]["s1"])
        self.assertIsNone(out["locksAfterOnDemand"]["s2"])
        self.assertIsNone(out["locksAfterOnDemand"]["s3"])
        self.assertEqual(out["lock9pm"]["fulfilled_by"], "early_manual")
        self.assertIn("cancelled", out["msgRun9pm"].lower())
        self.assertEqual(out["dispAfterCronSkip"], out["dispBeforeCron"])
        self.assertIn("Skipped 9:00 PM IST cron", out["msgCronSkip"])
        self.assertEqual(out["lock3pmCancelled"]["fulfilled_by"], "cancelled")
        self.assertIn("FULFILLED EARLY", out["msgSlots"])
        self.assertIn("CANCELLED", out["msgSlots"])
        self.assertIn("PENDING", out["msgSlots"])
        self.assertIsNone(out["lock3pmRestored"])
        self.assertEqual(out["natCmd"]["type"], "RUN_SLOT")
        self.assertEqual(out["natCmd"]["slot_hint"], "9am")


class TestPart2DailyBookStudioLedger(unittest.TestCase):
    def test_multi_chapter_same_day_specific_demand_and_book_log(self) -> None:
        out = _run_worker_node(r"""
const dateIst = sandbox.formatIstDateKey();

// 1. /run_slot 9pm -> dispatches Book #1 Ch 1, logs early_slot_9pm; Part 7: cursor does NOT advance on dispatch!
await sendMsg('/run_slot 9pm', 11);
const curAfterDisp1 = JSON.parse(kvStore.get('book_studio_cursor') || '{"book_index":0,"chapter_index":1}');
// Confirm approval via approve: callback advances cursor -> Ch 2
const d1 = sandbox.normalizeDraft({ content_kind: 'book_chapter', book_id: 'zero_to_one', book_title: 'Zero to One', book_author: 'Peter Thiel', chapter_number: 1, advances_cursor: true, trigger_source: 'early_slot_9pm', news_id: 'bk_1', video_script: [{ scene: 1, spoken_display: 'A' }, { scene: 2, spoken_display: 'B' }, { scene: 3, spoken_display: 'C' }, { scene: 4, spoken_display: 'D' }, { scene: 5, spoken_display: 'E' }] }, [], { niche: 'hidden_library', creationMode: 'book_chapter' });
await fakeEnv.VIDEO_DRAFTS.put('current_draft', JSON.stringify(d1));
await sandbox.handleCallbackQuery({ id: 'cq1', data: 'approve:' + d1.news_id + ':v1', message: { chat: { id: 99999 } } }, fakeEnv, 'https://video.peacefulife0.workers.dev');
const cur1 = JSON.parse(kvStore.get('book_studio_cursor'));

// 2. /library same day -> dispatches Book #1 Ch 2, approve advances cursor -> Ch 3
await sendMsg('/library', 12);
const d2 = sandbox.normalizeDraft({ content_kind: 'book_chapter', book_id: 'zero_to_one', book_title: 'Zero to One', book_author: 'Peter Thiel', chapter_number: 2, advances_cursor: true, trigger_source: 'extra_syllabus_chapter', news_id: 'bk_2', video_script: [{ scene: 1, spoken_display: 'A' }, { scene: 2, spoken_display: 'B' }, { scene: 3, spoken_display: 'C' }, { scene: 4, spoken_display: 'D' }, { scene: 5, spoken_display: 'E' }] }, [], { niche: 'hidden_library', creationMode: 'book_chapter' });
await fakeEnv.VIDEO_DRAFTS.put('current_draft', JSON.stringify(d2));
await sandbox.handleCallbackQuery({ id: 'cq2', data: 'approve:' + d2.news_id + ':v1', message: { chat: { id: 99999 } } }, fakeEnv, 'https://video.peacefulife0.workers.dev');
const cur2 = JSON.parse(kvStore.get('book_studio_cursor'));

// 3. /library 4 ch 2 -> logs specific_book_demand WITHOUT corrupting cursor (stays at Book #1 Ch 3!)
await sendMsg('/library 4 ch 2', 13);
const cur3 = JSON.parse(kvStore.get('book_studio_cursor'));

const logToday = JSON.parse(kvStore.get('book_daily_log:' + dateIst));
await sendMsg('/book_log', 14);
const msgBookLog = sentMessages[sentMessages.length - 1].body.text;
await sendMsg('/books', 15);
const msgBooks = sentMessages[sentMessages.length - 1].body.text;

const chJobs = dispatchedJobs.map((d) => ({
  title: d.client_payload.job.book.title,
  ch: d.client_payload.job.chapter_number,
  src: d.client_payload.job.trigger_source,
}));

console.log(JSON.stringify({ curAfterDisp1, cur1, cur2, cur3, logToday, msgBookLog, msgBooks, chJobs }));
""")
        self.assertEqual(out["chJobs"][0], {"title": "Zero to One", "ch": 1, "src": "early_slot_9pm"})
        self.assertEqual(out["chJobs"][1], {"title": "Zero to One", "ch": 2, "src": "extra_syllabus_chapter"})
        self.assertEqual(out["chJobs"][2], {"title": "Shoe Dog", "ch": 2, "src": "specific_book_demand"})

        # Part 7: cursor did NOT advance on dispatch; cleanly advances only on approval!
        self.assertEqual(out["curAfterDisp1"]["chapter_index"], 1)
        self.assertEqual(out["cur1"]["chapter_index"], 2)
        self.assertEqual(out["cur2"]["chapter_index"], 3)
        self.assertEqual(out["cur3"]["book_index"], 0)
        self.assertEqual(out["cur3"]["chapter_index"], 3)

        self.assertEqual(out["logToday"]["chapters_today_count"], 3)
        self.assertIn("Chapters logged: 3", out["msgBookLog"])
        self.assertIn("Tomorrow's next scheduled: #1 \"Zero to One\" by Peter Thiel — Ch 3", out["msgBookLog"])
        self.assertIn("Today's Book Activity: 3 chapter(s) generated today", out["msgBooks"])


class TestPart3DeadlyBlackAndJargonFirewall(unittest.TestCase):
    def test_jargon_firewall_cta_and_quote_faithfulness_and_depth_gate(self) -> None:
        draft = {
            "niche": "automation_edge",
            "editorial": {"headline": "Database Crash Study", "summary": "1,700 companies run legacy deployments."},
            "video_script": [
                {
                    "scene": 1,
                    "spoken_display": "OLTP systems with deterministic empirical concurrency face multi-writer race conditions. 1,700 companies use X without safety locks.",
                    "tts_script": "OLTP systems face race conditions.",
                },
                {
                    "scene": 2,
                    "spoken_display": "So just upskill in AI and stay informed. Reply OBEY or BUILD below.",
                    "tts_script": "Just upskill in AI.",
                },
            ],
            "social_metadata": {"pinned_comment": "Wait."},
        }
        sources = [{"source_id": "1", "title": "Report", "publisher": "reuters.com", "url": "https://www.reuters.com/tech/db", "excerpt": "1,700 companies use X in production."}]

        # 1. Depth evaluation flags missing 3rd-order fields, platitudes, jargon, and lazy OBEY/BUILD CTA
        depth = di.evaluate_insight_depth(draft)
        self.assertLess(depth["insight_depth_score"], 7.5)
        self.assertFalse(depth["ok"])
        self.assertIn("upskill in ai", depth["platitudes_found"])
        self.assertIn("oltp", depth["jargon_found"])
        self.assertIn("deterministic", depth["jargon_found"])
        self.assertIn("race conditions", depth["jargon_found"])
        self.assertIn("empirical", depth["jargon_found"])

        # 2. Quote-to-claim faithfulness catches unsupported modifier attached to cited number
        flags = di.check_quote_claim_faithfulness(draft, sources)
        self.assertTrue(any("without safety locks" in f for f in flags), flags)

        # 3. Jargon simplifier rewrites banned terms into everyday analogies
        audit = dr.audit_and_simplify_plain_hinglish(draft)
        self.assertEqual(audit["remaining_jargon"], [])
        self.assertIn("live transaction system", draft["video_script"][0]["spoken_display"].lower())

        # 4. Step B sharpening trigger runs Pass 2 when insight_depth_score < 7.5 and writes Insight Depth to $GITHUB_STEP_SUMMARY
        class FakeResp:
            def __init__(self, code: int, payload: dict):
                self.status_code = code
                self.ok = 200 <= code < 300
                self._p = payload
                self.text = json.dumps(payload)
            def json(self) -> dict:
                return self._p

        step_b_calls = []

        def fake_post(url, headers=None, json=None, data=None, timeout=45):
            if json and json.get("tools"):
                return FakeResp(200, {"choices": [{"message": {"content": "Verified report from reuters.com: 1,700 companies use X."}}]})
            step_b_calls.append(1)
            return FakeResp(200, {"choices": [{"message": {"content": __import__("json").dumps({
                "score": 8.9,
                "insight_depth_score": 5.5 if len(step_b_calls) == 1 else 8.6,
                "verdict": "PATCHED",
                "verified_claims_count": 1,
                "flagged_issues": [],
                "weak_domains_to_strip": [],
                "hidden_plumbing_patch": "Shared write queues collide at save time while cloud lock-in bills retry compute.",
                "silent_beneficiary_and_payer_patch": "Cloud billing meter captures retries while engineering teams absorb downtime.",
                "cold_asymmetric_lever_patch": "Isolate billing writes into an append-only ledger before scaling seats.",
                "pinned_comment_patch": "Will you keep shared writes or switch to locked ledgers: TRUST or LOCK?",
                "summary_verdict": "Depth sharpened using verified facts only.",
            })}}]})

        with tempfile.TemporaryDirectory() as tmp:
            summary_md = Path(tmp) / "summary.md"
            with patch.dict(os.environ, {"GITHUB_STEP_SUMMARY": str(summary_md)}):
                updated, _, report = di.run_inspection(
                    draft, sources, groq_api_key="gsk_test", http_post=fake_post, report_path=None, retry_delay=0.0,
                )
            summary_txt = summary_md.read_text(encoding="utf-8")
        self.assertEqual(len(step_b_calls), 2, "Should trigger Step B Pass 2 when insight_depth_score < 7.5")
        self.assertIn("Insight Depth", summary_txt)
        self.assertIn("insight_depth_score", report)
        self.assertTrue(updated.get("hidden_plumbing"))


class TestPublicPdfAntiLeak(unittest.TestCase):
    def test_public_pdf_contains_zero_internal_or_ai_footprints(self) -> None:
        out = _run_worker_node(r"""
const sources = [
  { source_id: '1', publisher: 'rbi.org.in', title: 'RBI 2026 Circular', url: 'https://www.rbi.org.in/circulars/2026', published_date: '15 Dec 2026', excerpt: 'Risk weights raised for unsecured loans.' },
  { source_id: '2', publisher: 'reuters.com', title: 'Reuters Brief', url: 'https://www.reuters.com/markets/rbi', published_date: '16 Dec 2026', excerpt: 'Banks repriced consumer lending spreads.' },
];
const draft = sandbox.normalizeDraft({
  content_kind: 'reel',
  pillar_id: 2,
  niche: 'capital_code',
  creation_mode: 'topic',
  recency_mode: 'news',
  recency_label: 'Recency mode: News',
  tavily_credits_used: 2,
  editorial: { headline: 'Hidden Cost of No-Cost EMI', summary: 'Subvention fees shift interest into merchant pricing.' },
  hidden_plumbing: 'Merchant discounts subsidize 0% loans while card fees reset silently.',
  silent_beneficiary_and_payer: 'Lenders collect upfront discounts while cash buyers overpay.',
  cold_asymmetric_lever: 'Demand the cash-checkout invoice discount before swiping.',
  comparison_rows: [
    { dimension: 'Merchant Fee', baseline_2023_2025: '1.8% average', current_2026: '3.2% average', india_angle: 'Tier-1 smartphone retail', global_angle: 'BNPL fee compression across US/EU retailers' },
  ],
  verification: {
    verified_claims: ['RBI raised unsecured loan risk weights in official circular.'],
    verified_claim_sources: [{ claim: 'RBI raised unsecured loan risk weights in official circular.', source_id: '1', publisher: 'rbi.org.in', url: 'https://www.rbi.org.in/circulars/2026', published_date: '15 Dec 2026' }],
    contradictions: ['Banks reported stable delinquency trends.'],
    limitations_and_uncertainty: ['Banks reported stable delinquency trends.'],
  },
  inspector_audit: {
    score: 9.1,
    insight_depth_score: 8.7,
    verdict: 'VERIFIED',
    step_a_model: 'openai/gpt-oss-120b',
    step_b_model: 'qwen/qwen3.8-27b',
    patches_count: 3,
    weak_blogs_stripped: 2,
    summary_verdict: 'Inspector verified via Tavily and auto-patches.',
  },
  video_config: { music_track: 'doc_cello_tension' },
  video_script: [1, 2, 3, 4, 5, 6].map((n) => ({
    scene: n, spoken_display: 'Line ' + n, tts_script: 'Line ' + n, on_screen_text: 'T' + n,
    article_cutout: n === 2 ? { show: true, source_id: '1', highlight_quote: 'Risk weights raised for unsecured loans.' } : { show: false },
  })),
}, sources, { pillarId: 2, niche: 'capital_code', creationMode: 'topic' });

const pdfBytes = sandbox.buildBriefPdf(draft);
const pdfText = Buffer.from(pdfBytes).toString('latin1');
const literals = [...pdfText.matchAll(/\(([^()\\]*(?:\\.[^()\\]*)*)\)\s*Tj/g)].map((m) => m[1].replace(/\\([()\\])/g, '$1'));
const telegramCard = sandbox.buildExecutiveCard(draft);
console.log(JSON.stringify({ joined: literals.join(' '), telegramCard }));
""")
        low_pdf = out["joined"].lower()
        banned_terms = [
            "human approval", "tavily", "inspector", "step a:", "step b:",
            "gpt-oss", "qwen", "auto-patches", "weak blogs", "notebooklm",
            "mode:", "music:", "recency:", "editor lens", "viewer lens",
            "cutout", "visual evidence map", "insight depth", "ai-generated",
        ]
        for term in banned_terms:
            self.assertNotIn(term, low_pdf, f"Public PDF leaked banned term: {term}")
        self.assertIn("PRIMARY-SOURCE VERIFIED", out["joined"])
        self.assertIn("7. METHODOLOGY & SOURCE VERIFICATION", out["joined"])
        self.assertIn("6. KEY PRIMARY EXCERPTS", out["joined"])
        # Private Telegram preview MUST still retain full telemetry!
        self.assertIn("Inspector Score:", out["telegramCard"])
        self.assertIn("Insight Depth:", out["telegramCard"])
        self.assertIn("Step A:", out["telegramCard"])
        self.assertIn("Tavily:", out["telegramCard"])


class TestDynamicCoversVisualMemoryAndHeroClean(unittest.TestCase):
    def test_historical_gate_blocks_2026_tech_and_hero_strips_scene_numbers(self) -> None:
        self.assertFalse(dr.is_explicitly_historical_topic("2026 OLTP database race conditions", "automation_edge"))
        self.assertFalse(rd.is_explicitly_historical_scene({"visual_query": "server rack 2026", "is_historical": False}, {"niche": "automation_edge"}))
        self.assertTrue(dr.is_explicitly_historical_topic("Edward Bernays propaganda 1928", "capital_code"))
        self.assertTrue(rd.is_explicitly_historical_scene({"visual_query": "printing press 1928", "is_historical": True}, {"niche": "hidden_library"}))

        theme = hc.resolve_theme("infra_tech", 1)
        brand = hc.get_brand_config()
        for bad_label in ("1 SYS //", "2 ARCH //", "7 LEVER //"):
            html_out = hc._build_kinetic_html({"on_screen_text": bad_label, "metric_badge": bad_label}, False, brand, theme)
            self.assertNotIn(bad_label, html_out)

    def test_dynamic_cover_engine_all_3_niches_antirepeat_safe_zones_and_fallback(self) -> None:
        # 1. Worker KV visual_history isolation & rotation across 4 consecutive episodes per niche
        out = _run_worker_node(r"""
const results = {};
for (const niche of ['automation_edge', 'capital_code', 'hidden_library']) {
  const layouts = [];
  for (let i = 0; i < 4; i++) {
    const hist = await sandbox.loadVisualHistory(fakeEnv, niche);
    const isBook = niche === 'hidden_library';
    const spec = sandbox.selectDynamicCoverSpec({
      content_kind: isBook ? 'book_chapter' : 'reel',
      niche,
      book_author: 'Edward Bernays',
      chapter_number: i + 1,
      editorial: { headline: 'Unique Story ' + niche + ' #' + i },
    }, hist);
    layouts.push(spec.layout_archetype);
    await sandbox.appendVisualHistory(fakeEnv, niche, {
      layout_archetype: spec.layout_archetype,
      camera_angle: spec.camera_angle,
      focal_motif: spec.focal_subject,
      pexels_ids: ['px_' + niche + '_' + i],
    });
  }
  results[niche] = { layouts, hist: await sandbox.loadVisualHistory(fakeEnv, niche) };
}
console.log(JSON.stringify(results));
""")
        for niche in ("automation_edge", "capital_code", "hidden_library"):
            lays = out[niche]["layouts"]
            # Never repeats immediately preceding 2 archetypes!
            for i in range(2, len(lays)):
                self.assertNotEqual(lays[i], lays[i - 1], f"{niche} repeated layout {lays}")
                self.assertNotEqual(lays[i], lays[i - 2], f"{niche} repeated within last 2 {lays}")
            # Strictly isolated per-niche pexels IDs!
            self.assertTrue(all(pid.startswith(f"px_{niche}_") for pid in out[niche]["hist"]["recent_pexels_ids"]))

        # 2. Safe-zone CSS assertions for 9:16 & 16:9 + FLUX fallback config
        for niche, is_book in (("automation_edge", False), ("capital_code", False), ("hidden_library", True), ("hidden_library", False)):
            draft = {
                "content_kind": "book_chapter" if is_book else "reel",
                "niche": niche,
                "book_title": "Propaganda",
                "book_author": "Edward Bernays",
                "chapter_number": 3,
                "editorial": {"headline": "Hidden Fee Trap"},
                "cover_spec": dr.build_dynamic_cover_spec({
                    "content_kind": "book_chapter" if is_book else "reel",
                    "niche": niche,
                    "book_title": "Propaganda",
                    "book_author": "Edward Bernays",
                    "chapter_number": 3,
                    "editorial": {"headline": "Hidden Fee Trap"},
                }),
            }
            cov_html, meta = hc.build_dynamic_cover_html(draft, bg_rel="", is_book=is_book)
            self.assertTrue(meta["used_fallback_svg"])
            self.assertIn("cov-fallback-svg", cov_html)
            if is_book:
                self.assertEqual(meta["width"], 1920)
                self.assertEqual(meta["height"], 1080)
                self.assertIn('id="cov-top-left">EDWARD BERNAYS<', cov_html)
                self.assertIn('id="cov-top-right">PROPAGANDA · CH. 03<', cov_html)
                self.assertIn('data-zone="yt-badge-clear"', cov_html)
            else:
                self.assertEqual(meta["width"], 1080)
                self.assertEqual(meta["height"], 1920)
                self.assertIn("top:240px; height:1440px;", cov_html)
                self.assertIn("left:68px; right:68px;", cov_html)

            fb = rd.build_cover_fallback_config(draft, reason="timeout")
            self.assertFalse(fb["blank_canvas"])
            self.assertIn(fb["layout_archetype"], hc.COVER_LAYOUT_ARCHETYPES)


class TestArchitectureDocsPack(unittest.TestCase):
    def test_docs_html_pdf_md_exist_and_pdf_valid(self) -> None:
        docs_dir = ROOT / "docs"
        p_html = docs_dir / "ENGINE1_V7_ARCHITECTURE.html"
        p_pdf = docs_dir / "ENGINE1_V7_ARCHITECTURE.pdf"
        p_md = docs_dir / "ENGINE1_V7_ARCHITECTURE.md"
        for p in (p_html, p_pdf, p_md):
            self.assertTrue(p.exists(), f"Missing {p}")
            self.assertGreater(p.stat().st_size, 2500, f"Unexpectedly small {p}")
        self.assertIn("<svg", p_html.read_text(encoding="utf-8"))
        self.assertIn("```mermaid", p_md.read_text(encoding="utf-8"))
        pdf_doc = pymupdf.open(p_pdf)
        self.assertGreaterEqual(len(pdf_doc), 2)
        full_txt = " ".join(pg.get_text() for pg in pdf_doc)
        self.assertIn("SYSTEM TOPOLOGY", full_txt)
        self.assertIn("book_daily_log", full_txt)
        pdf_doc.close()


if __name__ == "__main__":
    unittest.main()
