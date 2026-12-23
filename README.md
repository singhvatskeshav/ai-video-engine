# AI Video Intelligence Engine — Engine 1 (Daily 60s Reels & Shorts)

- **Format:** Strictly `9:16` vertical (`1080×1920`), **45–58 seconds (hard cap ≤60s)**
- **Daily Schedule (1 single Cloudflare cron: `30 3,9,15 * * *` UTC):**
  - `9:00 AM IST` (`03:30 UTC`) → **Pillar 1:** Hidden Shifts & Power Structures
  - `3:00 PM IST` (`09:30 UTC`) → **Pillar 2:** Leverage, Business & Future-Proof Strategy
  - `9:00 PM IST` (`15:30 UTC`) → **Pillar 3:** High-Agency Psychology & Execution Habits
- **Live Cloudflare Worker:** `https://video.peacefulife0.workers.dev/` (deployed with `AI` FLUX binding, `VIDEO_DRAFTS` KV, `gemini-4-hydrogen` priority chain, and Telegram webhook live)
- **Active Gemini Free-Tier Chain:** `gemini-4-hydrogen` → `gemini-3.8-flash` → `gemini-3.6-flash` → `gemini-3.5-flash-lite` (+ auto-discovery fallback; zero retired models)
- **Visual & Audio Standard:**
  - `#0A0A0A` matte black, `#FFFFFF` crisp white, `#D4AF37` muted gold, `#B23A3A` muted crimson (risk/danger only)
  - Minimalist **Cloudflare Workers AI FLUX** + sharp editorial typography **9:16 Cover PNG** on every Reel
  - Poster-style Nitish Rajput dark-glass **article & YouTube-caption cutouts** with animated **`#D4AF37` gold highlighter sweep** (zero paper animations)
  - Word-by-word synced **kinetic captions** (`Edge-TTS WordBoundary` + `gTTS` fallback)
  - Slow-panning **Coverr** B-roll (+ bespoke matte-black canvas fallback), dark ambient bed + light documentary SFX, compressed `<45 MB`
- **Deep Multi-Platform Research (`deep_research.py`):** Runs on GitHub Actions (zero 30s cutoff, **zero extra GitHub secrets** via HMAC-signed Worker proxy), combining Tavily primary web search, YouTube video/interview search, Tavily `/extract`, real **YouTube caption/transcript retrieval**, and **3 dedicated Gemini passes** (50-rule Evidence Auditor → Observatory Flow Restructurer → Visual/Cover Art Director).
- **3 On-Demand Modes in Telegram:**
  1. Topic On-Demand (`Research India's grid bottleneck from AI data centers`)
  2. Guided On-Demand (`Make a Reel on X, argue Y angle, use [link]`)
  3. Bring-Your-Own-Script (`Use my exact script: ...` or `Polish my script: ...`)
- **Queue Cursor Controls:** `Skip` · `Go back` · `Jump to Pillar 2` · `Reset` · `Status`
- **Future Engine 2 Bridge:** `POST /ingest-longform` placeholder + KV `longform_clip_queue`
- **Manual GitHub Upload:** See [`GITHUB_UPLOAD_GUIDE.md`](GITHUB_UPLOAD_GUIDE.md) for click-by-click steps.
