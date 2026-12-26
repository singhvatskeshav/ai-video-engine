# Engine 1 v7.0.1 — Lean 2-Niche 9:16 Reels Architecture

> **Brand:** `INTEGRATED` (`@integrate.ais`) · **Spec:** `2026-12-26-engine1-v7.0.1` · **Cron:** `30 3,9 * * *` UTC (`9 AM / 3 PM IST`) · **Zero Auto-Upload**  
> **Extracted:** Niche 3 (*The Hidden Library / Book Studio / Midnight Archivist*) now runs independently in `singhvatskeshav/book-studio-engine` with dedicated Worker `book-studio` (`30 15 * * *` UTC = 9:00 PM IST) and KV `BOOK_STUDIO_KV`.

## 1. End-to-End Topology

```mermaid
flowchart LR
  T["Telegram / Cron (9a, 3p IST)"] --> W["Cloudflare Worker v7.0.1 + KV"]
  W --> R["Exa /search → Tavily (≤3 cr)
Jina Reader · World Bank"]
  R --> L["Role-Split LLM Brain
Gemini Writer · STORM Brief
SambaNova Critic · Groq Inspector"]
  L --> G["4-Gate Adversarial Inspector
Fact≥8.5 · Depth≥8.0
Hinglish≥8.5 · Hygiene=True"]
  G --> A["Telegram Approval Gate
Public A4 PDF + Private Audit Card"]
  A -->|Approved| H["HyperFrames HTML→MP4
+ mms-forced-align
+ FFmpeg Post-FX (-14.5 LUFS)"]
  H --> D["QA Gate (0.0ms Drift)
+ 6-Layout Dynamic 9:16 Cover
→ Telegram Delivery Only"]
```

## 2. Early-Slot Auto-Cancel Flow (9 AM & 3 PM IST)

```mermaid
flowchart TD
  S1["/run_slot 9am|3pm"] --> L1["Write cron_slot_done:{date}:{slot} (36h TTL)"]
  L1 --> C["scheduled() checks lock first → Quiet Auto-Skip"]
  EX["Extra /automation or /capital on-demand"] --> NO["Leaves cron_slot_done untouched"]
```

## 3. Two Strictly Isolated Faceless Reel Niches (`config/niche_personas.json` v2)

| Niche | Slot (IST) | Persona | Signature Move | Sarvam Pace | Aspect & Runtime | Music Pool |
| --- | --- | --- | --- | --- | --- | --- |
| **THE AUTOMATION EDGE** | 9:00 AM | **Glitch Witness** | `cyan_glitch_reveal` (0.18s) | `1.04` | `9:16` · 50–142s (≤148s) | `tech_pulse_clean`, `tech_investigative` |
| **THE CAPITAL CODE** | 3:00 PM | **Shadow Auditor** | `red_cost_stamp` (0.22s) | `1.00` | `9:16` · 50–142s (≤148s) | `doc_cello_tension`, `boardroom_minimal` |

## 4. Core Commands, Controls & Security

- **Slots:** `/run_slot <9am|3pm>`, `/cancel_slot <9am|3pm>`, `/uncancel_slot <9am|3pm>`, `/slots`
- **On-Demand Niches:** `/automation <topic>`, `/capital <topic>`
- **Approval & Patch:** `approve:<id>:v<n>` / `Generate video`, `tweak:`, `theme:`, `settheme:`, `/undo`, `/stats`, `/status`
- **Research & LLM Stack:** Exa `/search` → Tavily (`≤3 cr`), Jina Reader, World Bank; Gemini writer (`gemini-4-hydrogen` / `3.8-flash` / `3.6-flash` / `3.5-flash-lite`), SambaNova depth critic (Gemini fallback), Groq 4-Gate Adversarial Inspector.
- **Public PDF Guarantees:** Truthful Section 7 status (`PRIMARY-SOURCE VERIFIED` only when `!review_required && score >= 8.0 && sources >= 2`), body prose never word-blanked, `₹ → Rs ` and NFKD accent folding in `sanitizePdfText`, zero internal AI/model metadata leaks.
- **Audio & Delivery:** Sarvam `bulbul:v4-flash` (`pace: 1.04` / `1.00`) → `edge-tts` → `gTTS`, sidechain-ducked CC0 music normalized to `-14.5 LUFS`, `300ms` dead-air music duck before signature cues, `0.0ms` decoded concat drift, `≤ 44 MB` Telegram guard. Delivery order for 9:16 Reels: `sendVideo` → `sendPhoto` (9:16 cover) → `sendMessage` (Publishing Pack).
