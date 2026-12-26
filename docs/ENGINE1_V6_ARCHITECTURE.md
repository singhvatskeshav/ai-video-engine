# ENGINE 1 v6.0.1 — Visual Architecture & Operations Manual

**Brand:** INTEGRATED (`@integrate.ais`) · **Spec:** `2026-12-26-engine1-v6.0.1` · **Cron:** `30 3,9,15 * * *` (UTC) · **Auto-Upload:** Disabled (human approval gate)

---

## 1. End-to-End System Topology

```mermaid
flowchart LR
    TG["Telegram Bot / Owner"] --> W["Cloudflare Worker (worker.js)"]
    CR["Cloudflare Cron (30 3,9,15 * * *)"] --> W
    W --> KV["Cloudflare KV (VIDEO_DRAFTS)<br/>cron_slot_done · book_daily_log<br/>book_studio_cursor · visual_history"]
    W -->|"repository_dispatch: research_reel"| DR["GitHub Actions: deep_research.py"]
    DR --> SR["Tier-0/1 Tavily (<=3 cr)<br/>+ loc.gov (<=1995) + World Bank"]
    SR --> IN["data_inspector.py<br/>Step A Groq/Gemini + Step B<br/>Confidence & Insight Depth (1-10)"]
    IN --> W
    W -->|"Private Card + Public A4 PDF"| TG
    TG -->|"Generate video (Approval Gate)"| W
    W -->|"repository_dispatch: render_video"| RD["GitHub Actions: render.py"]
    RD --> TTS["Sarvam bulbul:v4-flash<br/>Adaptive voice_cue + Onset Trim"]
    TTS --> COMP["html_compositor.py<br/>HyperFrames + GSAP + 6 Cover Archetypes"]
    COMP --> FF["FFmpeg CFR 30fps<br/>-14.5 LUFS Ducked Mix"]
    FF --> QA["qa_gate.py<br/>Drift / Silence / Duration Gate"]
    QA --> TG
    QA -.->|"v6.1 Hook Ready"| PUB["Buffer / YouTube Auto-Publish"]
```

---

## 2. Early Slot Auto-Cancel vs. Extra On-Demand Decision Tree

```mermaid
flowchart TD
    IN["Incoming Trigger"] --> QTrigger Type?
    Q -->|"/run_slot 9am|3pm|9pm"| EARLY["Run Exact Slot Pipeline<br/>Write cron_slot_done:DATE:SLOT<br/>fulfilled_by = early_manual (TTL 36h)"]
    Q -->|"/cancel_slot"| CANC["Write cron_slot_done:DATE:SLOT<br/>fulfilled_by = cancelled (TTL 36h)"]
    Q -->|"Cloudflare Cron Fires"| CHKcron_slot_done exists?
    CHK -->|"Yes"| SKIP["Auto-Skip (0 Tavily credits)<br/>1-line quiet Telegram log"]
    CHK -->|"No"| RUN["Run Scheduled Slot<br/>Write fulfilled_by = cron"]
    Q -->|"/automation|/capital <topic><br/>/library <book> ch N"| OD["Extra On-Demand<br/>NEVER writes cron_slot_done"]
    EARLY -->|"If 9pm"| LOG["Append book_daily_log:DATE<br/>Advance cursor past chapter"]
    RUN -->|"If 9pm"| LOG
    OD -->|"If specific book"| LOG2["Append book_daily_log:DATE<br/>(specific_book_demand; cursor untouched)"]
```

---

## 3. 3-Niche Isolation Matrix

| Niche | Persona | Slot (IST / UTC) | Aspect / Res | Runtime Cap | Visual Theme / Palette | Music Pool (Zero Overlap) | Voice Baseline |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **THE AUTOMATION EDGE** | The System Architect | 9:00 AM IST (03:30 UTC) | 9:16 (1080x1920) | 50-142s (cap 148s) | `infra_tech (#070B10 / #38BDF8)` | `tech_pulse_clean, tech_investigative` | `pitch -0.04, pace 1.09, temp 0.58` |
| **THE CAPITAL CODE** | The Forensic Auditor | 3:00 PM IST (09:30 UTC) | 9:16 (1080x1920) | 50-142s (cap 148s) | `markets_capital (#0D0F12 / #EAB308)` | `doc_cello_tension, boardroom_minimal` | `pitch -0.06, pace 1.05, temp 0.55` |
| **THE HIDDEN LIBRARY** | The Midnight Archivist | 9:00 PM IST (15:30 UTC) | 16:9 (1920x1080) / 9:16 opt | 180-270s (cap 285s) | `mindset_agency (#0E0A08 / #C8A252)` | `warm_cinema_ambient, philosophical_minimal` | `pitch -0.10, pace 0.99, temp 0.68` |

