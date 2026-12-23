// AI Video Intelligence Engine — Engine 1 (Daily 60-Second Reels & Shorts)
// Format: Strictly 9:16 (1080x1920), 45-58 seconds (never over 60s)
// Schedule: 1 Cloudflare cron trigger `30 3,9,15 * * *` (UTC) -> 9 AM / 3 PM / 9 PM IST

const PILLARS = [
  {
    id: 1,
    key: "pillar_1",
    slot_ist: "9:00 AM IST",
    utc_hour: 3,
    name: "Hidden Shifts & Power Structures",
    short_name: "Pillar 1 · Hidden Shifts",
    focus: "Hidden structural shifts, power structures, capital flows, policy incentives, supply chains, AI bottlenecks, and second-order global/India consequences — always backed by primary evidence, never conspiracy claims.",
    search_seed: "AI infrastructure energy supply chain policy shift primary report dataset institutional analysis",
    tone_hint: "Calm investigative observatory documentary — reveal the hidden mechanism with cold clarity.",
  },
  {
    id: 2,
    key: "pillar_2",
    slot_ist: "3:00 PM IST",
    utc_hour: 9,
    name: "Leverage, Business & Future-Proof Strategy",
    short_name: "Pillar 2 · Leverage & Strategy",
    focus: "Asymmetric opportunities, boring high-margin industries, business moats, pricing tactics, career positioning, and concrete future-proof strategy built for the next 10 years.",
    search_seed: "business moat pricing power emerging industry talent shortage economic report study",
    tone_hint: "Sharp strategic advisor — turn awareness of shifts into grounded, realistic leverage.",
  },
  {
    id: 3,
    key: "pillar_3",
    slot_ist: "9:00 PM IST",
    utc_hour: 15,
    name: "High-Agency Psychology & Execution Habits",
    short_name: "Pillar 3 · Psychology & Habits",
    focus: "Anti-fluff cognitive biases, decision frameworks, deep focus systems, mental models, inversion, second-order thinking, and execution habits grounded in behavioral science and real case studies.",
    search_seed: "cognitive bias behavioral economics decision making research study focus psychology",
    tone_hint: "Quiet, piercing mental clarity — expose the trap and give one crisp operating principle.",
  },
];

const HARD_EXCLUSIONS = [
  "Sports scores, match recaps, or athlete gossip",
  "Celebrity drama, movies, entertainment news, or pop-culture gossip",
  "Shallow daily breaking news with no structural or second-order lesson",
  "Generic motivational fluff (e.g. 'wake up at 5 AM', 'just grind harder')",
  "Unverified conspiracy theories lacking official reports, budgets, filings, or primary evidence",
];

const FUNDAMENTAL_RULES = [
  "Source verification: Verify information against credible sources.",
  "Multi-source validation: Seek independent corroboration.",
  "Fact-opinion separation: Never present opinions as facts.",
  "Originality: Never simply rewrite another publication.",
  "Timestamp accuracy: Track event time and publication time separately.",
  "Context preservation: Explain the background.",
  "Attribution: Identify who made each important claim.",
  "Evidence hierarchy: Prefer primary evidence over commentary.",
  "Uncertainty disclosure: Explicitly state what remains unknown.",
  "No fabrication: Never invent quotes, statistics, or sources.",
  "Headline accuracy: Headlines must reflect the actual story.",
  "Geographic accuracy: Identify the correct location and jurisdiction.",
  "Numerical accuracy: Independently validate important figures.",
  "Conflict identification: Disclose relevant conflicts of interest.",
  "Balanced representation: Include materially relevant perspectives.",
  "Privacy protection: Avoid unnecessary personal information.",
  "Defamation prevention: Do not publish unsupported allegations as facts.",
  "Cultural sensitivity: Account for cultural and regional context.",
  "Correction tracking: Preserve correction history.",
  "Duplicate detection: Detect previously published developments.",
  "Event differentiation: Distinguish new developments from old events.",
  "Manipulation detection: Identify propaganda and coordinated campaigns.",
  "Media verification: Verify images, videos, and their origins.",
  "Statistical context: Explain denominators and comparison periods.",
  "Causal discipline: Do not confuse correlation with causation.",
  "Legal compliance: Respect applicable laws and restrictions.",
  "Source transparency: Explain how information was obtained.",
  "AI transparency: Disclose meaningful AI-generated or altered content.",
  "Editorial review: Escalate high-risk stories for human review.",
  "Update management: Revisit stories when material facts change.",
];

const ADVANCED_RULES = [
  "Negative evidence rule: Absence of evidence is not evidence of absence.",
  "Source independence rule: Five outlets repeating one original source do not constitute five independent confirmations.",
  "Embargo integrity: Never publish embargoed information before authorized release.",
  "Premature certainty prohibition: Developing events must not be described as settled.",
  "Survivorship bias detection: Do not report only successful examples when failures materially change the picture.",
  "Base-rate rule: Explain how frequently an event normally occurs before presenting an unusual statistic.",
  "Denominator rule: A percentage must have an understandable underlying population.",
  "Selection-bias detection: Explain how the reported sample was selected.",
  "Quote-context preservation: Never remove qualifying language that changes a speaker's meaning.",
  "Temporal decay: Old information must not be presented as current.",
  "Source laundering prevention: Repeated citations to an unverified original claim do not make it verified.",
  "Correction propagation: If an underlying fact changes, identify every affected published story.",
  "Synthetic media detection: Treat suspicious audio, images, and videos as unverified until authenticated.",
  "Conflict-of-interest disclosure: Identify relevant financial, political, or institutional relationships.",
  "False-equivalence prevention: Do not give unsupported claims the same evidentiary weight as established facts.",
  "Forecast accountability: Track previous predictions against actual outcomes.",
  "Counterfactual discipline: Do not claim what would have happened under an alternative scenario without evidence.",
  "Uncertainty calibration: Confidence must reflect evidence quality, not the AI's writing confidence.",
  "Vulnerable-person protection: Apply additional safeguards to children, victims, and vulnerable sources.",
  "Public-interest exception: Consider whether sensitive information genuinely serves a public interest before publishing it.",
];

const EDITORIAL_RULES_TEXT = [
  "PART A — 30 Fundamental Universal Rules:",
  ...FUNDAMENTAL_RULES.map((r, i) => `A${i + 1}. ${r}`),
  "",
  "PART B — 20 Rare & Advanced Editorial Rules:",
  ...ADVANCED_RULES.map((r, i) => `B${i + 1}. ${r}`),
].join("\n");

const BANNED_CLICHES = [
  "in today's fast-paced world",
  "delve",
  "game-changer",
  "unlock",
  "tapestry",
  "revolutionize",
  "let's dive in",
  "buckle up",
  "ever wondered",
];

// Active Dec 2026 free-tier Gemini priority chains (hard ban on retired models)
const GEMINI_DEEP_CHAIN = [
  "gemini-4-hydrogen",
  "gemini-3.8-flash",
  "gemini-3.6-flash",
  "gemini-3.5-flash-lite",
];
const GEMINI_FAST_CHAIN = [
  "gemini-3.5-flash-lite",
  "gemini-3.8-flash",
  "gemini-3.6-flash",
  "gemini-4-hydrogen",
];
const BANNED_GEMINI_PATTERN = /^(?:gemini-1\.|gemini-2\.0|gemini-2\.5|gemini-4-argon)/i;
const EXCLUDED_MODEL_TYPES = /(embedding|imagen|veo|tts|audio|live|robotics|computer-use|aqa|bison|gecko|learnlm)/i;

const VOICE_PRESETS = {
  "en-US-AndrewMultilingualNeural": "Crisp Indian-US Strategist (Default)",
  "en-IN-PrabhatNeural": "Crisp Indian Strategist",
  "en-US-ChristopherNeural": "Deep US Strategist",
};

