#!/usr/bin/env python3
"""Headless unit tests for Engine 1 v7.0.1:
1. Locked 3 custom faceless personas (config/niche_personas.json v2) with zero cross-bleed.
2. Sarvam pace single-source-of-truth fix (1.04 / 1.00 / 0.93 — no old 1.10 / 0.99 defaults).
3. Gate 1 'No Receipt, No Hook' validator (`validate_hook_receipt_grounding`).
4. 9 MVP faceless SVG poses (3 niches x 3 poses) valid XML, hybrid placement, <= 2 signature cues, 300ms duck & 25% viewer interruption.
"""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import data_inspector as di
import hyperframes_compositor as hfc
import render as rd


class TestV701CustomFacelessPersonas(unittest.TestCase):
    def test_three_personas_disjoint_paces_signatures_and_endings(self) -> None:
        cfg = json.loads((ROOT / "config" / "niche_personas.json").read_text(encoding="utf-8"))
        self.assertEqual(cfg["version"], "2.0")
        self.assertEqual(cfg["spec_version"], "2026-12-26-engine1-v7.0.1")

        ae = cfg["niches"]["automation_edge"]
        cc = cfg["niches"]["capital_code"]
        hl = cfg["niches"]["hidden_library"]

        self.assertEqual(ae["persona_name"], "Glitch Witness")
        self.assertEqual(ae["narrative_mode"], "socratic_proof_urgency")
        self.assertEqual(ae["signature_move"], "cyan_glitch_reveal")
        self.assertEqual(ae["baseline_voice"]["pace"], 1.04)
        self.assertEqual(ae["baseline_voice"]["pitch"], -0.04)
        self.assertEqual(ae["baseline_voice"]["loudness"], 1.05)
        self.assertEqual(ae["baseline_voice"]["temperature"], 0.55)
        self.assertEqual(ae["ending_protocol"], "law_plus_either_or_loop")

        self.assertEqual(cc["persona_name"], "Shadow Auditor")
        self.assertEqual(cc["narrative_mode"], "forensic_receipt_auditor")
        self.assertEqual(cc["interruption_probability"], 0.25)
        self.assertEqual(cc["signature_move"], "red_cost_stamp")
        self.assertEqual(cc["baseline_voice"]["pace"], 1.00)
        self.assertEqual(cc["baseline_voice"]["pitch"], -0.10)
        self.assertEqual(cc["baseline_voice"]["loudness"], 1.04)
        self.assertEqual(cc["baseline_voice"]["temperature"], 0.50)
        self.assertEqual(cc["ending_protocol"], "law_plus_either_or_loop")

        self.assertEqual(hl["persona_name"], "Midnight Archivist")
        self.assertEqual(hl["narrative_mode"], "archival_story_sparring")
        self.assertEqual(hl["mid_chapter_pause_prompt"], "tum kya karte?")
        self.assertEqual(hl["signature_move"], "folio_open_and_law_seal")
        self.assertEqual(hl["baseline_voice"]["pace"], 0.93)
        self.assertEqual(hl["baseline_voice"]["pitch"], -0.14)
        self.assertEqual(hl["baseline_voice"]["loudness"], 1.00)
        self.assertEqual(hl["baseline_voice"]["temperature"], 0.48)
        self.assertEqual(hl["ending_protocol"]["book_chapter"], "sealed_law_no_cta")
        self.assertEqual(hl["ending_protocol"]["reel"], "law_plus_either_or_loop")

        # Disjoint signature moves
        sigs = {ae["signature_move"], cc["signature_move"], hl["signature_move"]}
        self.assertEqual(len(sigs), 3)

    def test_sarvam_pace_single_source_of_truth_in_python_and_worker(self) -> None:
        # Python render.py must NOT fall back to legacy 1.10 / 0.99 defaults
        self.assertEqual(rd.get_niche_baseline_pace("automation_edge"), 1.04)
        self.assertEqual(rd.get_niche_baseline_pace("capital_code"), 1.00)
        self.assertEqual(rd.get_niche_baseline_pace("hidden_library", is_book=True), 0.93)
        self.assertFalse(hasattr(rd, "SARVAM_DEFAULT_PACE_REEL"))
        self.assertFalse(hasattr(rd, "SARVAM_DEFAULT_PACE_BOOK"))

        for nid, exp_base in (("automation_edge", 1.04), ("capital_code", 1.00), ("hidden_library", 0.93)):
            p = rd.resolve_scene_sarvam_prosody(nid, "", is_book=(nid == "hidden_library"))
            self.assertEqual(p["baseline_pace"], exp_base)
            self.assertEqual(p["pace"], exp_base)

        # Clamping holds under extreme voice_cue delta
        p_hook = rd.resolve_scene_sarvam_prosody("hidden_library", "dark_hook", is_book=True)
        self.assertTrue(0.85 <= p_hook["pace"] <= 1.15)
        self.assertTrue(-0.25 <= p_hook["pitch"] <= 0.15)

        # worker.js NICHES default_sarvam_pace reflects JSON verbatim
        js = r"""
const fs = require('fs');
const vm = require('vm');
const path = require('path');
const root = process.argv[1];
const personas = JSON.parse(fs.readFileSync(path.join(root, 'config', 'niche_personas.json'), 'utf8'));
let src = fs.readFileSync(path.join(root, 'worker.js'), 'utf8')
  .replace(/^\s*import\s+NICHE_PERSONAS_CFG.*$/m, '')
  .replace(/export\s+default\s*\{/, 'const __default_export__ = {')
  .replace(/^\s*export\s+(async\s+)?function\s+/gm, '$1function ')
  .replace(/^\s*export\s+const\s+/gm, 'const ');
const sb = { NICHE_PERSONAS_CFG: personas, console, URL, URLSearchParams, TextEncoder, TextDecoder, Uint8Array, ArrayBuffer, Date, Math, JSON, RegExp, Object, Array, String, Number, Boolean, Error, Map, Set, Intl, encodeURIComponent, decodeURIComponent, isNaN, isFinite, parseInt, parseFloat, setTimeout, clearTimeout };
vm.createContext(sb);
vm.runInContext(src, sb);
const n = vm.runInContext('NICHES', sb);
console.log(JSON.stringify({
  ae: { name: n.automation_edge.persona_name, pace: n.automation_edge.default_sarvam_pace },
  cc: { name: n.capital_code.persona_name, pace: n.capital_code.default_sarvam_pace },
  hl: { name: n.hidden_library.persona_name, pace: n.hidden_library.default_sarvam_pace },
}));
"""
        proc = subprocess.run(["node", "-e", js, str(ROOT)], check=True, text=True, capture_output=True)
        out = json.loads(proc.stdout.strip())
        self.assertEqual(out["ae"], {"name": "Glitch Witness", "pace": 1.04})
        self.assertEqual(out["cc"], {"name": "Shadow Auditor", "pace": 1.0})
        self.assertEqual(out["hl"], {"name": "Midnight Archivist", "pace": 0.93})

    def test_no_receipt_no_hook_gate1_validation(self) -> None:
        sources = [{"title": "IT hiring study", "excerpt": "Fresher intake softened 18% after automation pilots."}]

        bad1 = {"video_script": [{"scene": 1, "spoken_display": "Company ne junior jobs delete kiya."}]}
        r1 = di.validate_hook_receipt_grounding(bad1, sources)
        self.assertFalse(r1["ok"])
        self.assertTrue(any("delete kiya" in u for u in r1["ungrounded_claims"]))
        self.assertTrue(r1["tightened_hook"])

        bad2 = {"video_script": [{"scene": 1, "spoken_display": "Usi din se sab badal gaya market mein."}]}
        r2 = di.validate_hook_receipt_grounding(bad2, sources)
        self.assertFalse(r2["ok"])
        self.assertTrue(any("sab badal gaya" in u for u in r2["ungrounded_claims"]))

        good = {"video_script": [{"scene": 1, "spoken_display": "AI ne kaam aasaan kiya. Toh naye logon ki hiring 18% kam kyun hui?"}]}
        r3 = di.validate_hook_receipt_grounding(good, sources)
        self.assertTrue(r3["ok"])
        self.assertEqual(r3["ungrounded_claims"], [])

    def test_nine_mvp_svgs_valid_hybrid_presence_and_cue_budget(self) -> None:
        # 1. All 9 MVP SVGs exist & parse as valid XML with <svg> root
        for slug in ("glitch_witness", "shadow_auditor", "midnight_archivist"):
            for pose in ("hook", "proof", "law"):
                p = ROOT / "assets" / "personas" / slug / f"{pose}.svg"
                self.assertTrue(p.exists(), f"Missing SVG: {p}")
                tree = ET.fromstring(p.read_text(encoding="utf-8"))
                self.assertTrue(tree.tag.endswith("svg"), f"Invalid root tag in {p}: {tree.tag}")

        # 2. Hybrid presence + <= 2 signature cues + 300ms dead-air duck + SFX filters
        for nid, is_book, expected_sig in (
            ("automation_edge", False, "cyan_glitch_reveal"),
            ("capital_code", False, "red_cost_stamp"),
            ("hidden_library", True, "folio_open_and_law_seal"),
        ):
            draft = {
                "content_kind": "book_chapter" if is_book else "reel",
                "niche": nid,
                "aspect": "16:9" if is_book else "9:16",
                "news_id": f"ep_{nid}",
                "video_script": [{"scene": i, "on_screen_text": f"BEAT {i}"} for i in range(1, 7)],
            }
            spec = hfc.build_hyperframes_composition_spec(draft, force_viewer_interruption=(nid == "capital_code"))
            self.assertEqual(spec["presence_mode"], "hybrid")
            self.assertEqual(spec["signature_move"], expected_sig)
            self.assertLessEqual(spec["signature_cues_count"], 2)
            self.assertGreaterEqual(spec["signature_cues_count"], 1)

            # Hook, proof, and law scenes carry SVG poses; middle evidence scenes stay pose-free!
            poses = [sc["persona_pose"] for sc in spec["scenes"]]
            self.assertEqual(poses[0], "hook")
            self.assertEqual(poses[-1], "law")
            self.assertIn("proof", poses)
            self.assertTrue(any(p is None for p in poses), f"Middle scenes must stay full-screen evidence: {poses}")

            for sc in spec["scenes"]:
                if sc["signature_cue"]:
                    self.assertEqual(sc["signature_cue"]["dead_air_duck_ms"], 300)
                if sc["persona_pose"]:
                    self.assertTrue(sc["persona_svg"] and (ROOT / sc["persona_svg"]).exists())

            sfx = rd.build_signature_sfx_filter(expected_sig)
            self.assertEqual(sfx["dead_air_duck_ms"], 300)
            self.assertTrue(sfx["ffmpeg_af"])

            if is_book:
                self.assertEqual(spec["ending_protocol"], "sealed_law_no_cta")
                self.assertFalse(spec["viewer_interruption"]["active"])
            elif nid == "capital_code":
                self.assertTrue(spec["viewer_interruption"]["active"])
                self.assertEqual(spec["viewer_interruption"]["label"], "VIEWER?")
                self.assertIn("highpass=f=380", rd.build_viewer_interruption_audio_filter())
            else:
                self.assertFalse(spec["viewer_interruption"]["active"])


if __name__ == "__main__":
    unittest.main()