---

## 4. Zero-Drift Audio / Caption Sync & QA Gate Pipeline

```mermaid
flowchart LR
    A["voice_cue<br/>(dark_hook / origin_reveal /<br/>proof_cold / leverage_punch)"] --> B["Sarvam bulbul:v4-flash<br/>(clamped pitch/pace/temp/loudness)"]
    B --> C["PCM Silence Trim<br/>(lead <=25ms, tail <=110ms)"]
    C --> D["Pause-Valley Alignment<br/>+ -70ms Caption Lead"]
    D --> E["Integer-Frame Quantization<br/>(@30fps CFR)"]
    E --> F["Decoded FFmpeg Concat<br/>+ -14.5 LUFS Ducked Mix"]
    F --> G["qa_gate.py<br/>scene drift <=45ms · total <=60ms<br/>Book <=285s · Reel <=148s"]
```

---

## 5. Master Telegram Commands & KV Side Effects

| Command / Trigger | Channel | Action & Result | KV Keys Mutated | Tavily Cost |
| :--- | :--- | :--- | :--- | :--- |
| `/start` | Slash | Sends schedule, command list & 3-niche inline keyboard | `None` | 0 |
| `/run_slot <9am|3pm|9pm>` | Slash / NL | Runs scheduled slot early & auto-cancels today's cron | `cron_slot_done:{date}:{slot}, book_daily_log` | 0 (9pm) / <=3 |
| `/cancel_slot <9am|3pm|9pm>` | Slash | Cancels today's scheduled cron run without dispatching | `cron_slot_done:{date}:{slot} (36h TTL)` | 0 |
| `/uncancel_slot <9am|3pm|9pm>` | Slash | Clears today's lock so scheduled cron runs normally | `deletes cron_slot_done:{date}:{slot}` | 0 |
| `/slots` | Slash | Displays today's IST status for all 3 slots | `Read-only` | 0 |
| `/automation <topic>` | Slash | Extra on-demand Automation Edge 9:16 Reel (cron untouched) | `persona_memory, visual_history` | <=3 |
| `/capital <topic>` | Slash | Extra on-demand Capital Code 9:16 Reel (cron untouched) | `persona_memory, visual_history` | <=3 |
| `/library` | Slash | Runs active Book Studio chapter (16:9, 180-270s); multi-ch safe | `book_daily_log, book_studio_cursor*` | 0 |
| `/library <book/#> [ch N]` | Slash | Runs specific syllabus or custom book (cursor untouched) | `book_daily_log (specific_book_demand)` | 0 |
| `/library reel <topic>` | Slash | Explicit 9:16 Reel override under Hidden Library persona | `persona_memory, visual_history` | <=3 |
| `/books | /library status` | Slash / NL | Active book, next 3 upcoming & today's chapter count | `Read-only` | 0 |
| `/book_log [YYYY-MM-DD]` | Slash | Daily Book Studio ledger + tomorrow's next chapter | `Read-only` | 0 |
| `/skip_chapter | /skip_book` | Slash / NL | Advances chapter or rolls to next book (bounded 1..50) | `book_studio_cursor, book_syllabus` | 0 |
| `/set_book <book> [ch N]` | Slash / NL | Moves active syllabus cursor permanently (bounds-checked) | `book_studio_cursor` | 0 |
| `/next_chapter | /repeat_chapter` | Slash / NL | Drafts or re-drafts active syllabus chapter (16:9) | `book_daily_log, book_studio_cursor*` | 0 |
| `/add_book T | A | Ch | Domain` | Slash / NL | Appends book to syllabus in KV as selected | `book_syllabus` | 0 |
| `/research | research now` | Slash / NL | Dispatches next rotating pillar via slot_cursor | `slot_cursor` | <=3 |
| `/generate | Generate video` | Slash / NL | Ensures FLUX cover, compacts draft, triggers render_video | `current_draft (if cover renewed)` | 0 |
| `/theme [hint]` | Slash / NL | Opens 5-theme menu or updates theme + cover_spec atomically | `current_draft, draft:prev` | 0 |
| `/hinglish | /english` | Slash / NL | Switches narration language & voice_id on active draft | `current_draft, draft:prev` | 0 |
| `Tweak scene N / 0:XX-0:YY: ...` | NL | 2-second targeted scene patch (freezes cover & audio) | `current_draft, draft:prev` | 0 |
| `/undo | /status` | Slash / NL | Swaps draft:prev or prints full system & slot diagnostics | `current_draft <-> draft:prev` | 0 |
| `/stats [latest v s sh]` | Slash / NL | Reads or records per-niche views/saves/shares metrics | `perf_log` | 0 |
| `/skip_pillar | /reset_queue` | Slash / NL | Shifts or resets rotating pillar_cursor (1..3) | `pillar_cursor` | 0 |