const DEFAULT_TIME_RANGES = ["0:00-0:08", "0:08-0:20", "0:20-0:33", "0:33-0:46", "0:46-0:55"];
const STORY_HISTORY_LIMIT = 40;
const LONGFORM_QUEUE_LIMIT = 30;
const COVER_TTL_SECONDS = 604800; // 7 days
const GITHUB_DISPATCH_MAX_BYTES = 58000;
const FLUX_MODEL = "@cf/black-forest-labs/flux-1-schnell";

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);

    // Health & binding diagnostics (no secrets exposed)
    if (request.method === "GET" && (url.pathname === "/" || url.pathname === "/health")) {
      const queue = await loadLongformQueue(env);
      const cursor = await getPillarCursor(env);
      return json({
        ok: true,
        service: "ai-video-intelligence-engine-1",
        engine: "Engine 1 — Daily 60s Reels & Shorts (9:16, 1080x1920)",
        spec_version: "2026-12-23-engine1-v2",
        configured: {
          telegram_token: Boolean(trimEnv(env.TELEGRAM_BOT_TOKEN)),
          telegram_chat_id: Boolean(trimEnv(env.TELEGRAM_CHAT_ID)),
          gemini: Boolean(trimEnv(env.GEMINI_API_KEY)),
          tavily: Boolean(trimEnv(env.TAVILY_API_KEY)),
          github: Boolean(trimEnv(env.GITHUB_PAT) && trimEnv(env.GITHUB_OWNER) && trimEnv(env.GITHUB_REPO)),
          kv_drafts: Boolean(env.VIDEO_DRAFTS),
          workers_ai: Boolean(env.AI),
        },
        models: {
          deep_chain: GEMINI_DEEP_CHAIN,
          fast_chain: GEMINI_FAST_CHAIN,
          pinned_model: trimEnv(env.GEMINI_MODEL) || null,
          flux_cover_model: FLUX_MODEL,
        },
        editorial: {
          rules_total: FUNDAMENTAL_RULES.length + ADVANCED_RULES.length,
          pillars: PILLARS.map((p) => ({ id: p.id, slot_ist: p.slot_ist, name: p.name })),
          current_cursor_pillar: PILLARS[cursor].id,
          hard_exclusions_count: HARD_EXCLUSIONS.length,
        },
        schedule: {
          cron_utc: "30 3,9,15 * * *",
          slots_ist: ["9:00 AM IST -> Pillar 1", "3:00 PM IST -> Pillar 2", "9:00 PM IST -> Pillar 3"],
        },
        longform_clip_queue_count: queue.length,
        endpoints: [
          "/", "/health", "/check-gemini", "/setup-webhook?force=1",
          "/test-brief", "/telegram", "/cover-asset/:id", "/ingest-longform",
        ],
      });
    }

    // Active Gemini probe (never reveals API key)
    if (request.method === "GET" && url.pathname === "/check-gemini") {
      try {
        requireBindings(env, ["GEMINI_API_KEY"]);
        const probe = await callGeminiWithFallback(
          env,
          'Return strictly valid JSON: {"ok": true, "engine": "engine1", "status": "ready"}',
          { mode: "deep", responseJson: true, maxOutputTokens: 120 },
        );
        return json({
          ok: true,
          selected_model: probe.model,
          priority_chain: GEMINI_DEEP_CHAIN,
          pinned_model: trimEnv(env.GEMINI_MODEL) || null,
          response_preview: probe.text.slice(0, 200),
          attempts: probe.attempts,
          discovered_models: probe.discoveredModels,
        });
      } catch (error) {
        logError("gemini check failed", error);
        return json({
          ok: false,
          priority_chain: GEMINI_DEEP_CHAIN,
          error: sanitizeError(error, 400),
          attempts: error?.attempts || [],
          discovered_models: error?.discoveredModels || [],
        }, 502);
      }
    }

    // Set or refresh Telegram webhook (supports ?force=1)
    if (["GET", "POST"].includes(request.method) && url.pathname === "/setup-webhook") {
      try {
        requireBindings(env, ["TELEGRAM_BOT_TOKEN"]);
        const force = url.searchParams.get("force") === "1";
        const secret = await deriveSecret(trimEnv(env.TELEGRAM_BOT_TOKEN), "video-engine:telegram-webhook:v2");
        const target = `${url.origin}/telegram`;
        const existing = await telegramApi(env, "getWebhookInfo", {});
        const existingUrl = existing?.result?.url || "";
        if (!force && existingUrl && existingUrl !== target) {
          let existingHost = "another webhook";
          try { existingHost = new URL(existingUrl).host; } catch { /* ignore */ }
          return json({
            ok: false,
            error: "Telegram already points to another webhook. Open /setup-webhook?force=1 to replace it.",
            existing_host: existingHost,
          }, 409);
        }
        const response = await telegramApi(env, "setWebhook", {
          url: target,
          secret_token: secret,
          allowed_updates: ["message"],
          drop_pending_updates: false,
        });
        return json({ ok: true, forced: force, webhook: target, secret_version: "v2", telegram: response });
      } catch (error) {
        logError("webhook setup failed", error);
        return json({ ok: false, error: "Webhook setup failed. Check Worker logs and bindings." }, 502);
      }
    }

    // Browser test endpoint (dispatches deep GitHub runner if available, else runs Worker fallback)
    if (["GET", "POST"].includes(request.method) && url.pathname === "/test-brief") {
      try {
        requireBindings(env, ["GEMINI_API_KEY", "TAVILY_API_KEY", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "VIDEO_DRAFTS"]);
        const pillarParam = Number.parseInt(url.searchParams.get("pillar") || "", 10);
        const topic = (url.searchParams.get("topic") || "").trim().slice(0, 300) || null;
        const pillar = pillarParam >= 1 && pillarParam <= 3
          ? PILLARS[pillarParam - 1]
          : PILLARS[await getPillarCursor(env)];
        const result = await startResearchJob(env, {
          creation_mode: topic ? "topic" : "pillar",
          pillar_id: pillar.id,
          topic,
          user_instructions: "",
          source_urls: [],
          custom_script: "",
          script_mode: null,
          origin: url.origin,
          prefer_sync_fallback: true,
        });
        return json({ ok: true, ...result });
      } catch (error) {
        logError("test brief failed", error);
        return json({ ok: false, error: sanitizeError(error, 350) }, 502);
      }
    }

    // Signed FLUX cover asset endpoint (keeps GitHub dispatch payload tiny, zero CF tokens in GitHub)
    if (request.method === "GET" && url.pathname.startsWith("/cover-asset/")) {
      try {
        requireBindings(env, ["TELEGRAM_BOT_TOKEN", "VIDEO_DRAFTS"]);
        const id = decodeURIComponent(url.pathname.slice("/cover-asset/".length)).trim();
        const exp = Number.parseInt(url.searchParams.get("exp") || "0", 10);
        const sig = url.searchParams.get("sig") || "";
        if (!id || !/^[A-Za-z0-9_-]{4,80}$/.test(id)) return new Response("Invalid id", { status: 400 });
        if (!Number.isFinite(exp) || exp < Math.floor(Date.now() / 1000)) return new Response("Link expired", { status: 403 });
        const expected = await deriveSecret(trimEnv(env.TELEGRAM_BOT_TOKEN), `video-engine:cover:${id}:${exp}`);
        if (!(await secureEqual(sig, expected))) return new Response("Unauthorized", { status: 401 });

        const bytes = await env.VIDEO_DRAFTS.get(`cover:${id}`, { type: "arrayBuffer" });
        if (!bytes) return new Response("Cover not found", { status: 404 });
        return new Response(bytes, {
          headers: {
            "content-type": "image/jpeg",
            "cache-control": "public, max-age=3600",
          },
        });
      } catch (error) {
        logError("cover asset serve failed", error);
        return new Response("Error loading cover", { status: 500 });
      }
    }

    // Future Engine 2 Bridge (weekly 15-min YouTube Worker -> Engine 1 clip jobs queue)
    if (request.method === "POST" && url.pathname === "/ingest-longform") {
      try {
        requireBindings(env, ["TELEGRAM_BOT_TOKEN", "VIDEO_DRAFTS"]);
        const rawBody = await request.text();
        const sig = request.headers.get("x-engine-signature") || "";
        const expected = await deriveSecret(trimEnv(env.TELEGRAM_BOT_TOKEN), `video-engine:bridge:${rawBody}`);
        if (!(await secureEqual(sig, expected))) return json({ ok: false, error: "Unauthorized" }, 401);

        const payload = JSON.parse(rawBody || "{}");
        const entry = {
          job_id: `lf_${crypto.randomUUID().slice(0, 8)}`,
          youtube_url: String(payload.youtube_url || "").slice(0, 400),
          title: String(payload.title || "Untitled Longform Episode").slice(0, 200),
          pillar_id: [1, 2, 3].includes(Number(payload.pillar_id)) ? Number(payload.pillar_id) : 1,
          clips: Array.isArray(payload.clips) ? payload.clips.slice(0, 6) : [],
          received_at: new Date().toISOString(),
          status: "queued",
        };
        const queue = await loadLongformQueue(env);
        const updated = [...queue, entry].slice(-LONGFORM_QUEUE_LIMIT);
        await env.VIDEO_DRAFTS.put("longform_clip_queue", JSON.stringify(updated));
        return json({ ok: true, queued_job_id: entry.job_id, queue_length: updated.length });
      } catch (error) {
        logError("ingest-longform failed", error);
        return json({ ok: false, error: "Invalid bridge payload" }, 400);
      }
    }

    // Signed internal proxy endpoints for GitHub Actions Deep Research Runner (ZERO extra GitHub Secrets!)
    if (request.method === "POST" && url.pathname.startsWith("/api/research-step/")) {
      try {
        requireBindings(env, ["TELEGRAM_BOT_TOKEN", "VIDEO_DRAFTS"]);
        const rawBody = await request.text();
        const providedSig = request.headers.get("x-engine-signature") || "";
        const expectedSig = await deriveSecret(trimEnv(env.TELEGRAM_BOT_TOKEN), `video-engine:research-step:${rawBody}`);
        if (!(await secureEqual(providedSig, expectedSig))) {
          return json({ ok: false, error: "Unauthorized" }, 401);
        }
        const step = url.pathname.slice("/api/research-step/".length);
        const body = JSON.parse(rawBody || "{}");

        if (step === "tavily-search") {
          const results = await searchTavily(env, String(body.query || ""), {
            maxResults: Number(body.max_results) || 6,
            includeDomains: Array.isArray(body.include_domains) ? body.include_domains : undefined,
          });
          return json({ ok: true, results });
        }
        if (step === "tavily-extract") {
          const urls = Array.isArray(body.urls) ? body.urls.slice(0, 3).map(String) : [];
          const extracted = await extractTavilyUrls(env, urls);
          return json({ ok: true, results: extracted });
        }
        if (step === "gemini") {
          const result = await callGeminiWithFallback(env, String(body.prompt || ""), {
            mode: body.mode === "fast" ? "fast" : "deep",
            responseJson: body.response_json !== false,
            maxOutputTokens: Math.min(Number(body.max_output_tokens) || 8192, 12000),
          });
          return json({
            ok: true,
            model: result.model,
            text: result.text,
            parsed: body.response_json !== false ? parseJsonSafe(result.text) : null,
          });
        }
        if (step === "story-history") {
          const history = await loadStoryHistory(env);
          return json({ ok: true, history });
        }
        if (step === "deliver") {
          const delivered = await finalizeAndDeliverDraft(env, body, url.origin);
          return json({ ok: true, ...delivered });
        }
        if (step === "error") {
          await sendTelegramText(
            env,
            `Deep research paused: ${String(body.message || "An unexpected issue occurred while gathering sources.").slice(0, 220)} Please try again in a minute.`,
          );
          return json({ ok: true });
        }
        return json({ ok: false, error: "Unknown research step" }, 404);
      } catch (error) {
        logError("research-step proxy failed", error);
        return json({ ok: false, error: sanitizeError(error, 320) }, 502);
      }
    }

    // Telegram Webhook (dual v1/v2 HMAC auth for zero-downtime transitions)
    if (url.pathname === "/telegram") {
      if (request.method !== "POST") return new Response("Method not allowed", { status: 405 });
      try {
        requireBindings(env, ["TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "VIDEO_DRAFTS"]);
        const provided = request.headers.get("x-telegram-bot-api-secret-token") || "";
        const token = trimEnv(env.TELEGRAM_BOT_TOKEN);
        const [expectedV2, expectedV1] = await Promise.all([
          deriveSecret(token, "video-engine:telegram-webhook:v2"),
          deriveSecret(token, "video-engine:telegram-webhook:v1"),
        ]);
        const [okV2, okV1] = await Promise.all([
          secureEqual(provided, expectedV2),
          secureEqual(provided, expectedV1),
        ]);
        if (!okV2 && !okV1) return new Response("Unauthorized", { status: 401 });

        const update = await request.json();
        ctx.waitUntil(handleTelegramUpdate(update, env, url.origin));
        return new Response("OK");
      } catch (error) {
        logError("telegram update rejected", error);
        return new Response("Bad request", { status: 400 });
      }
    }

    return json({ ok: false, error: "Not found" }, 404);
  },

  // Single cron trigger: `30 3,9,15 * * *` (UTC) -> 9 AM / 3 PM / 9 PM IST
  async scheduled(controller, env, ctx) {
    const scheduledDate = new Date(controller.scheduledTime || Date.now());
    const utcHour = scheduledDate.getUTCHours();
    const pillar = pillarForUtcHour(utcHour);
    const origin = trimEnv(env.WORKER_ORIGIN) || "https://video.peacefulife0.workers.dev";

    ctx.waitUntil((async () => {
      await env.VIDEO_DRAFTS.put("pillar_cursor", String((pillar.id) % PILLARS.length));
      await startResearchJob(env, {
        creation_mode: "pillar",
        pillar_id: pillar.id,
        topic: null,
        user_instructions: "",
        source_urls: [],
        custom_script: "",
        script_mode: null,
        origin,
        prefer_sync_fallback: true,
        is_scheduled: true,
      });
    })());
  },
};

function pillarForUtcHour(utcHour) {
  if (utcHour === 3) return PILLARS[0]; // 9:00 AM IST -> Pillar 1
  if (utcHour === 9) return PILLARS[1]; // 3:00 PM IST -> Pillar 2
  if (utcHour === 15) return PILLARS[2]; // 9:00 PM IST -> Pillar 3
  return PILLARS[0];
}

function trimEnv(value) {
  return String(value ?? "").trim();
}

function sanitizeError(error, limit = 300) {
  const msg = error instanceof Error ? error.message : String(error);
  return msg.replace(/bot\d+:[A-Za-z0-9_-]+/g, "bot[REDACTED]").slice(0, limit);
}

function json(value, status = 200) {
  return new Response(JSON.stringify(value), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" },
  });
}

function requireBindings(env, names) {
  const missing = names.filter((name) => {
    const v = env[name];
    return typeof v === "string" ? !v.trim() : !v;
  });
  if (missing.length) throw new Error(`Missing Worker bindings: ${missing.join(", ")}`);
}

function logError(message, error) {
  console.error(JSON.stringify({ message, error: sanitizeError(error, 400) }));
}

async function deriveSecret(masterSecret, context) {
  const key = await crypto.subtle.importKey(
    "raw",
    new TextEncoder().encode(masterSecret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"],
  );
  const sig = new Uint8Array(await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(context)));
  return btoa(String.fromCharCode(...sig)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, "");
}

