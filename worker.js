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

const CREATOR_PERSONA_PROMPT = `CREATOR PERSONA & EDITORIAL STANDARD (NON-NEGOTIABLE):
- Personality: High-agency, mentally tough, calm, observant, unsentimental, focused on real-world leverage rather than passive complaints or hype.
- Thinking pattern: Second-order systems thinking — trace Trigger -> Physical/Structural Constraint -> Hidden Power or Margin Shift -> Consequence rather than repeating surface headlines.
- Voice & cadence: Sharp, analytical, concise, varied sentence length, grounded in verified numbers and real publication dates — human investigative-documentary tone, zero robotic cadence.
- Fact discipline: Separate verified facts from projections, caveats, and early-stage plans plainly. Always name whether a number is actual, forecast, or single-company disclosure.
- Anti-cliché enforcement: ZERO generic AI/finance tropes (no "Here is what most investors miss", "In gold rushes", "What nobody talks about", "In today's fast-paced world", "game-changer", "let's dive in", clickbait exaggeration).
- Pronunciation care: When Indian financial/unit terms appear (crore, lakh, Indian entities), write spoken text naturally (e.g. "33,000 crore rupees" vs compact visual badge "₹33,000 cr").`;

const BANNED_CLICHES = [
  "in today's fast-paced world",
  "in the ever-evolving",
  "delve",
  "game-changer",
  "game changer",
  "unlock",
  "tapestry",
  "revolutionize",
  "let's dive in",
  "buckle up",
  "ever wondered",
  "here is what most investors miss",
  "what most investors miss",
  "here's what most people miss",
  "in gold rushes",
  "in a gold rush",
  "what nobody talks about",
  "nobody talks about",
  "the secret nobody",
  "plot twist",
  "spoiler alert",
  "the real question is",
  "at the end of the day",
  "needless to say",
  "it's important to note",
  "task homogenization",
  "structural bifurcation",
  "wage premium command",
  "exogenous shock",
  "paradigm shift",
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
const EXCLUDED_MODEL_TYPES = /(embedding|imagen|image|flash-image|pro-image|veo|tts|audio|live|robotics|computer-use|aqa|bison|gecko|learnlm)/i;

const BRAND_NAME = "KESHAV";
const BRAND_HANDLE = "@keshavats.in";
const DEFAULT_LANGUAGE = "hinglish";
const PERF_LOG_LIMIT = 100;

const VISUAL_THEMES = {
  editorial_news: { id: "editorial_news", label: "Editorial Newsprint", aliases: ["newspaper", "newsprint", "cream", "broadsheet", "light", "vox", "editorial"] },
  infra_tech: { id: "infra_tech", label: "Slate Blueprint", aliases: ["blueprint", "slate", "tech", "infra", "infrastructure", "navy", "engineering"] },
  markets_capital: { id: "markets_capital", label: "Emerald Capital", aliases: ["emerald", "markets", "capital", "finance", "money", "green", "brass", "ledger"] },
  policy_power: { id: "policy_power", label: "Dossier Parchment", aliases: ["policy", "power", "dossier", "parchment", "stone", "law", "regulatory", "legal"] },
  mindset_agency: { id: "mindset_agency", label: "Espresso Ochre", aliases: ["mindset", "agency", "espresso", "ochre", "terracotta", "psychology", "warm", "studio"] },
};

const VOICE_STYLE_CARD_HINT = `VOICE_STYLE_CARD v1.2 (Hinglish cadence calibration):
- Target 100-122 spoken words (~42-50s trimmed). Zero academic opening jargon ("task homogenization", "structural bifurcation").
- Zero stiff English-Hindi hybrids ("wage premium command" -> "zyada salary le rahe hain").
- India bridge: when citing US regulators (SEC), note the SEBI/RBI parallel honestly without inventing facts.
- Rule A10/A11 truthfulness: sharp tension WITHOUT fake fear-bait (never fake "salary zero" or fake jail claims).
- Scene 5 ends with a 1-word binary choice CTA (e.g. 'SHEET' ya 'SIGN').
- Dual-script: Roman Hinglish captions/display; Devanagari Hindi + English tech terms in tts_script.`;

function currentMonthYear() {
  return new Date().toLocaleString("en-US", { month: "long", year: "numeric", timeZone: "UTC" });
}

function maxValidPubYear() {
  return new Date().getUTCFullYear() + 1;
}

function internalSecret(env) {
  return trimEnv(env.ENGINE_INTERNAL_SECRET) || trimEnv(env.TELEGRAM_BOT_TOKEN);
}

async function requireAdminAuth(request, env) {
  const adminSecret = trimEnv(env.ADMIN_SECRET);
  if (!adminSecret) return false;
  const authHeader = String(request.headers.get("authorization") || "");
  if (authHeader.startsWith("Bearer ")) {
    const token = authHeader.slice(7).trim();
    if (token && await secureEqual(token, adminSecret)) return true;
  }
  const hmacHeader = String(request.headers.get("x-admin-signature") || "").trim();
  if (hmacHeader) {
    const u = new URL(request.url);
    const expected = await deriveSecret(adminSecret, `video-engine:admin:${request.method}:${u.pathname}`);
    if (await secureEqual(hmacHeader, expected)) return true;
  }
  return false;
}

function canonicalUrlForDup(u) {
  try {
    const parsed = new URL(String(u || "").trim());
    return `${parsed.hostname.replace(/^www\./i, "").toLowerCase()}${parsed.pathname.replace(/\/+$/, "").toLowerCase()}`;
  } catch {
    return "";
  }
}

function headlineTokens(text) {
  const stop = new Set(["the", "and", "for", "with", "that", "from", "this", "into", "over", "how", "why", "what", "are", "was", "has", "have", "its", "their"]);
  return new Set((String(text || "").toLowerCase().match(/[a-z0-9]{3,}/g) || []).filter((t) => !stop.has(t)));
}

function computeDuplicateOverlap(headline, entities, sourceUrls, history) {
  const curToks = headlineTokens(headline);
  const curEnts = new Set((Array.isArray(entities) ? entities : []).map((e) => String(e || "").trim().toLowerCase()).filter(Boolean));
  const curUrls = new Set((Array.isArray(sourceUrls) ? sourceUrls : []).map(canonicalUrlForDup).filter(Boolean));
  let best = 0;
  let matched = "";
  let urlDup = false;
  for (const h of (Array.isArray(history) ? history : [])) {
    const hHead = String(h?.headline || "");
    const hToks = headlineTokens(hHead);
    let inter = 0;
    for (const t of curToks) if (hToks.has(t)) inter += 1;
    const union = new Set([...curToks, ...hToks]).size;
    const jHead = union ? inter / union : 0;
    const hEnts = new Set((Array.isArray(h?.entities) ? h.entities : []).map((e) => String(e || "").trim().toLowerCase()).filter(Boolean));
    let eInter = 0;
    for (const e of curEnts) if (hEnts.has(e)) eInter += 1;
    const eUnion = new Set([...curEnts, ...hEnts]).size;
    const jEnt = eUnion ? eInter / eUnion : 0;
    let score = Math.max(jHead, 0.65 * jHead + 0.35 * jEnt);
    const hUrls = new Set((Array.isArray(h?.source_urls) ? h.source_urls : []).map(canonicalUrlForDup).filter(Boolean));
    for (const u of curUrls) {
      if (hUrls.has(u)) {
        urlDup = true;
        score = Math.max(score, 0.85);
      }
    }
    if (score > best) {
      best = score;
      matched = hHead.slice(0, 90);
    }
  }
  return { is_duplicate_risk: best > 0.55 || urlDup, max_similarity: Number(best.toFixed(3)), url_overlap: urlDup, matched_headline: matched };
}

function resolveVisualTheme(hint, pillarId = 1) {
  const raw = String(hint || "").trim().toLowerCase();
  if (raw) {
    const norm = raw.replace(/[^a-z0-9_]+/g, "_").replace(/^_+|_+$/g, "");
    if (VISUAL_THEMES[norm]) return VISUAL_THEMES[norm].id;
    for (const [id, data] of Object.entries(VISUAL_THEMES)) {
      if (raw.includes(id) || data.aliases.some((a) => raw.includes(a))) return id;
    }
  }
  const byPillar = { 1: "editorial_news", 2: "markets_capital", 3: "mindset_agency" };
  return byPillar[pillarId] || "editorial_news";
}

const VOICE_PRESETS = {
  "hi-IN-MadhurNeural": "Hinglish Strategist (Default · ₹0 edge-tts)",
  "en-IN-PrabhatNeural": "Crisp Indian Strategist",
  "en-US-AndrewMultilingualNeural": "Crisp Indian-US Strategist",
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

    // Health & binding diagnostics (public presence-only, zero secrets exposed)
    if (request.method === "GET" && (url.pathname === "/" || url.pathname === "/health")) {
      const [queue, cursor, perfLog, rawDraft] = await Promise.all([
        loadLongformQueue(env),
        getPillarCursor(env),
        loadPerfLog(env),
        env.VIDEO_DRAFTS ? env.VIDEO_DRAFTS.get("current_draft") : Promise.resolve(null),
      ]);
      let currentDraftId = null;
      try { currentDraftId = rawDraft ? (JSON.parse(rawDraft)?.news_id || null) : null; } catch { /* ignore */ }
      return json({
        ok: true,
        service: "ai-video-intelligence-engine-1",
        engine: "Engine 1 v5.1 — Theme-Adaptive HTML/CSS/GSAP Reels & Book Studio",
        spec_version: "2026-12-24-engine1-v5.1",
        brand: { name: BRAND_NAME, handle: trimEnv(env.BRAND_HANDLE) || BRAND_HANDLE },
        default_language: DEFAULT_LANGUAGE,
        themes: Object.keys(VISUAL_THEMES),
        current_draft_id: currentDraftId,
        perf_log_count: perfLog.length,
        security: {
          admin_auth_enabled: Boolean(trimEnv(env.ADMIN_SECRET)),
          internal_secret_decoupled: Boolean(trimEnv(env.ENGINE_INTERNAL_SECRET)),
        },
        configured: {
          telegram_token: Boolean(trimEnv(env.TELEGRAM_BOT_TOKEN)),
          telegram_chat_id: Boolean(trimEnv(env.TELEGRAM_CHAT_ID)),
          gemini: Boolean(trimEnv(env.GEMINI_API_KEY)),
          tavily: Boolean(trimEnv(env.TAVILY_API_KEY)),
          github: Boolean(trimEnv(env.GITHUB_PAT) && trimEnv(env.GITHUB_OWNER) && trimEnv(env.GITHUB_REPO)),
          kv_drafts: Boolean(env.VIDEO_DRAFTS),
          workers_ai: Boolean(env.AI),
          admin_secret: Boolean(trimEnv(env.ADMIN_SECRET)),
          internal_secret: Boolean(trimEnv(env.ENGINE_INTERNAL_SECRET)),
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
          slots_ist: [
            "9:00 AM IST -> Rotating Pillar (3-in-2 slot_cursor)",
            "3:00 PM IST -> Rotating Pillar (3-in-2 slot_cursor)",
            "9:00 PM IST -> Knowledge Reel Studio (Book Chapter)",
          ],
        },
        longform_clip_queue_count: queue.length,
        endpoints: [
          "/", "/health", "/check-gemini", "/check-cover", "/setup-webhook?force=1",
          "/test-brief", "/telegram", "/cover-asset/:id", "/ingest-longform",
        ],
      });
    }

    // Active FLUX cover smoke-test (P0-02: ADMIN_SECRET required, fail closed 401)
    if (request.method === "GET" && url.pathname === "/check-cover") {
      if (!(await requireAdminAuth(request, env))) return json({ ok: false, error: "Unauthorized" }, 401);
      try {
        requireBindings(env, ["AI"]);
        const testPrompt = "Minimalist matte black #0A0A0A background with subtle warm gold rim light on geometric dark obsidian cube, NO text, NO words, NO letters";
        const aiResp = await env.AI.run(FLUX_MODEL, {
          prompt: testPrompt,
          steps: 4,
        });
        const b64 = aiResp?.image;
        if (!b64 || typeof b64 !== "string") {
          return json({ ok: false, model: FLUX_MODEL, error: "Workers AI returned empty image field" }, 502);
        }
        const binaryLen = Math.floor((b64.replace(/=+$/, "").length * 3) / 4);
        return json({
          ok: true,
          model: FLUX_MODEL,
          payload_keys: ["prompt", "steps"],
          image_base64_length: b64.length,
          estimated_bytes: binaryLen,
        });
      } catch (error) {
        logError("cover check failed", error);
        return json({ ok: false, model: FLUX_MODEL, error: sanitizeError(error, 400) }, 502);
      }
    }

    // Active Gemini probe (P0-02: ADMIN_SECRET required, fail closed 401)
    if (request.method === "GET" && url.pathname === "/check-gemini") {
      if (!(await requireAdminAuth(request, env))) return json({ ok: false, error: "Unauthorized" }, 401);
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

    // Set or refresh Telegram webhook (P0-02: ADMIN_SECRET required, fail closed 401)
    if (["GET", "POST"].includes(request.method) && url.pathname === "/setup-webhook") {
      if (!(await requireAdminAuth(request, env))) return json({ ok: false, error: "Unauthorized" }, 401);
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
          allowed_updates: ["message", "callback_query"],
          drop_pending_updates: false,
        });
        return json({ ok: true, forced: force, webhook: target, secret_version: "v2", telegram: response });
      } catch (error) {
        logError("webhook setup failed", error);
        return json({ ok: false, error: "Webhook setup failed. Check Worker logs and bindings." }, 502);
      }
    }

    // Browser test endpoint (P0-02: ADMIN_SECRET required, fail closed 401)
    if (["GET", "POST"].includes(request.method) && url.pathname === "/test-brief") {
      if (!(await requireAdminAuth(request, env))) return json({ ok: false, error: "Unauthorized" }, 401);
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
        const expected = await deriveSecret(internalSecret(env), `video-engine:cover:${id}:${exp}`);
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
        const expected = await deriveSecret(internalSecret(env), `video-engine:bridge:${rawBody}`);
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
        const expectedSig = await deriveSecret(internalSecret(env), `video-engine:research-step:${rawBody}`);
        if (!(await secureEqual(providedSig, expectedSig))) {
          return json({ ok: false, error: "Unauthorized" }, 401);
        }
        const step = url.pathname.slice("/api/research-step/".length);
        const body = JSON.parse(rawBody || "{}");

        if (step === "tavily-search") {
          const results = await searchTavily(env, String(body.query || ""), {
            maxResults: Number(body.max_results) || 6,
            includeDomains: Array.isArray(body.include_domains) ? body.include_domains : undefined,
            topic: body.topic === "news" ? "news" : "general",
            searchDepth: body.search_depth === "basic" ? "basic" : "advanced",
            timeRange: typeof body.time_range === "string" ? body.time_range : null,
            filterByPublishedDate: Boolean(body.filter_by_published_date),
          });
          return json({ ok: true, results });
        }
        if (step === "tavily-extract") {
          const urls = Array.isArray(body.urls) ? body.urls.slice(0, 3).map(String) : [];
          const extracted = await extractTavilyUrls(env, urls);
          return json({ ok: true, results: extracted });
        }
        if (step === "gemini") {
          const wantJson = body.response_json !== false;
          const requestedTokens = Number(body.max_output_tokens) || 8192;
          const maxTokens = wantJson
            ? Math.max(8192, Math.min(requestedTokens, 12000))
            : Math.min(requestedTokens, 12000);
          const result = wantJson
            ? await callGeminiJsonWithRepair(env, String(body.prompt || ""), {
              mode: body.mode === "fast" ? "fast" : "deep",
              maxOutputTokens: maxTokens,
            })
            : await callGeminiWithFallback(env, String(body.prompt || ""), {
              mode: body.mode === "fast" ? "fast" : "deep",
              responseJson: false,
              maxOutputTokens: maxTokens,
            });
          return json({
            ok: true,
            model: result.model,
            repaired: Boolean(result.repaired),
            text: result.text,
            parsed: wantJson ? result.parsed : null,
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

  // Single cron trigger: `30 3,9,15 * * *` (UTC) -> 9 AM / 3 PM (3-in-2 rotating slot_cursor) & 9 PM (Book Studio)
  async scheduled(controller, env, ctx) {
    const scheduledDate = new Date(controller.scheduledTime || Date.now());
    const utcHour = scheduledDate.getUTCHours();
    const origin = trimEnv(env.WORKER_ORIGIN) || "https://video.peacefulife0.workers.dev";

    ctx.waitUntil((async () => {
      if (utcHour === 15) {
        // 9:00 PM IST -> Knowledge Reel Studio (Book Chapter Summary)
        const dispatched = await startNextBookChapterJob(env, origin);
        if (!dispatched.ok) {
          await sendTelegramText(env, dispatched.message).catch(() => {});
        }
        return;
      }
      // 9:00 AM (utc 3) & 3:00 PM (utc 9) IST -> 3-in-2 rotating slot_cursor (P1 -> P2 -> P3 -> P1...)
      const pillar = await advanceSlotCursor(env);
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

const BOOK_DOMAINS = [
  "Business & entrepreneurship",
  "Power, strategy, leadership & statecraft",
  "Wealth & financial intelligence",
  "Psychology & behavioural science",
  "Science, technology & AI",
  "Hidden Shelf",
];

async function getSlotCursor(env) {
  const raw = Number.parseInt((await env.VIDEO_DRAFTS.get("slot_cursor")) || "0", 10);
  return Number.isFinite(raw) && raw >= 0 ? raw % PILLARS.length : 0;
}

async function advanceSlotCursor(env) {
  const cur = await getSlotCursor(env);
  const pillar = PILLARS[cur];
  const next = (cur + 1) % PILLARS.length;
  await Promise.all([
    env.VIDEO_DRAFTS.put("slot_cursor", String(next)),
    env.VIDEO_DRAFTS.put("pillar_cursor", String(next)),
  ]);
  return pillar;
}

async function loadBookSyllabus(env) {
  try {
    const raw = await env.VIDEO_DRAFTS.get("book_syllabus");
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

async function loadBookCursor(env) {
  try {
    const raw = await env.VIDEO_DRAFTS.get("book_cursor");
    const parsed = raw ? JSON.parse(raw) : {};
    return {
      book_index: Math.max(0, Number.parseInt(parsed.book_index ?? 0, 10) || 0),
      chapter_index: Math.max(1, Number.parseInt(parsed.chapter_index ?? 1, 10) || 1),
      completed_books: Array.isArray(parsed.completed_books) ? parsed.completed_books : [],
    };
  } catch {
    return { book_index: 0, chapter_index: 1, completed_books: [] };
  }
}

async function saveBookCursor(env, cursor) {
  await env.VIDEO_DRAFTS.put("book_cursor", JSON.stringify(cursor));
  return cursor;
}

async function advanceBookCursor(env, { skipBook = false } = {}) {
  const [books, cur] = await Promise.all([loadBookSyllabus(env), loadBookCursor(env)]);
  if (!books.length) return { cursor: cur, activeBook: null, rolled: false };
  const idx = Math.min(cur.book_index, books.length - 1);
  const book = books[idx];
  const chCount = Math.max(1, Number(book?.chapter_count) || 10);
  if (skipBook || cur.chapter_index >= chCount) {
    const completed = [...new Set([...cur.completed_books, book?.id].filter(Boolean))];
    const nextIdx = idx + 1;
    const nextCur = { book_index: nextIdx, chapter_index: 1, completed_books: completed };
    await saveBookCursor(env, nextCur);
    return {
      cursor: nextCur,
      activeBook: nextIdx < books.length ? books[nextIdx] : null,
      rolled: true,
    };
  }
  const nextCur = { ...cur, chapter_index: cur.chapter_index + 1 };
  await saveBookCursor(env, nextCur);
  return { cursor: nextCur, activeBook: book, rolled: false };
}

async function startNextBookChapterJob(env, origin, { overrideChapter = null } = {}) {
  const [books, cur] = await Promise.all([loadBookSyllabus(env), loadBookCursor(env)]);
  if (!books.length || cur.book_index >= books.length) {
    return {
      ok: false,
      message:
        "9:00 PM Book Studio paused: book syllabus has no queued books.\n" +
        "Add one anytime with:\nAdd book: Title | Author | ChapterCount | Domain",
    };
  }
  const book = books[cur.book_index];
  const chapterNumber = overrideChapter || cur.chapter_index || 1;
  let masterMap = null;
  try {
    const rawMap = await env.VIDEO_DRAFTS.get(`book_master_map:${book.id}`);
    masterMap = rawMap ? JSON.parse(rawMap) : null;
  } catch { masterMap = null; }

  const pat = trimEnv(env.GITHUB_PAT);
  const owner = encodeURIComponent(trimEnv(env.GITHUB_OWNER));
  const repo = encodeURIComponent(trimEnv(env.GITHUB_REPO));
  if (!pat || !owner || !repo) {
    return { ok: false, message: "Book Studio requires GitHub Actions bindings (GITHUB_PAT/OWNER/REPO)." };
  }
  const payload = {
    event_type: "research_reel",
    client_payload: {
      job: {
        creation_mode: "book_chapter",
        pillar_id: 2,
        book,
        chapter_number: chapterNumber,
        book_master_map: masterMap,
        language: DEFAULT_LANGUAGE,
        is_scheduled: true,
        worker_origin: origin || "https://video.peacefulife0.workers.dev",
      },
    },
  };
  const resp = await fetch(`https://api.github.com/repos/${owner}/${repo}/dispatches`, {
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
  if (resp.status !== 204) {
    return { ok: false, message: `Book Studio dispatch failed (HTTP ${resp.status}).` };
  }
  return { ok: true, book_id: book.id, title: book.title, chapter_number: chapterNumber, status: resp.status };
}

function parseAddBookCommand(text) {
  const m = String(text || "").trim().match(/^(?:\/add_book|add\s+book)\s*[:\s]+(.+)$/i);
  if (!m) return null;
  const parts = m[1].split("|").map((x) => x.trim()).filter(Boolean);
  if (parts.length < 2) return null;
  const title = parts[0].slice(0, 140);
  const author = parts[1].slice(0, 100);
  const chapterCount = Math.max(1, Math.min(60, Number.parseInt(parts[2] || "10", 10) || 10));
  const domain = parts[3] && BOOK_DOMAINS.some((d) => d.toLowerCase().includes(parts[3].toLowerCase()))
    ? BOOK_DOMAINS.find((d) => d.toLowerCase().includes(parts[3].toLowerCase()))
    : BOOK_DOMAINS[0];
  const slug = `${title.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "").slice(0, 28)}_${crypto.randomUUID().slice(0, 4)}`;
  return {
    id: slug,
    title,
    author,
    edition: "",
    domain,
    priority: 1,
    difficulty: "intermediate",
    prerequisites: [],
    learning_objectives: [],
    chapter_count: chapterCount,
    chapters: [],
    reading_sequence: 1,
    lifecycle_stage: "queued",
    selection_status: "approved_by_user",
  };
}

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
      source_urls: Array.isArray(draft.verification?.sources) ? draft.verification.sources.slice(0, 6).map((s) => String(s?.url || "")).filter(Boolean) : [],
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
  const cleaned = String(text || "").trim();
  if (!cleaned || cleaned.includes("?")) return false;
  // Tolerate common fast-typing spellings (e.g. "genrate video", "genarate video", "rendr vidoe", "make reel")
  const verb = "(?:gen(?:erate|rate|arate|ertae|erte|erat|reate|rat)|rend(?:er|r)|make|create|export)";
  const noun = "(?:the\\s+|this\\s+|my\\s+|now\\s+)?(?:vid(?:eo|oe|io|o)|vedio|reel|short)";
  const positive = new RegExp(`\\b${verb}\\s+${noun}\\b`, "i").test(cleaned);
  const blocked = /\b(don't|do not|dont|never|not yet|wait|cancel|stop|hold|before|without|should i|could i|can i|would i|maybe|later|no)\b/i.test(cleaned);
  // Avoid hijacking Mode 1/2 topic prompts like "create video about AI chips" or "make video on India's grid"
  const newTopicClause = /\b(?:make|create)\s+(?:a\s+|the\s+|this\s+|my\s+)?(?:vid(?:eo|oe|io|o)|vedio|reel|short)\s+(?:about|on|regarding|explaining|covering|showing|of|for)\b/i.test(cleaned);
  return positive && !blocked && !newTopicClause;
}

async function loadPerfLog(env) {
  try {
    const raw = await env.VIDEO_DRAFTS.get("perf_log");
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed.slice(-PERF_LOG_LIMIT) : [];
  } catch {
    return [];
  }
}

async function appendPerfStat(env, { newsId, views, saves, shares }) {
  const log = await loadPerfLog(env);
  const rawDraft = await env.VIDEO_DRAFTS.get("current_draft");
  const cur = rawDraft ? JSON.parse(rawDraft) : null;
  const resolvedId = newsId === "latest" || !newsId
    ? String(cur?.news_id || "latest")
    : String(newsId).slice(0, 80);
  const matchCur = cur && cur.news_id === resolvedId;
  const entry = {
    news_id: resolvedId,
    views: Math.max(0, Number(views) || 0),
    saves: Math.max(0, Number(saves) || 0),
    shares: Math.max(0, Number(shares) || 0),
    score: Math.max(0, Number(saves) || 0) * 3 + Math.max(0, Number(shares) || 0) * 4 + Math.round(Math.max(0, Number(views) || 0) / 100),
    visual_theme: matchCur ? (cur.visual_theme || "editorial_news") : "unknown",
    pillar_id: matchCur ? (cur.pillar_id || null) : null,
    hook_preview: matchCur ? String(cur.video_script?.[0]?.on_screen_text || cur.editorial?.headline || "").slice(0, 70) : "",
    recorded_at: new Date().toISOString(),
  };
  const next = [...log.filter((x) => x?.news_id !== resolvedId), entry].slice(-PERF_LOG_LIMIT);
  await env.VIDEO_DRAFTS.put("perf_log", JSON.stringify(next));
  return entry;
}

function summarizePerfLog(log) {
  if (!Array.isArray(log) || !log.length) return null;
  const byTheme = new Map();
  const byPillar = new Map();
  let best = log[0];
  for (const e of log) {
    if ((e.score || 0) > (best.score || 0)) best = e;
    if (e.visual_theme && e.visual_theme !== "unknown") {
      const prev = byTheme.get(e.visual_theme) || { sum: 0, n: 0 };
      byTheme.set(e.visual_theme, { sum: prev.sum + (e.score || 0), n: prev.n + 1 });
    }
    if ([1, 2, 3].includes(Number(e.pillar_id))) {
      const prev = byPillar.get(e.pillar_id) || { sum: 0, n: 0 };
      byPillar.set(e.pillar_id, { sum: prev.sum + (e.score || 0), n: prev.n + 1 });
    }
  }
  const topTheme = [...byTheme.entries()].sort((a, b) => (b[1].sum / b[1].n) - (a[1].sum / a[1].n))[0]?.[0] || null;
  const topPillar = [...byPillar.entries()].sort((a, b) => (b[1].sum / b[1].n) - (a[1].sum / a[1].n))[0]?.[0] || null;
  return {
    count: log.length,
    top_theme: topTheme,
    top_pillar: topPillar,
    top_hook: best?.hook_preview || "",
    hint: topTheme || topPillar
      ? `Audience signal (${log.length} tracked): top theme=${topTheme || "n/a"}, top pillar=${topPillar || "n/a"}, strong hook="${best?.hook_preview || ""}".`
      : "",
  };
}

function parseStatsCommand(text) {
  const m = String(text || "").trim().match(/^\/?stats?\s+(\S+)\s+(\d+)\s+(\d+)\s+(\d+)$/i);
  if (!m) return null;
  return {
    newsId: m[1].trim(),
    views: Number.parseInt(m[2], 10),
    saves: Number.parseInt(m[3], 10),
    shares: Number.parseInt(m[4], 10),
  };
}

function parsePatchCommand(text) {
  const t = String(text || "").trim();
  const rangeMatch = t.match(/^(?:tweak|patch|fix|edit)\s+(\d+:\d+(?:\.\d+)?\s*[-–to]+\s*\d+:\d+(?:\.\d+)?)\s*[:\-]\s*(.+)$/i);
  if (rangeMatch) return { kind: "range", patch_range: rangeMatch[1].replace(/\s+/g, ""), instruction: rangeMatch[2].trim() };
  const sceneMatch = t.match(/^(?:tweak|patch|fix|edit)\s+scene\s*([1-5])\s*[:\-]\s*(.+)$/i);
  if (sceneMatch) return { kind: "scene", patch_scenes: sceneMatch[1], instruction: sceneMatch[2].trim() };
  return null;
}

async function saveCurrentDraftWithUndo(env, nextDraft, previousDraft = null) {
  if (previousDraft && typeof previousDraft === "object") {
    await env.VIDEO_DRAFTS.put("draft:prev", JSON.stringify(previousDraft));
  }
  await env.VIDEO_DRAFTS.put("current_draft", JSON.stringify(nextDraft));
}

function maybeGithubPatExpiryWarning(nowDate = new Date()) {
  const isoDate = nowDate.toISOString().slice(0, 10);
  if (isoDate >= "2027-03-08") {
    return "ACTION NEEDED: GITHUB_PAT expires ~2027-03-22. Renew token in GitHub & Cloudflare secrets.";
  }
  return "";
}

function quickCommandMatch(userText) {
  const t = userText.trim();
  const lower = t.toLowerCase();
  if (/^\/?start(?:@\w+)?$/i.test(t)) return { type: "START" };
  if (/^(?:\/)?status\??$/i.test(t)) return { type: "STATUS" };
  if (/^\/?undo$/i.test(t)) return { type: "UNDO" };
  if (/^\/?(?:research|research\s+now)$/i.test(t)) return { type: "RESEARCH_NOW" };
  if (/^\/?generate$/i.test(t)) return { type: "APPROVE_VIDEO" };
  if (/^\/?book[_\s]+progress$/i.test(t)) return { type: "BOOK_PROGRESS" };
  if (/^\/?next[_\s]+chapter$/i.test(t)) return { type: "NEXT_CHAPTER" };
  if (/^\/?repeat[_\s]+chapter$/i.test(t)) return { type: "REPEAT_CHAPTER" };
  if (/^\/?skip[_\s]+book$/i.test(t)) return { type: "SKIP_BOOK" };
  if (/^\/?next[_\s]+book$/i.test(t)) return { type: "NEXT_BOOK" };
  const addBook = parseAddBookCommand(t);
  if (addBook) return { type: "ADD_BOOK", book: addBook };
  if (/^\/?theme$/i.test(t)) return { type: "THEME_MENU" };
  if (/^\/?hinglish$/i.test(t)) return { type: "SWITCH_LANG", language: "hinglish" };
  if (/^\/?english$/i.test(t)) return { type: "SWITCH_LANG", language: "english" };
  const stats = parseStatsCommand(t);
  if (stats) return { type: "STATS", ...stats };
  const themeMatch = lower.match(/^(?:\/theme\s+|(?:switch|set|change)\s+(?:visual\s+)?theme\s+(?:to\s+)?)(.+)$/);
  if (themeMatch) return { type: "SWITCH_THEME", theme_hint: themeMatch[1].trim() };
  if (/^(?:switch|set|change)\s+(?:language\s+|mode\s+)?(?:to\s+)?english$/i.test(t)) return { type: "SWITCH_LANG", language: "english" };
  if (/^(?:switch|set|change)\s+(?:language\s+|mode\s+)?(?:to\s+)?hinglish$/i.test(t)) return { type: "SWITCH_LANG", language: "hinglish" };
  const patchCmd = parsePatchCommand(t);
  if (patchCmd) return { type: "PATCH_TWEAK", ...patchCmd };
  if (/^(?:\/skip_pillar|skip|next\s+pillar|next\s+topic|skip\s+pillar)$/i.test(t)) return { type: "CURSOR_SHIFT", delta: 1 };
  if (/^(?:go\s+back|back|previous\s+pillar|prev\s+pillar)$/i.test(t)) return { type: "CURSOR_SHIFT", delta: -1 };
  const jumpMatch = lower.match(/\b(?:jump|reset|switch|set)\s+(?:queue\s+|cursor\s+)?(?:to\s+)?pillar\s*([1-3])\b/);
  if (jumpMatch) return { type: "CURSOR_JUMP", pillar_id: Number.parseInt(jumpMatch[1], 10) };
  if (/^(?:\/reset_queue|reset(?:\s+queue|\s+cursor)?)$/i.test(t)) return { type: "CURSOR_JUMP", pillar_id: 1 };
  if (isExplicitVideoApproval(t) && t.length < 60) return { type: "APPROVE_VIDEO" };
  return null;
}

async function handleCallbackQuery(callbackQuery, env, origin) {
  const chatId = String(callbackQuery?.message?.chat?.id || "");
  if (chatId !== trimEnv(env.TELEGRAM_CHAT_ID)) return;
  const data = String(callbackQuery?.data || "");
  const cqId = callbackQuery?.id;
  const answer = (txt) => cqId ? telegramApi(env, "answerCallbackQuery", { callback_query_id: cqId, text: txt.slice(0, 180) }).catch(() => {}) : Promise.resolve();

  const rawDraft = await env.VIDEO_DRAFTS.get("current_draft");
  const currentDraft = rawDraft ? JSON.parse(rawDraft) : null;

  if (data.startsWith("approve:")) {
    // P2-03: Verify news_id + version lock matches active current_draft!
    const m = data.match(/^approve:([^:]+)(?::v(\d+))?$/i);
    const btnNewsId = m?.[1] || "";
    const btnVer = m?.[2] ? Number.parseInt(m[2], 10) : null;
    const curVer = Number.isInteger(currentDraft?.lifecycle?.version) ? currentDraft.lifecycle.version : 1;
    if (!currentDraft || (btnNewsId && btnNewsId !== String(currentDraft.news_id || "")) || (btnVer !== null && btnVer !== curVer)) {
      await answer("Stale button — draft changed or expired.");
      await sendTelegramText(
        env,
        `Approval ignored: that button belongs to ${btnNewsId || "an older draft"}${btnVer ? ` v${btnVer}` : ""}, ` +
        `but active draft is ${currentDraft?.news_id || "none"} v${curVer}. Use the latest card or reply "Generate video".`,
      );
      return;
    }
    // Approval-gated cursor progression for Book Studio episodes
    let bookNote = "";
    if (currentDraft.content_kind === "book_chapter") {
      const adv = await advanceBookCursor(env);
      bookNote = adv.rolled
        ? (adv.activeBook ? `\nBook complete! Next queued: ${adv.activeBook.title} Ch 1.` : "\nBook complete! Syllabus queue finished.")
        : `\nBook Studio advanced to Chapter ${adv.cursor.chapter_index}.`;
    }
    await answer("Approval confirmed.");
    await sendTelegramText(env, `Marked approved (${currentDraft.news_id} v${curVer}).${bookNote} Reply 'Generate video' only if you want a fresh render, or use /stats latest <views> <saves> <shares> after posting.`);
    return;
  }
  if (data.startsWith("tweak:")) {
    await answer("Send your 2s tweak command");
    await sendTelegramText(env,
      "2-second patch tweak ready.\nExamples:\n" +
      "• Tweak 0:12-0:14: sharpen caption to '26.3 GW Wall'\n" +
      "• Tweak scene 2: change cutout callout to ₹33,000 cr\n" +
      "Only the edited scene re-renders (cached audio & cover stay frozen).");
    return;
  }
  if (data.startsWith("theme:")) {
    await answer("Pick an editorial theme");
    await sendTelegramText(env, "Select a visual theme (patches using cached audio & cutouts):", {
      reply_markup: {
        inline_keyboard: [
          [
            { text: "Newsprint Cream", callback_data: "settheme:editorial_news" },
            { text: "Slate Blueprint", callback_data: "settheme:infra_tech" },
          ],
          [
            { text: "Emerald Capital", callback_data: "settheme:markets_capital" },
            { text: "Dossier Parchment", callback_data: "settheme:policy_power" },
          ],
          [{ text: "Espresso Ochre", callback_data: "settheme:mindset_agency" }],
        ],
      },
    });
    return;
  }
  if (data.startsWith("settheme:")) {
    const themeId = data.slice("settheme:".length);
    if (!VISUAL_THEMES[themeId] || !currentDraft) {
      await answer("No active draft");
      return;
    }
    const prevSnap = structuredClone(currentDraft);
    currentDraft.visual_theme = themeId;
    currentDraft.video_config = { ...(currentDraft.video_config || {}), visual_theme: themeId };
    await saveCurrentDraftWithUndo(env, currentDraft, prevSnap);
    await answer(`Theme set: ${VISUAL_THEMES[themeId].label}`);
    try {
      const dispatch = await triggerGithubRender(env, currentDraft, { patch: true, override_theme: themeId });
      await sendTelegramText(env, `Theme switched to ${VISUAL_THEMES[themeId].label} — patch render dispatched (HTTP ${dispatch.status}). Cover & Publishing Pack stay frozen.`);
    } catch (err) {
      await sendTelegramText(env, `Theme saved as ${VISUAL_THEMES[themeId].label}, but patch dispatch failed: ${sanitizeError(err, 220)}`);
    }
    return;
  }
  await answer("Action noted");
}

async function handleTelegramUpdate(update, env, origin) {
  try {
    if (Number.isInteger(update?.update_id)) {
      const dedupKey = `telegram:update:${update.update_id}`;
      if (await env.VIDEO_DRAFTS.get(dedupKey)) return;
      await env.VIDEO_DRAFTS.put(dedupKey, "1", { expirationTtl: 86400 });
    }

    if (update?.callback_query) {
      await handleCallbackQuery(update.callback_query, env, origin);
      return;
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
        `Engine 1 v5.0 is live — Reels & Knowledge Book Studio (${BRAND_HANDLE}).\n\n` +
        "Schedule: 9:00 AM & 3:00 PM IST (3-in-2 rotating Pillars) · 9:00 PM IST (Book Chapter Studio)\n" +
        `Next Pillar slot: ${nextPillar.short_name}\n` +
        `Default language: ${DEFAULT_LANGUAGE} (/hinglish or /english)\n` +
        "Themes: /theme (editorial_news · infra_tech · markets_capital · policy_power · mindset_agency)\n\n" +
        "Book Studio: /book_progress · /add_book · /next_chapter · /repeat_chapter · /skip_book · /next_book\n" +
        "Controls: /research · /generate · /undo · /stats latest 1200 45 18 · /status");
      return;
    }

    if (direct?.type === "RESEARCH_NOW") {
      const pillar = await advanceSlotCursor(env);
      await sendTelegramText(env, `Pulling ${pillar.short_name} via 3-in-2 rotating slot_cursor...`);
      await startResearchJob(env, {
        creation_mode: "pillar", pillar_id: pillar.id, topic: null, user_instructions: "",
        source_urls: [], custom_script: "", script_mode: null, origin, prefer_sync_fallback: true, is_scheduled: false,
      });
      return;
    }

    if (direct?.type === "THEME_MENU") {
      await sendTelegramText(env, "Pick an editorial theme:", {
        reply_markup: {
          inline_keyboard: [
            [{ text: "Newsprint Cream", callback_data: "settheme:editorial_news" }, { text: "Slate Blueprint", callback_data: "settheme:infra_tech" }],
            [{ text: "Emerald Capital", callback_data: "settheme:markets_capital" }, { text: "Dossier Parchment", callback_data: "settheme:policy_power" }],
            [{ text: "Espresso Ochre", callback_data: "settheme:mindset_agency" }],
          ],
        },
      });
      return;
    }

    if (direct?.type === "ADD_BOOK") {
      const books = await loadBookSyllabus(env);
      const nextBook = { ...direct.book, reading_sequence: books.length + 1 };
      books.push(nextBook);
      await env.VIDEO_DRAFTS.put("book_syllabus", JSON.stringify(books));
      await sendTelegramText(env, `Book queued (#${books.length}): "${nextBook.title}" by ${nextBook.author} (${nextBook.chapter_count} chapters · ${nextBook.domain}). Use /next_chapter or wait for 9 PM IST.`);
      return;
    }

    if (direct?.type === "BOOK_PROGRESS") {
      const [books, cur] = await Promise.all([loadBookSyllabus(env), loadBookCursor(env)]);
      if (!books.length) {
        await sendTelegramText(env, "Book Studio syllabus is empty. Add a book:\nAdd book: Title | Author | ChapterCount | Domain");
        return;
      }
      const active = books[cur.book_index];
      await sendTelegramText(env,
        "KNOWLEDGE BOOK STUDIO PROGRESS\n" +
        `Queued books: ${books.length} · Completed: ${cur.completed_books.length}\n` +
        (active ? `Current: "${active.title}" by ${active.author} — Ch ${cur.chapter_index}/${active.chapter_count} (${active.domain})` : "All queued books finished! Add a new book."));
      return;
    }

    if (direct?.type === "NEXT_CHAPTER") {
      const res = await startNextBookChapterJob(env, origin);
      await sendTelegramText(env, res.ok ? `Drafting "${res.title}" Chapter ${res.chapter_number} (75-110s arc)...` : res.message);
      return;
    }

    if (direct?.type === "REPEAT_CHAPTER") {
      const res = await startNextBookChapterJob(env, origin);
      await sendTelegramText(env, res.ok ? `Re-drafting "${res.title}" Chapter ${res.chapter_number}...` : res.message);
      return;
    }

    if (direct?.type === "SKIP_BOOK" || direct?.type === "NEXT_BOOK") {
      const adv = await advanceBookCursor(env, { skipBook: true });
      await sendTelegramText(env, adv.activeBook
        ? `Moved to next book: "${adv.activeBook.title}" by ${adv.activeBook.author} (Ch 1/${adv.activeBook.chapter_count}). Send /next_chapter to draft now.`
        : "No more books in syllabus queue. Add one via: Add book: Title | Author | Chapters | Domain");
      return;
    }

    if (direct?.type === "STATS") {
      const saved = await appendPerfStat(env, direct);
      await sendTelegramText(env,
        `Stats logged for ${saved.news_id}: ${saved.views} views · ${saved.saves} saves · ${saved.shares} shares (theme=${saved.visual_theme}, pillar=${saved.pillar_id || "?"}).\n` +
        "Use /status anytime to view top-performing theme, pillar & hook pattern.");
      return;
    }

    if (direct?.type === "STATUS") {
      const [slotCur, rawDraft, queue, perfLog, books, bookCur] = await Promise.all([
        getSlotCursor(env),
        env.VIDEO_DRAFTS.get("current_draft"),
        loadLongformQueue(env),
        loadPerfLog(env),
        loadBookSyllabus(env),
        loadBookCursor(env),
      ]);
      const draft = rawDraft ? JSON.parse(rawDraft) : null;
      const nextP = PILLARS[slotCur];
      const perf = summarizePerfLog(perfLog);
      const activeBook = books[bookCur.book_index];
      const lines = [
        "ENGINE 1 v5.0 STATUS",
        `Next rotating Pillar (3-in-2 slot_cursor): ${nextP.short_name}`,
        "Schedule: 9 AM & 3 PM IST (Pillars) · 9 PM IST (Book Studio)",
        `Book Studio: ${books.length} queued · ${bookCur.completed_books.length} done` +
          (activeBook ? ` · "${activeBook.title}" Ch ${bookCur.chapter_index}/${activeBook.chapter_count}` : " · empty"),
        `Longform bridge queue: ${queue.length} pending`,
      ];
      if (perf) {
        lines.push(
          `Performance log (${perf.count}): top theme=${perf.top_theme || "n/a"} · top pillar=${perf.top_pillar || "n/a"}` +
          (perf.top_hook ? ` · best hook="${perf.top_hook}"` : ""),
        );
      }
      const patWarn = maybeGithubPatExpiryWarning();
      if (patWarn) lines.push("", patWarn);
      if (draft) {
        lines.push(
          "",
          `Active draft: ${draft.editorial?.headline || "Untitled"}`,
          `Pillar ${draft.pillar_id || "?"} · v${draft.lifecycle?.version || 1} · Theme: ${draft.visual_theme || "editorial_news"} · Lang: ${draft.video_config?.language || DEFAULT_LANGUAGE}`,
          `Voice: ${draft.video_config?.voice_id || "default"}`,
          `Cover title: ${draft.cover_config?.title || "Pending"}`,
          'Reply naturally to tweak, "Switch theme to ...", or "Generate video" to render.',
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

    if (direct?.type === "UNDO") {
      const [rawPrev, rawCur] = await Promise.all([
        env.VIDEO_DRAFTS.get("draft:prev"),
        env.VIDEO_DRAFTS.get("current_draft"),
      ]);
      if (!rawPrev) {
        await sendTelegramText(env, "Nothing to undo yet — no previous draft snapshot saved.");
        return;
      }
      await env.VIDEO_DRAFTS.put("current_draft", rawPrev);
      if (rawCur) await env.VIDEO_DRAFTS.put("draft:prev", rawCur);
      const restored = JSON.parse(rawPrev);
      await sendTelegramText(
        env,
        `Restored previous draft: ${restored.editorial?.headline || "Untitled"} (${restored.news_id} v${restored.lifecycle?.version || 1} · Theme: ${restored.visual_theme || "editorial_news"}). Send /undo again to toggle back.`,
      );
      return;
    }

    const rawDraft = await env.VIDEO_DRAFTS.get("current_draft");
    const currentDraft = rawDraft ? JSON.parse(rawDraft) : null;

    if (direct?.type === "SWITCH_THEME") {
      if (!currentDraft) {
        await sendTelegramText(env, "No active draft yet. Send a topic first, then switch theme anytime.");
        return;
      }
      const themeId = resolveVisualTheme(direct.theme_hint, currentDraft.pillar_id || 1);
      const prevSnap = structuredClone(currentDraft);
      currentDraft.visual_theme = themeId;
      currentDraft.video_config = { ...(currentDraft.video_config || {}), visual_theme: themeId };
      await saveCurrentDraftWithUndo(env, currentDraft, prevSnap);
      await sendTelegramText(env, `Theme updated to ${VISUAL_THEMES[themeId].label} (${themeId}). Reply "Generate video" to render (or /undo to revert).`);
      return;
    }

    if (direct?.type === "SWITCH_LANG") {
      if (!currentDraft) {
        await sendTelegramText(env, `Language preference noted: ${direct.language}. Send a topic to create your next draft in ${direct.language}.`);
        return;
      }
      const prevSnap = structuredClone(currentDraft);
      const nextVoice = direct.language === "hinglish" ? "hi-IN-MadhurNeural" : "en-IN-PrabhatNeural";
      currentDraft.video_config = {
        ...(currentDraft.video_config || {}),
        language: direct.language,
        voice_id: nextVoice,
        voice_style: VOICE_PRESETS[nextVoice],
      };
      currentDraft.metadata = { ...(currentDraft.metadata || {}), language: direct.language };
      await saveCurrentDraftWithUndo(env, currentDraft, prevSnap);
      await sendTelegramText(env, `Language switched to ${direct.language} (voice: ${nextVoice}). Reply "Tweak scene ..." to rewrite lines or /undo to revert.`);
      return;
    }

    if (direct?.type === "PATCH_TWEAK") {
      if (!currentDraft) {
        await sendTelegramText(env, "No active draft found to patch. Send a topic first.");
        return;
      }
      await sendTelegramText(env, `Applying 2-second patch (${direct.patch_scenes ? `scene ${direct.patch_scenes}` : direct.patch_range})...`);
      const editPrompt = `Apply ONLY this targeted tweak to the draft JSON and return the COMPLETE updated draft JSON (EXACTLY 5 scenes, keep untouched scenes verbatim):
Tweak target: ${direct.patch_scenes ? `Scene ${direct.patch_scenes}` : `Time range ${direct.patch_range}`}
Instruction: ${direct.instruction}
Current draft: ${JSON.stringify(compactDraftForRouter(currentDraft))}`;
      const editedRaw = await callGeminiJson(env, editPrompt, { mode: "fast", maxOutputTokens: 8192 });
      const updated = normalizeDraft(editedRaw, currentDraft.research_sources || [], {
        pillarId: currentDraft.pillar_id || 1,
        previousDraft: currentDraft,
        editNote: `${direct.kind} patch: ${direct.instruction}`,
        brandHandle: trimEnv(env.BRAND_HANDLE) || BRAND_HANDLE,
      });
      updated.cover_config.cover_asset_url = currentDraft.cover_config?.cover_asset_url || "";
      updated.cover_config.cover_exp = currentDraft.cover_config?.cover_exp || 0;
      await saveCurrentDraftWithUndo(env, updated, currentDraft);
      try {
        const dispatch = await triggerGithubRender(env, updated, {
          patch: true,
          patch_scenes: direct.patch_scenes || "",
          patch_range: direct.patch_range || "",
          override_theme: updated.visual_theme,
        });
        await sendTelegramText(env, `Patch render v${updated.lifecycle.version} dispatched (HTTP ${dispatch.status}) — only changed scene(s) re-render; cover & Publishing Pack stay frozen.`);
      } catch (err) {
        await sendTelegramText(env, `Draft updated to v${updated.lifecycle.version}, but patch dispatch failed: ${sanitizeError(err, 220)}`);
      }
      return;
    }

    if (direct?.type === "APPROVE_VIDEO") {
      await handleApproveVideo(env, currentDraft, origin);
      return;
    }

    // Immediate acknowledgment (<2s UX rule) before Gemini routing
    const intent = await interpretUserPrompt(env, userText, currentDraft);

    if (intent.action === "APPROVE_VIDEO") {
      if (isExplicitVideoApproval(userText)) {
        await handleApproveVideo(env, currentDraft, origin);
      } else {
        // NEVER forward Gemini's reply_summary when blocking approval — prevents fake "Triggering render..." replies!
        await sendTelegramText(
          env,
          'Nothing was sent to GitHub yet. To start rendering the current draft, reply: Generate video',
        );
      }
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

      await saveCurrentDraftWithUndo(env, updated, currentDraft);
      const pdf = buildBriefPdf(updated);
      const card = buildExecutiveCard(updated, { isUpdate: true, note: intent.reply_summary });
      await sendTelegramText(env, card);
      await sendTelegramPdf(
        env,
        pdf,
        buildDossierFilename(updated),
        `Updated Dossier v${updated.lifecycle.version}: ${updated.editorial.headline}\nReply "Generate video" when ready.`,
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

    const dispatch = await triggerGithubRender(env, currentDraft);
    await sendTelegramText(env,
      `Approved — rendering started on GitHub Actions (HTTP ${dispatch.status}).\n` +
      `Title: ${currentDraft.editorial?.headline || "Untitled"}\n` +
      `Format: 9:16 Reel (1080x1920) · v${currentDraft.lifecycle?.version || 1}\n` +
      `Voice: ${VOICE_PRESETS[currentDraft.video_config?.voice_id] || currentDraft.video_config?.voice_id}\n` +
      `Payload: ${Math.round(dispatch.payload_bytes / 1024)} KB · FLUX cover: ${currentDraft.cover_config?.cover_asset_url ? "ready" : "fallback"}\n\n` +
      "You'll receive 3 clean messages when finished: (1) 1080p MP4 Reel, (2) 9:16 Cover PNG, (3) Copy-ready Publishing Pack.");
  } catch (error) {
    logError("github render dispatch failed", error);
    const detail = sanitizeError(error, 260);
    await sendTelegramText(env,
      `GitHub render dispatch failed — NO workflow run started.\nDetail: ${detail}\nCheck your GitHub PAT (Actions/Contents RW) and render_video.yml, then reply "Generate video" again.`);
  }
}

async function interpretUserPrompt(env, userText, currentDraft) {
  const prompt = `${CREATOR_PERSONA_PROMPT}

You are the fast natural-language command router for Engine 1 (Daily 60-Second 9:16 Reels & Shorts).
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
- CRITICAL: NEVER say "Triggering video render", "Rendering started", or claim a video was dispatched/rendered in reply_summary — the Worker sends its own verified status only after GitHub returns HTTP 204.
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
  const perfSummary = summarizePerfLog(await loadPerfLog(env));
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
        language: job.language || DEFAULT_LANGUAGE,
        is_scheduled: Boolean(job.is_scheduled),
        perf_hint: job.is_scheduled && perfSummary?.hint ? perfSummary.hint : "",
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

function normalizeExcerptText(text) {
  return String(text || "")
    .replace(/\u00a0/g, " ")
    .replace(/(\d\s?(?:GW|MW|TW|TWh|GWh|MWh|kW|cr|bn|tn|%|Rs))([A-Z][a-z])/g, "$1 $2")
    .replace(/([a-z])([A-Z][a-z]{2,})/g, "$1 $2")
    .replace(/(\d)([A-Z][a-z]{2,})/g, "$1 $2")
    .replace(/\s+/g, " ")
    .trim();
}

function classifyRecencyMode(job, pillar) {
  const creationMode = String(job?.creation_mode || "topic").toLowerCase();
  const text = `${job?.topic || ""} ${job?.user_instructions || ""}`.toLowerCase();
  const deepSignals = /\b(deep\s+research|foundational|seminal|study|studies|white\s*paper|paper|report|history|historical|essay|mental\s+model|cognitive\s+bias|psychology|framework|long[- ]?term|first\s+principles|book|classic)\b/.test(text);
  const curYear = String(new Date().getUTCFullYear());
  const newsSignals = new RegExp(`\\b(today|yesterday|this\\s+week|breaking|latest|just\\s+announced|current\\s+event|news|update|this\\s+month|recent|${curYear}|now|announcement|earnings|budget|policy\\s+just|surge|crisis)\\b`).test(text);
  const weekSignal = /\b(today|yesterday|this\s+week|past\s+week|last\s+7\s+days|breaking)\b/.test(text);

  if (creationMode === "pillar" && Number(pillar?.id) === 3 && !newsSignals) {
    return { mode: "deep_research", tavily_topic: "general", time_range: null, filter_by_published_date: false, label: "Recency mode: Deep Research — foundational dates allowed" };
  }
  if (deepSignals && !weekSignal) {
    return { mode: "deep_research", tavily_topic: "general", time_range: null, filter_by_published_date: false, label: "Recency mode: Deep Research — foundational dates allowed" };
  }
  if (newsSignals || (creationMode === "pillar" && [1, 2].includes(Number(pillar?.id)))) {
    const tr = weekSignal ? "week" : "month";
    return { mode: "news", tavily_topic: "news", time_range: tr, filter_by_published_date: true, label: `Recency mode: News (fresh dated reporting · ${tr})` };
  }
  return { mode: "deep_research", tavily_topic: "general", time_range: null, filter_by_published_date: false, label: "Recency mode: Deep Research — foundational dates allowed" };
}

const MONTH_SHORT_JS = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const MONTH_MAP_JS = { jan: 1, january: 1, feb: 2, february: 2, mar: 3, march: 3, apr: 4, april: 4, may: 5, jun: 6, june: 6, jul: 7, july: 7, aug: 8, august: 8, sep: 9, sept: 9, september: 9, oct: 10, october: 10, nov: 11, november: 11, dec: 12, december: 12 };

function extractCleanDateFromText(raw) {
  const s = String(raw || "").trim();
  const maxYear = maxValidPubYear();
  if (!s || /^(date not provided|date unverified|user provided|video transcript|recent|none|null|na|n\/a)$/i.test(s)) return null;
  let m = s.match(/\b(19\d{2}|20\d{2})[-/_.](\d{1,2})[-/_.](\d{1,2})\b/);
  if (m && +m[1] >= 1990 && +m[1] <= maxYear && +m[2] >= 1 && +m[2] <= 12 && +m[3] >= 1 && +m[3] <= 31) {
    return `${+m[3]} ${MONTH_SHORT_JS[+m[2]]} ${m[1]}`;
  }
  m = s.match(/\b(\d{1,2})[- /\s]+(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)[- /\s,]+(19\d{2}|20\d{2})\b/i);
  if (m && +m[3] >= 1990 && +m[3] <= maxYear) {
    return `${+m[1]} ${MONTH_SHORT_JS[MONTH_MAP_JS[m[2].toLowerCase()]]} ${m[3]}`;
  }
  m = s.match(/\b(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)[- /\s,]+(19\d{2}|20\d{2})\b/i);
  if (m && +m[2] >= 1990 && +m[2] <= maxYear) {
    return `${MONTH_SHORT_JS[MONTH_MAP_JS[m[1].toLowerCase()]]} ${m[2]}`;
  }
  m = s.match(/(?:^|[^\d])(19\d{2}|20\d{2})[-/](0[1-9]|1[0-2])(?:[^\d]|$)/);
  if (m && +m[1] >= 1990 && +m[1] <= maxYear) {
    return `${MONTH_SHORT_JS[+m[2]]} ${m[1]}`;
  }
  m = s.match(/(?:^|[^\d])(20[0-2]\d)(0[1-9]|1[0-2])(?:[^\d]|$)/);
  if (m && +m[1] >= 1990 && +m[1] <= maxYear) {
    return `${MONTH_SHORT_JS[+m[2]]} ${m[1]}`;
  }
  return null;
}

function classifySourceKind(item, recencyMode = "deep_research") {
  const existing = String(item?.source_kind || "").toUpperCase();
  if (["NEWS", "REPORT/PDF", "VIDEO", "WEB"].includes(existing)) return existing;
  const url = String(item?.url || "");
  if (/youtube\.com|youtu\.be/i.test(url) || String(item?.source_type || "").toLowerCase() === "video") return "VIDEO";
  if (/\.pdf(?:[?#]|$)|_pdf/i.test(url)) return "REPORT/PDF";
  if (recencyMode === "news" || /\/news\/|\/daily-news\/|reuters\.com|bloomberg\.com|thehindu\.com|livemint\.com|economictimes|business-standard|ft\.com|cnbc\.com/i.test(url)) return "NEWS";
  return "WEB";
}

function normalizeSourceDate(rawDate, url, excerpt, recencyMode) {
  const fromMeta = extractCleanDateFromText(rawDate);
  if (fromMeta) return fromMeta;
  const fromUrl = extractCleanDateFromText(url);
  if (fromUrl) return fromUrl;
  const ytPub = String(excerpt || "").match(/Published:\s*([0-9]{4}-[0-9]{2}-[0-9]{2})/i);
  if (ytPub) {
    const d = extractCleanDateFromText(ytPub[1]);
    if (d) return d;
  }
  return "Date unverified";
}

async function runWorkerFallbackResearch(env, job) {
  const pillar = PILLARS[(job.pillar_id || 1) - 1] || PILLARS[0];
  const recency = classifyRecencyMode(job, pillar);
  const baseTopic = job.topic || pillar.search_seed;
  const query = job.creation_mode === "script_verbatim"
    ? `${String(job.custom_script || baseTopic).slice(0, 160)} report study data statistics`
    : `${baseTopic} primary report study data official analysis`;

  const [webSources, videoSources, history] = await Promise.all([
    searchTavily(env, query, {
      maxResults: 6,
      topic: recency.tavily_topic,
      timeRange: recency.time_range,
      filterByPublishedDate: recency.filter_by_published_date,
    }),
    searchTavily(env, `${baseTopic} site:youtube.com interview analysis`, { maxResults: 3, topic: "general" }).catch(() => []),
    loadStoryHistory(env),
  ]);
  const combined = deduplicateSources([...webSources, ...videoSources]).slice(0, 9).map((s) => ({
    ...s,
    source_kind: classifySourceKind(s, recency.mode),
    published_date: normalizeSourceDate(s.published_date, s.url, s.excerpt, recency.mode),
    date_pill: normalizeSourceDate(s.published_date, s.url, s.excerpt, recency.mode),
    excerpt: normalizeExcerptText(s.excerpt),
  }));
  if (!combined.length && job.creation_mode !== "script_verbatim") {
    throw new Error("Tavily search returned no usable sources.");
  }

  // Dedicated 2-step Gemini synthesis inside Worker fallback
  const rawDraft = await synthesizeReelDraft(env, {
    pillar,
    recency,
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
    recency_mode: recency.mode,
    recency_label: recency.label,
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
  const topic = options.topic === "news" ? "news" : "general";
  const payload = {
    api_key: apiKey,
    query: String(query || "").slice(0, 380),
    topic,
    search_depth: options.searchDepth === "basic" ? "basic" : "advanced",
    max_results: Math.min(Math.max(Number(options.maxResults) || 6, 1), 10),
    include_answer: false,
    include_raw_content: false,
  };
  if (Array.isArray(options.includeDomains) && options.includeDomains.length) {
    payload.include_domains = options.includeDomains;
  }
  if (options.timeRange && ["day", "week", "month", "year"].includes(options.timeRange)) {
    payload.time_range = options.timeRange;
  }
  if (options.filterByPublishedDate && topic === "news") {
    payload.filter_by_published_date = true;
  }
  let response = await fetch("https://api.tavily.com/search", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (response.status === 400 && payload.filter_by_published_date) {
    delete payload.filter_by_published_date;
    response = await fetch("https://api.tavily.com/search", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(payload),
    });
  }
  if (!response.ok) throw new Error(`Tavily search failed (${response.status})`);
  const data = await response.json();
  return (data.results || []).filter((item) => item?.url && item?.title).map((item, idx) => {
    const url = String(item.url).slice(0, 1500);
    const excerpt = normalizeExcerptText(String(item.content || "").slice(0, 1400));
    const kind = classifySourceKind({ url }, topic === "news" ? "news" : "deep_research");
    const pubDate = normalizeSourceDate(item.published_date, url, excerpt, topic === "news" ? "news" : "deep_research");
    return {
      source_id: String(idx + 1),
      source_type: kind === "VIDEO" ? "video" : "article",
      source_kind: kind,
      title: String(item.title).slice(0, 300),
      url,
      publisher: publisherFromUrl(url),
      published_date: pubDate,
      date_pill: pubDate,
      excerpt,
    };
  });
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
  const { pillar, recency, creation_mode, topic, user_instructions, custom_script, script_mode, sources, history } = ctx;
  const recentTitles = (history || []).slice(-10).map((h) => h.headline);
  const recencyLabel = recency?.label || "Recency mode: Deep Research — foundational dates allowed";

  // Pass 1: Evidence audit & Chain-of-Consequence blueprint
  const auditPrompt = `${CREATOR_PERSONA_PROMPT}
${VOICE_STYLE_CARD_HINT}

You are the senior investigative evidence auditor for Engine 1 v4.
Audit all sources strictly under the 50-rule editorial framework below.
RECENCY CONTEXT: ${recencyLabel} (current date: ${currentMonthYear()}). Always display true publication dates; never frame old studies as breaking news.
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

  // Pass 2: Observatory documentary script + zoomed proof cards + FLUX cover brief
  const verbatimRule = script_mode === "verbatim"
    ? `CRITICAL VERBATIM LOCK: Preserve the user's EXACT spoken words below inside video_script[].spoken_text (split neatly across 5 scenes, DO NOT rewrite or invent words!). Custom script: """${custom_script}"""`
    : (script_mode === "polish"
      ? `POLISH MODE: Keep the user's core ideas, voice, and structure while tightening phrasing to 42-50 seconds (**100-122 spoken words**) and verifying claims. Custom script: """${custom_script}"""`
      : "Write an original 42-50 second (**STRICTLY 100-122 spoken words** across EXACTLY 5 scenes) observatory documentary script.");

  const scriptPrompt = `${CREATOR_PERSONA_PROMPT}
${VOICE_STYLE_CARD_HINT}

You are an elite documentary scriptwriter & editor (calm Nitish Rajput investigative clarity + editorial restraint).
RECENCY CONTEXT: ${recencyLabel} (current date: ${currentMonthYear()}). Prefer ${new Date().getUTCFullYear() - 1}-${new Date().getUTCFullYear()} primary sources; label any 2024 landmark study as baseline.
TONE: ${pillar.tone_hint} — insightful, serious, observational, zero shouting, zero robotic AI clichés (${BANNED_CLICHES.join(", ")}).
STRUCTURE (strictly 9:16 Reel, 42-50 seconds trimmed, NEVER over 55 seconds):
- Scene 1 (0:00-0:07): Plain, sharp 3-second disruption hook (NO academic jargon like "task homogenization").
- Scene 2 (0:07-0:17): Verified proof & zoomed quote card (exact publisher + verbatim excerpt + highlight phrase).
- Scene 3 (0:17-0:28): Second-order hidden Chain-of-Consequence (node-by-node flowchart).
- Scene 4 (0:28-0:39): Real leverage + honest India SEBI/RBI parallel when citing US regulators (no stiff English-Hindi hybrids like "wage premium command").
- Scene 5 (0:39-0:47): End with a 1-word binary choice CTA (e.g., Comment mein ek word likho: 'SHEET' ya 'SIGN'!). Zero fake fear-bait ("salary zero", fake jail claims).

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
    // Schema allows only `prompt` (1..2048 chars) and `steps` (<=8); do NOT send `seed` (causes error 5006).
    const aiResp = await env.AI.run(FLUX_MODEL, {
      prompt: cleanPrompt.slice(0, 2000),
      steps: 4,
    });
    const b64 = aiResp?.image;
    if (!b64) return null;

    const binaryStr = atob(b64);
    const bytes = new Uint8Array(binaryStr.length);
    for (let i = 0; i < binaryStr.length; i += 1) bytes[i] = binaryStr.charCodeAt(i);

    await env.VIDEO_DRAFTS.put(`cover:${newsId}`, bytes, { expirationTtl: COVER_TTL_SECONDS });
    const exp = Math.floor(Date.now() / 1000) + COVER_TTL_SECONDS;
    const sig = await deriveSecret(internalSecret(env), `video-engine:cover:${newsId}:${exp}`);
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
    recencyMode: payload.recency_mode || payload.draft?.recency_mode || "deep_research",
    recencyLabel: payload.recency_label || payload.draft?.recency_label || "",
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

  // P1-13: Deterministic duplicate warning against recent story history (>0.55 Jaccard or canonical URL)
  const history = await loadStoryHistory(env);
  const dup = computeDuplicateOverlap(
    draft.editorial?.headline || "",
    draft.event?.entities || [],
    sources.map((s) => s?.url || ""),
    history,
  );
  if (dup.is_duplicate_risk) {
    draft.verification.limitations_and_uncertainty = [
      ...(draft.verification.limitations_and_uncertainty || []),
      `Duplicate warning (sim=${dup.max_similarity}): overlaps with '${dup.matched_headline}'`,
    ].slice(0, 20);
  }

  if (payload.book_master_map && payload.book_id && env.VIDEO_DRAFTS) {
    await env.VIDEO_DRAFTS.put(`book_master_map:${payload.book_id}`, JSON.stringify(payload.book_master_map));
    draft.book_master_map = payload.book_master_map;
  }

  const prevRaw = await env.VIDEO_DRAFTS.get("current_draft");
  const prevObj = prevRaw ? (() => { try { return JSON.parse(prevRaw); } catch { return null; } })() : null;
  await saveCurrentDraftWithUndo(env, draft, prevObj);
  await appendStoryHistory(env, draft);

  // Send Executive Scannable Card + styled A4 PDF (and optional FLUX raw preview caption hint)
  const card = buildExecutiveCard(draft, { isUpdate: false });
  const pdf = buildBriefPdf(draft);
  await sendTelegramText(env, card);
  await sendTelegramPdf(
    env,
    pdf,
    buildDossierFilename(draft),
    `Research Dossier PDF · ${draft.content_kind === "book_chapter" ? "Book Studio" : PILLARS[pillarId - 1].short_name} · ${draft.editorial.headline}\n` +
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

function normalizeVoiceId(value, language = DEFAULT_LANGUAGE) {
  const raw = String(value || "").trim();
  if (VOICE_PRESETS[raw]) return raw;
  const lower = raw.toLowerCase();
  if (lower.includes("madhur") || lower.includes("hinglish") || lower.includes("hindi")) return "hi-IN-MadhurNeural";
  if (lower.includes("prabhat") || lower.includes("indian")) return "en-IN-PrabhatNeural";
  if (lower.includes("christopher") || lower.includes("deep")) return "en-US-ChristopherNeural";
  if (lower.includes("andrew")) return "en-US-AndrewMultilingualNeural";
  return language === "hinglish" ? "hi-IN-MadhurNeural" : "en-IN-PrabhatNeural";
}

function normalizeDraft(input, sources, options = {}) {
  if (!input || typeof input !== "object") throw new Error("Draft is not an object");
  const {
    pillarId = 1,
    newsId = null,
    previousDraft = null,
    editNote = "",
    creationMode = "topic",
    recencyMode = null,
    recencyLabel = "",
    runner = "github_deep_research",
    brandHandle = "",
  } = options;

  const resolvedRecencyMode = recencyMode || input.recency_mode || previousDraft?.recency_mode || "deep_research";
  const resolvedRecencyLabel = recencyLabel || input.recency_label || previousDraft?.recency_label || (
    resolvedRecencyMode === "news"
      ? "Recency mode: News"
      : "Recency mode: Deep Research — foundational dates allowed"
  );

  const resolvedPillarId = [1, 2, 3].includes(Number(input.pillar_id || previousDraft?.pillar_id || pillarId))
    ? Number(input.pillar_id || previousDraft?.pillar_id || pillarId)
    : 1;
  const pillar = PILLARS[resolvedPillarId - 1];
  const nowIso = new Date().toISOString();

  const isBook = String(input.content_kind || previousDraft?.content_kind || "").toLowerCase() === "book_chapter"
    || (Array.isArray(input.video_script) && input.video_script.length === 6);
  const expectedScenes = isBook ? 6 : 5;
  const incomingScenes = Array.isArray(input.video_script) ? input.video_script.slice(0, expectedScenes) : [];
  if (incomingScenes.length !== expectedScenes) throw new Error(`${isBook ? "Book chapter" : "Reel"} draft must contain exactly ${expectedScenes} scenes`);

  const sourceList = Array.isArray(sources) ? sources : [];
  const sourceById = new Map(sourceList.map((s) => [String(s.source_id), s]));

  const normalizedScenes = incomingScenes.map((scene, index) => {
    const cutout = scene?.article_cutout || {};
    const reqId = String(cutout.source_id || "").trim();
    const src = reqId ? sourceById.get(reqId) : null;
    const showCutout = Boolean(src && cutout.show !== false);
    const quote = normalizeExcerptText(String(cutout.highlight_quote || src?.excerpt || "")).slice(0, 280);
    const phrase = normalizeExcerptText(String(cutout.highlight_phrase || "")).slice(0, 100);
    const srcKind = src ? classifySourceKind(src, resolvedRecencyMode) : "WEB";
    const pubDate = src ? (
      src.published_date && !/^date not provided$/i.test(String(src.published_date))
        ? String(src.published_date)
        : normalizeSourceDate(src.published_date, src.url, src.excerpt, resolvedRecencyMode)
    ) : "Date unverified";
    const dateUpdated = String(src?.date_updated || cutout.date_updated || "").slice(0, 40);
    const datePill = String(src?.date_pill || cutout.date_pill || pubDate).slice(0, 40);
    const spokenDisplay = String(scene?.spoken_display || scene?.spoken_text || "").slice(0, 900);
    const ttsScript = String(scene?.tts_script || spokenDisplay).slice(0, 1200);
    return {
      scene: index + 1,
      time_range: String(scene?.time_range || DEFAULT_TIME_RANGES[index]).slice(0, 24),
      spoken_text: String(scene?.spoken_text || spokenDisplay).slice(0, 900),
      spoken_display: spokenDisplay,
      tts_script: ttsScript,
      on_screen_text: String(scene?.on_screen_text || "").slice(0, 90),
      accent_word: String(scene?.accent_word || "").slice(0, 40),
      visual_query: String(scene?.visual_query || "editorial documentary architecture").slice(0, 200),
      tone_accent: scene?.tone_accent === "crimson" ? "crimson" : "gold",
      metric_badge: String(scene?.metric_badge || "").slice(0, 32),
      explainer: scene?.explainer && typeof scene.explainer === "object" ? scene.explainer : null,
      article_cutout: showCutout ? {
        show: true,
        source_id: src.source_id,
        source_type: srcKind === "VIDEO" ? "video" : "article",
        source_kind: srcKind,
        cutout_type: cutout.cutout_type === "masthead" ? "masthead" : "proof_crop",
        publisher: src.publisher,
        headline: src.title,
        date: pubDate,
        published_date: pubDate,
        date_updated: dateUpdated,
        date_pill: datePill,
        date_layer: String(src?.date_layer || cutout.date_layer || "").slice(0, 40),
        url: src.url,
        highlight_quote: quote,
        highlight_phrase: phrase,
        callout_value: String(cutout.callout_value || "").slice(0, 32),
        callout_label: String(cutout.callout_label || "").slice(0, 40),
      } : { show: false },
    };
  });

  if (sourceList.length && !normalizedScenes.some((s) => s.article_cutout.show)) {
    const src = sourceList[0];
    const srcKind = classifySourceKind(src, resolvedRecencyMode);
    const pubDate = src.published_date && !/^date not provided$/i.test(String(src.published_date))
      ? String(src.published_date)
      : normalizeSourceDate(src.published_date, src.url, src.excerpt, resolvedRecencyMode);
    normalizedScenes[1].article_cutout = {
      show: true,
      source_id: src.source_id,
      source_type: srcKind === "VIDEO" ? "video" : "article",
      source_kind: srcKind,
      cutout_type: "proof_crop",
      publisher: src.publisher,
      headline: src.title,
      date: pubDate,
      published_date: pubDate,
      date_updated: String(src.date_updated || ""),
      date_pill: String(src.date_pill || pubDate),
      date_layer: String(src.date_layer || ""),
      url: src.url,
      highlight_quote: normalizeExcerptText(String(src.excerpt || "")).slice(0, 260),
      highlight_phrase: "",
      callout_value: "",
      callout_label: "",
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
  if (wordCount > 128) {
    limitations.push(`Pacing note: ${wordCount} spoken words may run over 52s (target 100-122 words).`);
  }

  const rawVoiceCfg = input.video_config && typeof input.video_config === "object" ? input.video_config : {};
  const language = String(rawVoiceCfg.language || input.language || previousDraft?.video_config?.language || DEFAULT_LANGUAGE).toLowerCase() === "english" ? "english" : "hinglish";
  const visualTheme = resolveVisualTheme(input.visual_theme || rawVoiceCfg.visual_theme || previousDraft?.visual_theme, resolvedPillarId);
  const voiceId = normalizeVoiceId(rawVoiceCfg.voice_id || previousDraft?.video_config?.voice_id, language);
  const rawCover = input.cover_config && typeof input.cover_config === "object" ? input.cover_config : {};
  const prevCover = previousDraft?.cover_config || {};

  const prevLifecycle = previousDraft?.lifecycle || {};
  const prevVersion = Number.isInteger(prevLifecycle.version) ? prevLifecycle.version : 1;
  const nextVersion = previousDraft ? prevVersion + 1 : 1;
  const prevHist = Array.isArray(prevLifecycle.correction_history) ? prevLifecycle.correction_history : [];

  return {
    news_id: String(previousDraft?.news_id || newsId || `${nowIso.slice(0, 10)}_${crypto.randomUUID().slice(0, 8)}`).slice(0, 80),
    content_kind: isBook ? "book_chapter" : "reel",
    pillar_id: resolvedPillarId,
    slot_ist: isBook ? "9:00 PM IST (Book Studio)" : pillar.slot_ist,
    narrative_trap: String(input.narrative_trap || previousDraft?.narrative_trap || "").slice(0, 260),
    signal: String(input.signal || previousDraft?.signal || "").slice(0, 320),
    untangled_reality: String(input.untangled_reality || previousDraft?.untangled_reality || "").slice(0, 360),
    tactical_teaching: input.tactical_teaching && typeof input.tactical_teaching === "object"
      ? { name: String(input.tactical_teaching.name || "").slice(0, 80), rule: String(input.tactical_teaching.rule || "").slice(0, 220) }
      : (previousDraft?.tactical_teaching || null),
    execution_move_24h: String(input.execution_move_24h || previousDraft?.execution_move_24h || "").slice(0, 220),
    self_assessment_cta: String(input.self_assessment_cta || previousDraft?.self_assessment_cta || "").slice(0, 120),
    book_id: String(input.book_id || previousDraft?.book_id || "").slice(0, 80),
    chapter_number: Number(input.chapter_number || previousDraft?.chapter_number || 0) || undefined,
    domain: pillar.name,
    subdomain: String(input.subdomain || previousDraft?.subdomain || pillar.short_name).slice(0, 100),
    category: `pillar_${resolvedPillarId}`,
    mode: String(input.mode || previousDraft?.mode || "Analysis").slice(0, 60),
    visual_theme: visualTheme,
    creation_mode: String(previousDraft?.creation_mode || creationMode).slice(0, 40),
    recency_mode: resolvedRecencyMode,
    recency_label: resolvedRecencyLabel,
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
      sources: sourceList.map((s) => {
        const kind = classifySourceKind(s, resolvedRecencyMode);
        const pub = s.published_date && !/^date not provided$/i.test(String(s.published_date))
          ? String(s.published_date)
          : normalizeSourceDate(s.published_date, s.url, s.excerpt, resolvedRecencyMode);
        return {
          source_id: s.source_id,
          source_type: kind === "VIDEO" ? "video" : "article",
          source_kind: kind,
          title: s.title,
          url: s.url,
          publisher: s.publisher,
          date: pub,
          published_date: pub,
          date_updated: String(s.date_updated || ""),
          date_pill: String(s.date_pill || pub),
        };
      }),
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
      language,
      visual_theme: visualTheme,
      voice_id: voiceId,
      voice_style: VOICE_PRESETS[voiceId] || "Hinglish Strategist",
      voice_rate: /^[+-]?\d{1,2}%$/.test(String(rawVoiceCfg.voice_rate || "")) ? String(rawVoiceCfg.voice_rate) : (previousDraft?.video_config?.voice_rate || "+2%"),
      voice_pitch: /^[+-]?\d{1,2}Hz$/i.test(String(rawVoiceCfg.voice_pitch || "")) ? String(rawVoiceCfg.voice_pitch) : (previousDraft?.video_config?.voice_pitch || "-2Hz"),
      ambient_audio: typeof rawVoiceCfg.ambient_audio === "boolean" ? rawVoiceCfg.ambient_audio : (previousDraft?.video_config?.ambient_audio ?? true),
      brand_handle: String(rawVoiceCfg.brand_handle || previousDraft?.video_config?.brand_handle || brandHandle || BRAND_HANDLE).slice(0, 40),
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
      language,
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
  delete copy.book_master_map;
  const encLen = (o) => new TextEncoder().encode(JSON.stringify({ event_type: "render_video", client_payload: { draft: o } })).length;
  // Stage 1: as-is without research_sources
  if (encLen(copy) <= GITHUB_DISPATCH_MAX_BYTES) return copy;

  // Stage 2: compact verification.sources
  if (copy.verification?.sources) {
    copy.verification.sources = copy.verification.sources.map((s) => ({
      source_id: s.source_id,
      source_type: s.source_type,
      publisher: String(s.publisher || "").slice(0, 60),
      date: String(s.date || "").slice(0, 32),
      title: String(s.title || "").slice(0, 100),
      url: String(s.url || "").slice(0, 240),
    }));
  }
  if (encLen(copy) <= GITHUB_DISPATCH_MAX_BYTES) return copy;

  // Stage 3: trim long editorial/verification arrays & cutout quotes
  if (copy.editorial) {
    copy.editorial.summary = String(copy.editorial.summary || "").slice(0, 420);
    copy.editorial.why_it_matters = String(copy.editorial.why_it_matters || "").slice(0, 240);
    copy.editorial.future_outlook = String(copy.editorial.future_outlook || "").slice(0, 220);
    copy.editorial.implications = (copy.editorial.implications || []).slice(0, 3).map((x) => String(x).slice(0, 120));
    copy.editorial.limitations = (copy.editorial.limitations || []).slice(0, 3).map((x) => String(x).slice(0, 120));
  }
  if (copy.verification) {
    copy.verification.verified_claims = (copy.verification.verified_claims || []).slice(0, 6).map((x) => String(x).slice(0, 140));
    copy.verification.unverified_claims = [];
    copy.verification.contradictions = (copy.verification.contradictions || []).slice(0, 2).map((x) => String(x).slice(0, 120));
    copy.verification.limitations_and_uncertainty = (copy.verification.limitations_and_uncertainty || []).slice(0, 4).map((x) => String(x).slice(0, 120));
    copy.verification.sources = (copy.verification.sources || []).slice(0, 6).map((s) => ({
      source_id: s.source_id,
      publisher: String(s.publisher || "").slice(0, 40),
      date: String(s.date || "").slice(0, 24),
      url: String(s.url || "").slice(0, 160),
    }));
  }
  if (Array.isArray(copy.video_script)) {
    copy.video_script = copy.video_script.map((sc) => ({
      ...sc,
      article_cutout: sc.article_cutout?.show
        ? { ...sc.article_cutout, highlight_quote: String(sc.article_cutout.highlight_quote || "").slice(0, 220), headline: String(sc.article_cutout.headline || "").slice(0, 120) }
        : { show: false },
    }));
  }
  if (encLen(copy) <= GITHUB_DISPATCH_MAX_BYTES) return copy;

  // Stage 4: drop non-render editorial fields (sources stay in KV & PDF!)
  if (copy.verification) {
    copy.verification.sources = (copy.verification.sources || []).slice(0, 3).map((s) => ({
      source_id: s.source_id, publisher: String(s.publisher || "").slice(0, 32), date: String(s.date || "").slice(0, 20),
    }));
    copy.verification.verified_claims = [];
    copy.verification.limitations_and_uncertainty = [];
  }
  if (copy.event) copy.event.description = "";
  if (copy.editorial) {
    copy.editorial.implications = [];
    copy.editorial.limitations = [];
    copy.editorial.future_outlook = "";
    copy.editorial.why_it_matters = "";
  }
  if (copy.lifecycle) copy.lifecycle.correction_history = [];
  if (copy.social_metadata?.caption) copy.social_metadata.caption = String(copy.social_metadata.caption).slice(0, 600);
  if (encLen(copy) <= GITHUB_DISPATCH_MAX_BYTES) return copy;

  throw new Error(`Unable to compact draft below ${GITHUB_DISPATCH_MAX_BYTES} bytes (got ${encLen(copy)} bytes).`);
}

async function triggerGithubRender(env, draft, patchOptions = {}) {
  requireBindings(env, ["GITHUB_PAT", "GITHUB_OWNER", "GITHUB_REPO"]);
  const pat = trimEnv(env.GITHUB_PAT);
  const owner = encodeURIComponent(trimEnv(env.GITHUB_OWNER));
  const repo = encodeURIComponent(trimEnv(env.GITHUB_REPO));
  const compact = compactDraftForGithubRender(draft);
  const validLen = compact?.content_kind === "book_chapter" ? 6 : 5;
  if (!Array.isArray(compact?.video_script) || compact.video_script.length !== validLen) {
    throw new Error(`Current draft does not have ${validLen} valid video scenes.`);
  }
  const clientPayload = { draft: compact };
  if (patchOptions?.patch) {
    clientPayload.patch = true;
    if (patchOptions.patch_scenes) clientPayload.patch_scenes = String(patchOptions.patch_scenes);
    if (patchOptions.patch_range) clientPayload.patch_range = String(patchOptions.patch_range);
    if (patchOptions.override_theme) clientPayload.override_theme = String(patchOptions.override_theme);
    if (patchOptions.override_lang) clientPayload.override_lang = String(patchOptions.override_lang);
  }
  const requestBody = JSON.stringify({ event_type: "render_video", client_payload: clientPayload });
  const payloadBytes = new TextEncoder().encode(requestBody).length;
  if (payloadBytes > 64000) {
    throw new Error(`Render payload too large (${payloadBytes} bytes; GitHub limit ~65 KB).`);
  }

  const endpoint = `https://api.github.com/repos/${owner}/${repo}/dispatches`;
  const response = await fetch(endpoint, {
    method: "POST",
    headers: {
      authorization: `Bearer ${pat}`,
      accept: "application/vnd.github+json",
      "content-type": "application/json",
      "user-agent": "ai-video-engine1-worker",
      "x-github-api-version": "2022-11-28",
    },
    body: requestBody,
  });

  if (response.status !== 204) {
    let bodyText = "";
    try { bodyText = (await response.text()).slice(0, 300); } catch { /* ignore */ }
    logError("github dispatch non-204", new Error(`status=${response.status} bytes=${payloadBytes} body=${bodyText}`));
    throw new Error(`GitHub HTTP ${response.status}: ${bodyText || "dispatch rejected"}`);
  }
  return { status: response.status, payload_bytes: payloadBytes };
}

function buildGeminiCandidateModels(env, mode = "deep", discovered = []) {
  const pinned = trimEnv(env.GEMINI_MODEL);
  const chain = mode === "fast" ? GEMINI_FAST_CHAIN : GEMINI_DEEP_CHAIN;
  const candidates = mode === "fast"
    ? [...chain, ...(pinned ? [pinned] : []), ...discovered]
    : [...(pinned && !BANNED_GEMINI_PATTERN.test(pinned) ? [pinned] : []), ...chain, ...discovered];
  return [...new Set(candidates)].filter((m) => m && !BANNED_GEMINI_PATTERN.test(m));
}

async function discoverGeminiModels(apiKey, env = null) {
  const cacheKey = "gemini:discovered_models";
  if (env?.VIDEO_DRAFTS) {
    try {
      const cached = await env.VIDEO_DRAFTS.get(cacheKey);
      if (cached) {
        const parsed = JSON.parse(cached);
        if (Array.isArray(parsed) && parsed.length) return parsed;
      }
    } catch { /* ignore */ }
  }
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
    const out = names.slice(0, 10);
    if (env?.VIDEO_DRAFTS && out.length) {
      await env.VIDEO_DRAFTS.put(cacheKey, JSON.stringify(out), { expirationTtl: 21600 }).catch(() => {});
    }
    return out;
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

function extractOutermostJsonSlice(text) {
  const objStart = text.indexOf("{");
  const arrStart = text.indexOf("[");
  let start = -1;
  let openCh = "";
  let closeCh = "";
  if (objStart !== -1 && (arrStart === -1 || objStart < arrStart)) {
    start = objStart;
    openCh = "{";
    closeCh = "}";
  } else if (arrStart !== -1) {
    start = arrStart;
    openCh = "[";
    closeCh = "]";
  }
  if (start === -1) return null;

  // Walk with string awareness to find the matching closing brace/bracket
  let depth = 0;
  let inString = false;
  let escaped = false;
  for (let i = start; i < text.length; i += 1) {
    const ch = text[i];
    if (inString) {
      if (escaped) {
        escaped = false;
      } else if (ch === "\\") {
        escaped = true;
      } else if (ch === '"') {
        inString = false;
      }
      continue;
    }
    if (ch === '"') {
      inString = true;
    } else if (ch === openCh) {
      depth += 1;
    } else if (ch === closeCh) {
      depth -= 1;
      if (depth === 0) return text.slice(start, i + 1);
    }
  }
  const fallbackEnd = text.lastIndexOf(closeCh);
  return fallbackEnd > start ? text.slice(start, fallbackEnd + 1) : text.slice(start);
}

function sanitizeJsonText(input) {
  // Remove BOM and normalize stray zero-width characters
  let s = String(input || "").replace(/^\uFEFF/, "").replace(/[\u200B-\u200D]/g, "");

  // State-machine pass: escape raw control chars & fix likely unescaped interior quotes inside strings
  let out = "";
  let inString = false;
  let escaped = false;
  for (let i = 0; i < s.length; i += 1) {
    const ch = s[i];
    if (inString) {
      if (escaped) {
        out += ch;
        escaped = false;
        continue;
      }
      if (ch === "\\") {
        out += ch;
        escaped = true;
        continue;
      }
      if (ch === "\n") { out += "\\n"; continue; }
      if (ch === "\r") { out += "\\r"; continue; }
      if (ch === "\t") { out += "\\t"; continue; }
      if (ch.charCodeAt(0) < 0x20) { out += " "; continue; }
      if (ch === '"') {
        // Look ahead past whitespace: valid closing quote precedes :, ,, }, ], or end-of-text
        let j = i + 1;
        while (j < s.length && (s[j] === " " || s[j] === "\t" || s[j] === "\n" || s[j] === "\r")) j += 1;
        const next = j < s.length ? s[j] : "";
        if (next === ":" || next === "," || next === "}" || next === "]" || next === "" || next === '"') {
          out += '"';
          inString = false;
        } else {
          out += '\\"';
        }
        continue;
      }
      out += ch;
    } else {
      if (ch === '"') {
        inString = true;
        out += ch;
      } else if (ch === "/" && s[i + 1] === "/") {
        while (i < s.length && s[i] !== "\n") i += 1;
      } else if (ch === "/" && s[i + 1] === "*") {
        i += 2;
        while (i < s.length && !(s[i] === "*" && s[i + 1] === "/")) i += 1;
        i += 1;
      } else if (ch === "\u201c" || ch === "\u201d") {
        out += '"';
      } else {
        out += ch;
      }
    }
  }

  // Strip trailing commas before } or ] (repeated in case of nested trailing commas)
  let cleaned = out;
  for (let pass = 0; pass < 3; pass += 1) {
    const next = cleaned.replace(/,(\s*[}\]])/g, "$1");
    if (next === cleaned) break;
    cleaned = next;
  }
  return cleaned;
}

function parseJsonSafe(rawText) {
  const trimmed = String(rawText || "").trim();
  if (!trimmed) throw new Error("Gemini returned an empty response");

  const candidates = [];
  candidates.push(trimmed);

  const fenced = trimmed.match(/```(?:json)?\s*([\s\S]*?)```/i);
  if (fenced) candidates.push(fenced[1].trim());

  const strippedFences = trimmed.replace(/^```(?:json)?\s*/i, "").replace(/\s*```$/i, "").trim();
  if (strippedFences !== trimmed) candidates.push(strippedFences);

  for (const base of [...candidates]) {
    const slice = extractOutermostJsonSlice(base);
    if (slice && !candidates.includes(slice)) candidates.push(slice);
  }

  let lastErr = null;
  for (const candidate of candidates) {
    try {
      return JSON.parse(candidate);
    } catch (err) {
      lastErr = err;
    }
    try {
      return JSON.parse(sanitizeJsonText(candidate));
    } catch (err) {
      lastErr = err;
    }
  }
  throw lastErr || new Error("Gemini returned invalid JSON");
}

function delayMs(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function callGeminiWithFallback(env, prompt, options = {}) {
  requireBindings(env, ["GEMINI_API_KEY"]);
  const apiKey = trimEnv(env.GEMINI_API_KEY);
  const { mode = "deep", responseJson = true, maxOutputTokens = 8192 } = options;
  const effectiveMaxTokens = responseJson ? Math.max(8192, maxOutputTokens) : maxOutputTokens;
  const attempts = [];
  let discoveredModels = [];

  const tryModel = async (model) => {
    // P2-11: Skip models in 5-min 429/404 cooldown
    if (env?.VIDEO_DRAFTS) {
      try {
        if (await env.VIDEO_DRAFTS.get(`gemini:cooldown:${model}`)) {
          attempts.push({ model, status: "COOLDOWN", retry: 0, error: "5m cooldown active" });
          return null;
        }
      } catch { /* ignore */ }
    }
    const endpoint = `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(model)}:generateContent`;
    const isSlowPrimary = /hydrogen/i.test(model);
    const maxRetries = isSlowPrimary ? 1 : 2;
    for (let retry = 0; retry < maxRetries; retry += 1) {
      let response;
      try {
        response = await fetch(endpoint, {
          method: "POST",
          headers: { "content-type": "application/json", "x-goog-api-key": apiKey },
          signal: AbortSignal.timeout(15000),
          body: JSON.stringify({
            contents: [{ role: "user", parts: [{ text: prompt }] }],
            generationConfig: {
              temperature: mode === "fast" ? 0.2 : 0.35,
              maxOutputTokens: effectiveMaxTokens,
              ...(responseJson ? { responseMimeType: "application/json" } : {}),
            },
          }),
        });
      } catch (fetchErr) {
        const msg = fetchErr?.name === "TimeoutError" || fetchErr?.name === "AbortError"
          ? "Timeout after 15s"
          : String(fetchErr?.message || fetchErr).slice(0, 120);
        attempts.push({ model, status: "TIMEOUT", retry, error: msg });
        return null;
      }
      if (!response.ok) {
        let detail = "";
        try {
          const errData = await response.json();
          detail = String(errData?.error?.message || "").slice(0, 160);
        } catch { /* ignore */ }
        attempts.push({ model, status: response.status, retry, error: detail || `HTTP ${response.status}` });
        if ((response.status === 429 || response.status === 404) && env?.VIDEO_DRAFTS) {
          await env.VIDEO_DRAFTS.put(`gemini:cooldown:${model}`, "1", { expirationTtl: 300 }).catch(() => {});
        }
        if (response.status === 503 && isSlowPrimary) {
          return null;
        }
        if ((response.status === 502 || response.status === 503) && retry === 0 && !isSlowPrimary) {
          await delayMs(650);
          continue;
        }
        return null;
      }
      const data = await response.json();
      const finishReason = data?.candidates?.[0]?.finishReason || "";
      const text = extractGeminiText(data);
      if (!text) {
        attempts.push({ model, status: 200, retry, error: `Empty response (${finishReason || "no text"})` });
        return null;
      }
      if (finishReason === "MAX_TOKENS") {
        logError("gemini output truncated", new Error(`model=${model} hit MAX_TOKENS (${effectiveMaxTokens})`));
      }
      attempts.push({ model, status: 200, ok: true, finishReason });
      return { model, text, finishReason, attempts, discoveredModels };
    }
    return null;
  };

  for (const model of buildGeminiCandidateModels(env, mode)) {
    const hit = await tryModel(model);
    if (hit) return hit;
  }

  discoveredModels = await discoverGeminiModels(apiKey, env);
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

async function callGeminiJsonWithRepair(env, prompt, options = {}) {
  const maxOutputTokens = Math.max(8192, options.maxOutputTokens || 8192);
  const first = await callGeminiWithFallback(env, prompt, {
    mode: options.mode || "deep",
    responseJson: true,
    maxOutputTokens,
  });
  try {
    return { ...first, parsed: parseJsonSafe(first.text), repaired: false };
  } catch (firstErr) {
    const parseMsg = firstErr instanceof Error ? firstErr.message.slice(0, 220) : String(firstErr).slice(0, 220);
    logError("gemini JSON parse failed, running 1-shot repair", new Error(parseMsg));
    const repairPrompt = `Fix the following malformed JSON and return ONLY strictly valid JSON with the exact same keys and data preserved. Do not add commentary or markdown fences.
Parse error: ${parseMsg}
Malformed JSON:
${first.text.slice(0, 22000)}`;
    const repaired = await callGeminiWithFallback(env, repairPrompt, {
      mode: "fast",
      responseJson: true,
      maxOutputTokens: Math.max(8192, maxOutputTokens),
    });
    return { ...repaired, parsed: parseJsonSafe(repaired.text), repaired: true };
  }
}

async function callGeminiJson(env, prompt, options = {}) {
  const result = await callGeminiJsonWithRepair(env, prompt, options);
  return result.parsed;
}

function slugifyFilename(text, maxLen = 40) {
  return String(text || "dossier")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, maxLen) || "dossier";
}

function buildDossierFilename(draft) {
  const datePart = String(draft?.metadata?.created_at || new Date().toISOString()).slice(0, 10);
  if (draft?.content_kind === "book_chapter") {
    const bookSlug = slugifyFilename(draft.book_id || draft.editorial?.headline || "book", 34);
    const chNum = String(draft.chapter_number || 1).padStart(2, "0");
    return `${datePart}_${bookSlug}_ch${chNum}_dossier.pdf`;
  }
  const slug = slugifyFilename(draft?.editorial?.headline || draft?.event?.title || draft?.news_id || "topic", 38);
  return `${datePart}_${slug}_research-dossier.pdf`;
}

function authorityTierLabel(url) {
  const host = publisherFromUrl(url).toLowerCase();
  if (/(citigroup|citi|jpmorgan|rbi\.org\.in|sebi\.gov\.in|pib\.gov\.in|imf\.org|oecd\.org|worldbank\.org|sec\.gov|federalreserve|nber\.org|cea\.nic\.in|iea\.org|arxiv\.org|\.gov$|\.gov\.in$|\.nic\.in$|\.edu$)/i.test(host)) {
    return "Tier 1 Primary";
  }
  if (/(reuters|bloomberg|ft\.com|economist|livemint|business-standard|thehindu|economictimes|cnbc|apnews|wsj|bbc|mckinsey|bcg|goldmansachs|morganstanley|\.org$)/i.test(host)) {
    return "Tier 2 Institutional";
  }
  if (/(quintedge|note\.com|linkedin|medium|scribd|quora|ensureias|legacyias)/i.test(host)) {
    return "Tier 3 Demoted";
  }
  return "General Web";
}

function formatIstStamp(isoStr) {
  try {
    const d = new Date(isoStr || Date.now());
    const utc = d.toISOString().slice(0, 16).replace("T", " ") + " UTC";
    const ist = new Date(d.getTime() + 330 * 60 * 1000).toISOString().slice(0, 16).replace("T", " ") + " IST";
    return `${utc} | ${ist}`;
  } catch {
    return new Date().toISOString().slice(0, 10) + " UTC";
  }
}

// Standalone Selectable-Text A4 Research Dossier / Book Chapter PDF (ZERO video/scene clutter!)
function buildBriefPdf(draft) {
  const PAGE_W = 595;
  const PAGE_H = 842;
  const MX = 42;
  const CW = PAGE_W - MX * 2;
  const FOOTER_Y = 36;
  const isBook = draft?.content_kind === "book_chapter";
  const version = draft.lifecycle?.version || 1;
  const pillar = PILLARS[(draft.pillar_id || 1) - 1] || PILLARS[0];
  const pages = [];
  let stream = "";
  let annots = [];
  let y = PAGE_H - 40;

  const pushPage = () => {
    if (stream) pages.push({ stream, annots });
    stream = "";
    annots = [];
  };

  const newPage = (first = false) => {
    pushPage();
    if (first) {
      stream += "0.055 0.125 0.106 rg\n0 726 595 116 re f\n0.831 0.686 0.216 rg\n0 723 595 3 re f\n";
      const kicker = isBook
        ? `KNOWLEDGE DOSSIER  |  ${String(draft.domain || "BOOK STUDY").toUpperCase()}  |  CHAPTER ${draft.chapter_number || 1}`
        : `RESEARCH DOSSIER  |  ${pillar.short_name.toUpperCase()}  |  ${BRAND_NAME} | ${BRAND_HANDLE}`;
      stream += pdfText("/F2", 7.8, MX, 810, sanitizePdfText(kicker).slice(0, 96), [0.831, 0.686, 0.216]);
      const hLines = wrapText(sanitizePdfText(draft.editorial?.headline || (isBook ? "Book Chapter Dossier" : "Research Dossier")), 52).slice(0, 2);
      let hy = 782;
      for (const line of hLines) {
        stream += pdfText("/F2", 16.0, MX, hy, line, [1, 1, 1]);
        hy -= 20;
      }
      const subMeta = isBook
        ? `Doc: ${draft.news_id || "book"}  |  v${version}  |  Standalone Reference Memo (No Video Markup)`
        : `Doc: ${draft.news_id || "dossier"}  |  v${version}  |  ${BRAND_NAME} | ${BRAND_HANDLE}  |  Universal Reference Memo`;
      stream += pdfText("/F1", 7.6, MX, 736, sanitizePdfText(subMeta).slice(0, 100), [0.84, 0.88, 0.86]);
      y = 702;
    } else {
      stream += "0.055 0.125 0.106 rg\n0 812 595 30 re f\n0.831 0.686 0.216 rg\n0 810 595 2 re f\n";
      const hdr = isBook
        ? `KNOWLEDGE DOSSIER  |  CH ${draft.chapter_number || 1}  |  ${BRAND_NAME} | ${BRAND_HANDLE}`
        : `RESEARCH DOSSIER  |  v${version}  |  ${BRAND_NAME} | ${BRAND_HANDLE}`;
      stream += pdfText("/F2", 7.8, MX, 823, sanitizePdfText(hdr), [0.831, 0.686, 0.216]);
      stream += pdfText("/F1", 7.4, 415, 823, sanitizePdfText(draft.news_id || "").slice(0, 28), [0.82, 0.86, 0.84]);
      y = 786;
    }
  };

  const ensureSpace = (needed) => { if (y - needed < FOOTER_Y + 24) newPage(false); };
  const section = (title) => {
    ensureSpace(46);
    y -= 6;
    stream += `0.831 0.686 0.216 rg\n${MX} ${y - 4} 3 13 re f\n`;
    stream += pdfText("/F2", 9.8, MX + 10, y, sanitizePdfText(title), [0.06, 0.11, 0.09]);
    stream += `0.84 0.86 0.85 RG\n0.6 w\n${MX} ${y - 8} m ${PAGE_W - MX} ${y - 8} l S\n`;
    y -= 20;
  };
  const para = (text, opts = {}) => {
    const { font = "/F1", size = 8.4, leading = 11.8, maxChars = 98, color = [0.15, 0.16, 0.15], indent = 0, label = "", linkUrl = "" } = opts;
    const content = sanitizePdfText(label ? `${label}: ${text}` : text);
    if (!content.trim()) return;
    const lines = wrapText(content, Math.max(24, maxChars - Math.floor(indent / 4.8)));
    for (const line of lines) {
      ensureSpace(leading + 2);
      const xPos = MX + indent;
      stream += pdfText(font, size, xPos, y, line, color);
      if (linkUrl && /^https?:\/\//i.test(linkUrl)) {
        const wEst = Math.min(CW - indent, line.length * (size * 0.50));
        annots.push({ rect: [xPos, y - 2, xPos + wEst, y + size + 1], url: linkUrl });
      }
      y -= leading;
    }
  };

  const sources = Array.isArray(draft.verification?.sources) ? draft.verification.sources : [];
  newPage(true);

  if (isBook) {
    // 9:00 PM Book Chapter Standalone Dossier (zero scene/video tags!)
    const mm = draft.book_master_map || {};
    stream += `0.955 0.949 0.922 rg\n${MX} ${y - 42} ${CW} 48 re f\n0.831 0.686 0.216 RG\n0.7 w\n${MX} ${y - 42} ${CW} 48 re S\n`;
    stream += pdfText("/F2", 7.8, MX + 10, y - 9, sanitizePdfText(`BOOK: ${mm.title || draft.event?.title || draft.editorial?.headline || "Untitled"}  |  AUTHOR: ${mm.author || "Unverified"}  |  CH ${draft.chapter_number || 1}`).slice(0, 96), [0.08, 0.12, 0.10]);
    stream += pdfText("/F1", 7.1, MX + 10, y - 22, sanitizePdfText(`Domain: ${draft.domain || "General"}  |  ${formatIstStamp(draft.metadata?.created_at)}  |  Human Review Required`).slice(0, 122), [0.24, 0.26, 0.25]);
    stream += pdfText("/F2", 7.3, MX + 10, y - 34, sanitizePdfText(`Transformative Analysis Memo | Original commentary separated from author claims | Zero full-chapter copying`), [0.38, 0.30, 0.06]);
    y -= 60;

    section("1. WHOLE-BOOK THESIS CONTEXT & CONTINUITY");
    para(mm.core_thesis || draft.editorial?.summary || "Book thesis context pending master map synthesis.", { label: "Core Thesis" });
    para(`Previous: ${draft.chapter_number > 1 ? `Chapter ${draft.chapter_number - 1}` : "Opening chapter"} | Next: Chapter ${(draft.chapter_number || 1) + 1}`, { label: "Reading Sequence", font: "/F2", size: 8.1 });
    if (Array.isArray(mm.core_concepts) && mm.core_concepts.length) {
      para(mm.core_concepts.slice(0, 8).join(" | "), { label: "Core Concepts", size: 8.1 });
    }
    y -= 4;

    section("2. AUTHOR'S CORE ARGUMENTS (DISTILLED, NON-VERBATIM)");
    para(draft.signal || draft.editorial?.summary || "Core chapter thesis summarized strictly from verified overview sources.", { label: "Author's Argument" });
    for (const claim of draft.verification?.verified_claims || []) {
      para(`* ${claim}`, { indent: 6, size: 8.2 });
    }
    y -= 4;

    section("3. EDITORIAL COMMENTARY & CRITICAL LENS");
    para(draft.untangled_reality || draft.editorial?.why_it_matters || "Separate author thesis from real-world constraints, incentives, and empirical limits.", { label: "Editorial Analysis" });
    para(draft.narrative_trap || "Common misreading to avoid when applying this chapter.", { label: "Common Misreading", indent: 4, size: 8.1 });
    y -= 4;

    section("4. PRACTICAL APPLICATIONS & 24-HOUR EXECUTION");
    if (draft.tactical_teaching?.name || draft.tactical_teaching?.rule) {
      para(`${draft.tactical_teaching.name || "Operating Principle"} — ${draft.tactical_teaching.rule || ""}`, { label: "Named Principle", font: "/F2", size: 8.3 });
    }
    para(draft.execution_move_24h || "Apply one testable observation from this chapter within 24 hours.", { label: "24-Hour Move" });
    y -= 4;

    section("5. DISPUTED CLAIMS, UNCERTAINTY & REFERENCE URLS");
    if (mm.uncertainty_note) para(mm.uncertainty_note, { label: "Structure Caveat", color: [0.46, 0.24, 0.05] });
    for (const lim of draft.verification?.limitations_and_uncertainty || draft.editorial?.limitations || []) {
      para(`- ${lim}`, { indent: 6, size: 8.0, color: [0.42, 0.24, 0.08] });
    }
    for (const s of sources) {
      para(`[${s.source_id}] ${s.publisher || "Source"} (${s.published_date || s.date || "Date unverified"}) - ${s.title || ""}`, { font: "/F2", size: 7.7, leading: 10.6 });
      if (s.url) para(s.url, { size: 7.2, leading: 9.8, color: [0.12, 0.32, 0.62], indent: 10, linkUrl: s.url });
    }
  } else {
    // Pillar / On-Demand Standalone Research Dossier (ZERO Scene/Storyboard/Video fields!)
    stream += `0.955 0.949 0.922 rg\n${MX} ${y - 52} ${CW} 58 re f\n0.831 0.686 0.216 RG\n0.7 w\n${MX} ${y - 52} ${CW} 58 re S\n`;
    stream += pdfText("/F2", 7.8, MX + 10, y - 9, sanitizePdfText(`STATUS: HUMAN REVIEW REQUIRED  |  PILLAR: ${pillar.short_name}  |  MODE: ${draft.creation_mode || "topic"}`).slice(0, 96), [0.08, 0.12, 0.10]);
    stream += pdfText("/F1", 7.1, MX + 10, y - 21, sanitizePdfText(`Timestamp: ${formatIstStamp(draft.metadata?.created_at)}  |  Sources: ${sources.length}  |  Scope: ${draft.event?.geographic_scope || "global"}`).slice(0, 122), [0.24, 0.26, 0.25]);
    stream += pdfText("/F1", 7.4, MX + 10, y - 33, sanitizePdfText(`Recency: ${draft.recency_label || draft.recency_mode || "Deep Research"}`).slice(0, 102), [0.24, 0.26, 0.25]);
    stream += pdfText("/F2", 7.4, MX + 10, y - 45, sanitizePdfText(`Confidence: ${draft.verification?.confidence || "Medium - pending human review"}`).slice(0, 102), [0.38, 0.30, 0.06]);
    y -= 68;

    section("1. EXECUTIVE BRIEF & CORE THESIS");
    para(draft.editorial?.summary || "", { label: "Executive Summary" });
    para(draft.editorial?.why_it_matters || "", { label: "Why It Matters" });
    if (Array.isArray(draft.event?.entities) && draft.event.entities.length) {
      para(draft.event.entities.join(", "), { label: "Key Entities", size: 8.0, color: [0.28, 0.30, 0.29] });
    }
    y -= 4;

    section("2. SOVEREIGN INTELLIGENCE MATRIX");
    para(draft.narrative_trap || "Surface consensus claim questioned against primary evidence.", { label: "Narrative Trap to Ignore" });
    para(draft.signal || `${draft.event?.description || draft.editorial?.summary || ""} [${draft.event?.event_date || "Date unverified"}]`, { label: "The Signal" });
    para(draft.untangled_reality || draft.editorial?.why_it_matters || "", { label: "Untangled Reality" });
    if (Array.isArray(draft.cross_domain_chain) && draft.cross_domain_chain.length) {
      para(draft.cross_domain_chain.join(" -> "), { label: "Chain of Consequence", font: "/F2", size: 8.1 });
    }
    y -= 4;

    section("3. VERIFIED FACTS, DATA & VERBATIM EXCERPTS");
    const vClaims = draft.verification?.verified_claims || [];
    if (vClaims.length) {
      vClaims.forEach((c, i) => {
        const cite = sources[Math.min(i, Math.max(0, sources.length - 1))]?.source_id || String(i + 1);
        para(`[${cite}] ${c}`, { indent: 4, size: 8.1 });
      });
    } else {
      para("No isolated claim list supplied — review full Source Registry below.", { size: 8.0, color: [0.36, 0.36, 0.36] });
    }
    // Extract ONLY authentic verbatim evidence excerpts (NO video metadata / NO scene labels!)
    const excerptSeen = new Set();
    for (const sc of draft.video_script || []) {
      const cut = sc?.article_cutout;
      if (!cut?.show || !cut.highlight_quote) continue;
      const key = `${cut.publisher}|${String(cut.highlight_quote).slice(0, 60)}`;
      if (excerptSeen.has(key)) continue;
      excerptSeen.add(key);
      const citeId = cut.source_id || "1";
      const dLabel = cut.published_date || cut.date || "Date unverified";
      para(`"${cut.highlight_quote}" — ${cut.publisher || "Source"} (${dLabel}) [${citeId}]`, {
        indent: 8, size: 7.9, leading: 11.2, color: [0.16, 0.22, 0.19], label: "Verbatim Excerpt",
      });
    }
    y -= 4;

    section("4. COUNTER-EVIDENCE, CONTRADICTIONS & LIMITATIONS");
    const contras = draft.verification?.contradictions || [];
    const lims = [...(draft.verification?.limitations_and_uncertainty || []), ...(draft.editorial?.limitations || [])];
    if (contras.length) {
      contras.forEach((c) => para(`Contradiction: ${c}`, { indent: 4, size: 8.0, color: [0.50, 0.18, 0.14] }));
    }
    if (lims.length) {
      lims.slice(0, 10).forEach((l) => para(`Limitation / Caveat: ${l}`, { indent: 4, size: 8.0, color: [0.46, 0.26, 0.06] }));
    }
    if (!contras.length && !lims.length) {
      para("No major contradictions recorded; verify denominators, base rates, and update timestamps before citing.", { size: 8.0 });
    }
    y -= 4;

    section("5. TACTICAL TEACHING, 24H MOVE & OUTLOOK");
    if (draft.tactical_teaching?.name || draft.tactical_teaching?.rule) {
      para(`${draft.tactical_teaching.name || "Operating Law"} — ${draft.tactical_teaching.rule || ""}`, { label: "Tactical Teaching", font: "/F2", size: 8.3 });
    }
    if (draft.execution_move_24h) {
      para(draft.execution_move_24h, { label: "24-Hour Execution Move" });
    }
    if (draft.editorial?.future_outlook) {
      para(draft.editorial.future_outlook, { label: "Outlook / Falsification Signals" });
    }
    y -= 4;

    section("6. COMPLETE NUMBERED SOURCE REGISTRY");
    for (const s of sources) {
      const kind = s.source_kind || (s.source_type === "video" ? "VIDEO" : "WEB");
      const pubDate = s.published_date || s.date || "Date unverified";
      const tier = authorityTierLabel(s.url || "");
      const dateInfo = s.date_updated ? `Pub: ${pubDate} | Upd: ${s.date_updated}` : `Pub: ${pubDate}`;
      const layer = s.date_layer ? ` | Layer: ${s.date_layer}` : "";
      para(`[${s.source_id}] [${kind}] ${s.publisher || "Source"} — ${s.title || ""}`, { font: "/F2", size: 7.8, leading: 10.6 });
      para(`${tier} | ${dateInfo}${layer} | Status: ${pubDate === "Date unverified" ? "Date Unverified" : "Verified"}`, { size: 7.1, leading: 9.6, color: [0.34, 0.36, 0.35], indent: 10 });
      if (s.url) para(s.url, { size: 7.1, leading: 9.6, color: [0.12, 0.32, 0.62], indent: 10, linkUrl: s.url });
      y -= 2;
    }
  }

  pushPage();
  const total = pages.length;
  const finalPages = pages.map((pg, idx) => ({
    annots: pg.annots,
    stream:
      pg.stream +
      `0.82 0.84 0.83 RG\n0.5 w\n${MX} ${FOOTER_Y + 12} m ${PAGE_W - MX} ${FOOTER_Y + 12} l S\n` +
      pdfText("/F1", 7.2, MX, FOOTER_Y, sanitizePdfText(`${BRAND_NAME} | ${BRAND_HANDLE} — Standalone Research Dossier (Notion / Drive / NotebookLM ready)`), [0.34, 0.36, 0.35]) +
      pdfText("/F2", 7.4, PAGE_W - MX - 54, FOOTER_Y, `Page ${idx + 1} of ${total}`, [0.22, 0.24, 0.23]),
  }));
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

function encodePdf(pages, pageW = 595, pageH = 842) {
  const enc = new TextEncoder();
  const objects = [];
  const addObj = (v) => { objects.push(v); return objects.length; };
  const catalogId = addObj("");
  const pagesId = addObj("");
  const fontId = addObj("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>");
  const boldId = addObj("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>");
  const pageIds = pages.map((pg) => {
    const content = typeof pg === "string" ? pg : pg.stream;
    const annotIds = (typeof pg === "object" && Array.isArray(pg.annots) ? pg.annots : []).map((a) => {
      const [x1, y1, x2, y2] = a.rect;
      const safeUrl = escapePdf(String(a.url || "").slice(0, 400));
      return addObj(`<< /Type /Annot /Subtype /Link /Rect [${x1.toFixed(1)} ${y1.toFixed(1)} ${x2.toFixed(1)} ${y2.toFixed(1)}] /Border [0 0 0] /A << /S /URI /URI (${safeUrl}) >> >>`);
    });
    const contentId = addObj(`<< /Length ${enc.encode(content).length} >>\nstream\n${content}endstream`);
    const annotsEntry = annotIds.length ? ` /Annots [${annotIds.map((id) => `${id} 0 R`).join(" ")}]` : "";
    return addObj(`<< /Type /Page /Parent ${pagesId} 0 R /MediaBox [0 0 ${pageW} ${pageH}] /Resources << /Font << /F1 ${fontId} 0 R /F2 ${boldId} 0 R >> >>${annotsEntry} /Contents ${contentId} 0 R >>`);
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
