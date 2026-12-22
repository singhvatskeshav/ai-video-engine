# Video Intelligence Engine

This repository contains the Cloudflare Worker for Telegram research briefs and the GitHub Actions video renderer.

## What happens

1. The Cloudflare Worker researches a topic and sends a PDF draft to Telegram.
2. You review or edit the text in Telegram.
3. The Worker starts a render only after you explicitly ask for a video.
4. GitHub Actions renders a 1080p video, saves a downloadable artifact, and sends it to Telegram when the Telegram repository secrets are configured.
5. YouTube upload is optional and defaults to off. If enabled, the privacy status defaults to `unlisted`.

Every brief remains a draft for human review. The research pipeline does not independently prove the claims in its sources.

## Cloudflare Worker

The live Worker is named `video`. `worker.js` expects these existing bindings:

- Secrets: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `GEMINI_API_KEY`, `TAVILY_API_KEY`, `GITHUB_PAT`, `GITHUB_OWNER`, `GITHUB_REPO`
- KV namespace: `VIDEO_DRAFTS`
- Optional text variable: `GEMINI_MODEL` (defaults to `gemini-3.8-flash`)

The `wrangler.jsonc` file records the current Worker name, KV binding, model, and two UTC schedules. Do not deploy a replacement Worker until its secret bindings have been checked in the Cloudflare dashboard.

After the Worker code is deployed, open the `video` Worker in Cloudflare and use **Settings → Triggers → Cron Triggers** to confirm:

- `30 3 * * *` for 9:00 AM India time
- `30 15 * * *` for 9:00 PM India time

Then open the Worker URL ending in `/setup-webhook` once to connect Telegram. The Worker checks Telegram's webhook secret header on incoming updates. If the bot already points to another webhook, the setup page reports that and leaves the current connection alone.

## GitHub Actions

The repository is empty until you add these files. In GitHub, open the repository, choose **Add file → Upload files**, and upload `README.md`, `render.py`, `requirements.txt`, `worker.js`, `wrangler.jsonc`, and `.gitignore` from this bundle. Commit the upload to `main`. Then choose **Add file → Create new file**, enter `.github/workflows/render_video.yml` as the filename, paste in the workflow from this bundle, and commit it. GitHub needs that workflow file before the Worker can start rendering.

In the repository, open **Settings → Secrets and variables → Actions → New repository secret** and add:

- `COVERR_API_KEY`
- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID`

The workflow can render without Coverr by using the dark fallback, and it saves a video artifact even if Telegram delivery is not configured. Never paste API keys into this repository or into chat.

Optional YouTube upload requires these additional repository secrets:

- `YOUTUBE_CLIENT_ID`
- `YOUTUBE_CLIENT_SECRET`
- `YOUTUBE_REFRESH_TOKEN`

Also add a repository variable named `YOUTUBE_UPLOAD` with value `true` to enable it. The default privacy is `unlisted`; set `YOUTUBE_PRIVACY_STATUS` to `private` or `public` only when you intend that visibility. YouTube credentials and channel permissions must be prepared in Google Cloud first.

## Video output

The renderer creates 1920×1080 landscape or 1080×1920 vertical MP4 files, uses speech synthesis for each scene, and shows a source card when the reviewed draft includes one. It adds visible Coverr attribution when Coverr stock footage is used. If stock search fails, it uses a dark background instead of failing the render.

Use the `Generate video` instruction only after reviewing the PDF. The renderer does not publish videos publicly unless YouTube is enabled and its privacy variable is explicitly set to `public`.