async function secureEqual(left, right) {
  const enc = new TextEncoder();
  const [lh, rh] = await Promise.all([
    crypto.subtle.digest("SHA-256", enc.encode(String(left))),
    crypto.subtle.digest("SHA-256", enc.encode(String(right))),
  ]);
  if (typeof crypto.subtle.timingSafeEqual === "function") {
    return crypto.subtle.timingSafeEqual(lh, rh);
  }
  const a = new Uint8Array(lh);
  const b = new Uint8Array(rh);
  let diff = a.length ^ b.length;
  for (let i = 0; i < Math.min(a.length, b.length); i += 1) diff |= a[i] ^ b[i];
  return diff === 0;
}

async function telegramApi(env, method, body) {
  const token = trimEnv(env.TELEGRAM_BOT_TOKEN);
  const response = await fetch(`https://api.telegram.org/bot${token}/${method}`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok || !data.ok) throw new Error(`Telegram ${method} failed (${response.status})`);
  return data;
}

async function sendTelegramText(env, text, extra = {}) {
  return telegramApi(env, "sendMessage", {
    chat_id: trimEnv(env.TELEGRAM_CHAT_ID),
    text: String(text).slice(0, 3900),
    disable_web_page_preview: true,
    ...extra,
  });
}

async function sendTelegramPdf(env, bytes, filename, caption) {
  const token = trimEnv(env.TELEGRAM_BOT_TOKEN);
  const form = new FormData();
  form.append("chat_id", trimEnv(env.TELEGRAM_CHAT_ID));
  form.append("caption", String(caption).slice(0, 1000));
  form.append("document", new Blob([bytes], { type: "application/pdf" }), filename);
  const response = await fetch(`https://api.telegram.org/bot${token}/sendDocument`, {
    method: "POST",
    body: form,
  });
  const data = await response.json();
  if (!response.ok || !data.ok) throw new Error(`Telegram PDF delivery failed (${response.status})`);
  return data;
}

async function sendTelegramPhoto(env, bytes, filename, caption) {
  const token = trimEnv(env.TELEGRAM_BOT_TOKEN);
  const form = new FormData();
  form.append("chat_id", trimEnv(env.TELEGRAM_CHAT_ID));
  form.append("caption", String(caption).slice(0, 1000));
  form.append("photo", new Blob([bytes], { type: "image/jpeg" }), filename);
  const response = await fetch(`https://api.telegram.org/bot${token}/sendPhoto`, {
    method: "POST",
    body: form,
  });
  const data = await response.json();
  if (!response.ok || !data.ok) throw new Error(`Telegram photo delivery failed (${response.status})`);
  return data;
}

async function getPillarCursor(env) {
  const raw = Number.parseInt((await env.VIDEO_DRAFTS.get("pillar_cursor")) || "0", 10);
  return Number.isFinite(raw) && raw >= 0 ? raw % PILLARS.length : 0;
}

async function setPillarCursor(env, index) {
  const normalized = ((index % PILLARS.length) + PILLARS.length) % PILLARS.length;
  await env.VIDEO_DRAFTS.put("pillar_cursor", String(normalized));
  return normalized;
}

async function loadStoryHistory(env) {
  try {
    const raw = await env.VIDEO_DRAFTS.get("story_history");
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed.slice(-STORY_HISTORY_LIMIT) : [];
  } catch {
    return [];
  }
}

async function appendStoryHistory(env, draft) {
  try {
    const history = await loadStoryHistory(env);
    const entry = {
      news_id: draft.news_id,
      pillar_id: draft.pillar_id,
      pillar: draft.domain,
      headline: String(draft.editorial?.headline || "").slice(0, 160),
      event_date: String(draft.event?.event_date || "").slice(0, 40),
      entities: Array.isArray(draft.event?.entities) ? draft.event.entities.slice(0, 8).map(String) : [],
      created_at: draft.metadata?.created_at || new Date().toISOString(),
    };
    const next = [...history.filter((x) => x?.news_id !== entry.news_id), entry].slice(-STORY_HISTORY_LIMIT);
    await env.VIDEO_DRAFTS.put("story_history", JSON.stringify(next));
  } catch (error) {
    logError("story history update skipped", error);
  }
}

