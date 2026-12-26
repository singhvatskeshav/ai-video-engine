# AI Video Intelligence Engine — Engine 1 v7.0.1 (2-Niche 9:16 Reels Engine)

> **Note:** Niche 3 (**The Hidden Library / Book Studio / Midnight Archivist**) has been extracted to the standalone repository [`singhvatskeshav/book-studio-engine`](https://github.com/singhvatskeshav/book-studio-engine) with its own Cloudflare Worker (`book-studio`) and KV (`BOOK_STUDIO_KV`).

- **Format:** Strictly `9:16` vertical (`1080×1920`), **50–142s target (`<= 148s` hard cap, 6–12 scenes)**
- **Daily Schedule (single Cloudflare cron: `30 3,9 * * *` UTC):**
  - `9:00 AM IST` (`03:30 UTC`) → **THE AUTOMATION EDGE** (`automation_edge`, **Glitch Witness**, Sarvam `pace: 1.04`, `infra_tech`)
  - `3:00 PM IST` (`09:30 UTC`) → **THE CAPITAL CODE** (`capital_code`, **Shadow Auditor**, Sarvam `pace: 1.00`, `markets_capital`)
- **Live Cloudflare Worker:** `https://video.peacefulife0.workers.dev/` (`spec_version: 2026-12-26-engine1-v7.0.1`)
- **Rendering & Sync:** HyperFrames (`Apache-2.0`) HTML-to-MP4 + `html_compositor.py` fallback, `mms-forced-align`, Sarvam `bulbul:v4-flash` → `edge-tts` → `gTTS`, FFmpeg Post-FX (`-14.5 LUFS`, `0.0ms` drift, `≤ 44 MB` guard).
- **4-Gate Adversarial Inspector:** Exa → Tavily (`≤ 3` credits), Jina Reader, World Bank, Gemini Writer, SambaNova Depth Critic, Groq 4-Gate Inspector.
- **Slot Controls:** `/run_slot <9am|3pm>`, `/cancel_slot <9am|3pm>`, `/uncancel_slot <9am|3pm>`, `/slots`, `/automation <topic>`, `/capital <topic>`.
- **Zero Auto-Upload:** Telegram delivery only (1080p MP4 Reel + 9:16 Cover JPG + Publishing Pack).
