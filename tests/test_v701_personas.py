#!/usr/bin/env python3
"""Headless unit tests for Engine 1 v7.0.1 (2-Niche 9:16 Reels Architecture):
1. Locked 2 custom faceless personas (Glitch Witness & Shadow Auditor) with zero cross-bleed.
2. Sarvam pace single-source-of-truth fix (1.04 / 1.00 — no legacy defaults).
3. Gate 1 'No Receipt, No Hook' validator (`validate_hook_receipt_grounding`).
4. 6 MVP faceless SVG poses (2 niches x 3 poses) valid XML, hybrid placement, <= 2 signature cues, 300ms duck & 25% viewer interruption.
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


class TestV701TwoReelPersonas(unittest.TestCase):
    def test_two_personas_disjoint_paces_signatures_and_endings(self) -> None:
        cfg = json.loads((ROOT / "config" / "niche_personas.json").read_text(encoding="utf-8"))
        self.assertEqual(cfg["version"], "2.0")
        self.assertEqual(set(cfg["niches"].keys()), {"automation_edge", "capital_code"})

        ae = cfg["niches"]["automation_edge"]
        cc = cfg["niches"]["capital_code"]
        self.assertEqual(ae["persona_name"], "Glitch Witness")
        self.assertEqual(ae["baseline_voice"]["pace"], 1.04)
        self.assertEqual(ae["signature_move"], "cyan_glitch_reveal")
        self.assertEqual(cc["persona_name"], "Shadow Auditor")
        self.assertEqual(cc["baseline_voice"]["pace"], 1.00)
        self.assertEqual(cc["signature_move"], "red_cost_stamp")
        self.assertEqual(cc["interruption_probability"], 0.25)
        self.assertNotEqual(ae["signature_move"], cc["signature_move"])

    def test_sarvam_pace_single_source_of_truth_in_python_and_worker(self) -> None:
        self.assertEqual(rd.get_niche_baseline_pace("automation_edge"), 1.04)
        self.assertEqual(rd.get_niche_baseline_pace("capital_code"), 1.00)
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
  keys: Object.keys(n),
  ae: { name: n.automation_edge.persona_name, pace: n.automation_edge.default_sarvam_pace },
  cc: { name: n.capital_code.persona_name, pace: n.capital_code.default_sarvam_pace },
}));
"""
        proc = subprocess.run(["node", "-e", js, str(ROOT)], check=True, text=True, capture_output=True)
        out = json.loads(proc.stdout.strip())
        self.assertEqual(out["keys"], ["automation_edge", "capital_code"])
        self.assertEqual(out["ae"], {"name": "Glitch Witness", "pace": 1.04})
        self.assertEqual(out["cc"], {"name": "Shadow Auditor", "pace": 1.0})

    def test_no_receipt_no_hook_gate1_validation(self) -> None:
        sources = [{"title": "IT hiring study", "excerpt": "Fresher intake softened 18% after automation pilots."}]
        bad = {"video_script": [{"scene": 1, "spoken_display": "Company ne junior jobs delete kiya."}]}
        self.assertFalse(di.validate_hook_receipt_grounding(bad, sources)["ok"])
        good = {"video_script": [{"scene": 1, "spoken_display": "AI ne kaam aasaan kiya. Toh naye logon ki hiring 18% kam kyun hui?"}]}
        self.assertTrue(di.validate_hook_receipt_grounding(good, sources)["ok"])

    def test_six_mvp_svgs_valid_and_midnight_archivist_removed(self) -> None:
        self.assertFalse((ROOT / "assets" / "personas" / "midnight_archivist").exists())
        self.assertFalse((ROOT / "config" / "book_syllabus.json").exists())
        for slug in ("glitch_witness", "shadow_auditor"):
            for pose in ("hook", "proof", "law"):
                p = ROOT / "assets" / "personas" / slug / f"{pose}.svg"
                self.assertTrue(p.exists(), f"Missing SVG: {p}")
                tree = ET.fromstring(p.read_text(encoding="utf-8"))
                self.assertTrue(tree.tag.endswith("svg"))

        for nid, expected_sig in (("automation_edge", "cyan_glitch_reveal"), ("capital_code", "red_cost_stamp")):
            draft = {
                "content_kind": "reel", "niche": nid, "aspect": "9:16", "news_id": f"ep_{nid}",
                "video_script": [{"scene": i, "on_screen_text": f"BEAT {i}"} for i in range(1, 7)],
            }
            spec = hfc.build_hyperframes_composition_spec(draft, force_viewer_interruption=(nid == "capital_code"))
            self.assertEqual(spec["signature_move"], expected_sig)
            self.assertLessEqual(spec["signature_cues_count"], 2)
            sfx = rd.build_signature_sfx_filter(expected_sig)
            self.assertEqual(sfx["dead_air_duck_ms"], 300)


if __name__ == "__main__":
    unittest.main()
