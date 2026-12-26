# Engine 1 v7.0 — Enterprise Faceless Free-Tier Architecture

> **Brand:** `INTEGRATED` (`@integrate.ais`) · **Spec:** `2026-12-26-engine1-v7.0` · **Cron:** `30 3,9,15 * * *` UTC (`9 AM / 3 PM / 9 PM IST`) · **Zero Auto-Upload**

## 1. End-to-End Topology

```mermaid
flowchart LR
  T["Telegram / Cron (9a, 3p, 9p IST)"] --> W["Cloudflare Worker v7.0 + KV"]
  W --> R["Exa /search → Tavily (≤3 cr)
Jina Reader · loc.gov · World Bank"]
  R --> L["Role-Split LLM Brain
Gemini Writer · STORM Brief
SambaNova Critic · Groq Inspector"]
  L --> G["4-Gate Adversarial Inspector
Fact≥8.5 · Depth≥8.0
Hinglish≥8.5 · Hygiene=True"]
  G --> A["Telegram Approval Gate
Public A4 PDF + Private Audit Card"]
  A -->|Approved Once| H["HyperFrames HTML→MP4
+ mms-forced-align (fp32)
+ FFmpeg Post-FX (-14.5 LUFS)"]
  H --> D["QA Gate (0.0ms Drift)
+ 6-Layout Dynamic Cover
→ Telegram Delivery Only"]
```

## 2. Early-Slot Auto-Cancel & Idempotent Cursor Integrity (Part 7)

```mermaid
flowchart TD
  S1["/run_slot 9am|3pm|9pm"] --> L1["Write cron_slot_done:{date}:{slot} (36h TTL)"]
  L1 --> C["scheduled() checks lock first → Quiet Auto-Skip"]
  EX["Extra /automation, /capital, /library <book>, /repeat_chapter"] --> NO["Leaves cron_slot_done untouched"]
  NO --> DISP["Dispatch NEVER advances book_studio_cursor"]
  DISP --> APP["handleApproveVideo / approve: callback"]
  APP --> IDEM["advanceBookCursorOnceForDraft()
Checks !draft.cursor_advanced → advances ONCE & persists"]
```

## 3. Three Strictly Isolated Faceless Niches (`config/niche_personas.json` v2)

| Niche | Slot (IST) | Narrative Mode | Avatar Slot | Aspect & Runtime | Music Pool |
| --- | --- | --- | --- | --- | --- |
| **THE AUTOMATION EDGE** | 9:00 AM | `suspense_dialogue_hook` | `faceless_silhouette` | `9:16` · 50–142s (≤148s) | `tech_pulse_clean`, `tech_investigative` |
| **THE CAPITAL CODE** | 3:00 PM | `forensic_monologue` | `stylized_editorial_cutout` | `9:16` · 50–142s (≤148s) | `doc_cello_tension`, `boardroom_minimal` |
| **THE HIDDEN LIBRARY** | 9:00 PM | `archival_storyteller` | `none` (archival noir) | `16:9` · 180–270s (≤285s, 420–650w) | `warm_cinema_ambient`, `philosophical_minimal` |

## 4. Core Commands & Controls

- **Slots:** `/run_slot <9am|3pm|9pm>`, `/cancel_slot <slot>`, `/uncancel_slot <slot>`, `/slots`
- **Book Studio:** `/library`, `/library <book # or name> [ch N]`, `/library reel <topic>`, `/repeat_chapter` (`advances_cursor: false`), `/skip_chapter`, `/skip_book`, `/set_book <book> [ch N]`, `/books`, `/book_log [YYYY-MM-DD]`
- **Approval & Patch:** `approve:<id>:v<n>` / `Generate video` (idempotent cursor lock), `tweak:`, `theme:`, `settheme:`
- **Research & LLM Stack:** Exa `/search` → Tavily (`≤3 cr`), Jina Reader, `loc.gov`, World Bank; Gemini writer, SambaNova critic (Gemini fallback), Groq 4-Gate Inspector.
- **Public PDF Guarantees (Part 7):** Truthful Section 7 status (`PRIMARY-SOURCE VERIFIED` only when `!review_required && score >= 8.0 && sources >= 2`), body prose never word-blanked, `₹ → Rs ` and NFKD accent folding in `sanitizePdfText`.