async function loadLongformQueue(env) {
  try {
    const raw = await env.VIDEO_DRAFTS.get("longform_clip_queue");
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function extractUrlsFromText(text) {
  const matches = String(text || "").match(/https?:\/\/[^\s)>,]+/gi) || [];
  return [...new Set(matches.map((u) => u.replace(/[.,;!?]+$/, "")))].slice(0, 5);
}

function isExplicitVideoApproval(text) {
  const positive = /\b(generate|render|make|create|export)\s+(?:the\s+|this\s+|my\s+)?video\b/i.test(text);
  const blocked = /\b(don't|do not|never|not yet|wait|cancel|stop|hold|before|without|should i|could i|can i|would i|maybe|later)\b/i.test(text);
  return positive && !blocked;
}

function quickCommandMatch(userText) {
  const t = userText.trim();
  const lower = t.toLowerCase();
  if (/^\/?start(?:@\w+)?$/i.test(t)) return { type: "START" };
  if (/^(?:\/)?status\??$/i.test(t)) return { type: "STATUS" };
  if (/^(?:skip|next\s+pillar|next\s+topic|skip\s+pillar)$/i.test(t)) return { type: "CURSOR_SHIFT", delta: 1 };
  if (/^(?:go\s+back|back|previous\s+pillar|prev\s+pillar)$/i.test(t)) return { type: "CURSOR_SHIFT", delta: -1 };
  const jumpMatch = lower.match(/\b(?:jump|reset|switch|set)\s+(?:queue\s+|cursor\s+)?(?:to\s+)?pillar\s*([1-3])\b/);
  if (jumpMatch) return { type: "CURSOR_JUMP", pillar_id: Number.parseInt(jumpMatch[1], 10) };
  if (/^reset(?:\s+queue|\s+cursor)?$/i.test(t)) return { type: "CURSOR_JUMP", pillar_id: 1 };
  if (isExplicitVideoApproval(t) && t.length < 60) return { type: "APPROVE_VIDEO" };
  return null;
}

async function handleTelegramUpdate(update, env, origin) {
  try {
    if (Number.isInteger(update?.update_id)) {
      const dedupKey = `telegram:update:${update.update_id}`;
      if (await env.VIDEO_DRAFTS.get(dedupKey)) return;
      await env.VIDEO_DRAFTS.put(dedupKey, "1", { expirationTtl: 86400 });
    }

    const message = update?.message;
    if (!message?.text || String(message.chat?.id) !== trimEnv(env.TELEGRAM_CHAT_ID)) return;
    const userText = message.text.trim();
    if (!userText) return;

    // Zero-latency direct commands (<1s reply, no Gemini wait)
    const direct = quickCommandMatch(userText);
    if (direct?.type === "START") {
      const cursor = await getPillarCursor(env);
      const nextPillar = PILLARS[cursor];
      await sendTelegramText(env,
        "Engine 1 is live — Daily 60s Reels & Shorts (9:16, 1080x1920).\n\n" +
        "Schedule: 9:00 AM (Pillar 1) · 3:00 PM (Pillar 2) · 9:00 PM (Pillar 3) IST\n" +
        `Next in queue: ${nextPillar.short_name}\n\n` +
        "3 On-Demand Modes (plain English):\n" +
        "1. Topic: Research India's grid bottleneck from AI data centers\n" +
        "2. Guided: Make a Reel on X, argue Y angle, use [link]\n" +
        "3. Own Script: Use my exact script: ... (or Polish my script: ...)\n\n" +
        "Queue controls: Skip · Go back · Jump to Pillar 2 · Status\n" +
        "Videos render ONLY after you reply: Generate video.");
      return;
    }

    if (direct?.type === "STATUS") {
      const [cursor, rawDraft, queue] = await Promise.all([
        getPillarCursor(env),
        env.VIDEO_DRAFTS.get("current_draft"),
        loadLongformQueue(env),
      ]);
      const draft = rawDraft ? JSON.parse(rawDraft) : null;
      const nextP = PILLARS[cursor];
      const lines = [
        "ENGINE 1 STATUS",
        `Next pillar in queue: ${nextP.short_name} (${nextP.slot_ist})`,
        "Schedule: 9 AM · 3 PM · 9 PM IST (single cron)",
        `Longform bridge queue: ${queue.length} pending`,
      ];
      if (draft) {
        lines.push(
          "",
          `Active draft: ${draft.editorial?.headline || "Untitled"}`,
          `Pillar ${draft.pillar_id || "?"} · v${draft.lifecycle?.version || 1} · Voice: ${draft.video_config?.voice_id || "default"}`,
          `Cover title: ${draft.cover_config?.title || "Pending"}`,
          'Reply naturally to tweak, or reply "Generate video" to render.',
        );
      } else {
        lines.push("", "No active draft yet. Send a topic, guided brief, or your own script anytime.");
      }
      await sendTelegramText(env, lines.join("\n"));
      return;
    }

    if (direct?.type === "CURSOR_SHIFT") {
      const cur = await getPillarCursor(env);
      const next = await setPillarCursor(env, cur + direct.delta);
      await sendTelegramText(env,
        `Queue updated. Next run starts at: ${PILLARS[next].short_name} (${PILLARS[next].name}).\n` +
        'Reply "Research now" to pull it immediately, or send any topic.');
      return;
    }

    if (direct?.type === "CURSOR_JUMP") {
      const next = await setPillarCursor(env, direct.pillar_id - 1);
      await sendTelegramText(env,
        `Queue cursor jumped to ${PILLARS[next].short_name} (${PILLARS[next].name}).\n` +
        'All upcoming runs continue from here. Send "Research now" or wait for the next slot.');
      return;
    }

    const rawDraft = await env.VIDEO_DRAFTS.get("current_draft");
    const currentDraft = rawDraft ? JSON.parse(rawDraft) : null;

    if (direct?.type === "APPROVE_VIDEO") {
      await handleApproveVideo(env, currentDraft, origin);
      return;
    }

    // Immediate acknowledgment (<2s UX rule) before Gemini routing
    const intent = await interpretUserPrompt(env, userText, currentDraft);

    if (intent.action === "APPROVE_VIDEO" && isExplicitVideoApproval(userText)) {
      await handleApproveVideo(env, currentDraft, origin);
      return;
    }

    if (intent.action === "CURSOR_UPDATE" && [1, 2, 3].includes(intent.pillar_id)) {
      const next = await setPillarCursor(env, intent.pillar_id - 1);
      await sendTelegramText(env, `Queue cursor moved to ${PILLARS[next].short_name}.`);
      return;
    }

    // Handle all 3 On-Demand creation modes
    if (["NEW_TOPIC", "GUIDED_TOPIC", "SCRIPT_VERBATIM", "SCRIPT_POLISH"].includes(intent.action)) {
      const cursor = await getPillarCursor(env);
      const selectedPillar = [1, 2, 3].includes(intent.pillar_id) ? PILLARS[intent.pillar_id - 1] : PILLARS[cursor];
      const urls = extractUrlsFromText(userText);
      const modeMap = {
        NEW_TOPIC: "topic",
        GUIDED_TOPIC: "guided",
        SCRIPT_VERBATIM: "script_verbatim",
        SCRIPT_POLISH: "script_polish",
      };
      const creationMode = modeMap[intent.action];
      const topicLabel = (intent.topic_query || userText).replace(/\s+/g, " ").slice(0, 70);

      // Crisp 1-line instant status
      const ackMap = {
        topic: `Deep research started on ${selectedPillar.short_name}: "${topicLabel}" — gathering web, video captions & primary sources (~1-3 min)...`,
        guided: `Guided deep research started on ${selectedPillar.short_name} — following your angle & links (~1-3 min)...`,
        script_verbatim: `Locking your exact script verbatim — finding authentic poster cutouts & FLUX cover visual (~1 min)...`,
        script_polish: `Polishing your script (keeping your ideas & voice) — fact-checking & attaching poster cutouts (~1-2 min)...`,
      };
      await sendTelegramText(env, ackMap[creationMode]);

      await startResearchJob(env, {
        creation_mode: creationMode,
        pillar_id: selectedPillar.id,
        topic: intent.topic_query || (creationMode.startsWith("script") ? "Custom creator script" : userText),
        user_instructions: intent.instructions || (creationMode === "guided" ? userText : ""),
        source_urls: urls,
        custom_script: creationMode.startsWith("script") ? (intent.custom_script || stripScriptPrefix(userText)) : "",
        script_mode: creationMode === "script_verbatim" ? "verbatim" : (creationMode === "script_polish" ? "polish" : null),
        origin,
        prefer_sync_fallback: true,
      });
      return;
    }

    if (!currentDraft) {
      await sendTelegramText(env,
        "No active draft yet. Send a topic, a guided brief with links, or paste your own script (\"Use my exact script: ...\").");
      return;
    }

    if (intent.action === "EDIT_DRAFT" && intent.updated_draft) {
      await sendTelegramText(env, `Applying your edit: ${intent.reply_summary || "Updating draft text..."}`);
      const updated = normalizeDraft(intent.updated_draft, currentDraft.research_sources || [], {
        pillarId: currentDraft.pillar_id || 1,
        previousDraft: currentDraft,
        editNote: intent.reply_summary || userText.slice(0, 140),
        brandHandle: trimEnv(env.BRAND_HANDLE),
      });

      // Regenerate FLUX cover only if cover prompt/visual meaningfully changed
      if (
        updated.cover_config.flux_prompt &&
        updated.cover_config.flux_prompt !== currentDraft.cover_config?.flux_prompt
      ) {
        const cover = await generateFluxCoverAsset(env, updated.news_id, updated.cover_config.flux_prompt, origin);
        if (cover) {
          updated.cover_config.cover_asset_url = cover.url;
          updated.cover_config.cover_exp = cover.exp;
        }
      } else if (currentDraft.cover_config?.cover_asset_url) {
        updated.cover_config.cover_asset_url = currentDraft.cover_config.cover_asset_url;
        updated.cover_config.cover_exp = currentDraft.cover_config.cover_exp;
      }

      await env.VIDEO_DRAFTS.put("current_draft", JSON.stringify(updated));
      const pdf = buildBriefPdf(updated);
      const card = buildExecutiveCard(updated, { isUpdate: true, note: intent.reply_summary });
      await sendTelegramText(env, card);
      await sendTelegramPdf(
        env,
        pdf,
        `reel_brief_${updated.news_id}_v${updated.lifecycle.version}.pdf`,
        `Updated v${updated.lifecycle.version}: ${updated.editorial.headline}\nReply "Generate video" when ready.`,
      );
      return;
    }

    await sendTelegramText(env, intent.reply_summary || 'Tell me what to research, tweak, or paste your script — or reply "Generate video" to render.');
  } catch (error) {
    logError("telegram command failed", error);
    try {
      await sendTelegramText(env, "I hit a snag finishing that request. Please try again in a moment; your current draft is safe.");
    } catch { /* ignore */ }
  }
}

function stripScriptPrefix(text) {
  return String(text || "")
    .replace(/^(?:use\s+my\s+exact\s+script|my\s+exact\s+script|exact\s+script|polish\s+my\s+script|tighten\s+my\s+script|my\s+script)\s*[:\-]\s*/i, "")
    .trim();
}

async function handleApproveVideo(env, currentDraft, origin) {
  if (!currentDraft) {
    await sendTelegramText(env, "There is no draft ready yet. Send a topic or your own script first.");
    return;
  }
  try {
    // Ensure a live signed cover URL exists (regenerate if missing/expiring within 1h)
    const nowSec = Math.floor(Date.now() / 1000);
    if (!currentDraft.cover_config?.cover_asset_url || (currentDraft.cover_config?.cover_exp || 0) < nowSec + 3600) {
      const prompt = currentDraft.cover_config?.flux_prompt || buildDefaultFluxPrompt(currentDraft);
      const cover = await generateFluxCoverAsset(env, currentDraft.news_id, prompt, origin);
      if (cover) {
        currentDraft.cover_config = {
          ...(currentDraft.cover_config || {}),
          cover_asset_url: cover.url,
          cover_exp: cover.exp,
        };
        await env.VIDEO_DRAFTS.put("current_draft", JSON.stringify(currentDraft));
      }
    }

    await triggerGithubRender(env, currentDraft);
    await sendTelegramText(env,
      `Approved — rendering started on GitHub Actions.\n` +
      `Title: ${currentDraft.editorial?.headline || "Untitled"}\n` +
      `Format: 9:16 Reel (1080x1920) · v${currentDraft.lifecycle?.version || 1}\n` +
      `Voice: ${VOICE_PRESETS[currentDraft.video_config?.voice_id] || currentDraft.video_config?.voice_id}\n\n` +
      "You'll receive 3 clean messages when finished: (1) 1080p MP4 Reel, (2) 9:16 Cover PNG, (3) Copy-ready Publishing Pack.");
  } catch (error) {
    logError("github render dispatch failed", error);
    await sendTelegramText(env,
      "The video renderer isn't connected on GitHub yet. Upload the staged Engine 1 files & workflows to your repo, confirm the 3 Actions secrets, then reply \"Generate video\" again.");
  }
}

async function interpretUserPrompt(env, userText, currentDraft) {
  const prompt = `You are the fast natural-language command router for Engine 1 (Daily 60-Second 9:16 Reels & Shorts).
Return STRICT JSON only with keys:
action, pillar_id, topic_query, instructions, custom_script, reply_summary, updated_draft.

Actions:
- NEW_TOPIC: User wants deep research on a fresh topic (e.g. "Research India's grid bottleneck from AI data centers").
- GUIDED_TOPIC: User gives a topic PLUS specific angle, tone, target audience, or URLs to follow (e.g. "Make a Reel on X, argue Y angle, use [link]").
- SCRIPT_VERBATIM: User pasted their own script and wants exact words kept untouched ("use my exact script: ...").
- SCRIPT_POLISH: User pasted their own script and wants light tightening/polish/fact-check ("polish my script: ...").
- EDIT_DRAFT: User wants a text edit on the current draft (sharpen hook, tweak scene, switch voice, change cover title, toggle ambient audio). Return COMPLETE updated_draft JSON preserving all 5 scenes and real source_id values!
  Supported voice_id values:
  * en-US-AndrewMultilingualNeural (default Indian-US crisp)
  * en-IN-PrabhatNeural (Indian crisp)
  * en-US-ChristopherNeural (deep US strategist)
- CURSOR_UPDATE: User wants to change the pillar queue cursor (pillar_id: 1, 2, or 3).
- APPROVE_VIDEO: ONLY when user explicitly commands video rendering right now.
- CHAT_OR_EXPLAIN: Questions, discussion, or unclear requests.

Rules:
- Avoid robotic AI clichés: ${BANNED_CLICHES.join(", ")}.
- Never claim a video was already rendered.
- Set updated_draft to null unless action is EDIT_DRAFT.
- pillar_id: 1 (Hidden Shifts), 2 (Leverage/Business), 3 (Psychology/Habits), or null.

User message: ${userText}
Current draft: ${JSON.stringify(currentDraft ? compactDraftForRouter(currentDraft) : null)}
JSON:`;
  const result = await callGeminiJson(env, prompt, { mode: "fast", maxOutputTokens: 8192 });
  const allowed = new Set([
    "NEW_TOPIC", "GUIDED_TOPIC", "SCRIPT_VERBATIM", "SCRIPT_POLISH",
    "EDIT_DRAFT", "CURSOR_UPDATE", "APPROVE_VIDEO", "CHAT_OR_EXPLAIN",
  ]);
  return {
    action: allowed.has(result?.action) ? result.action : "CHAT_OR_EXPLAIN",
    pillar_id: [1, 2, 3].includes(Number(result?.pillar_id)) ? Number(result.pillar_id) : null,
    topic_query: typeof result?.topic_query === "string" ? result.topic_query.slice(0, 400) : "",
    instructions: typeof result?.instructions === "string" ? result.instructions.slice(0, 1200) : "",
    custom_script: typeof result?.custom_script === "string" ? result.custom_script.slice(0, 3000) : "",
    reply_summary: typeof result?.reply_summary === "string" ? result.reply_summary.slice(0, 1000) : "",
    updated_draft: result?.updated_draft && typeof result.updated_draft === "object" ? result.updated_draft : null,
  };
}

function compactDraftForRouter(draft) {
  const copy = structuredClone(draft);
  delete copy.research_sources;
  if (copy.editorial?.article_body) copy.editorial.article_body = copy.editorial.article_body.slice(0, 400);
  return copy;
}

// Dispatches deep research to GitHub Actions (zero 30s cutoff, zero extra secrets via signed Worker proxy).
// Seamlessly falls back to in-Worker multi-pass research if GitHub deep_research.yml isn't uploaded yet.
async function startResearchJob(env, job) {
  const canDispatch = Boolean(trimEnv(env.GITHUB_PAT) && trimEnv(env.GITHUB_OWNER) && trimEnv(env.GITHUB_REPO));
  if (canDispatch) {
    try {
      await triggerGithubResearch(env, job);
      return { dispatched_to: "github_actions", pillar_id: job.pillar_id, creation_mode: job.creation_mode };
    } catch (error) {
      logError("github deep_research dispatch unavailable, using Worker fallback", error);
    }
  }
  if (!job.prefer_sync_fallback) {
    throw new Error("Deep research runner is not available on GitHub yet.");
  }
  const delivered = await runWorkerFallbackResearch(env, job);
  return { dispatched_to: "worker_fallback", ...delivered };
}

async function triggerGithubResearch(env, job) {
  const pat = trimEnv(env.GITHUB_PAT);
  const owner = encodeURIComponent(trimEnv(env.GITHUB_OWNER));
  const repo = encodeURIComponent(trimEnv(env.GITHUB_REPO));
  const payload = {
    event_type: "research_reel",
    client_payload: {
      job: {
        creation_mode: job.creation_mode,
        pillar_id: job.pillar_id,
        topic: job.topic || "",
        user_instructions: String(job.user_instructions || "").slice(0, 1200),
        source_urls: Array.isArray(job.source_urls) ? job.source_urls.slice(0, 5) : [],
        custom_script: String(job.custom_script || "").slice(0, 3000),
        script_mode: job.script_mode || "",
        worker_origin: job.origin || "https://video.peacefulife0.workers.dev",
      },
    },
  };
  const response = await fetch(`https://api.github.com/repos/${owner}/${repo}/dispatches`, {
    method: "POST",
    headers: {
      authorization: `Bearer ${pat}`,
      accept: "application/vnd.github+json",
      "content-type": "application/json",
      "user-agent": "ai-video-engine1-worker",
      "x-github-api-version": "2022-11-28",
    },
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw new Error(`GitHub research dispatch failed (${response.status})`);
}

async function runWorkerFallbackResearch(env, job) {
  const pillar = PILLARS[(job.pillar_id || 1) - 1] || PILLARS[0];
  const baseTopic = job.topic || pillar.search_seed;
  const query = job.creation_mode === "script_verbatim"
    ? `${String(job.custom_script || baseTopic).slice(0, 160)} report study data statistics`
    : `${baseTopic} primary report study data official analysis`;

  const [webSources, videoSources, history] = await Promise.all([
    searchTavily(env, query, { maxResults: 6 }),
    searchTavily(env, `${baseTopic} site:youtube.com interview analysis`, { maxResults: 3 }).catch(() => []),
    loadStoryHistory(env),
  ]);
  const combined = deduplicateSources([...webSources, ...videoSources]).slice(0, 9);
  if (!combined.length && job.creation_mode !== "script_verbatim") {
    throw new Error("Tavily search returned no usable sources.");
  }

  // Dedicated 2-step Gemini synthesis inside Worker fallback
  const rawDraft = await synthesizeReelDraft(env, {
    pillar,
    creation_mode: job.creation_mode,
    topic: job.topic,
    user_instructions: job.user_instructions,
    custom_script: job.custom_script,
    script_mode: job.script_mode,
    sources: combined,
    history,
    runner: "worker_fallback",
  });
  return finalizeAndDeliverDraft(env, {
    draft: rawDraft,
    sources: combined,
    pillar_id: pillar.id,
    creation_mode: job.creation_mode,
    runner: "worker_fallback",
  }, job.origin || "https://video.peacefulife0.workers.dev");
}

function deduplicateSources(items) {
  const seen = new Set();
  const out = [];
  for (const item of items) {
    if (!item?.url || seen.has(item.url)) continue;
    seen.add(item.url);
    out.push({ ...item, source_id: String(out.length + 1) });
  }
  return out;
}

async function searchTavily(env, query, options = {}) {
  const apiKey = trimEnv(env.TAVILY_API_KEY);
  const payload = {
    api_key: apiKey,
    query: String(query || "").slice(0, 380),
    search_depth: "advanced",
    max_results: Math.min(Math.max(Number(options.maxResults) || 6, 1), 10),
    include_answer: false,
    include_raw_content: false,
  };
  if (Array.isArray(options.includeDomains) && options.includeDomains.length) {
    payload.include_domains = options.includeDomains;
  }
  const response = await fetch("https://api.tavily.com/search", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw new Error(`Tavily search failed (${response.status})`);
  const data = await response.json();
  return (data.results || []).filter((item) => item?.url && item?.title).map((item, idx) => ({
    source_id: String(idx + 1),
    source_type: /youtube\.com|youtu\.be/i.test(String(item.url)) ? "video" : "article",
    title: String(item.title).slice(0, 300),
    url: String(item.url).slice(0, 1500),
    publisher: publisherFromUrl(item.url),
    published_date: String(item.published_date || "Date not provided").slice(0, 80),
    excerpt: String(item.content || "").slice(0, 1400),
  }));
}

async function extractTavilyUrls(env, urls) {
  const apiKey = trimEnv(env.TAVILY_API_KEY);
  const valid = urls.filter((u) => /^https?:\/\//i.test(u)).slice(0, 3);
  if (!valid.length) return [];
  const response = await fetch("https://api.tavily.com/extract", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ api_key: apiKey, urls: valid }),
  });
  if (!response.ok) return [];
  const data = await response.json();
  return (data.results || []).map((item) => ({
    url: String(item.url || ""),
    raw_content: String(item.raw_content || "").slice(0, 4500),
  }));
}

function publisherFromUrl(value) {
  try { return new URL(value).hostname.replace(/^www\./, ""); }
  catch { return "Verified Source"; }
}

async function synthesizeReelDraft(env, ctx) {
  const { pillar, creation_mode, topic, user_instructions, custom_script, script_mode, sources, history } = ctx;
  const recentTitles = (history || []).slice(-10).map((h) => h.headline);

  // Pass 1: Evidence audit & Chain-of-Consequence blueprint
  const auditPrompt = `You are the senior investigative evidence auditor for Engine 1.
Audit all sources strictly under the 50-rule editorial framework below.
Eliminate duplicates, source laundering, unsupported hype, and hard-excluded fluff.

HARD EXCLUSIONS (never cover): ${HARD_EXCLUSIONS.join(" | ")}
50 EDITORIAL RULES:
${EDITORIAL_RULES_TEXT}

PILLAR: ${pillar.short_name} — ${pillar.focus}
MODE: ${creation_mode}
TOPIC: ${topic || "Select the sharpest structural insight supported by the sources"}
USER GUIDANCE: ${user_instructions || "None"}
RECENT EPISODES (avoid repeating): ${JSON.stringify(recentTitles)}
SOURCES: ${JSON.stringify(sources)}

Return STRICT JSON:
{
  "chosen_angle": "",
  "core_thesis": "",
  "chain_of_consequence": ["Step 1", "Step 2", "Step 3", "Leverage"],
  "verified_facts": [{"fact": "", "source_id": "1", "verbatim_excerpt": "", "is_risk_stat": false}],
  "limitations_and_uncertainty": [""],
  "confidence": "High|Medium|Low — 1 line rationale",
  "contradictions": [],
  "primary_sources_used": []
}`;
  const audit = await callGeminiJson(env, auditPrompt, { mode: "deep", maxOutputTokens: 4096 });

  // Pass 2: Observatory documentary script + poster cutouts + FLUX cover brief
  const verbatimRule = script_mode === "verbatim"
    ? `CRITICAL VERBATIM LOCK: Preserve the user's EXACT spoken words below inside video_script[].spoken_text (split neatly across 5 scenes, DO NOT rewrite or invent words!). Custom script: """${custom_script}"""`
    : (script_mode === "polish"
      ? `POLISH MODE: Keep the user's core ideas, voice, and structure while tightening phrasing to 45-58 seconds (~115-145 words) and verifying claims. Custom script: """${custom_script}"""`
      : "Write an original 45-58 second (~115-145 spoken words across EXACTLY 5 scenes) observatory documentary script.");

  const scriptPrompt = `You are an elite documentary scriptwriter & editor (calm Nitish Rajput investigative clarity + @wealth dark-luxury restraint).
TONE: ${pillar.tone_hint} — insightful, serious, observational, zero shouting, zero robotic AI clichés (${BANNED_CLICHES.join(", ")}).
STRUCTURE (strictly 9:16 Reel, 45-58 seconds total, NEVER over 60 seconds):
- Scene 1 (0:00-0:08): First 3-second high-value disruption hook.
- Scene 2 (0:08-0:20): Verified proof & real poster cutout (exact publisher/video + verbatim excerpt + highlight phrase).
- Scene 3 (0:20-0:33): Second-order hidden Chain-of-Consequence.
- Scene 4 (0:33-0:46): Real leverage / solution / what serious operators do (attach second cutout if strong).
- Scene 5 (0:46-0:55): Quiet authority reflection + thought-provoking question driving comment debate.

${verbatimRule}

AUDITED EVIDENCE: ${JSON.stringify(audit)}
SOURCES (use real source_id only!): ${JSON.stringify(sources)}

Return STRICT JSON:
{
  "domain": "${pillar.name}",
  "subdomain": "specific sub-angle",
  "category": "pillar_${pillar.id}",
  "mode": "Analysis",
  "event": { "title": "", "description": "", "event_date": "", "event_location": "Global/India", "entities": [], "geographic_scope": "" },
  "editorial": { "headline": "", "summary": "", "why_it_matters": "", "implications": [], "limitations": [], "future_outlook": "" },
  "cross_domain_chain": ["A", "B", "C", "Leverage"],
  "verification": {
    "verified_claims": [], "unverified_claims": [], "contradictions": [],
    "limitations_and_uncertainty": [], "confidence": "Medium — rationale", "review_required": true
  },
  "cover_config": {
    "title": "2-4 WORD BOLD TITLE",
    "accent_word": "1 word from title for gold highlight",
    "tone_badge": "gold|crimson",
    "flux_prompt": "minimalist dark luxury moody editorial photograph, matte black background #0A0A0A, single iconic physical subject representing the topic, dramatic rim lighting, subtle warm gold highlights, shallow depth of field, NO text, NO words, NO letters, NO watermark, vertical 9:16 composition"
  },
  "video_config": {
    "format": "reel_1080p",
    "voice_id": "en-US-AndrewMultilingualNeural",
    "voice_style": "Crisp Indian-US Strategist",
    "voice_rate": "+2%",
    "voice_pitch": "-2Hz",
    "ambient_audio": true,
    "brand_handle": ""
  },
  "video_script": [
    {
      "scene": 1, "time_range": "0:00-0:08",
      "spoken_text": "", "on_screen_text": "", "accent_word": "",
      "visual_query": "moody dark cinematic stock query",
      "tone_accent": "gold|crimson",
      "metric_badge": "",
      "article_cutout": { "show": false, "source_id": "", "highlight_quote": "", "highlight_phrase": "" }
    }
  ],
  "social_metadata": {
    "youtube_title": "Shorts title <= 70 chars",
    "caption": "Punchy Reels caption + why it matters + source credit line",
    "pinned_comment": "Sharp debate question",
    "tags": ["5 to 7 niche hashtags without #"]
  }
}
JSON:`;
  return callGeminiJson(env, scriptPrompt, { mode: "deep", maxOutputTokens: 8192 });
}

function buildDefaultFluxPrompt(draft) {
  const subject = String(draft.editorial?.headline || draft.domain || "global infrastructure").slice(0, 110);
  return `Minimalist dark luxury moody editorial photograph representing ${subject}, matte black background #0A0A0A, single dramatic iconic subject with warm gold rim lighting, ultra clean negative space at top and bottom, cinematic depth of field, zero text, zero letters, zero watermark, vertical 9:16`;
}

async function generateFluxCoverAsset(env, newsId, fluxPrompt, origin) {
  if (!env.AI || !env.VIDEO_DRAFTS) return null;
  try {
    const cleanPrompt = `${String(fluxPrompt || "").slice(0, 600)}, NO text, NO words, NO letters, NO logo, matte black shadows #0A0A0A, moody editorial lighting`;
    const seed = Math.floor(Math.random() * 1000000);
    const aiResp = await env.AI.run(FLUX_MODEL, {
      prompt: cleanPrompt,
      steps: 4,
      seed,
    });
    const b64 = aiResp?.image;
    if (!b64) return null;

    const binaryStr = atob(b64);
    const bytes = new Uint8Array(binaryStr.length);
    for (let i = 0; i < binaryStr.length; i += 1) bytes[i] = binaryStr.charCodeAt(i);

    await env.VIDEO_DRAFTS.put(`cover:${newsId}`, bytes, { expirationTtl: COVER_TTL_SECONDS });
    const exp = Math.floor(Date.now() / 1000) + COVER_TTL_SECONDS;
    const sig = await deriveSecret(trimEnv(env.TELEGRAM_BOT_TOKEN), `video-engine:cover:${newsId}:${exp}`);
    const baseOrigin = (origin || "https://video.peacefulife0.workers.dev").replace(/\/+$/, "");
    return {
      url: `${baseOrigin}/cover-asset/${encodeURIComponent(newsId)}?exp=${exp}&sig=${encodeURIComponent(sig)}`,
      exp,
      bytes,
    };
  } catch (error) {
    logError("FLUX cover generation failed (non-fatal)", error);
    return null;
  }
}

async function finalizeAndDeliverDraft(env, payload, origin) {
  const pillarId = [1, 2, 3].includes(Number(payload.pillar_id)) ? Number(payload.pillar_id) : 1;
  const sources = Array.isArray(payload.sources) ? payload.sources : [];
  const newsId = `${new Date().toISOString().slice(0, 10)}_${crypto.randomUUID().slice(0, 8)}`;

  const draft = normalizeDraft(payload.draft || {}, sources, {
    pillarId,
    newsId,
    creationMode: payload.creation_mode || "topic",
    runner: payload.runner || "github_deep_research",
    brandHandle: trimEnv(env.BRAND_HANDLE),
  });
  draft.research_sources = sources;

  // Generate minimalist FLUX background art on Cloudflare Workers AI ($0, 10k neurons/day)
  const cover = await generateFluxCoverAsset(
    env,
    draft.news_id,
    draft.cover_config.flux_prompt || buildDefaultFluxPrompt(draft),
    origin,
  );
  if (cover) {
    draft.cover_config.cover_asset_url = cover.url;
    draft.cover_config.cover_exp = cover.exp;
  }

  await env.VIDEO_DRAFTS.put("current_draft", JSON.stringify(draft));
  await appendStoryHistory(env, draft);

  // Send Executive Scannable Card + styled A4 PDF (and optional FLUX raw preview caption hint)
  const card = buildExecutiveCard(draft, { isUpdate: false });
  const pdf = buildBriefPdf(draft);
  await sendTelegramText(env, card);
  await sendTelegramPdf(
    env,
    pdf,
    `reel_brief_${draft.news_id}_v1.pdf`,
    `Full A4 Brief PDF · ${PILLARS[pillarId - 1].short_name} · ${draft.editorial.headline}\n` +
    (cover ? "FLUX 9:16 cover background generated & ready.\n" : "") +
    'Reply "Generate video" only when approved.',
  );

  return {
    news_id: draft.news_id,
    pillar_id: draft.pillar_id,
    headline: draft.editorial.headline,
    sources_count: sources.length,
    cover_generated: Boolean(cover),
    runner: draft.metadata.runner,
  };
}

function normalizeStringArray(value, limit = 16, maxLen = 360) {
  if (!Array.isArray(value)) return [];
  return value.slice(0, limit).map((v) => String(v ?? "").trim().slice(0, maxLen)).filter(Boolean);
}

function countWords(text) {
  return String(text || "").trim().split(/\s+/).filter(Boolean).length;
}

function normalizeVoiceId(value) {
  const raw = String(value || "").trim();
  if (VOICE_PRESETS[raw]) return raw;
  const lower = raw.toLowerCase();
  if (lower.includes("prabhat") || lower.includes("indian")) return "en-IN-PrabhatNeural";
  if (lower.includes("christopher") || lower.includes("deep")) return "en-US-ChristopherNeural";
  return "en-US-AndrewMultilingualNeural";
}

function normalizeDraft(input, sources, options = {}) {
  if (!input || typeof input !== "object") throw new Error("Draft is not an object");
  const {
    pillarId = 1,
    newsId = null,
    previousDraft = null,
    editNote = "",
    creationMode = "topic",
    runner = "github_deep_research",
    brandHandle = "",
  } = options;

  const resolvedPillarId = [1, 2, 3].includes(Number(input.pillar_id || previousDraft?.pillar_id || pillarId))
    ? Number(input.pillar_id || previousDraft?.pillar_id || pillarId)
    : 1;
  const pillar = PILLARS[resolvedPillarId - 1];
  const nowIso = new Date().toISOString();

  const incomingScenes = Array.isArray(input.video_script) ? input.video_script.slice(0, 5) : [];
  if (incomingScenes.length !== 5) throw new Error("Reel draft must contain exactly 5 scenes");

  const sourceList = Array.isArray(sources) ? sources : [];
  const sourceById = new Map(sourceList.map((s) => [String(s.source_id), s]));

  const normalizedScenes = incomingScenes.map((scene, index) => {
    const cutout = scene?.article_cutout || {};
    const reqId = String(cutout.source_id || "").trim();
    const src = reqId ? sourceById.get(reqId) : null;
    const showCutout = Boolean(src && cutout.show !== false);
    const quote = String(cutout.highlight_quote || src?.excerpt || "").slice(0, 260);
    const phrase = String(cutout.highlight_phrase || "").slice(0, 90);
    return {
      scene: index + 1,
      time_range: String(scene?.time_range || DEFAULT_TIME_RANGES[index]).slice(0, 24),
      spoken_text: String(scene?.spoken_text || "").slice(0, 900),
      on_screen_text: String(scene?.on_screen_text || "").slice(0, 90),
      accent_word: String(scene?.accent_word || "").slice(0, 40),
      visual_query: String(scene?.visual_query || "moody dark cinematic architecture").slice(0, 200),
      tone_accent: scene?.tone_accent === "crimson" ? "crimson" : "gold",
      metric_badge: String(scene?.metric_badge || "").slice(0, 32),
      article_cutout: showCutout ? {
        show: true,
        source_id: src.source_id,
        source_type: src.source_type || (/youtube\.com|youtu\.be/i.test(src.url) ? "video" : "article"),
        publisher: src.publisher,
        headline: src.title,
        date: src.published_date,
        url: src.url,
        highlight_quote: quote,
        highlight_phrase: phrase,
      } : { show: false },
    };
  });

  if (sourceList.length && !normalizedScenes.some((s) => s.article_cutout.show)) {
    const src = sourceList[0];
    normalizedScenes[1].article_cutout = {
      show: true,
      source_id: src.source_id,
      source_type: src.source_type || "article",
      publisher: src.publisher,
      headline: src.title,
      date: src.published_date,
      url: src.url,
      highlight_quote: String(src.excerpt || "").slice(0, 240),
      highlight_phrase: "",
    };
  }

  const spokenAll = normalizedScenes.map((s) => s.spoken_text).join(" ");
  const lowerAll = `${input.editorial?.headline || ""} ${spokenAll}`.toLowerCase();
  const clicheHits = BANNED_CLICHES.filter((c) => lowerAll.includes(c));
  const rawVer = input.verification && typeof input.verification === "object" ? input.verification : {};
  const limitations = normalizeStringArray(rawVer.limitations_and_uncertainty ?? previousDraft?.verification?.limitations_and_uncertainty, 20, 300);
  if (clicheHits.length) {
    limitations.push(`Style check: detected cliché(s) (${clicheHits.join(", ")}) — consider tweaking.`);
  }
  const wordCount = countWords(spokenAll);
  if (wordCount > 158) {
    limitations.push(`Pacing note: ${wordCount} spoken words may run close to 60s (target 115-145 words).`);
  }

  const rawVoiceCfg = input.video_config && typeof input.video_config === "object" ? input.video_config : {};
  const voiceId = normalizeVoiceId(rawVoiceCfg.voice_id || previousDraft?.video_config?.voice_id);
  const rawCover = input.cover_config && typeof input.cover_config === "object" ? input.cover_config : {};
  const prevCover = previousDraft?.cover_config || {};

  const prevLifecycle = previousDraft?.lifecycle || {};
  const prevVersion = Number.isInteger(prevLifecycle.version) ? prevLifecycle.version : 1;
  const nextVersion = previousDraft ? prevVersion + 1 : 1;
  const prevHist = Array.isArray(prevLifecycle.correction_history) ? prevLifecycle.correction_history : [];

  return {
    news_id: String(previousDraft?.news_id || newsId || `${nowIso.slice(0, 10)}_${crypto.randomUUID().slice(0, 8)}`).slice(0, 80),
    pillar_id: resolvedPillarId,
    slot_ist: pillar.slot_ist,
    domain: pillar.name,
    subdomain: String(input.subdomain || previousDraft?.subdomain || pillar.short_name).slice(0, 100),
    category: `pillar_${resolvedPillarId}`,
    mode: String(input.mode || previousDraft?.mode || "Analysis").slice(0, 60),
    creation_mode: String(previousDraft?.creation_mode || creationMode).slice(0, 40),
    event: {
      title: String(input.event?.title || input.editorial?.headline || previousDraft?.event?.title || "").slice(0, 220),
      description: String(input.event?.description || previousDraft?.event?.description || "").slice(0, 700),
      event_date: String(input.event?.event_date || previousDraft?.event?.event_date || "Recent").slice(0, 60),
      event_location: String(input.event?.event_location || previousDraft?.event?.event_location || "Global / India").slice(0, 120),
      entities: normalizeStringArray(input.event?.entities ?? previousDraft?.event?.entities, 12, 80),
      geographic_scope: String(input.event?.geographic_scope || previousDraft?.event?.geographic_scope || "global").slice(0, 60),
    },
    editorial: {
      headline: String(input.editorial?.headline || previousDraft?.editorial?.headline || "Daily Intelligence Reel").slice(0, 180),
      summary: String(input.editorial?.summary || previousDraft?.editorial?.summary || "").slice(0, 900),
      why_it_matters: String(input.editorial?.why_it_matters || previousDraft?.editorial?.why_it_matters || "").slice(0, 600),
      implications: normalizeStringArray(input.editorial?.implications ?? previousDraft?.editorial?.implications, 8, 220),
      limitations: normalizeStringArray(input.editorial?.limitations ?? previousDraft?.editorial?.limitations, 8, 220),
      future_outlook: String(input.editorial?.future_outlook || previousDraft?.editorial?.future_outlook || "").slice(0, 600),
    },
    cross_domain_chain: normalizeStringArray(input.cross_domain_chain ?? previousDraft?.cross_domain_chain, 6, 180),
    verification: {
      sources: sourceList.map(({ source_id, source_type, title, url, publisher, published_date }) => ({
        source_id,
        source_type: source_type || "article",
        title,
        url,
        publisher,
        date: published_date,
      })),
      verified_claims: normalizeStringArray(rawVer.verified_claims ?? previousDraft?.verification?.verified_claims, 15, 260),
      unverified_claims: normalizeStringArray(rawVer.unverified_claims ?? previousDraft?.verification?.unverified_claims, 10, 240),
      contradictions: normalizeStringArray(rawVer.contradictions ?? previousDraft?.verification?.contradictions, 8, 240),
      limitations_and_uncertainty: limitations,
      confidence: String(rawVer.confidence || previousDraft?.verification?.confidence || "Medium — pending human review").slice(0, 180),
      review_required: true,
      pipeline_status: "human_review_required",
    },
    cover_config: {
      title: String(rawCover.title || prevCover.title || "WATCH CLOSER").toUpperCase().slice(0, 42),
      accent_word: String(rawCover.accent_word || prevCover.accent_word || "").toUpperCase().slice(0, 24),
      tone_badge: rawCover.tone_badge === "crimson" ? "crimson" : "gold",
      flux_prompt: String(rawCover.flux_prompt || prevCover.flux_prompt || buildDefaultFluxPrompt(input)).slice(0, 600),
      cover_asset_url: rawCover.cover_asset_url || prevCover.cover_asset_url || "",
      cover_exp: rawCover.cover_exp || prevCover.cover_exp || 0,
    },
    video_config: {
      format: "reel_1080p", // Engine 1 strictly 9:16 1080x1920
      voice_id: voiceId,
      voice_style: VOICE_PRESETS[voiceId] || "Crisp Indian-US Strategist",
      voice_rate: /^[+-]?\d{1,2}%$/.test(String(rawVoiceCfg.voice_rate || "")) ? String(rawVoiceCfg.voice_rate) : (previousDraft?.video_config?.voice_rate || "+2%"),
      voice_pitch: /^[+-]?\d{1,2}Hz$/i.test(String(rawVoiceCfg.voice_pitch || "")) ? String(rawVoiceCfg.voice_pitch) : (previousDraft?.video_config?.voice_pitch || "-2Hz"),
      ambient_audio: typeof rawVoiceCfg.ambient_audio === "boolean" ? rawVoiceCfg.ambient_audio : (previousDraft?.video_config?.ambient_audio ?? true),
      brand_handle: String(rawVoiceCfg.brand_handle || previousDraft?.video_config?.brand_handle || brandHandle || "").slice(0, 40),
    },
    video_script: normalizedScenes,
    social_metadata: {
      youtube_title: String(input.social_metadata?.youtube_title || previousDraft?.social_metadata?.youtube_title || input.editorial?.headline || "").slice(0, 100),
      caption: String(input.social_metadata?.caption || previousDraft?.social_metadata?.caption || input.editorial?.summary || "").slice(0, 1500),
      pinned_comment: String(input.social_metadata?.pinned_comment || previousDraft?.social_metadata?.pinned_comment || "").slice(0, 500),
      tags: normalizeStringArray(input.social_metadata?.tags ?? previousDraft?.social_metadata?.tags, 7, 36),
    },
    metadata: {
      author: "AI Video Intelligence Engine 1",
      runner: String(previousDraft?.metadata?.runner || runner).slice(0, 40),
      spoken_words: wordCount,
      created_at: String(previousDraft?.metadata?.created_at || nowIso),
      updated_at: nowIso,
      language: "en",
    },
    lifecycle: {
      status: "draft",
      version: nextVersion,
      correction_history: previousDraft && editNote
        ? [...prevHist, { version: nextVersion, updated_at: nowIso, note: String(editNote).slice(0, 180) }].slice(-12)
        : prevHist,
    },
    research_sources: sourceList.length ? sourceList : (previousDraft?.research_sources || []),
  };
}

function buildExecutiveCard(draft, { isUpdate = false, note = "" } = {}) {
  const pillar = PILLARS[(draft.pillar_id || 1) - 1] || PILLARS[0];
  const hook = draft.video_script?.[0]?.spoken_text || "";
  const chain = (draft.cross_domain_chain || []).slice(0, 4).join(" -> ");
  const sceneLines = (draft.video_script || []).map((s) => {
    const gist = String(s.on_screen_text || s.spoken_text || "").slice(0, 52);
    const cutout = s.article_cutout?.show
      ? ` [${s.article_cutout.source_type === "video" ? "YT" : "SRC"}: ${s.article_cutout.publisher}]`
      : "";
    return `• ${s.time_range} — ${gist}${cutout}`;
  });
  const caution = draft.verification?.limitations_and_uncertainty?.[0] || "Human review required before posting.";
  const version = draft.lifecycle?.version || 1;
  const header = isUpdate
    ? `[UPDATED v${version} · ${pillar.short_name}]`
    : `[${pillar.slot_ist} · ${pillar.short_name}]`;

  const lines = [
    header,
    `${draft.editorial?.headline || "Daily Reel Brief"}`,
    ...(isUpdate && note ? [`Change: ${note}`] : []),
    "",
    `3-SEC HOOK:\n${hook}`,
    "",
    `CHAIN OF CONSEQUENCE:\n${chain || "Direct insight synthesis"}`,
    "",
    `5-SCENE FLOW (${draft.metadata?.spoken_words || 0} words · ~50-56s):\n${sceneLines.join("\n")}`,
    "",
    `COVER CONCEPT (9:16 FLUX):\n"${draft.cover_config?.title || ""}" (${draft.cover_config?.tone_badge || "gold"})`,
    "",
    `VERIFICATION:\n${draft.verification?.confidence || "Pending"} | ${caution}`,
    "",
    'Reply naturally to tweak (e.g. "Sharpen Scene 1", "Switch voice", "Skip to Pillar 2", "Status") — or reply "Generate video" to render.',
  ];
  return lines.join("\n").slice(0, 3850);
}

function compactDraftForGithubRender(draft) {
  const copy = structuredClone(draft);
  delete copy.research_sources;
  const encLen = (o) => new TextEncoder().encode(JSON.stringify({ event_type: "render_video", client_payload: { draft: o } })).length;
  if (encLen(copy) <= GITHUB_DISPATCH_MAX_BYTES) return copy;
  copy.verification.sources = (copy.verification.sources || []).map((s) => ({
    source_id: s.source_id,
    source_type: s.source_type,
    publisher: s.publisher,
    date: s.date,
    title: String(s.title || "").slice(0, 120),
    url: String(s.url || "").slice(0, 300),
  }));
  return copy;
}

async function triggerGithubRender(env, draft) {
  const pat = trimEnv(env.GITHUB_PAT);
  const owner = encodeURIComponent(trimEnv(env.GITHUB_OWNER));
  const repo = encodeURIComponent(trimEnv(env.GITHUB_REPO));
  const compact = compactDraftForGithubRender(draft);
  const response = await fetch(`https://api.github.com/repos/${owner}/${repo}/dispatches`, {
    method: "POST",
    headers: {
      authorization: `Bearer ${pat}`,
      accept: "application/vnd.github+json",
      "content-type": "application/json",
      "user-agent": "ai-video-engine1-worker",
      "x-github-api-version": "2022-11-28",
    },
    body: JSON.stringify({ event_type: "render_video", client_payload: { draft: compact } }),
  });
  if (!response.ok) throw new Error(`GitHub render dispatch failed (${response.status})`);
}

function buildGeminiCandidateModels(env, mode = "deep", discovered = []) {
  const pinned = trimEnv(env.GEMINI_MODEL);
  const chain = mode === "fast" ? GEMINI_FAST_CHAIN : GEMINI_DEEP_CHAIN;
  const candidates = mode === "fast"
    ? [...chain, ...(pinned ? [pinned] : []), ...discovered]
    : [...(pinned && !BANNED_GEMINI_PATTERN.test(pinned) ? [pinned] : []), ...chain, ...discovered];
  return [...new Set(candidates)].filter((m) => m && !BANNED_GEMINI_PATTERN.test(m));
}

async function discoverGeminiModels(apiKey) {
  try {
    const resp = await fetch("https://generativelanguage.googleapis.com/v1beta/models", {
      method: "GET",
      headers: { "x-goog-api-key": apiKey },
    });
    if (!resp.ok) return [];
    const data = await resp.json();
    const names = (data.models || [])
      .filter((m) => Array.isArray(m?.supportedGenerationMethods) && m.supportedGenerationMethods.includes("generateContent"))
      .map((m) => String(m.name || "").replace(/^models\//, ""))
      .filter((name) => /^gemini-/i.test(name) && !BANNED_GEMINI_PATTERN.test(name) && !EXCLUDED_MODEL_TYPES.test(name));
    names.sort((a, b) => {
      const score = (x) => (x.includes("hydrogen") ? 4 : x.includes("flash-lite") ? 2 : x.includes("flash") ? 3 : 1);
      return score(b) - score(a) || b.localeCompare(a);
    });
    return names.slice(0, 10);
  } catch {
    return [];
  }
}

function extractGeminiText(data) {
  const parts = data?.candidates?.[0]?.content?.parts;
  if (!Array.isArray(parts)) return "";
  return parts
    .filter((part) => !part?.thought && typeof part?.text === "string")
    .map((part) => part.text)
    .join("")
    .trim();
}

function parseJsonSafe(rawText) {
  const trimmed = String(rawText || "").trim();
  if (!trimmed) throw new Error("Gemini returned an empty response");
  try {
    return JSON.parse(trimmed);
  } catch {
    const fenced = trimmed.match(/```(?:json)?\s*([\s\S]*?)```/i);
    if (fenced) return JSON.parse(fenced[1].trim());
    const start = trimmed.indexOf("{");
    const end = trimmed.lastIndexOf("}");
    if (start !== -1 && end > start) return JSON.parse(trimmed.slice(start, end + 1));
    throw new Error("Gemini returned invalid JSON");
  }
}

async function callGeminiWithFallback(env, prompt, options = {}) {
  requireBindings(env, ["GEMINI_API_KEY"]);
  const apiKey = trimEnv(env.GEMINI_API_KEY);
  const { mode = "deep", responseJson = true, maxOutputTokens = 8192 } = options;
  const attempts = [];
  let discoveredModels = [];

  const tryModel = async (model) => {
    const endpoint = `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(model)}:generateContent`;
    const response = await fetch(endpoint, {
      method: "POST",
      headers: { "content-type": "application/json", "x-goog-api-key": apiKey },
      body: JSON.stringify({
        contents: [{ role: "user", parts: [{ text: prompt }] }],
        generationConfig: {
          temperature: mode === "fast" ? 0.2 : 0.35,
          maxOutputTokens,
          ...(responseJson ? { responseMimeType: "application/json" } : {}),
        },
      }),
    });
    if (!response.ok) {
      let detail = "";
      try {
        const errData = await response.json();
        detail = String(errData?.error?.message || "").slice(0, 160);
      } catch { /* ignore */ }
      attempts.push({ model, status: response.status, error: detail || `HTTP ${response.status}` });
      return null;
    }
    const data = await response.json();
    const text = extractGeminiText(data);
    if (!text) {
      attempts.push({ model, status: 200, error: "Empty response after stripping thought parts" });
      return null;
    }
    attempts.push({ model, status: 200, ok: true });
    return { model, text, attempts, discoveredModels };
  };

  for (const model of buildGeminiCandidateModels(env, mode)) {
    const hit = await tryModel(model);
    if (hit) return hit;
  }

  discoveredModels = await discoverGeminiModels(apiKey);
  const tried = new Set(attempts.map((a) => a.model));
  for (const model of discoveredModels) {
    if (tried.has(model)) continue;
    const hit = await tryModel(model);
    if (hit) {
      hit.discoveredModels = discoveredModels;
      return hit;
    }
  }

  const last = attempts[attempts.length - 1];
  const err = new Error(`All active Gemini models failed (${attempts.length} tried; last=${last?.model || "none"} ${last?.status || ""})`);
  err.attempts = attempts;
  err.discoveredModels = discoveredModels;
  throw err;
}

async function callGeminiJson(env, prompt, options = {}) {
  const result = await callGeminiWithFallback(env, prompt, { responseJson: true, ...options });
  return parseJsonSafe(result.text);
}

// Styled pure-JS multi-page A4 PDF brief (595 x 842 pt)
function buildBriefPdf(draft) {
  const PAGE_W = 595;
  const PAGE_H = 842;
  const MX = 42;
  const CW = PAGE_W - MX * 2;
  const FOOTER_Y = 38;
  const version = draft.lifecycle?.version || 1;
  const pillar = PILLARS[(draft.pillar_id || 1) - 1] || PILLARS[0];
  const pageStreams = [];
  let stream = "";
  let y = PAGE_H - 42;

  const newPage = (first = false) => {
    if (stream) pageStreams.push(stream);
    stream = "";
    if (first) {
      stream += "0.039 0.039 0.039 rg\n0 714 595 128 re f\n0.831 0.686 0.216 rg\n0 711 595 3 re f\n";
      stream += pdfText("/F2", 8.2, MX, 804, sanitizePdfText(`ENGINE 1 · 9:16 REEL BRIEF  |  ${pillar.short_name.toUpperCase()}  |  ${pillar.slot_ist}`), [0.831, 0.686, 0.216]);
      const hLines = wrapText(sanitizePdfText(draft.editorial?.headline || "Daily Reel Brief"), 52).slice(0, 2);
      let hy = 776;
      for (const line of hLines) {
        stream += pdfText("/F2", 16.5, MX, hy, line, [1, 1, 1]);
        hy -= 21;
      }
      stream += pdfText("/F1", 8.0, MX, 725, sanitizePdfText(`Draft v${version}  |  9:16 (1080x1920)  |  ${draft.metadata?.spoken_words || 0} words  |  Mode: ${draft.creation_mode}`), [0.84, 0.84, 0.84]);
      y = 688;
    } else {
      stream += "0.039 0.039 0.039 rg\n0 812 595 30 re f\n0.831 0.686 0.216 rg\n0 810 595 2 re f\n";
      stream += pdfText("/F2", 8.0, MX, 823, `ENGINE 1 REEL BRIEF  |  DRAFT v${version}`, [0.831, 0.686, 0.216]);
      stream += pdfText("/F1", 7.8, 390, 823, sanitizePdfText(draft.news_id || ""), [0.82, 0.82, 0.82]);
      y = 784;
    }
  };

  const ensureSpace = (needed) => { if (y - needed < FOOTER_Y + 22) newPage(false); };
  const section = (title) => {
    ensureSpace(52);
    y -= 6;
    stream += `0.831 0.686 0.216 rg\n${MX} ${y - 4} 3 14 re f\n`;
    stream += pdfText("/F2", 10.2, MX + 10, y, sanitizePdfText(title), [0.06, 0.06, 0.06]);
    stream += `0.86 0.86 0.86 RG\n0.6 w\n${MX} ${y - 8} m ${PAGE_W - MX} ${y - 8} l S\n`;
    y -= 22;
  };
  const para = (text, opts = {}) => {
    const { font = "/F1", size = 8.6, leading = 12.2, maxChars = 94, color = [0.16, 0.16, 0.16], indent = 0, label = "" } = opts;
    const content = sanitizePdfText(label ? `${label}: ${text}` : text);
    if (!content.trim()) return;
    for (const line of wrapText(content, Math.max(20, maxChars - Math.floor(indent / 5)))) {
      ensureSpace(leading + 2);
      stream += pdfText(font, size, MX + indent, y, line, color);
      y -= leading;
    }
  };

  newPage(true);

  stream += `0.955 0.945 0.91 rg\n${MX} ${y - 32} ${CW} 38 re f\n0.831 0.686 0.216 RG\n0.7 w\n${MX} ${y - 32} ${CW} 38 re S\n`;
  stream += pdfText("/F2", 8.0, MX + 10, y - 9, sanitizePdfText(`STATUS: HUMAN REVIEW REQUIRED  |  VOICE: ${draft.video_config?.voice_id} (${draft.video_config?.voice_rate}, ${draft.video_config?.voice_pitch})`), [0.08, 0.08, 0.08]);
  stream += pdfText("/F1", 7.8, MX + 10, y - 23, sanitizePdfText(`Cover Title: "${draft.cover_config?.title}"  |  Ambient Bed: ${draft.video_config?.ambient_audio ? "ON" : "OFF"}  |  Sources: ${(draft.verification?.sources || []).length}  |  Runner: ${draft.metadata?.runner || "worker"}`), [0.24, 0.24, 0.24]);
  y -= 50;

  section("1. CORE BRIEF & CHAIN OF CONSEQUENCE");
  para(draft.editorial?.summary || "", { label: "Summary" });
  para(draft.editorial?.why_it_matters || "", { label: "Why It Matters" });
  y -= 2;
  (draft.cross_domain_chain || []).forEach((step, idx, arr) => {
    para(`${idx + 1}. ${step}`, { font: idx === arr.length - 1 ? "/F2" : "/F1", indent: 6 });
  });
  y -= 6;

  section("2. 5-SCENE 9:16 SCRIPT & POSTER CUTOUTS");
  for (const scene of draft.video_script || []) {
    const cutout = scene.article_cutout;
    ensureSpace(cutout?.show ? 132 : 70);
    stream += `0.075 0.075 0.085 rg\n${MX} ${y - 13} ${CW} 17 re f\n`;
    stream += pdfText("/F2", 8.3, MX + 8, y - 8, sanitizePdfText(`SCENE ${scene.scene}  |  ${scene.time_range}  |  GOLD: ${scene.accent_word || "-"}  |  TONE: ${scene.tone_accent || "gold"}`), [0.831, 0.686, 0.216]);
    y -= 24;
    para(scene.on_screen_text || "", { label: "ON-SCREEN", font: "/F2", size: 8.5, indent: 4 });
    para(scene.spoken_text || "", { label: "SPOKEN", size: 8.5, indent: 4 });
    para(scene.visual_query || "", { label: "B-ROLL", size: 7.9, color: [0.34, 0.34, 0.34], indent: 4 });
    if (cutout?.show) {
      const hLines = wrapText(sanitizePdfText(cutout.headline || ""), 82).slice(0, 2);
      const qLines = wrapText(sanitizePdfText(`"${cutout.highlight_quote || ""}"`), 84).slice(0, 2);
      const boxH = 24 + hLines.length * 10.5 + qLines.length * 10.5 + 12;
      ensureSpace(boxH + 6);
      const barRgb = scene.tone_accent === "crimson" ? "0.698 0.227 0.227" : "0.831 0.686 0.216";
      stream += `0.055 0.06 0.07 rg\n${MX + 8} ${y - boxH + 6} ${CW - 16} ${boxH} re f\n${barRgb} rg\n${MX + 8} ${y - boxH + 6} 3.5 ${boxH} re f\n`;
      let cy = y - 6;
      const badge = cutout.source_type === "video" ? "YOUTUBE CAPTION CUTOUT" : "POSTER ARTICLE CUTOUT";
      stream += pdfText("/F2", 7.1, MX + 18, cy, sanitizePdfText(`${badge}  |  ${cutout.publisher}  |  ${cutout.date}`).slice(0, 96), [0.831, 0.686, 0.216]);
      cy -= 11;
      for (const hl of hLines) { stream += pdfText("/F2", 7.8, MX + 18, cy, hl, [1, 1, 1]); cy -= 10.5; }
      for (const ql of qLines) { stream += pdfText("/F1", 7.5, MX + 18, cy, ql, [0.92, 0.85, 0.60]); cy -= 10.5; }
      stream += pdfText("/F1", 6.8, MX + 18, cy, sanitizePdfText(cutout.url || "").slice(0, 98), [0.68, 0.68, 0.68]);
      y -= boxH + 8;
    } else {
      y -= 6;
    }
  }

  section("3. MINIMALIST FLUX 9:16 COVER BRIEF");
  para(draft.cover_config?.title || "", { label: "Cover Title (2-4 words)", font: "/F2" });
  para(draft.cover_config?.accent_word || "", { label: "Gold Accent Word" });
  para(draft.cover_config?.flux_prompt || "", { label: "FLUX Prompt", size: 7.9, color: [0.3, 0.3, 0.3] });
  y -= 6;

  section("4. VERIFICATION & SOURCES");
  para(draft.verification?.confidence || "", { label: "Confidence", font: "/F2", size: 8.3 });
  for (const c of draft.verification?.limitations_and_uncertainty || []) {
    para(`Caution: ${c}`, { size: 7.9, color: [0.46, 0.24, 0.05], indent: 6, leading: 11.2 });
  }
  for (const s of draft.verification?.sources || []) {
    para(`[${s.source_id}] (${s.source_type === "video" ? "VIDEO" : "WEB"}) ${s.publisher} (${s.date}) - ${s.title}`, { font: "/F2", size: 7.8, leading: 10.8 });
    para(s.url || "", { size: 7.2, leading: 9.8, color: [0.25, 0.35, 0.55], indent: 10 });
  }
  y -= 6;

  section("5. COPY-READY PUBLISHING PACK");
  para(draft.social_metadata?.youtube_title || "", { label: "Shorts Title", font: "/F2" });
  para(draft.social_metadata?.caption || "", { label: "Reels Caption" });
  para(draft.social_metadata?.pinned_comment || "", { label: "Pinned Comment" });
  para((draft.social_metadata?.tags || []).map((t) => `#${String(t).replace(/^#/, "")}`).join(" "), { label: "Hashtags", size: 8.0 });

  if (stream) pageStreams.push(stream);
  const total = pageStreams.length;
  const finalPages = pageStreams.map((content, idx) => (
    content +
    `0.82 0.82 0.82 RG\n0.5 w\n${MX} ${FOOTER_Y + 12} m ${PAGE_W - MX} ${FOOTER_Y + 12} l S\n` +
    pdfText("/F1", 7.3, MX, FOOTER_Y, "Engine 1 · Strictly text-first. Reply 'Generate video' in Telegram only when approved.", [0.38, 0.38, 0.38]) +
    pdfText("/F2", 7.5, PAGE_W - MX - 56, FOOTER_Y, `Page ${idx + 1} of ${total}`, [0.25, 0.25, 0.25])
  ));
  return encodePdf(finalPages, PAGE_W, PAGE_H);
}

function pdfText(font, size, x, y, text, rgb = [0, 0, 0]) {
  return `${rgb[0].toFixed(3)} ${rgb[1].toFixed(3)} ${rgb[2].toFixed(3)} rg\nBT ${font} ${size} Tf ${x.toFixed(1)} ${y.toFixed(1)} Td (${escapePdf(text)}) Tj ET\n`;
}

function wrapText(text, limit) {
  const tokens = String(text || "").split(/\s+/).filter(Boolean);
  if (!tokens.length) return [""];
  const out = [];
  let line = "";
  for (const raw of tokens) {
    let word = raw;
    while (word.length > limit) {
      if (line) { out.push(line); line = ""; }
      out.push(word.slice(0, limit));
      word = word.slice(limit);
    }
    const next = line ? `${line} ${word}` : word;
    if (next.length > limit && line) { out.push(line); line = word; }
    else line = next;
  }
  if (line) out.push(line);
  return out;
}

function sanitizePdfText(value) {
  return String(value || "")
    .replace(/[\u2018\u2019]/g, "'")
    .replace(/[\u201c\u201d]/g, '"')
    .replace(/[\u2013\u2014]/g, "-")
    .replace(/\u2192/g, "->")
    .replace(/\u00b7/g, "|")
    .replace(/\u2022/g, "*")
    .replace(/\u2026/g, "...")
    .replace(/\u00a0/g, " ")
    .replace(/[^\x20-\x7e]/g, " ");
}

function escapePdf(value) {
  return String(value || "").replace(/\\/g, "\\\\").replace(/\(/g, "\\(").replace(/\)/g, "\\)");
}

function encodePdf(streams, pageW = 595, pageH = 842) {
  const enc = new TextEncoder();
  const objects = [];
  const addObj = (v) => { objects.push(v); return objects.length; };
  const catalogId = addObj("");
  const pagesId = addObj("");
  const fontId = addObj("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>");
  const boldId = addObj("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>");
  const pageIds = streams.map((content) => {
    const contentId = addObj(`<< /Length ${enc.encode(content).length} >>\nstream\n${content}endstream`);
    return addObj(`<< /Type /Page /Parent ${pagesId} 0 R /MediaBox [0 0 ${pageW} ${pageH}] /Resources << /Font << /F1 ${fontId} 0 R /F2 ${boldId} 0 R >> >> /Contents ${contentId} 0 R >>`);
  });
  objects[catalogId - 1] = `<< /Type /Catalog /Pages ${pagesId} 0 R >>`;
  objects[pagesId - 1] = `<< /Type /Pages /Kids [${pageIds.map((id) => `${id} 0 R`).join(" ")}] /Count ${pageIds.length} >>`;
  let pdf = "%PDF-1.4\n";
  const offsets = [0];
  objects.forEach((body, idx) => { offsets.push(enc.encode(pdf).length); pdf += `${idx + 1} 0 obj\n${body}\nendobj\n`; });
  const xref = enc.encode(pdf).length;
  pdf += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n`;
  for (let i = 1; i < offsets.length; i += 1) pdf += `${String(offsets[i]).padStart(10, "0")} 00000 n \n`;
  pdf += `trailer\n<< /Size ${objects.length + 1} /Root ${catalogId} 0 R >>\nstartxref\n${xref}\n%%EOF`;
  return enc.encode(pdf);
}