## 6. Inline Buttons (`callback_data`)

| Button | `callback_data` | Action | Tavily Cost |
| :--- | :--- | :--- | :--- |
| **Automation Edge** | `niche_run:automation_edge` | On-demand Pillar 1 9:16 dispatch (cron untouched) | <=3 |
| **Capital Code** | `niche_run:capital_code` | On-demand Pillar 2 9:16 dispatch (cron untouched) | <=3 |
| **Hidden Library** | `niche_run:hidden_library` | Starts next Book Studio 16:9 chapter (advances cursor) | 0 |
| **Theme Picker (5x)** | `settheme:<theme_id>` | Switches theme & triggers patch render (cover frozen) | 0 |
| **Approve (external)** | `approve:<news_id>:v<N>` | Version-locked approval; logs approved chapter in ledger | 0 |
| **Tweak / Theme (ext)** | `tweak:* | theme:*` | Shows patch tweak examples or 5-button theme picker | 0 |

## 7. API, Model & Fallback Chain

| Layer | Primary | Fallback / Guard | Role |
| :--- | :--- | :--- | :--- |
| Primary Web Search | Tavily Search & Extract | TAVILY_MAX_CREDITS_PER_RUN = 3 | Query 1 Tier-1 + Query 2 counter + Cond. Credit 3 |
| Historical Archives | loc.gov JSON + Wikimedia | 0 Tavily credits | Strictly gated to year <= 1995 / historical books |
| Macro Time-Series | World Bank Open Data API | 0 Tavily credits | NY.GDP.MKTP.KD.ZG / FP.CPI.TOTL.ZG -> SVG chart |
| Step A Live Verifier | Groq openai/gpt-oss-120b | gpt-oss-20b -> Gemini grounding | Read-only live fact check + fallback diagnostics |
| Step B Patch & Depth | Groq qwen/qwen3.8-27b | gpt-oss-120b -> CF env.AI | Confidence score + insight_depth_score (1-10) gate |
| Script & Research LLM | Gemini 4 Hydrogen (deep) | 3.8-flash -> 3.6-flash -> 3.5-lite | 3-pass Reel / 3-stage Book Studio pipeline |
| Cover Image Gen | CF Workers AI FLUX-1 Schnell | 4 steps, zero text baked in | Fallback: SVG editorial poster in rotating archetype |
| Narration TTS | Sarvam bulbul:v4-flash | Edge-TTS Madhur/Prabhat fallback | Adaptive prosody per voice_cue (strictly clamped) |
| Stock Video B-Roll | Pexels / Coverr / Pixabay | visual_history anti-repeat IDs | Keyword relevance filter; never random junk |
| Persistence & Auth | Cloudflare KV (VIDEO_DRAFTS) | HMAC ADMIN + INTERNAL secrets | 36h slot locks, daily book log, visual_history |
| Compositor & Video | HyperFrames + GSAP + FFmpeg | Playwright Chromium (GH Actions) | CFR 30fps, -14.5 LUFS, 0.0ms decoded concat |
| v6.1 Auto-Publish Hook | Buffer / YouTube Data API | READY (zero auto-upload today) | Attaches verified brief + cover + MP4 after gate |

---

## 8. Security & Public PDF Guarantees
- `ADMIN_SECRET` & `ENGINE_INTERNAL_SECRET` decoupled HMAC authentication; zero auto-upload.
- **Public A4 Research Brief PDF (`buildBriefPdf`)**: Zero internal/AI/bot/production traces (verified by automated anti-leak regression test). Internal diagnostics (`Inspector Score`, `Insight Depth`, `Step A/B`, `Tavily`) stay strictly inside private Telegram previews & `$GITHUB_STEP_SUMMARY`.
- **Universal Dynamic Cover Engine**: 6 rotating archetypes across `9:16` (`1080x1440` safe box) and `16:9` (bottom-right `330x165` YouTube badge clearance + Top-Left Author / Top-Right Book · `CH. XX`), backed by per-niche `visual_history:{niche_id}`.
