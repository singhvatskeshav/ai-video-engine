// AI Video Intelligence Engine — Engine 1 v7.0 (Enterprise Faceless Free-Tier Architecture)
// 3 Strictly Isolated Niche Identities loaded from config/niche_personas.json v2 (single source of truth)
// Schedule: 1 Cloudflare cron trigger `30 3,9,15 * * *` (UTC) -> 9 AM Automation Edge · 3 PM Capital Code · 9 PM Hidden Library

import NICHE_PERSONAS_CFG from "./config/niche_personas.json";

const SPEC_VERSION = "2026-12-26-engine1-v7.0.1";
const PERSONA_MEMORY_LIMIT = Number(NICHE_PERSONAS_CFG?.memory_limit || 5);
const VOICE_CUES = NICHE_PERSONAS_CFG?.voice_cues || {
  dark_hook: { pitch_delta: -0.14, pace_delta: -0.06, temperature: 0.56, loudness: 1.00 },
  tension_drop: { pitch_delta: -0.14, pace_delta: -0.06, temperature: 0.56, loudness: 1.00 },
  origin_reveal: { pitch_delta: -0.08, pace_delta: -0.02, temperature: 0.72, loudness: 1.00 },
  proof_cold: { pitch_delta: -0.02, pace_delta: 0.03, temperature: 0.48, loudness: 1.02 },
  leverage_punch: { pitch_delta: 0.06, pace_delta: 0.05, temperature: 0.65, loudness: 1.08 },
  debate_cta: { pitch_delta: 0.06, pace_delta: 0.05, temperature: 0.65, loudness: 1.08 },
};
const VALID_VOICE_CUES = new Set(Object.keys(VOICE_CUES));
const VOICE_CLAMP = NICHE_PERSONAS_CFG?.voice_clamp || {
  pitch: [-0.25, 0.15],
  pace: [0.85, 1.15],
  loudness: [0.85, 1.20],
  temperature: [0.40, 0.85],
};

function getNichePersona(nicheId) {
  const map = NICHE_PERSONAS_CFG?.niches || {};
  const key = String(nicheId || "").trim().toLowerCase();
  return map[key] || map.automation_edge;
}

const FORMAT_ARCHETYPES = ["villains_playbook", "who_paid_for_this", "then_vs_now", "what_they_say_vs_mean", "myth_flip"];
const NICHE_FORMAT_ROTATION = {
  automation_edge: [...(getNichePersona("automation_edge")?.allowed_formats || ["what_they_say_vs_mean", "villains_playbook", "then_vs_now", "who_paid_for_this", "myth_flip"])],
  capital_code: [...(getNichePersona("capital_code")?.allowed_formats || ["who_paid_for_this", "what_they_say_vs_mean", "then_vs_now", "myth_flip", "villains_playbook"])],
  hidden_library: [...(getNichePersona("hidden_library")?.allowed_formats || ["myth_flip", "then_vs_now", "villains_playbook", "who_paid_for_this", "what_they_say_vs_mean"])],
};

function selectFormatArchetype(nicheId, history = [], explicit = "") {
  const persona = getNichePersona(nicheId);
  const allowed = Array.isArray(persona?.allowed_formats) && persona.allowed_formats.length
    ? persona.allowed_formats
    : (NICHE_FORMAT_ROTATION[nicheId] || FORMAT_ARCHETYPES);
  const exp = String(explicit || "").trim().toLowerCase();
  if (allowed.includes(exp)) return exp;
  let lastFmt = "";
  const arr = Array.isArray(history) ? history : (Array.isArray(history?.recent_formats) ? history.recent_formats.map((f) => ({ format_archetype: f, niche: nicheId })) : []);
  for (let i = arr.length - 1; i >= 0; i -= 1) {
    const h = arr[i];
    const hFmt = String(typeof h === "string" ? h : (h?.format_archetype || "")).trim().toLowerCase();
    const hNiche = String(typeof h === "string" ? nicheId : (h?.niche || "")).trim().toLowerCase();
    if (allowed.includes(hFmt) && (!hNiche || hNiche === nicheId)) {
      lastFmt = hFmt;
      break;
    }
  }
  const idx = allowed.indexOf(lastFmt);
  return idx >= 0 ? allowed[(idx + 1) % allowed.length] : allowed[0];
}

const MUSIC_LIBRARY_MAP = {
  automation_edge: { clean: "tech_pulse_clean", urgent: "tech_pulse_clean", investigative: "tech_investigative", reflective: "tech_pulse_clean" },
  capital_code: { investigative: "doc_cello_tension", urgent: "doc_cello_tension", reflective: "boardroom_minimal", clean: "boardroom_minimal" },
  hidden_library: { reflective: "warm_cinema_ambient", clean: "warm_cinema_ambient", investigative: "philosophical_minimal", urgent: "philosophical_minimal" },
};

function selectMusicTrack(nicheId, textBlob = "", explicitTrack = "", memory = null) {
  const nKey = MUSIC_LIBRARY_MAP[nicheId] ? nicheId : "automation_edge";
  const persona = getNichePersona(nKey);
  const allowed = Array.isArray(persona?.allowed_music_tracks) && persona.allowed_music_tracks.length
    ? persona.allowed_music_tracks
    : Object.values(MUSIC_LIBRARY_MAP[nKey]);
  const allowedSet = new Set(allowed);
  const low = String(textBlob || "").toLowerCase();
  let mood = (nKey === "hidden_library" || nKey === "capital_code") ? "reflective" : "clean";
  if (/(crash|scam|fraud|layoff|crisis|risk|trap|shock|warning|debt|loss|ban|fine|audit|leak|tariff|rbi|sebi|power|machiavelli|kautilya|war)/.test(low)) {
    mood = "investigative";
  } else if (/(breaking|urgent|fast|deadline|replace|today|24h)/.test(low)) {
    mood = "urgent";
  }
  const exp = String(explicitTrack || "").trim().toLowerCase().replace(/\.mp3$/i, "");
  // Zero cross-bleed: never accept a track outside THIS niche's allowed_music_tracks!
  if (exp && allowedSet.has(exp)) return { music_track: exp, music_mood: mood };
  let pick = MUSIC_LIBRARY_MAP[nKey][mood];
  if (!allowedSet.has(pick)) pick = allowed[0];
  const lastTracks = Array.isArray(memory?.recent_music_tracks) ? memory.recent_music_tracks : [];
  if (lastTracks.length && lastTracks[lastTracks.length - 1] === pick && allowed.length > 1) {
    pick = allowed.find((t) => t !== pick) || pick;
  }
  return { music_track: pick, music_mood: mood };
}

function emptyPersonaMemory(nicheId) {
  return {
    niche_id: nicheId,
    recent_formats: [],
    recent_hook_styles: [],
    recent_music_tracks: [],
    updated_at: null,
  };
}

async function loadPersonaMemory(env, nicheId) {
  const nKey = ["automation_edge", "capital_code", "hidden_library"].includes(nicheId) ? nicheId : "automation_edge";
  if (!env?.VIDEO_DRAFTS) return emptyPersonaMemory(nKey);
  try {
    const raw = await env.VIDEO_DRAFTS.get(`persona_memory:${nKey}`);
    const parsed = raw ? JSON.parse(raw) : null;
    if (!parsed || typeof parsed !== "object") return emptyPersonaMemory(nKey);
    return {
      niche_id: nKey,
      recent_formats: Array.isArray(parsed.recent_formats) ? parsed.recent_formats.slice(-PERSONA_MEMORY_LIMIT) : [],
      recent_hook_styles: Array.isArray(parsed.recent_hook_styles) ? parsed.recent_hook_styles.slice(-PERSONA_MEMORY_LIMIT) : [],
      recent_music_tracks: Array.isArray(parsed.recent_music_tracks) ? parsed.recent_music_tracks.slice(-PERSONA_MEMORY_LIMIT) : [],
      updated_at: parsed.updated_at || null,
    };
  } catch {
    return emptyPersonaMemory(nKey);
  }
}

async function appendPersonaMemory(env, nicheId, { format_archetype = "", hook_style = "", music_track = "" } = {}) {
  const nKey = ["automation_edge", "capital_code", "hidden_library"].includes(nicheId) ? nicheId : "automation_edge";
  const cur = await loadPersonaMemory(env, nKey);
  const next = {
    niche_id: nKey,
    recent_formats: format_archetype
      ? [...cur.recent_formats, String(format_archetype).toLowerCase()].slice(-PERSONA_MEMORY_LIMIT)
      : cur.recent_formats,
    recent_hook_styles: hook_style
      ? [...cur.recent_hook_styles, String(hook_style).slice(0, 60)].slice(-PERSONA_MEMORY_LIMIT)
      : cur.recent_hook_styles,
    recent_music_tracks: music_track
      ? [...cur.recent_music_tracks, String(music_track).toLowerCase()].slice(-PERSONA_MEMORY_LIMIT)
      : cur.recent_music_tracks,
    updated_at: new Date().toISOString(),
  };
  if (env?.VIDEO_DRAFTS) {
    await env.VIDEO_DRAFTS.put(`persona_memory:${nKey}`, JSON.stringify(next));
  }
  return next;
}

function formatIsolatedPersonaPrompt(nicheId) {
  const p = getNichePersona(nicheId);
  if (!p) return "";
  return [
    `ACTIVE ISOLATED PERSONA: ${p.persona_name} (${p.name}) — ZERO CROSS-BLEED.`,
    `WORLDVIEW: ${p.worldview}`,
    `TONE RULES:\n- ${(p.tone_rules || []).join("\n- ")}`,
    `HINGLISH CADENCE: ${p.hinglish_cadence}`,
    `FORBIDDEN CLICHÉS (NEVER USE): ${(p.forbidden_cliches || []).join(" | ")}`,
    `ALLOWED FORMATS: ${(p.allowed_formats || []).join(", ")}`,
    `ALLOWED MUSIC POOL: ${(p.allowed_music_tracks || []).join(", ")}`,
  ].join("\n");
}

function ensureFullPinnedComment(rawPinned, ctaPair = [], { headline = "", isBook = false } = {}) {
  let cleaned = String(rawPinned || "").trim().replace(/^["']+|["']+$/g, "");
  cleaned = cleaned.replace(/\b(follow\s+me|follow\s+for\s+more|like\s+and\s+subscribe|subscribe\s+karo|like\s+karo|share\s+karo)\b/gi, "").replace(/\s{2,}/g, " ").trim();
  const words = cleaned.match(/[A-Za-z0-9']+/g) || [];
  const truncated = words.length < 6 || !cleaned.includes("?");
  if (!truncated) {
    if (ctaPair.length >= 2) {
      const [a, b] = [ctaPair[0].toUpperCase(), ctaPair[1].toUpperCase()];
      if (!cleaned.toUpperCase().includes(a) || !cleaned.toUpperCase().includes(b)) {
        return `${cleaned} Reply with 1 word: '${a}' or '${b}'?`;
      }
    }
    return cleaned.slice(0, 320);
  }
  if (ctaPair.length >= 2) {
    const [a, b] = [ctaPair[0].toUpperCase(), ctaPair[1].toUpperCase()];
    return `Honest call on ${isBook ? "this chapter" : "this shift"}: are you picking '${a}' or '${b}' — and why in 1 line?`;
  }
  const bit = String(headline || "").replace(/\s+/g, " ").trim().slice(0, 52).replace(/[.,:;!?]+$/, "");
  return bit
    ? `Where do you stand on '${bit}' — drop 1 word and your biggest reason below?`
    : "Which side of this trade-off actually holds up in real life — drop 1 word and why below?";
}

function withTimeout(promise, ms, label = "timeout") {
  let timer;
  const timeout = new Promise((_, reject) => {
    timer = setTimeout(() => reject(new Error(label)), ms);
  });
  return Promise.race([promise, timeout]).finally(() => clearTimeout(timer));
}

const NICHES = {
  automation_edge: {
    id: "automation_edge",
    key: "automation_edge",
    pillar_id: 1,
    slot_ist: "9:00 AM IST",
    utc_hour: 3,
    name: "THE AUTOMATION EDGE",
    short_name: "Niche 1 · Automation Edge",
    core_question: "How can I do more?",
    content_kind: "reel",
    format: "reel_1080p",
    aspect: "9:16",
    resolution: "1080x1920",
    min_duration_sec: 50.0,
    max_duration_sec: 148.0,
    target_duration_label: "50-142s (6-12 scenes)",
    persona_name: getNichePersona("automation_edge")?.persona_name || "Glitch Witness",
    header_tag: "SYS // CASE FILE",
    chrome_style: "terminal_cyan",
    default_theme: "infra_tech",
    default_voice_rate: getNichePersona("automation_edge")?.baseline_voice?.edge_rate || "+4%",
    default_sarvam_pace: Number(getNichePersona("automation_edge")?.baseline_voice?.pace ?? 1.04),
    focus: "AI systems & agent architectures, automation replacing obedient repetitive roles, vendor lock-in vs open-source leverage, robotics & operator blueprints.",
    search_seed: "AI agents workflow automation architecture benchmark lock-in open source primary report",
    tone_hint: "Glitch Witness — solo calm eerie contradiction followed immediately by urgent verified receipt drop.",
    structure_hint: "Beat 1 The Illusion (0-5s) -> Beat 2 Origin & Hidden Architecture -> Beat 3 Unseen Cost & Verified Counter-Reality -> Beat 4 System-Cracking Operator Blueprint + blunt 1-word debate.",
  },
  capital_code: {
    id: "capital_code",
    key: "capital_code",
    pillar_id: 2,
    slot_ist: "3:00 PM IST",
    utc_hour: 9,
    name: "THE CAPITAL CODE",
    short_name: "Niche 2 · Capital Code",
    core_question: "How does the world work?",
    content_kind: "reel",
    format: "reel_1080p",
    aspect: "9:16",
    resolution: "1080x1920",
    min_duration_sec: 50.0,
    max_duration_sec: 148.0,
    target_duration_label: "50-142s (6-12 scenes)",
    persona_name: getNichePersona("capital_code")?.persona_name || "Shadow Auditor",
    header_tag: "DOSSIER // FOLLOW THE CAPITAL",
    chrome_style: "dossier_gold",
    default_theme: "markets_capital",
    default_voice_rate: getNichePersona("capital_code")?.baseline_voice?.edge_rate || "+0%",
    default_sarvam_pace: Number(getNichePersona("capital_code")?.baseline_voice?.pace ?? 1.00),
    focus: "Indian & global capital flows, RBI/SEBI/policy control, balance sheets, debt loops, corporate architecture, incentives, margins, M&A & asymmetric insider rules.",
    search_seed: "RBI SEBI policy balance sheet corporate filings margins capital allocation primary report",
    tone_hint: "Shadow Auditor — solo dry forensic narrator auditing bills, spreads, and balance sheets with receipt-first proof.",
    structure_hint: "Beat 1 The Illusion (0-5s) -> Beat 2 Follow The Money & Balance-Sheet Mechanism -> Beat 3 Who Pays & Verified Counter-Reality -> Beat 4 Asymmetric Capital Lever + blunt 1-word debate.",
  },
  hidden_library: {
    id: "hidden_library",
    key: "hidden_library",
    pillar_id: 3,
    slot_ist: "9:00 PM IST",
    utc_hour: 15,
    name: "THE HIDDEN LIBRARY",
    short_name: "Niche 3 · Hidden Library",
    core_question: "How should I think?",
    content_kind: "book_chapter",
    format: "landscape_1080p",
    aspect: "16:9",
    resolution: "1920x1080",
    min_duration_sec: 180.0,
    max_duration_sec: 285.0,
    target_duration_label: "180-270s (3.0-4.5 min masterclass)",
    persona_name: getNichePersona("hidden_library")?.persona_name || "Midnight Archivist",
    header_tag: "ARCHIVE // CHAPTER & LAW",
    chrome_style: "archival_noir",
    default_theme: "mindset_agency",
    default_voice_rate: getNichePersona("hidden_library")?.baseline_voice?.edge_rate || "-4%",
    default_sarvam_pace: Number(getNichePersona("hidden_library")?.baseline_voice?.pace ?? 0.93),
    focus: "50-Book Candidate Syllabus, documented manuals of mind, crowd psychology, propaganda, power, strategy & modern system-cracking formulas.",
    search_seed: "classic psychology propaganda strategy power book thesis primary historical analysis",
    tone_hint: "Midnight Archivist — solo slow-burn archival storyteller opening dated manuals with one 'tum kya karte?' pause and a sealed law (zero CTAs in 16:9).",
    structure_hint: "Beat 1 Chapter Title Plate (0-6s) -> Beat 2 Core Problem -> Beat 3 Deep Mechanism & Origin -> Beat 4 Modern System Application -> Beat 5 Chapter Lock-In.",
  },
};
const NICHE_IDS = ["automation_edge", "capital_code", "hidden_library"];

function resolveNicheForUtcHour(utcHour) {
  if (utcHour === 3) return NICHES.automation_edge;
  if (utcHour === 9) return NICHES.capital_code;
  if (utcHour === 15) return NICHES.hidden_library;
  return NICHES.automation_edge;
}

function resolveNicheById(rawNiche, fallbackPillarId = 1, contentKind = "reel") {
  const low = String(rawNiche || "").trim().toLowerCase().replace(/[\s\-]+/g, "_");
  if (low && NICHES[low]) return NICHES[low];
  if (String(contentKind || "").toLowerCase() === "book_chapter" || low.includes("hidden") || low.includes("library") || low.includes("book")) {
    return NICHES.hidden_library;
  }
  if (low.includes("automation") || low.includes("edge") || Number(fallbackPillarId) === 1) return NICHES.automation_edge;
  if (low.includes("capital") || low.includes("code") || Number(fallbackPillarId) === 2) return NICHES.capital_code;
  return NICHES.hidden_library;
}

function resolveNicheFromDraft(draft) {
  if (!draft || typeof draft !== "object") return "automation_edge";
  if (String(draft.content_kind || "").toLowerCase() === "book_chapter") return "hidden_library";
  const explicit = String(draft.niche || "").trim().toLowerCase();
  if (NICHES[explicit]) return explicit;
  return Number(draft.pillar_id) === 2 ? "capital_code" : "automation_edge";
}

function formatDurationMMSS(totalSeconds) {
  const sec = Math.max(0, Math.round(Number(totalSeconds) || 0));
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  return `${m}:${String(s).padStart(2, "0")}`;
}

function normalizeTimeRangeMMSS(rangeStr) {
  const raw = String(rangeStr || "").trim();
  const m = raw.match(/^(?:(\d+):)?(\d+(?:\.\d+)?)\s*[-–—]+\s*(?:(\d+):)?(\d+(?:\.\d+)?)$/);
  if (!m) return raw;
  const sMin = Number.parseInt(m[1] || "0", 10);
  const sSec = Math.round(Number.parseFloat(m[2]));
  const eMin = Number.parseInt(m[3] || "0", 10);
  const eSec = Math.round(Number.parseFloat(m[4]));
  return `${formatDurationMMSS(sMin * 60 + sSec)}-${formatDurationMMSS(eMin * 60 + eSec)}`;
}

const PILLARS = [
  {
    id: 1,
    key: "pillar_1",
    niche: "automation_edge",
    slot_ist: "9:00 AM IST",
    utc_hour: 3,
    name: "THE AUTOMATION EDGE",
    short_name: "Niche 1 · Automation Edge",
    focus: NICHES.automation_edge.focus,
    search_seed: NICHES.automation_edge.search_seed,
    tone_hint: NICHES.automation_edge.tone_hint,
  },
  {
    id: 2,
    key: "pillar_2",
    niche: "capital_code",
    slot_ist: "3:00 PM IST",
    utc_hour: 9,
    name: "THE CAPITAL CODE",
    short_name: "Niche 2 · Capital Code",
    focus: NICHES.capital_code.focus,
    search_seed: NICHES.capital_code.search_seed,
    tone_hint: NICHES.capital_code.tone_hint,
  },
  {
    id: 3,
    key: "pillar_3",
    niche: "hidden_library",
    slot_ist: "9:00 PM IST",
    utc_hour: 15,
    name: "THE HIDDEN LIBRARY",
    short_name: "Niche 3 · Hidden Library",
    focus: NICHES.hidden_library.focus,
    search_seed: NICHES.hidden_library.search_seed,
    tone_hint: NICHES.hidden_library.tone_hint,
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

const CREATOR_PERSONA_PROMPT = `CREATOR PERSONA — "VERIFIED DARK SYSTEMS" (@integrate.ais):
- Tagline: "Systems over effort. Leverage over noise. Think sharper or get replaced."
- Personality: Cold, surgical, unsentimental systems investigator — NEVER a polite business news anchor. Expose hidden incentives, documented propaganda/psychological engineering, corporate architecture, and systemic shifts.
- Proof Discipline (ZERO fake conspiracies): Anchor every claim to Tier-0/1 primary filings, official reports, or documented historical manuals. Always name whether a figure is actual, forecast, or single-company disclosure.
- Thinking pattern: Illusion -> Origin & Hidden Mechanism -> Unseen Cost & Verified Counter-Reality -> System-Cracking Lever.
- Voice & cadence: Sharp, calm, plain 8th-grade Hinglish clauses (6-14 words/clause), varied rhythm, zero filler, zero robotic cadence.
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

const BRAND_NAME = "INTEGRATED";
const BRAND_HANDLE = "@integrate.ais";

function normalizeBrandHandle(rawHandle) {
  const clean = String(rawHandle || "").trim();
  if (!clean || /keshav(ats\.in|vats|\s+vats)/i.test(clean)) return BRAND_HANDLE;
  return clean;
}
const DEFAULT_LANGUAGE = "hinglish";
const PERF_LOG_LIMIT = 100;

const VISUAL_THEMES = {
  editorial_news: { id: "editorial_news", label: "Editorial Newsprint", aliases: ["newspaper", "newsprint", "cream", "broadsheet", "light", "vox", "editorial"] },
  infra_tech: { id: "infra_tech", label: "Slate Blueprint", aliases: ["blueprint", "slate", "tech", "infra", "infrastructure", "navy", "engineering"] },
  markets_capital: { id: "markets_capital", label: "Emerald Capital", aliases: ["emerald", "markets", "capital", "finance", "money", "green", "brass", "ledger"] },
  policy_power: { id: "policy_power", label: "Dossier Parchment", aliases: ["policy", "power", "dossier", "parchment", "stone", "law", "regulatory", "legal"] },
  mindset_agency: { id: "mindset_agency", label: "Espresso Ochre", aliases: ["mindset", "agency", "espresso", "ochre", "terracotta", "psychology", "warm", "studio"] },
};

const VOICE_STYLE_CARD_HINT = `VOICE_STYLE_CARD v1.3 (Chai-Tapri Plain Hinglish + Viewer-First Psychology):
- Simple words, smart ideas (8th-grade plain Hinglish for spoken scripts/captions; exact official codes stay inside the A4 Dossier PDF).
- Short conversational sentences: 6-12 words per clause (hard cap 14 words). Use natural pauses ('—', ',', '?') and micro-beats ('Socho ek second...', 'Asli khel yahan hai...').
- ZERO unexplained jargon: ban raw 'corpus', 'sovereign allocation', 'asymmetric leverage', 'cognitive friction', 'arbitrage', 'complexity aversion', 'liquidity fencing', 'macro tailwind', 'unit economics', 'paradigm shift', 'regulatory arbitrage', 'task homogenization', 'structural bifurcation', 'wage premium command', 'fiduciary accountability'.
- Translate essential terms in next 4-6 words with everyday Indian analogies ('market ka safety locker', 'chhota risk, bada fayda', 'dimag ka aalas', 'har ek order pe bachat').
- BAN weak bulletin/textbook openers ('SEBI ne circular nikala...', 'RBI ne...', 'Aaj hum baat karenge...', 'Globalization aur technology...', 'Is chapter mein...'). Open 0-3s with a sharp viewer-first question, contrarian truth, or everyday mistake.
- Comment-First Ending (final 5-7s): ZERO 'Follow me', 'Follow for more', 'Like and subscribe', 'Share karo'. End with a topic-specific 1-word debate/self-test comment trigger + matching PINNED COMMENT.
- Dual-script: Roman Hinglish captions/display; Devanagari Hindi + English tech terms in tts_script.`;

const PLAIN_HINGLISH_BANNED_JARGON = [
  "corpus",
  "sovereign allocation",
  "asymmetric leverage",
  "cognitive friction",
  "regulatory arbitrage",
  "arbitrage",
  "complexity aversion",
  "liquidity fencing",
  "macro tailwind",
  "unit economics",
  "paradigm shift",
  "task homogenization",
  "structural bifurcation",
  "wage premium command",
  "significant wage premium",
  "fiduciary accountability",
  "exogenous shock",
  "leverage paradigm",
  "oltp",
  "deterministic",
  "empirical",
  "concurrency",
  "commit-time",
  "multi-writer",
  "race conditions",
  "race condition",
  "topological",
  "invariants",
  "invariant",
  "orchestrators",
  "orchestrator",
  "transactional isolation",
  "subvention",
  "amortization",
];

const JARGON_SIMPLIFICATION_MAP = [
  [/\bsovereign allocation\b/gi, "sarkari paisa lagana"],
  [/\basymmetric leverage\b/gi, "chhota risk, bada fayda"],
  [/\bcognitive friction\b/gi, "dimag ka bojh"],
  [/\bcomplexity aversion\b/gi, "dimag ka aalas"],
  [/\bliquidity fencing\b/gi, "market ka safety locker"],
  [/\bregulatory arbitrage\b/gi, "rules ka loophole"],
  [/\bmacro tailwind\b/gi, "bade market ka support"],
  [/\bunit economics\b/gi, "har ek order pe bachat"],
  [/\bparadigm shift\b/gi, "bada badlav"],
  [/\btask homogenization\b/gi, "sabka routine kaam ek jaisa hona"],
  [/\bstructural bifurcation\b/gi, "kaam do hisson mein batna"],
  [/\bwage premium command\b/gi, "zyada salary lena"],
  [/\bsignificant wage premium\b/gi, "kaafi zyada salary"],
  [/\bfiduciary accountability\b/gi, "kagaz pe zimmedari"],
  [/\bexogenous shock\b/gi, "bahari jhatka"],
  [/\bleverage paradigm\b/gi, "fayda uthane ka tareeka"],
  [/\barbitrage\b/gi, "price gap se pakka fayda"],
  [/\bcorpus\b/gi, "jama paisa"],
  [/\bmulti-writer\s+race\s+conditions?\b/gi, "do log ek hi bank register mein ek second mein entry karein"],
  [/\brace\s+conditions?\b/gi, "ek saath entry takraane ki galti"],
  [/\btransactional\s+isolation\b/gi, "har entry ka alag safe locker"],
  [/\bcommit-time\b/gi, "save hone ke aakhiri second pe"],
  [/\bmulti-writer\b/gi, "ek saath kai log likhne waale"],
  [/\bconcurrency\b/gi, "ek hi waqt pe kai kaam"],
  [/\bdeterministic\b/gi, "har baar exact wahi result"],
  [/\boltp\b/gi, "live transaction system"],
  [/\bempirical\b/gi, "asli record pe aadharit"],
  [/\btopological\b/gi, "naksha aur judav"],
  [/\binvariants?\b/gi, "kabhi na tootne wale rules"],
  [/\borchestrators?\b/gi, "poore kaam ka control system"],
  [/\bsubvention\b/gi, "sarkari chhoot ya subsidy"],
  [/\bamortization\b/gi, "kharch ko kishton mein baantna"],
];

const DEADLY_BLACK_BANNED_PLATITUDES = [
  "upskill in ai", "stay informed", "avoid debt", "diversify", "focus on value", "work harder", "embrace change", "be proactive",
];

const COVER_LAYOUT_ARCHETYPES = [
  "macro_focal_object",
  "split_tension_diptych",
  "archival_cutout_collage",
  "asymmetric_editorial_offset",
  "data_shock_poster",
  "dramatic_silhouette_spotlight",
];
const COVER_CAMERA_ANGLES = [
  "macro_closeup",
  "low_angle_monument",
  "overhead_flatlay",
  "dramatic_side_profile",
  "split_perspective",
  "shallow_dof_corridor",
];
const COVER_LIGHTING_MOODS = [
  "rim_lit_noir",
  "high_contrast_chiaroscuro",
  "backlit_silhouette",
  "harsh_editorial_flash",
  "warm_single_lamp",
];
const VISUAL_HISTORY_LIMIT = 15;

function emptyVisualHistory(nicheId) {
  return {
    niche_id: nicheId,
    recent_cover_archetypes: [],
    recent_camera_angles: [],
    recent_focal_motifs: [],
    recent_pexels_ids: [],
    updated_at: null,
  };
}

async function loadVisualHistory(env, nicheId) {
  const nKey = ["automation_edge", "capital_code", "hidden_library"].includes(nicheId) ? nicheId : "automation_edge";
  if (!env?.VIDEO_DRAFTS) return emptyVisualHistory(nKey);
  try {
    const raw = await env.VIDEO_DRAFTS.get(`visual_history:${nKey}`);
    const parsed = raw ? JSON.parse(raw) : null;
    if (!parsed || typeof parsed !== "object") return emptyVisualHistory(nKey);
    return {
      niche_id: nKey,
      recent_cover_archetypes: Array.isArray(parsed.recent_cover_archetypes) ? parsed.recent_cover_archetypes.slice(-VISUAL_HISTORY_LIMIT) : [],
      recent_camera_angles: Array.isArray(parsed.recent_camera_angles) ? parsed.recent_camera_angles.slice(-VISUAL_HISTORY_LIMIT) : [],
      recent_focal_motifs: Array.isArray(parsed.recent_focal_motifs) ? parsed.recent_focal_motifs.slice(-VISUAL_HISTORY_LIMIT) : [],
      recent_pexels_ids: Array.isArray(parsed.recent_pexels_ids) ? parsed.recent_pexels_ids.slice(-VISUAL_HISTORY_LIMIT) : [],
      updated_at: parsed.updated_at || null,
    };
  } catch {
    return emptyVisualHistory(nKey);
  }
}

async function appendVisualHistory(env, nicheId, { layout_archetype = "", camera_angle = "", focal_motif = "", pexels_ids = [] } = {}) {
  const nKey = ["automation_edge", "capital_code", "hidden_library"].includes(nicheId) ? nicheId : "automation_edge";
  const cur = await loadVisualHistory(env, nKey);
  const next = {
    niche_id: nKey,
    recent_cover_archetypes: layout_archetype
      ? [...cur.recent_cover_archetypes, String(layout_archetype).toLowerCase()].slice(-VISUAL_HISTORY_LIMIT)
      : cur.recent_cover_archetypes,
    recent_camera_angles: camera_angle
      ? [...cur.recent_camera_angles, String(camera_angle).toLowerCase()].slice(-VISUAL_HISTORY_LIMIT)
      : cur.recent_camera_angles,
    recent_focal_motifs: focal_motif
      ? [...cur.recent_focal_motifs, String(focal_motif).toLowerCase().slice(0, 80)].slice(-VISUAL_HISTORY_LIMIT)
      : cur.recent_focal_motifs,
    recent_pexels_ids: Array.isArray(pexels_ids) && pexels_ids.length
      ? [...new Set([...cur.recent_pexels_ids, ...pexels_ids.map(String)])].slice(-VISUAL_HISTORY_LIMIT)
      : cur.recent_pexels_ids,
    updated_at: new Date().toISOString(),
  };
  if (env?.VIDEO_DRAFTS) {
    await env.VIDEO_DRAFTS.put(`visual_history:${nKey}`, JSON.stringify(next));
  }
  return next;
}

function selectDynamicCoverSpec(draft = {}, visualHistory = null) {
  const isBook = String(draft?.content_kind || "").toLowerCase() === "book_chapter";
  const nicheId = isBook
    ? "hidden_library"
    : resolveNicheById(draft?.niche, draft?.pillar_id || 1, "reel").id;
  const persona = getNichePersona(nicheId);
  const pal = persona?.visual_world?.palette || { bg: "#070B10", accent: "#38BDF8", accent_secondary: "#00E5FF" };
  const hist = visualHistory && typeof visualHistory === "object" ? visualHistory : emptyVisualHistory(nicheId);
  const recentArch = (hist.recent_cover_archetypes || []).slice(-2).map((x) => String(x).toLowerCase());
  const recentAngles = (hist.recent_camera_angles || []).slice(-1).map((x) => String(x).toLowerCase());
  const recentMotifs = new Set((hist.recent_focal_motifs || []).slice(-5).map((x) => String(x).toLowerCase()));

  const existing = draft?.cover_spec && typeof draft.cover_spec === "object" ? draft.cover_spec : {};
  const seed = `${draft?.editorial?.headline || ""} ${draft?.book_title || ""} ${draft?.chapter_title || ""} ${draft?.signal || ""} ${draft?.cover_config?.title || ""}`.trim();
  const h = _titleHash(seed || `${nicheId}_${recentArch.length}`);

  const availArch = COVER_LAYOUT_ARCHETYPES.filter((a) => !recentArch.includes(a));
  const poolArch = availArch.length ? availArch : COVER_LAYOUT_ARCHETYPES;
  const reqArch = String(existing.layout_archetype || "").toLowerCase();
  const layout_archetype = (COVER_LAYOUT_ARCHETYPES.includes(reqArch) && !recentArch.includes(reqArch))
    ? reqArch
    : poolArch[h % poolArch.length];

  const availAngles = COVER_CAMERA_ANGLES.filter((a) => !recentAngles.includes(a));
  const poolAngles = availAngles.length ? availAngles : COVER_CAMERA_ANGLES;
  const reqAngle = String(existing.camera_angle || "").toLowerCase();
  const camera_angle = (COVER_CAMERA_ANGLES.includes(reqAngle) && !recentAngles.includes(reqAngle))
    ? reqAngle
    : poolAngles[h % poolAngles.length];

  const reqLight = String(existing.lighting_mood || "").toLowerCase();
  const lighting_mood = COVER_LIGHTING_MOODS.includes(reqLight) ? reqLight : COVER_LIGHTING_MOODS[h % COVER_LIGHTING_MOODS.length];

  const motifPools = {
    automation_edge: [
      "glowing server rack warning lights beside tangled fiber patch cords",
      "empty office desks lined with stacked paper resumes under cold overhead lamp",
      "colliding database ledger rows etched on dark anodized glass",
      "industrial mechanical switch lever catching cyan edge highlight",
      "braided optical cable array clipped into matte obsidian patch bay",
      "cracked terminal glass reflecting stark system telemetry lines",
    ],
    capital_code: [
      "Indian smartphone checkout terminal beside rupee notes on dark slate",
      "brushed-brass balance scale tipping under dark counterweight blocks",
      "marble bank counter reflecting embossed loan contract sheets",
      "heavy steel vault locking wheel angled inside deep shadow",
      "stacked obsidian ledger blocks balanced on brushed platinum fulcrum",
      "folded sovereign bond certificate under directional warm key light",
    ],
    hidden_library: [
      "candlelit mahogany treaty desk with folded archival newspaper broadsheet",
      "weighted bronze chess king casting long shadow across parchment manuscript",
      "wax-sealed antique dossier folder beside tarnished brass compass",
      "open clothbound vintage ledger with brass bookmark under single warm lamp",
      "aged glass magnifying lens over carved walnut archive box",
      "fountain pen nib resting beside dark linen-bound strategy notebook",
    ],
  };
  const mPool = motifPools[nicheId] || motifPools.capital_code;
  const rawFocal = String(existing.focal_subject || "").trim();
  const badFocal = !rawFocal || /\b(robot face|glowing brain|generic template)\b/i.test(rawFocal) || recentMotifs.has(rawFocal.toLowerCase());
  let focal_subject = rawFocal;
  if (badFocal) {
    const fresh = mPool.filter((m) => !recentMotifs.has(m.toLowerCase()));
    const usePool = fresh.length ? fresh : mPool;
    focal_subject = usePool[h % usePool.length];
  }

  let hookRaw = String(existing.hook_headline || draft?.cover_config?.title || draft?.editorial?.headline || "KEY SHIFT").trim();
  hookRaw = hookRaw.replace(/^\s*0?\d{1,2}\s+(?:SYS|ARCH|LEVER|DOSSIER|BEAT|SCENE)\s*(?:\/\/|\/|:)?\s*/i, "").trim();
  const hookWords = hookRaw.replace(/[^\w₹$%→\-\s]/g, "").split(/\s+/).filter(Boolean).slice(0, 4);
  const hook_headline = (hookWords.join(" ") || "KEY SHIFT").replace(/[.,:;!?—–-]+$/g, "").toUpperCase();

  const kicker_label = isBook
    ? `${String(draft?.book_author || "ARCHIVE").trim().toUpperCase().slice(0, 26)} · CH. ${String(draft?.chapter_number || 1).padStart(2, "0")}`
    : String(existing.kicker_label || draft?.signal || persona?.name || nicheId).trim().toUpperCase().slice(0, 32);

  const aspectClause = isBook
    ? "16:9 widescreen composition, bottom-right corner completely free of clutter"
    : "9:16 vertical composition, focal subject framed inside centered 3:4 safe box";
  const flux_prompt = `Editorial studio photograph of ${focal_subject}, camera angle: ${camera_angle.replace(/_/g, " ")}, lighting: ${lighting_mood.replace(/_/g, " ")}, palette strictly dark ${pal.bg} background with ${pal.accent} and ${pal.accent_secondary} accents only, ${aspectClause}, zero text, zero letters, zero numbers, zero logos, zero watermarks, zero robot faces`.slice(0, 950);

  return {
    focal_subject,
    hook_headline,
    kicker_label,
    layout_archetype,
    camera_angle,
    lighting_mood,
    flux_prompt,
  };
}

// ---------------------------------------------------------------------------
// v6.0.1 Early Slot Execution & Cron Auto-Cancel (IST daily KV locks, 36h TTL)
// ---------------------------------------------------------------------------
const SLOT_LOCK_TTL_SECONDS = 36 * 3600;
const SLOT_DEFS = {
  slot_1_9am: {
    slot_id: "slot_1_9am",
    short: "9am",
    time_label: "9:00 AM IST",
    niche: "automation_edge",
    pillar_id: 1,
    utc_hour: 3,
    name: "9 AM (Automation Edge)",
    aliases: ["9am", "9", "slot1", "slot_1", "slot_1_9am", "automation", "automation_edge", "edge", "pillar1"],
  },
  slot_2_3pm: {
    slot_id: "slot_2_3pm",
    short: "3pm",
    time_label: "3:00 PM IST",
    niche: "capital_code",
    pillar_id: 2,
    utc_hour: 9,
    name: "3 PM (Capital Code)",
    aliases: ["3pm", "3", "15", "slot2", "slot_2", "slot_2_3pm", "capital", "capital_code", "code", "pillar2"],
  },
  slot_3_9pm: {
    slot_id: "slot_3_9pm",
    short: "9pm",
    time_label: "9:00 PM IST",
    niche: "hidden_library",
    pillar_id: 3,
    utc_hour: 15,
    name: "9 PM (Hidden Library)",
    aliases: ["9pm", "21", "slot3", "slot_3", "slot_3_9pm", "library", "hidden_library", "books", "book", "pillar3"],
  },
};

function formatIstDateKey(dateObj = new Date()) {
  const istMs = dateObj.getTime() + 330 * 60 * 1000;
  return new Date(istMs).toISOString().slice(0, 10);
}

function formatIstTimestamp(dateObj = new Date()) {
  const istMs = dateObj.getTime() + 330 * 60 * 1000;
  return new Date(istMs).toISOString().slice(0, 16).replace("T", " ") + " IST";
}

function resolveSlotDef(rawHint) {
  const key = String(rawHint || "").trim().toLowerCase().replace(/[\s:]+/g, "_").replace(/^_+|_+$/g, "");
  if (!key) return null;
  for (const def of Object.values(SLOT_DEFS)) {
    if (def.aliases.includes(key) || def.aliases.includes(key.replace(/_/g, ""))) return def;
  }
  return null;
}

function slotDefForUtcHour(utcHour) {
  if (utcHour === 3) return SLOT_DEFS.slot_1_9am;
  if (utcHour === 9) return SLOT_DEFS.slot_2_3pm;
  if (utcHour === 15) return SLOT_DEFS.slot_3_9pm;
  return SLOT_DEFS.slot_1_9am;
}

function slotDoneKey(dateIst, slotId) {
  return `cron_slot_done:${dateIst}:${slotId}`;
}

async function readSlotLock(env, slotId, dateIst = formatIstDateKey()) {
  if (!env?.VIDEO_DRAFTS) return null;
  try {
    const raw = await env.VIDEO_DRAFTS.get(slotDoneKey(dateIst, slotId));
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

async function writeSlotLock(env, slotId, record, dateIst = formatIstDateKey()) {
  if (!env?.VIDEO_DRAFTS) return record;
  await env.VIDEO_DRAFTS.put(slotDoneKey(dateIst, slotId), JSON.stringify(record), { expirationTtl: SLOT_LOCK_TTL_SECONDS });
  return record;
}

async function clearSlotLock(env, slotId, dateIst = formatIstDateKey()) {
  if (!env?.VIDEO_DRAFTS || typeof env.VIDEO_DRAFTS.delete !== "function") {
    if (env?.VIDEO_DRAFTS) await env.VIDEO_DRAFTS.put(slotDoneKey(dateIst, slotId), "", { expirationTtl: 60 });
    return;
  }
  await env.VIDEO_DRAFTS.delete(slotDoneKey(dateIst, slotId));
}

async function formatSlotsStatusReply(env, dateIst = formatIstDateKey()) {
  const rows = [];
  for (const def of Object.values(SLOT_DEFS)) {
    const lock = await readSlotLock(env, def.slot_id, dateIst);
    let badge = "PENDING";
    if (lock?.fulfilled_by === "early_manual") badge = `FULFILLED EARLY (${lock.triggered_at_ist || dateIst})`;
    else if (lock?.fulfilled_by === "cron") badge = `CRON COMPLETED (${lock.triggered_at_ist || dateIst})`;
    else if (lock?.fulfilled_by === "cancelled") badge = `CANCELLED (${lock.triggered_at_ist || dateIst})`;
    rows.push(`• ${def.name} · ${def.time_label} — ${badge}`);
  }
  return [
    `TODAY'S SLOTS (${dateIst} IST)`,
    ...rows,
    "",
    "Controls: /run_slot <9am|3pm|9pm> · /cancel_slot <9am|3pm|9pm> · /uncancel_slot <9am|3pm|9pm>",
  ].join("\n");
}

// ---------------------------------------------------------------------------
// v6.0.1 Daily Book Studio Tracking Ledger (`book_daily_log:{YYYY-MM-DD_IST}`)
// ---------------------------------------------------------------------------
function bookDailyLogKey(dateIst = formatIstDateKey()) {
  return `book_daily_log:${dateIst}`;
}

async function loadBookDailyLog(env, dateIst = formatIstDateKey()) {
  if (!env?.VIDEO_DRAFTS) return { date_ist: dateIst, chapters_today_count: 0, entries: [] };
  try {
    const raw = await env.VIDEO_DRAFTS.get(bookDailyLogKey(dateIst));
    const parsed = raw ? JSON.parse(raw) : null;
    if (!parsed || typeof parsed !== "object") return { date_ist: dateIst, chapters_today_count: 0, entries: [] };
    const entries = Array.isArray(parsed.entries) ? parsed.entries : [];
    return { date_ist: dateIst, chapters_today_count: entries.length, entries };
  } catch {
    return { date_ist: dateIst, chapters_today_count: 0, entries: [] };
  }
}

async function appendBookDailyLog(env, entry, dateIst = formatIstDateKey()) {
  const cur = await loadBookDailyLog(env, dateIst);
  const record = {
    date_ist: dateIst,
    timestamp_ist: entry.timestamp_ist || formatIstTimestamp(),
    book_number: entry.book_number ?? null,
    book_id: String(entry.book_id || ""),
    book_title: String(entry.book_title || "Untitled Book"),
    author: String(entry.author || "Unverified Author"),
    chapter_number: Math.max(1, Number(entry.chapter_number) || 1),
    trigger_source: String(entry.trigger_source || "extra_syllabus_chapter"),
    aspect: String(entry.aspect || "16:9"),
    status: String(entry.status || "dispatched"),
    news_id: String(entry.news_id || ""),
  };
  const nextEntries = [...cur.entries];
  // Update existing entry if matching news_id (or dispatched placeholder for same book+ch+source with empty news_id)
  const matchIdx = nextEntries.findIndex((e) => (
    (record.news_id && e.news_id && e.news_id === record.news_id)
    || (!e.news_id && e.book_id === record.book_id && Number(e.chapter_number) === record.chapter_number && e.trigger_source === record.trigger_source && e.status === "dispatched")
  ));
  if (matchIdx >= 0) nextEntries[matchIdx] = { ...nextEntries[matchIdx], ...record };
  else nextEntries.push(record);

  const nextLog = { date_ist: dateIst, chapters_today_count: nextEntries.length, entries: nextEntries };
  if (env?.VIDEO_DRAFTS) {
    await env.VIDEO_DRAFTS.put(bookDailyLogKey(dateIst), JSON.stringify(nextLog));
    try {
      const idxRaw = await env.VIDEO_DRAFTS.get("book_history_index");
      const idxArr = idxRaw ? JSON.parse(idxRaw) : [];
      const filtered = (Array.isArray(idxArr) ? idxArr : []).filter((d) => d?.date_ist !== dateIst);
      filtered.push({
        date_ist: dateIst,
        chapters_today_count: nextEntries.length,
        book_ids: [...new Set(nextEntries.map((e) => e.book_id).filter(Boolean))],
      });
      await env.VIDEO_DRAFTS.put("book_history_index", JSON.stringify(filtered.slice(-60)));
    } catch { /* non-fatal index update */ }
  }
  return nextLog;
}

async function formatBookLogReply(env, dateIst = formatIstDateKey()) {
  const [log, books, cur] = await Promise.all([
    loadBookDailyLog(env, dateIst),
    loadBookSyllabus(env),
    loadBookCursor(env),
  ]);
  const lines = [
    `BOOK STUDIO DAILY LEDGER (${dateIst} IST)`,
    `Chapters logged: ${log.chapters_today_count}`,
  ];
  if (log.entries.length) {
    for (const e of log.entries) {
      const numLbl = e.book_number ? `#${e.book_number}` : "Custom";
      lines.push(`• ${numLbl} · ${e.book_title} · Ch ${e.chapter_number} · ${e.trigger_source} [${e.status}]`);
    }
  } else {
    lines.push("• No chapters generated on this date.");
  }
  if (books.length) {
    const safeIdx = Math.max(0, Math.min(cur.book_index || 0, books.length - 1));
    const nextBk = books[safeIdx];
    const nextNum = getSyllabusBookNumber(nextBk, safeIdx);
    lines.push("", `Tomorrow's next scheduled: #${nextNum} "${nextBk.title}" by ${nextBk.author} — Ch ${cur.chapter_index || 1}`);
  }
  return lines.join("\n");
}

const WEAK_OPENER_PATTERNS = [
  /^\s*sebi\s+ne\s+circular/i,
  /^\s*rbi\s+ne\b/i,
  /^\s*aaj\s+hum\s+baat\s+karenge/i,
  /^\s*globalization\s+aur\s+technology/i,
  /^\s*is\s+chapter\s+mein/i,
  /^\s*in\s+this\s+video/i,
  /^\s*today\s+we\s+will\s+discuss/i,
  /^\s*welcome\s+back/i,
  /^\s*hello\s+guys/i,
];

const BANNED_CTA_PATTERNS = [
  /\bfollow\s+me\b/gi,
  /\bfollow\s+for\s+more\b/gi,
  /\blike\s+and\s+subscribe\b/gi,
  /\bsubscribe\s+karo\b/gi,
  /\blike\s+karo\b/gi,
  /\bshare\s+karo\b/gi,
  /\bhit\s+the\s+bell\b/gi,
  /\bbell\s+icon\b/gi,
];

function simplifyPlainHinglishText(text) {
  let out = String(text || "");
  const replaced = [];
  for (const [re, replacement] of JARGON_SIMPLIFICATION_MAP) {
    if (re.test(out)) {
      replaced.push(replacement);
      out = out.replace(re, replacement);
    }
  }
  for (const re of BANNED_CTA_PATTERNS) {
    out = out.replace(re, "").replace(/\s{2,}/g, " ").trim();
  }
  return { text: out.replace(/\s+([,.;?!])/g, "$1").trim(), replaced };
}

function auditAndSimplifyPlainHinglish(draft, { isVerbatim = false } = {}) {
  if (!draft || typeof draft !== "object" || !Array.isArray(draft.video_script)) {
    return { jargon_replaced: [], weak_opener: false, max_sentence_words: 0, banned_cta_removed: false };
  }
  const jargonReplaced = [];
  let maxSentWords = 0;
  let bannedCtaFound = false;
  for (const sc of draft.video_script) {
    if (!isVerbatim) {
      const disp = String(sc.spoken_display || sc.spoken_text || "");
      const hasBanCta = BANNED_CTA_PATTERNS.some((re) => { re.lastIndex = 0; return re.test(disp); });
      if (hasBanCta) bannedCtaFound = true;
      const simp = simplifyPlainHinglishText(disp);
      if (simp.replaced.length) jargonReplaced.push(...simp.replaced);
      sc.spoken_display = simp.text;
      sc.spoken_text = simp.text;
      if (typeof sc.tts_script === "string" && sc.tts_script.trim()) {
        sc.tts_script = simplifyPlainHinglishText(sc.tts_script).text;
      }
    }
    const sents = String(sc.spoken_display || sc.spoken_text || "").split(/[.!?]+/).map((x) => x.trim()).filter(Boolean);
    for (const st of sents) {
      const wc = st.split(/\s+/).filter(Boolean).length;
      if (wc > maxSentWords) maxSentWords = wc;
    }
  }
  const hook = String(draft.video_script[0]?.spoken_display || draft.video_script[0]?.spoken_text || "");
  const weakOpener = WEAK_OPENER_PATTERNS.some((re) => re.test(hook));
  return {
    jargon_replaced: [...new Set(jargonReplaced)],
    weak_opener: weakOpener,
    max_sentence_words: maxSentWords,
    banned_cta_removed: bannedCtaFound,
  };
}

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
  const byPillar = { 1: "infra_tech", 2: "markets_capital", 3: "mindset_agency" };
  return byPillar[pillarId] || "infra_tech";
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
      const [queue, cursor, perfLog, rawDraft, syllabus] = await Promise.all([
        loadLongformQueue(env),
        getPillarCursor(env),
        loadPerfLog(env),
        env.VIDEO_DRAFTS ? env.VIDEO_DRAFTS.get("current_draft") : Promise.resolve(null),
        loadBookSyllabus(env),
      ]);
      let currentDraftId = null;
      try { currentDraftId = rawDraft ? (JSON.parse(rawDraft)?.news_id || null) : null; } catch { /* ignore */ }
      return json({
        ok: true,
        service: "ai-video-intelligence-engine-1",
        engine: "Engine 1 v7.0.1 — Custom Faceless Personas & Sarvam Pace Lock",
        spec_version: SPEC_VERSION,
        brand: { name: BRAND_NAME, handle: normalizeBrandHandle(trimEnv(env.BRAND_HANDLE)) },
        default_language: DEFAULT_LANGUAGE,
        format_archetypes: FORMAT_ARCHETYPES,
        persona_memory_enabled: true,
        niche_personas_version: NICHE_PERSONAS_CFG?.version || "2.0",
        hyperframes_enabled: true,
        mms_forced_align_enabled: true,
        four_gate_inspector: true,
        research_providers: ["exa", "jina_reader", "tavily_fallback", "loc_gov", "world_bank"],
        llm_roles: { writer: "gemini", depth_critic: "sambanova_or_gemini", inspector: "groq" },
        on_demand_niche_commands: ["/automation", "/capital", "/library"],
        book_commands: ["/library", "/skip_chapter", "/skip_book", "/set_book", "/repeat_chapter", "/books", "/book_log"],
        slot_commands: ["/run_slot", "/cancel_slot", "/uncancel_slot", "/slots"],
        book_cursor_kv_key: "book_studio_cursor",
        visual_history_enabled: true,
        voice_cues: [...VALID_VOICE_CUES],
        niches: 3,
        niche_registry: NICHE_IDS.map((id) => ({
          id,
          name: NICHES[id].name,
          persona_name: NICHES[id].persona_name,
          header_tag: NICHES[id].header_tag,
          chrome_style: NICHES[id].chrome_style,
          slot_ist: NICHES[id].slot_ist,
          aspect: NICHES[id].aspect,
          max_duration_sec: NICHES[id].max_duration_sec,
          default_theme: NICHES[id].default_theme,
          core_question: NICHES[id].core_question,
        })),
        themes: Object.keys(VISUAL_THEMES),
        book_syllabus_count: syllabus.length,
        book_lifecycle_stages: BOOK_LIFECYCLE_STAGES,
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
            "9:00 AM IST -> THE AUTOMATION EDGE (automation_edge · 9:16 · infra_tech)",
            "3:00 PM IST -> THE CAPITAL CODE (capital_code · 9:16 · markets_capital)",
            "9:00 PM IST -> THE HIDDEN LIBRARY (hidden_library · 16:9 Book Studio · 180-270s masterclass)",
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
          const out = await searchTavily(env, String(body.query || ""), {
            maxResults: Number(body.max_results) || 6,
            includeDomains: Array.isArray(body.include_domains) ? body.include_domains : undefined,
            excludeDomains: Array.isArray(body.exclude_domains) ? body.exclude_domains : undefined,
            topic: body.topic === "news" ? "news" : "general",
            searchDepth: body.search_depth === "advanced" ? "advanced" : "basic",
            includeRawContent: body.include_raw_content === "markdown" ? "markdown" : Boolean(body.include_raw_content),
            includePublishedDate: body.include_published_date !== false,
            includeUsage: body.include_usage !== false,
            timeRange: typeof body.time_range === "string" ? body.time_range : null,
            filterByPublishedDate: Boolean(body.filter_by_published_date),
            returnMeta: true,
          });
          return json({ ok: true, results: out.results, usage_credits: out.usage_credits });
        }
        if (step === "tavily-extract") {
          const urls = Array.isArray(body.urls) ? body.urls.slice(0, 5).map(String) : [];
          const out = await extractTavilyUrls(env, urls, {
            extractDepth: body.extract_depth === "advanced" ? "advanced" : "basic",
            includeUsage: body.include_usage !== false,
            returnMeta: true,
          });
          return json({ ok: true, results: out.results, usage_credits: out.usage_credits });
        }
        if (step === "ai-patch") {
          if (!env.AI) return json({ ok: false, error: "Workers AI binding unavailable" }, 503);
          const aiPrompt = String(body.prompt || "").slice(0, 14000);
          let aiResp = null;
          const modelUsed = "@cf/openai/gpt-oss-120b";
          try {
            aiResp = await env.AI.run(modelUsed, {
              messages: [{ role: "user", content: aiPrompt }],
              max_tokens: 4000,
              temperature: 0.1,
            });
          } catch {
            aiResp = await env.AI.run(modelUsed, { input: aiPrompt });
          }
          const rawTxt = String(aiResp?.response || aiResp?.output_text || aiResp?.choices?.[0]?.message?.content || (typeof aiResp === "string" ? aiResp : JSON.stringify(aiResp || {})));
          let parsed = null;
          if (body.response_json !== false) {
            try { parsed = parseJsonSafe(rawTxt); } catch { parsed = null; }
          }
          return json({ ok: true, model: modelUsed, text: rawTxt, parsed });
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
              googleSearchGrounding: Boolean(body.google_search_grounding),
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

  // Single cron trigger: `30 3,9,15 * * *` (UTC) -> 3 strictly isolated niches (9 AM Automation Edge · 3 PM Capital Code · 9 PM Hidden Library)
  async scheduled(controller, env, ctx) {
    const scheduledDate = new Date(controller.scheduledTime || Date.now());
    const utcHour = scheduledDate.getUTCHours();
    const dateIst = formatIstDateKey(scheduledDate);
    const origin = trimEnv(env.WORKER_ORIGIN) || "https://video.peacefulife0.workers.dev";
    const slotDef = slotDefForUtcHour(utcHour);
    const niche = resolveNicheForUtcHour(utcHour);

    ctx.waitUntil((async () => {
      const existingLock = await readSlotLock(env, slotDef.slot_id, dateIst);
      if (existingLock && existingLock.fulfilled_by) {
        const reasonTxt = existingLock.fulfilled_by === "cancelled"
          ? "cancelled today"
          : (existingLock.fulfilled_by === "early_manual" ? "already fulfilled early today" : "already completed today");
        console.log(JSON.stringify({ event: "cron_slot_skipped", date_ist: dateIst, slot_id: slotDef.slot_id, fulfilled_by: existingLock.fulfilled_by }));
        await sendTelegramText(env, `Skipped ${slotDef.time_label} cron — ${reasonTxt}.`).catch(() => {});
        return;
      }
      if (niche.id === "hidden_library") {
        // 9:00 PM IST -> THE HIDDEN LIBRARY (16:9 Book Studio, 180-270s masterclass, cap <=285s)
        // Part 7 cursor integrity: NEVER advance cursor on dispatch; advance strictly once on confirmed approval!
        const dispatched = await startNextBookChapterJob(env, origin, {
          isScheduled: true,
          triggerSource: "scheduled_9pm",
        });
        if (dispatched.ok) {
          await writeSlotLock(env, slotDef.slot_id, {
            fulfilled_by: "cron",
            triggered_at_ist: formatIstTimestamp(scheduledDate),
            job_id: dispatched.job_id || `${dateIst}_${slotDef.slot_id}`,
            slot_id: slotDef.slot_id,
            niche: niche.id,
          }, dateIst);
        } else {
          await sendTelegramText(env, dispatched.message).catch(() => {});
        }
        return;
      }
      // 9:00 AM IST -> automation_edge | 3:00 PM IST -> capital_code
      const jobRes = await startResearchJob(env, {
        creation_mode: "niche",
        niche: niche.id,
        pillar_id: niche.pillar_id,
        visual_theme: niche.default_theme,
        topic: null,
        user_instructions: "",
        source_urls: [],
        custom_script: "",
        script_mode: null,
        origin,
        prefer_sync_fallback: true,
        is_scheduled: true,
      });
      await writeSlotLock(env, slotDef.slot_id, {
        fulfilled_by: "cron",
        triggered_at_ist: formatIstTimestamp(scheduledDate),
        job_id: jobRes?.news_id || `${dateIst}_${slotDef.slot_id}`,
        slot_id: slotDef.slot_id,
        niche: niche.id,
      }, dateIst);
    })());
  },
};

const BOOK_DOMAINS = [
  "Business, entrepreneurship and company building",
  "Power, strategy, leadership and statecraft",
  "Wealth, investing and financial intelligence",
  "Psychology and behavioural science",
  "Science, technology and artificial intelligence",
  "Hidden Shelf — uncommon and high-leverage knowledge",
];

const BOOK_LIFECYCLE_STAGES = [
  "candidate",
  "selected",
  "mapped",
  "in_progress",
  "completed",
  "archived",
];

const BOOK_DEFAULT_THEME_BY_DOMAIN = {
  "Business, entrepreneurship and company building": "markets_capital",
  "Power, strategy, leadership and statecraft": "policy_power",
  "Wealth, investing and financial intelligence": "markets_capital",
  "Psychology and behavioural science": "mindset_agency",
  "Science, technology and artificial intelligence": "infra_tech",
  "Hidden Shelf — uncommon and high-leverage knowledge": "policy_power",
};

const DEFAULT_BOOK_SYLLABUS = [
  {
    "id": "zero_to_one",
    "reading_sequence": 1,
    "title": "Zero to One",
    "author": "Peter Thiel",
    "edition": null,
    "domain": "Business, entrepreneurship and company building",
    "default_theme": "markets_capital",
    "priority": 1,
    "difficulty": "intermediate",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": 14,
    "chapters": [
      {
        "number": 1,
        "title": "The Challenge of the Future",
        "key_concepts": []
      }
    ],
    "lifecycle_stage": "selected",
    "selection_status": "selected"
  },
  {
    "id": "the_outsiders",
    "reading_sequence": 2,
    "title": "The Outsiders",
    "author": "William N. Thorndike",
    "edition": null,
    "domain": "Business, entrepreneurship and company building",
    "default_theme": "markets_capital",
    "priority": 1,
    "difficulty": "intermediate",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "business_adventures",
    "reading_sequence": 3,
    "title": "Business Adventures",
    "author": "John Brooks",
    "edition": null,
    "domain": "Business, entrepreneurship and company building",
    "default_theme": "editorial_news",
    "priority": 2,
    "difficulty": "intermediate",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "shoe_dog",
    "reading_sequence": 4,
    "title": "Shoe Dog",
    "author": "Phil Knight",
    "edition": null,
    "domain": "Business, entrepreneurship and company building",
    "default_theme": "editorial_news",
    "priority": 2,
    "difficulty": "foundational",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "the_hard_thing_about_hard_things",
    "reading_sequence": 5,
    "title": "The Hard Thing About Hard Things",
    "author": "Ben Horowitz",
    "edition": null,
    "domain": "Business, entrepreneurship and company building",
    "default_theme": "markets_capital",
    "priority": 1,
    "difficulty": "intermediate",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "high_output_management",
    "reading_sequence": 6,
    "title": "High Output Management",
    "author": "Andrew Grove",
    "edition": null,
    "domain": "Business, entrepreneurship and company building",
    "default_theme": "markets_capital",
    "priority": 1,
    "difficulty": "intermediate",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "the_innovators_dilemma",
    "reading_sequence": 7,
    "title": "The Innovator's Dilemma",
    "author": "Clayton Christensen",
    "edition": null,
    "domain": "Business, entrepreneurship and company building",
    "default_theme": "editorial_news",
    "priority": 1,
    "difficulty": "advanced",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "made_in_america",
    "reading_sequence": 8,
    "title": "Made in America",
    "author": "Sam Walton",
    "edition": null,
    "domain": "Business, entrepreneurship and company building",
    "default_theme": "editorial_news",
    "priority": 2,
    "difficulty": "foundational",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "the_goal",
    "reading_sequence": 9,
    "title": "The Goal",
    "author": "Eliyahu M. Goldratt",
    "edition": null,
    "domain": "Business, entrepreneurship and company building",
    "default_theme": "markets_capital",
    "priority": 2,
    "difficulty": "intermediate",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "good_to_great",
    "reading_sequence": 10,
    "title": "Good to Great",
    "author": "Jim Collins",
    "edition": null,
    "domain": "Business, entrepreneurship and company building",
    "default_theme": "editorial_news",
    "priority": 2,
    "difficulty": "intermediate",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "the_prince",
    "reading_sequence": 11,
    "title": "The Prince",
    "author": "Niccolò Machiavelli",
    "edition": null,
    "domain": "Power, strategy, leadership and statecraft",
    "default_theme": "policy_power",
    "priority": 1,
    "difficulty": "intermediate",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "the_48_laws_of_power",
    "reading_sequence": 12,
    "title": "The 48 Laws of Power",
    "author": "Robert Greene",
    "edition": null,
    "domain": "Power, strategy, leadership and statecraft",
    "default_theme": "policy_power",
    "priority": 1,
    "difficulty": "intermediate",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "the_dictators_handbook",
    "reading_sequence": 13,
    "title": "The Dictator's Handbook",
    "author": "Bruce Bueno de Mesquita and Alastair Smith",
    "edition": null,
    "domain": "Power, strategy, leadership and statecraft",
    "default_theme": "policy_power",
    "priority": 1,
    "difficulty": "advanced",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "the_strategy_of_conflict",
    "reading_sequence": 14,
    "title": "The Strategy of Conflict",
    "author": "Thomas Schelling",
    "edition": null,
    "domain": "Power, strategy, leadership and statecraft",
    "default_theme": "policy_power",
    "priority": 1,
    "difficulty": "advanced",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "on_war",
    "reading_sequence": 15,
    "title": "On War",
    "author": "Carl von Clausewitz",
    "edition": null,
    "domain": "Power, strategy, leadership and statecraft",
    "default_theme": "policy_power",
    "priority": 2,
    "difficulty": "advanced",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "the_art_of_war",
    "reading_sequence": 16,
    "title": "The Art of War",
    "author": "Sun Tzu",
    "edition": null,
    "domain": "Power, strategy, leadership and statecraft",
    "default_theme": "policy_power",
    "priority": 1,
    "difficulty": "foundational",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "the_lessons_of_history",
    "reading_sequence": 17,
    "title": "The Lessons of History",
    "author": "Will and Ariel Durant",
    "edition": null,
    "domain": "Power, strategy, leadership and statecraft",
    "default_theme": "policy_power",
    "priority": 1,
    "difficulty": "intermediate",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "the_power_broker",
    "reading_sequence": 18,
    "title": "The Power Broker",
    "author": "Robert A. Caro",
    "edition": null,
    "domain": "Power, strategy, leadership and statecraft",
    "default_theme": "policy_power",
    "priority": 2,
    "difficulty": "advanced",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "the_33_strategies_of_war",
    "reading_sequence": 19,
    "title": "The 33 Strategies of War",
    "author": "Robert Greene",
    "edition": null,
    "domain": "Power, strategy, leadership and statecraft",
    "default_theme": "policy_power",
    "priority": 2,
    "difficulty": "intermediate",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "the_art_of_worldly_wisdom",
    "reading_sequence": 20,
    "title": "The Art of Worldly Wisdom",
    "author": "Baltasar Gracián",
    "edition": null,
    "domain": "Power, strategy, leadership and statecraft",
    "default_theme": "policy_power",
    "priority": 2,
    "difficulty": "intermediate",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "the_intelligent_investor",
    "reading_sequence": 21,
    "title": "The Intelligent Investor",
    "author": "Benjamin Graham",
    "edition": null,
    "domain": "Wealth, investing and financial intelligence",
    "default_theme": "markets_capital",
    "priority": 1,
    "difficulty": "intermediate",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "poor_charlies_almanack",
    "reading_sequence": 22,
    "title": "Poor Charlie's Almanack",
    "author": "Charlie Munger",
    "edition": null,
    "domain": "Wealth, investing and financial intelligence",
    "default_theme": "markets_capital",
    "priority": 1,
    "difficulty": "intermediate",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "the_most_important_thing",
    "reading_sequence": 23,
    "title": "The Most Important Thing",
    "author": "Howard Marks",
    "edition": null,
    "domain": "Wealth, investing and financial intelligence",
    "default_theme": "markets_capital",
    "priority": 1,
    "difficulty": "intermediate",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "the_essays_of_warren_buffett",
    "reading_sequence": 24,
    "title": "The Essays of Warren Buffett",
    "author": "Warren Buffett / Lawrence Cunningham",
    "edition": null,
    "domain": "Wealth, investing and financial intelligence",
    "default_theme": "markets_capital",
    "priority": 1,
    "difficulty": "intermediate",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "against_the_gods",
    "reading_sequence": 25,
    "title": "Against the Gods",
    "author": "Peter L. Bernstein",
    "edition": null,
    "domain": "Wealth, investing and financial intelligence",
    "default_theme": "markets_capital",
    "priority": 2,
    "difficulty": "advanced",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "the_psychology_of_money",
    "reading_sequence": 26,
    "title": "The Psychology of Money",
    "author": "Morgan Housel",
    "edition": null,
    "domain": "Wealth, investing and financial intelligence",
    "default_theme": "markets_capital",
    "priority": 1,
    "difficulty": "foundational",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "where_are_the_customers_yachts",
    "reading_sequence": 27,
    "title": "Where Are the Customers' Yachts?",
    "author": "Fred Schwed Jr.",
    "edition": null,
    "domain": "Wealth, investing and financial intelligence",
    "default_theme": "markets_capital",
    "priority": 2,
    "difficulty": "foundational",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "thinking_fast_and_slow",
    "reading_sequence": 28,
    "title": "Thinking, Fast and Slow",
    "author": "Daniel Kahneman",
    "edition": null,
    "domain": "Psychology and behavioural science",
    "default_theme": "mindset_agency",
    "priority": 1,
    "difficulty": "intermediate",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "influence",
    "reading_sequence": 29,
    "title": "Influence",
    "author": "Robert Cialdini",
    "edition": null,
    "domain": "Psychology and behavioural science",
    "default_theme": "mindset_agency",
    "priority": 1,
    "difficulty": "foundational",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "the_elephant_in_the_brain",
    "reading_sequence": 30,
    "title": "The Elephant in the Brain",
    "author": "Kevin Simler and Robin Hanson",
    "edition": null,
    "domain": "Psychology and behavioural science",
    "default_theme": "mindset_agency",
    "priority": 1,
    "difficulty": "advanced",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "predictably_irrational",
    "reading_sequence": 31,
    "title": "Predictably Irrational",
    "author": "Dan Ariely",
    "edition": null,
    "domain": "Psychology and behavioural science",
    "default_theme": "mindset_agency",
    "priority": 2,
    "difficulty": "foundational",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "the_true_believer",
    "reading_sequence": 32,
    "title": "The True Believer",
    "author": "Eric Hoffer",
    "edition": null,
    "domain": "Psychology and behavioural science",
    "default_theme": "mindset_agency",
    "priority": 2,
    "difficulty": "intermediate",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "the_great_mental_models",
    "reading_sequence": 33,
    "title": "The Great Mental Models",
    "author": "Shane Parrish / Farnam Street",
    "edition": null,
    "domain": "Psychology and behavioural science",
    "default_theme": "mindset_agency",
    "priority": 1,
    "difficulty": "foundational",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "superintelligence",
    "reading_sequence": 34,
    "title": "Superintelligence",
    "author": "Nick Bostrom",
    "edition": null,
    "domain": "Science, technology and artificial intelligence",
    "default_theme": "infra_tech",
    "priority": 1,
    "difficulty": "advanced",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "the_innovators",
    "reading_sequence": 35,
    "title": "The Innovators",
    "author": "Walter Isaacson",
    "edition": null,
    "domain": "Science, technology and artificial intelligence",
    "default_theme": "infra_tech",
    "priority": 2,
    "difficulty": "foundational",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "the_beginning_of_infinity",
    "reading_sequence": 36,
    "title": "The Beginning of Infinity",
    "author": "David Deutsch",
    "edition": null,
    "domain": "Science, technology and artificial intelligence",
    "default_theme": "infra_tech",
    "priority": 1,
    "difficulty": "advanced",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "life_3_0",
    "reading_sequence": 37,
    "title": "Life 3.0",
    "author": "Max Tegmark",
    "edition": null,
    "domain": "Science, technology and artificial intelligence",
    "default_theme": "infra_tech",
    "priority": 2,
    "difficulty": "intermediate",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "the_structure_of_scientific_revolutions",
    "reading_sequence": 38,
    "title": "The Structure of Scientific Revolutions",
    "author": "Thomas S. Kuhn",
    "edition": null,
    "domain": "Science, technology and artificial intelligence",
    "default_theme": "infra_tech",
    "priority": 1,
    "difficulty": "advanced",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "memos_from_the_chairman",
    "reading_sequence": 39,
    "title": "Memos from the Chairman",
    "author": "Alan C. Greenberg",
    "edition": null,
    "domain": "Hidden Shelf — uncommon and high-leverage knowledge",
    "default_theme": "policy_power",
    "priority": 2,
    "difficulty": "intermediate",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "the_book_of_five_rings",
    "reading_sequence": 40,
    "title": "The Book of Five Rings",
    "author": "Miyamoto Musashi",
    "edition": null,
    "domain": "Hidden Shelf — uncommon and high-leverage knowledge",
    "default_theme": "mindset_agency",
    "priority": 1,
    "difficulty": "intermediate",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "the_craft_of_power",
    "reading_sequence": 41,
    "title": "The Craft of Power",
    "author": "R. G. H. Siu",
    "edition": null,
    "domain": "Hidden Shelf — uncommon and high-leverage knowledge",
    "default_theme": "policy_power",
    "priority": 2,
    "difficulty": "advanced",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "the_logic_of_political_survival",
    "reading_sequence": 42,
    "title": "The Logic of Political Survival",
    "author": "Bruce Bueno de Mesquita et al.",
    "edition": null,
    "domain": "Hidden Shelf — uncommon and high-leverage knowledge",
    "default_theme": "policy_power",
    "priority": 2,
    "difficulty": "advanced",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "the_federalist_papers",
    "reading_sequence": 43,
    "title": "The Federalist Papers",
    "author": "Alexander Hamilton, James Madison and John Jay",
    "edition": null,
    "domain": "Hidden Shelf — uncommon and high-leverage knowledge",
    "default_theme": "policy_power",
    "priority": 2,
    "difficulty": "advanced",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "essays_montaigne",
    "reading_sequence": 44,
    "title": "Essays",
    "author": "Michel de Montaigne",
    "edition": null,
    "domain": "Hidden Shelf — uncommon and high-leverage knowledge",
    "default_theme": "mindset_agency",
    "priority": 2,
    "difficulty": "advanced",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "the_lessons_of_the_masters",
    "reading_sequence": 45,
    "title": "The Lessons of the Masters",
    "author": "George Steiner",
    "edition": null,
    "domain": "Hidden Shelf — uncommon and high-leverage knowledge",
    "default_theme": "mindset_agency",
    "priority": 2,
    "difficulty": "advanced",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "arthashastra",
    "reading_sequence": 46,
    "title": "Arthashastra",
    "author": "Kautilya",
    "edition": null,
    "domain": "Hidden Shelf — uncommon and high-leverage knowledge",
    "default_theme": "policy_power",
    "priority": 1,
    "difficulty": "advanced",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "beyond_good_and_evil",
    "reading_sequence": 47,
    "title": "Beyond Good and Evil",
    "author": "Friedrich Nietzsche",
    "edition": null,
    "domain": "Hidden Shelf — uncommon and high-leverage knowledge",
    "default_theme": "mindset_agency",
    "priority": 2,
    "difficulty": "advanced",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "the_genealogy_of_morals",
    "reading_sequence": 48,
    "title": "The Genealogy of Morals",
    "author": "Friedrich Nietzsche",
    "edition": null,
    "domain": "Hidden Shelf — uncommon and high-leverage knowledge",
    "default_theme": "mindset_agency",
    "priority": 2,
    "difficulty": "advanced",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "the_box",
    "reading_sequence": 49,
    "title": "The Box",
    "author": "Marc Levinson",
    "edition": null,
    "domain": "Hidden Shelf — uncommon and high-leverage knowledge",
    "default_theme": "policy_power",
    "priority": 2,
    "difficulty": "intermediate",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  },
  {
    "id": "the_thirty_six_stratagems",
    "reading_sequence": 50,
    "title": "The Thirty-Six Stratagems",
    "author": "Traditional Chinese strategic text",
    "edition": null,
    "domain": "Hidden Shelf — uncommon and high-leverage knowledge",
    "default_theme": "policy_power",
    "priority": 1,
    "difficulty": "foundational",
    "prerequisites": [],
    "learning_objectives": [],
    "chapter_count": null,
    "chapters": [],
    "lifecycle_stage": "candidate",
    "selection_status": "candidate"
  }
];

const BOOK_TIME_RANGES = [
  "0:00-0:06", "0:06-0:30", "0:30-0:58", "0:58-1:26", "1:26-1:54",
  "1:54-2:22", "2:22-2:50", "2:50-3:18", "3:18-3:46", "3:46-4:10",
  "4:10-4:22", "4:22-4:30",
];

const BOOK_STAGE_TRANSITIONS = {
  candidate: ["selected", "mapped", "archived"],
  selected: ["mapped", "in_progress", "archived"],
  mapped: ["in_progress", "completed", "archived"],
  in_progress: ["completed", "mapped", "archived"],
  completed: ["archived", "in_progress"],
  archived: ["candidate", "selected"],
};

function transitionBookLifecycle(book, targetStage) {
  if (!book || typeof book !== "object") return book;
  const target = String(targetStage || "").toLowerCase();
  if (!BOOK_LIFECYCLE_STAGES.includes(target)) return book;
  const current = BOOK_LIFECYCLE_STAGES.includes(String(book.lifecycle_stage || "").toLowerCase())
    ? String(book.lifecycle_stage).toLowerCase()
    : "candidate";
  if (current === target) return book;
  const allowed = BOOK_STAGE_TRANSITIONS[current] || [];
  if (!allowed.includes(target)) return book;
  return {
    ...book,
    lifecycle_stage: target,
    selection_status: target === "candidate" ? "candidate" : (target === "archived" ? "archived" : target),
  };
}

function matchDomainLabel(rawDomain) {
  const low = String(rawDomain || "").trim().toLowerCase();
  if (!low) return BOOK_DOMAINS[0];
  const exact = BOOK_DOMAINS.find((d) => d.toLowerCase() === low);
  if (exact) return exact;
  if (/(hidden|uncommon|shelf|classic|philosophy|stratagem|arthashastra)/.test(low)) return BOOK_DOMAINS[5];
  if (/(science|tech|ai|artificial|physics|computing)/.test(low)) return BOOK_DOMAINS[4];
  if (/(psych|behav|bias|habit|mindset|mental)/.test(low)) return BOOK_DOMAINS[3];
  if (/(wealth|invest|financ|money|capital|market)/.test(low)) return BOOK_DOMAINS[2];
  if (/(power|strateg|leader|statecraft|war|politic|polic)/.test(low)) return BOOK_DOMAINS[1];
  return BOOK_DOMAINS[0];
}

function getDefaultBookTheme(book) {
  if (book?.default_theme && VISUAL_THEMES[book.default_theme]) return book.default_theme;
  return BOOK_DEFAULT_THEME_BY_DOMAIN[book?.domain] || "mindset_agency";
}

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
  const cloneDefault = () => structuredClone(DEFAULT_BOOK_SYLLABUS);
  if (!env?.VIDEO_DRAFTS) return cloneDefault();
  try {
    const raw = await env.VIDEO_DRAFTS.get("book_syllabus");
    if (raw) {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed) && parsed.length > 0) return parsed;
    }
    const seeded = cloneDefault();
    if (seeded.length > 0) {
      await env.VIDEO_DRAFTS.put("book_syllabus", JSON.stringify(seeded));
    }
    return seeded;
  } catch {
    return cloneDefault();
  }
}

async function updateBookInSyllabus(env, bookId, updaterFn) {
  if (!env?.VIDEO_DRAFTS || !bookId) return null;
  const books = await loadBookSyllabus(env);
  const idx = books.findIndex((b) => String(b?.id || "") === String(bookId));
  if (idx === -1) return null;
  const updated = updaterFn(books[idx]);
  if (!updated) return books[idx];
  books[idx] = updated;
  await env.VIDEO_DRAFTS.put("book_syllabus", JSON.stringify(books));
  return updated;
}

const BOOK_CURSOR_KV_KEY = "book_studio_cursor";

async function loadBookCursor(env) {
  try {
    let raw = await env.VIDEO_DRAFTS.get(BOOK_CURSOR_KV_KEY);
    if (!raw) {
      // Seamless read fallback from legacy key name
      raw = await env.VIDEO_DRAFTS.get("book_cursor");
    }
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
  const safeCursor = {
    book_index: Math.max(0, Number.parseInt(cursor?.book_index ?? 0, 10) || 0),
    chapter_index: Math.max(1, Number.parseInt(cursor?.chapter_index ?? 1, 10) || 1),
    completed_books: Array.isArray(cursor?.completed_books) ? cursor.completed_books : [],
  };
  await env.VIDEO_DRAFTS.put(BOOK_CURSOR_KV_KEY, JSON.stringify(safeCursor));
  return safeCursor;
}

function getSyllabusBookNumber(book, fallbackIndex = 0) {
  const seq = Number(book?.reading_sequence);
  return Number.isFinite(seq) && seq > 0 ? Math.floor(seq) : (fallbackIndex + 1);
}

function findSyllabusBookByNumber(num, books = []) {
  const n = Number.parseInt(String(num), 10);
  if (!Number.isFinite(n) || n < 1 || !Array.isArray(books) || !books.length) return { book: null, index: -1 };
  const seqIdx = books.findIndex((b) => Number(b?.reading_sequence) === n);
  if (seqIdx >= 0) return { book: books[seqIdx], index: seqIdx };
  if (n <= books.length) return { book: books[n - 1], index: n - 1 };
  return { book: null, index: -1 };
}

function parseBookCommandTarget(rawText, books = []) {
  let rem = String(rawText || "").trim();
  if (!rem) return null;
  let explicitChapter = null;
  const chTail = rem.match(/\s+(?:chapter|ch\.?)\s*#?\s*(\d{1,3})\s*$/i);
  if (chTail) {
    explicitChapter = Math.max(1, Number.parseInt(chTail[1], 10) || 1);
    rem = rem.slice(0, chTail.index).trim();
  } else {
    const chAny = rem.match(/\b(?:chapter|ch\.?)\s*#?\s*(\d{1,3})\b/i);
    if (chAny) {
      explicitChapter = Math.max(1, Number.parseInt(chAny[1], 10) || 1);
      rem = `${rem.slice(0, chAny.index)} ${rem.slice(chAny.index + chAny[0].length)}`.replace(/\s{2,}/g, " ").trim();
    }
  }
  rem = rem.replace(/^book\s+/i, "").replace(/^[#]+/, "").trim();
  const numOnly = rem.match(/^(\d{1,4})$/);
  if (numOnly) {
    const num = Number.parseInt(numOnly[1], 10);
    const hit = findSyllabusBookByNumber(num, books);
    return {
      is_number: true,
      book_number: num,
      book_index: hit.index,
      matched_syllabus_id: hit.book?.id || null,
      book_title: hit.book?.title || "",
      author: hit.book?.author || "",
      chapter_number: explicitChapter || 1,
      out_of_range: !hit.book,
      is_custom: false,
      raw_query: String(rawText || "").trim(),
    };
  }
  let parsedTitle = rem;
  let parsedAuthor = "";
  const byMatch = rem.match(/^(.+?)\s+by\s+(.+)$/i);
  if (byMatch) {
    parsedTitle = byMatch[1].trim();
    parsedAuthor = byMatch[2].trim();
  } else {
    const dashMatch = rem.match(/^(.+?)\s+[—–-]\s+(.+)$/);
    if (dashMatch && dashMatch[2].trim().split(/\s+/).length <= 5) {
      parsedTitle = dashMatch[1].trim();
      parsedAuthor = dashMatch[2].trim();
    }
  }
  const matchedBook = matchBookInSyllabus(parsedTitle, books) || matchBookInSyllabus(rem, books);
  if (matchedBook) {
    const mIdx = books.findIndex((b) => b?.id === matchedBook.id);
    return {
      is_number: false,
      book_number: getSyllabusBookNumber(matchedBook, mIdx >= 0 ? mIdx : 0),
      book_index: mIdx,
      matched_syllabus_id: matchedBook.id,
      book_title: matchedBook.title,
      author: matchedBook.author || parsedAuthor || "",
      chapter_number: explicitChapter || 1,
      out_of_range: false,
      is_custom: false,
      raw_query: String(rawText || "").trim(),
    };
  }
  return {
    is_number: false,
    book_number: null,
    book_index: -1,
    matched_syllabus_id: null,
    book_title: parsedTitle.replace(/^["']+|["']+$/g, "").trim().slice(0, 140),
    author: parsedAuthor.replace(/^["']+|["']+$/g, "").trim().slice(0, 100) || "Unverified Author",
    chapter_number: explicitChapter || 1,
    out_of_range: false,
    is_custom: true,
    raw_query: String(rawText || "").trim(),
  };
}

function formatBooksStatusReply(books = [], cur = { book_index: 0, chapter_index: 1, completed_books: [] }, todayCount = 0) {
  if (!Array.isArray(books) || !books.length) {
    return "Book Studio syllabus is empty. Add a book naturally or via:\nAdd book: Title | Author | ChapterCount | Domain";
  }
  const idx = Math.max(0, Math.min(cur.book_index || 0, books.length - 1));
  const active = books[idx];
  const bookNum = getSyllabusBookNumber(active, idx);
  const chLabel = active?.chapter_count ? `Ch ${cur.chapter_index}/${active.chapter_count}` : `Ch ${cur.chapter_index}`;
  const upcoming = books.slice(idx + 1, idx + 4).map((b, off) => {
    const n = getSyllabusBookNumber(b, idx + 1 + off);
    return `• #${n} "${b.title}" — ${b.author}`;
  });
  return [
    "THE HIDDEN LIBRARY — BOOK STUDIO (16:9 · 180-270s · 0 Tavily)",
    `Syllabus: ${books.length} books · Completed: ${(cur.completed_books || []).length}`,
    `Today's Book Activity: ${todayCount} chapter(s) generated today`,
    `Active: #${bookNum} "${active.title}" by ${active.author} — ${chLabel} [${active.lifecycle_stage || "selected"}]`,
    ...(upcoming.length ? ["", "Next 3 upcoming:", ...upcoming] : ["", "End of syllabus reached."]),
    "",
    "Controls: /library · /library <book # or name> [ch N] · /skip_chapter · /skip_book · /set_book <book> [ch N] · /books · /book_log",
  ].join("\n");
}

async function setBookCursorToTarget(env, rawQuery) {
  const [books, cur] = await Promise.all([loadBookSyllabus(env), loadBookCursor(env)]);
  if (!books.length) return { ok: false, message: "Book Studio syllabus is empty." };
  const parsed = parseBookCommandTarget(rawQuery, books);
  if (!parsed) {
    return { ok: false, message: "Usage: /set_book <book # or title> [ch <N>]" };
  }
  if (parsed.out_of_range) {
    return { ok: false, message: `Book #${parsed.book_number} is out of range (1-${books.length}). Use /books to check the syllabus.` };
  }
  if (parsed.book_index < 0 || !parsed.matched_syllabus_id) {
    return {
      ok: false,
      message: `"${parsed.book_title}" is not in the ${books.length}-book syllabus. Use /library ${parsed.raw_query} to run it on-demand without moving the queue.`,
    };
  }
  const targetBook = books[parsed.book_index];
  const chCount = Number(targetBook?.chapter_count) > 0 ? Number(targetBook.chapter_count) : null;
  const requestedCh = Math.max(1, Number.parseInt(String(parsed.chapter_number || 1), 10) || 1);
  const clampedCh = chCount !== null ? Math.min(requestedCh, chCount) : requestedCh;
  const nextCur = await saveBookCursor(env, {
    book_index: parsed.book_index,
    chapter_index: clampedCh,
    completed_books: cur.completed_books || [],
  });
  return {
    ok: true,
    cursor: nextCur,
    book: targetBook,
    book_number: getSyllabusBookNumber(targetBook, parsed.book_index),
    chapter_clamped: chCount !== null && requestedCh > chCount,
  };
}

async function advanceBookCursor(env, { skipBook = false } = {}) {
  const [books, cur] = await Promise.all([loadBookSyllabus(env), loadBookCursor(env)]);
  if (!books.length) return { cursor: cur, activeBook: null, book_index: 0, book_number: 0, rolled: false, at_end: true };
  const idx = Math.max(0, Math.min(cur.book_index, books.length - 1));
  const book = books[idx];
  const chCount = Number(book?.chapter_count) > 0 ? Number(book.chapter_count) : null;
  const shouldRoll = skipBook || (chCount !== null && cur.chapter_index >= chCount);
  if (shouldRoll) {
    const completed = [...new Set([...(cur.completed_books || []), book?.id].filter(Boolean))];
    const atEnd = idx + 1 >= books.length;
    const nextIdx = atEnd ? books.length - 1 : idx + 1;
    const nextBooks = books.map((b, i) => {
      if (i === idx) return transitionBookLifecycle(b, "completed");
      if (!atEnd && i === nextIdx && b?.lifecycle_stage === "candidate") return transitionBookLifecycle(b, "selected");
      return b;
    });
    if (env?.VIDEO_DRAFTS) {
      await env.VIDEO_DRAFTS.put("book_syllabus", JSON.stringify(nextBooks));
    }
    const nextCur = await saveBookCursor(env, { book_index: nextIdx, chapter_index: 1, completed_books: completed });
    const nextBook = nextBooks[nextIdx] || null;
    return {
      cursor: nextCur,
      activeBook: nextBook,
      book_index: nextIdx,
      book_number: nextBook ? getSyllabusBookNumber(nextBook, nextIdx) : 0,
      rolled: true,
      at_end: atEnd,
    };
  }
  const nextBooks = books.map((b, i) => (i === idx && ["candidate", "selected", "mapped"].includes(b?.lifecycle_stage)
    ? transitionBookLifecycle(b, "in_progress")
    : b));
  if (env?.VIDEO_DRAFTS) {
    await env.VIDEO_DRAFTS.put("book_syllabus", JSON.stringify(nextBooks));
  }
  const nextCur = await saveBookCursor(env, { ...cur, book_index: idx, chapter_index: cur.chapter_index + 1 });
  return {
    cursor: nextCur,
    activeBook: nextBooks[idx],
    book_index: idx,
    book_number: getSyllabusBookNumber(nextBooks[idx], idx),
    rolled: false,
    at_end: false,
  };
}

function normalizeMatchToken(s) {
  return String(s || "").toLowerCase().replace(/[^a-z0-9\s]+/g, " ").replace(/\s+/g, " ").trim();
}

function matchBookInSyllabus(text, books = []) {
  const normText = normalizeMatchToken(text);
  if (!normText || !Array.isArray(books) || !books.length) return null;
  const scored = [];
  for (const b of books) {
    const normTitle = normalizeMatchToken(b?.title);
    if (!normTitle) continue;
    // Exact full title word-boundary match (skip ultra-generic 1-word titles like "essays" unless author or explicit match)
    if (normTitle === "essays") {
      if (normText.includes("montaigne") && normText.includes("essays")) scored.push({ book: b, score: 100 });
      continue;
    }
    if (normTitle === "influence") {
      if (/\binfluence\b/.test(normText) && /(cialdini|book|chapter|ch\s*\d|summary|psych)/.test(normText)) {
        scored.push({ book: b, score: 90 });
      }
      continue;
    }
    if (normTitle === "the box") {
      if (/\bthe box\b/.test(normText) && /(levinson|container|shipping|book|chapter|ch\s*\d|summary)/.test(normText)) {
        scored.push({ book: b, score: 92 });
      }
      continue;
    }
    if (normTitle === "the goal") {
      if (/\bthe goal\b/.test(normText) && /(goldratt|bottleneck|theory of constraints|book|chapter|ch\s*\d|summary)/.test(normText)) {
        scored.push({ book: b, score: 92 });
      }
      continue;
    }
    const reTitle = new RegExp(`(?:^|\\s)${normTitle.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?:\\s|$)`);
    if (reTitle.test(normText)) {
      scored.push({ book: b, score: 50 + normTitle.length });
      continue;
    }
    const normNoThe = normTitle.replace(/^the\s+/, "");
    if (normNoThe.length >= 7) {
      const reShort = new RegExp(`(?:^|\\s)${normNoThe.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?:\\s|$)`);
      if (reShort.test(normText)) {
        scored.push({ book: b, score: 35 + normNoThe.length });
      }
    }
  }
  scored.sort((a, b) => b.score - a.score);
  return scored[0]?.book || null;
}

function extractVisualLookHint(text) {
  const low = String(text || "").toLowerCase();
  const patterns = [
    [/\b(dark\s+espresso|espresso\s+ochre|espresso|terracotta|ochre|warm\s+studio)\b/, "mindset_agency"],
    [/\b(dossier\s+parchment|parchment\s+look|parchment|dossier\s+look|stone\s+parchment|legal\s+dossier)\b/, "policy_power"],
    [/\b(light\s+newspaper|newspaper\s+look|newsprint|broadsheet|editorial\s+news(?:print)?)\b/, "editorial_news"],
    [/\b(slate\s+tech|slate\s+blueprint|blueprint|tech\s+diagram|navy\s+slate|infra\s+tech)\b/, "infra_tech"],
    [/\b(emerald\s+finance|emerald\s+capital|emerald\s+look|finance\s+look|ledger\s+look|forest\s+emerald)\b/, "markets_capital"],
  ];
  for (const [re, themeId] of patterns) {
    if (re.test(low)) return themeId;
  }
  const m = low.match(/\b(?:look|style|aesthetic|mood|theme)\s*(?:should\s+be|as|in|:)?\s*["']?([a-z0-9 \-]{4,48})["']?/);
  if (m && !/^(the|this|that|my|our|your|is|it)$/i.test(m[1].trim())) {
    const resolved = VISUAL_THEMES[m[1].trim()] ? m[1].trim() : null;
    if (resolved) return resolved;
    for (const [id, data] of Object.entries(VISUAL_THEMES)) {
      if (data.aliases.some((a) => m[1].includes(a))) return id;
    }
  }
  return "";
}

function hasExplicitCombineIntent(text) {
  return /\b(combine|merge|connect|link|tie|mix|blend)\s+(?:it\s+|this\s+)?with\s+(?:the\s+|my\s+)?(?:active|current|today'?s|latest|previous)?\s*(?:news|draft|reel|story)\b/i.test(String(text || ""));
}

function classifyNichePrompt(text, syllabus = []) {
  const t = String(text || "").trim();
  const low = t.toLowerCase();
  // 1. Explicit niche declarations win immediately
  if (/\b(?:automation\s+edge|the\s+automation\s+edge|niche\s*1)\b/i.test(t)) {
    return { niche: "automation_edge", explicit: true, reason: "explicit_niche_1" };
  }
  if (/\b(?:capital\s+code|the\s+capital\s+code|niche\s*2)\b/i.test(t)) {
    return { niche: "capital_code", explicit: true, reason: "explicit_niche_2" };
  }
  if (/\b(?:hidden\s+library|the\s+hidden\s+library|niche\s*3|book\s+studio|book\s+video|book\s+chapter|book\s+summary)\b/i.test(t)) {
    return { niche: "hidden_library", explicit: true, reason: "explicit_niche_3" };
  }
  // 2. Book / chapter / psychology / philosophy syllabus signals -> hidden_library
  if (matchBookInSyllabus(t, syllabus)) {
    return { niche: "hidden_library", explicit: false, reason: "syllabus_match" };
  }
  if (/\b(?:chapter\s+\d+|ch\.?\s*\d+|from\s+(?:the\s+)?book|raw\s+book\s+notes|book\s+breakdown|machiavelli|sun\s+tzu|kahneman|peter\s+thiel|charlie\s+munger|kautilya|clausewitz|stoicism|philosophy\s+of|mental\s+model|cognitive\s+bias|psychology\s+of|robert\s+greene|morgan\s+housel|benjamin\s+graham|cialdini|nietzsche|montaigne)\b/i.test(low)) {
    return { niche: "hidden_library", explicit: false, reason: "book_psychology_signal" };
  }
  // 3. Economics / policy / AI business model signals -> capital_code (checked BEFORE generic 'ai'!)
  if (/\b(?:makes?\s+money|business\s+model|monetiz|revenue|margin|unit\s+economics|valuation|rbi\b|sebi\b|fed\b|sec\b|m&a\b|merger|acquisition|ipo\b|tariff|inflation|bond|yield|gdp|fiscal|monetary|policy\s+shift|interest\s+rate|capital\s+allocation|earnings|profit|crore|lakh|billion[- ]dollar|stock\s+market|wealth|pricing\s+power|economics|economy|bank\s+rate|rupee|dollar)\b/i.test(low)) {
    return { niche: "capital_code", explicit: false, reason: "capital_economics_signal" };
  }
  // 4. AI tools / agents / workflows / automation / open-source / robotics -> automation_edge
  if (/\b(?:ai\s+tool|ai\s+agent|agentic|workflow|automate|automation|n8n|zapier|make\.com|open[- ]?source|self[- ]?host|mcp\b|prompt|coding\s+tool|copilot|cursor\b|claude\b|llm\b|api\b|cli\b|python\s+script|no[- ]?code|robotics|robot\b|local\s+model|free\s+tool|zero[- ]?cost|cloud\s+tool|browser\s+agent|voice\s+agent|saas\s+demo|productivity\s+hack)\b/i.test(low)) {
    return { niche: "automation_edge", explicit: false, reason: "automation_tool_signal" };
  }
  // Default fallback for current-event/general prompt without explicit book cues
  return { niche: "capital_code", explicit: false, reason: "default_analytical" };
}

function shouldCheckFreeformBookRouter(text, syllabus = []) {
  const t = String(text || "").trim();
  if (!t || t.startsWith("/")) return false;
  const cls = classifyNichePrompt(t, syllabus);
  if (cls.explicit && cls.niche !== "hidden_library") return false;
  if (cls.niche === "hidden_library") return true;
  return false;
}

async function parseFreeformBookPrompt(env, userText, syllabus = [], currentDraft = null) {
  const t = String(userText || "").trim();
  const matchedBook = matchBookInSyllabus(t, syllabus);
  const chNumMatch = t.match(/\b(?:chapter|ch\.?)\s*#?\s*(\d{1,3})\b/i);
  const chapterNum = chNumMatch ? Number.parseInt(chNumMatch[1], 10) : null;
  const lookOverride = extractVisualLookHint(t);
  const langOverride = /\b(?:in\s+)?english(?:\s+only|\s+language|\s+mode)?\b/i.test(t)
    ? "english"
    : (/\b(?:in\s+)?hinglish\b/i.test(t) ? "hinglish" : null);
  const explicitCombine = hasExplicitCombineIntent(t);

  const isQueueCue = /\b(?:queue|add|save|bookmark)\s+(?:this\s+|the\s+)?book\b|\bto\s+(?:my\s+|the\s+)?(?:reading\s+list|book\s+queue|syllabus)\b/i.test(t)
    && !/\b(?:draft|make|create|generate|write|summarize|explain|now|today)\b/i.test(t);

  const rawPrompt = `You are the Free-Form Dual-Mode Prompt Router for Engine 1 v5.3.
Parse the owner's casual Telegram message into STRICT JSON ONLY — no markdown, no pipe syntax required.

Known Syllabus IDs (partial match ok): ${JSON.stringify((syllabus || []).slice(0, 50).map((b) => ({ id: b.id, title: b.title, author: b.author })))}
Active draft kind (DO NOT inherit unless user explicitly asks to combine!): ${currentDraft?.content_kind || "none"}

Return STRICT JSON with EXACTLY these keys:
{
  "intent": "draft_book_now | queue_book | tweak_active | pillar_research",
  "niche": "hidden_library | capital_code | automation_edge",
  "book_title": "...",
  "author": "...",
  "chapter_number": null,
  "chapter_title": null,
  "raw_context": "...",
  "visual_look_override": "...",
  "special_instructions": "...",
  "language_override": null,
  "matched_syllabus_id": null,
  "combine_with_active_draft": false
}

Routing rules:
- If the user asks for a book or chapter breakdown/summary/video (even right after a news draft!), set intent="draft_book_now" and combine_with_active_draft=false unless they explicitly ask to merge with the active news draft.
- If the user only wants to add/queue a book to the syllabus without drafting now, set intent="queue_book".
- If the user wants to tweak the active draft without switching to a new book or new news topic, set intent="tweak_active".
- If the user asks for a news/current-event/pillar topic (NOT a book), set intent="pillar_research".
- Preserve any pasted personal notes, excerpts, or summary text verbatim inside raw_context.
- Extract any custom aesthetic/look/color/theme direction into visual_look_override (e.g. "dark espresso documentary look", "dossier parchment look", "light newspaper look", "slate tech diagram style", "emerald finance look").
- Extract editorial recommendations, pacing preferences, or custom hook/CTA angles into special_instructions.
- language_override must be "hinglish", "english", or null.
- Never invent chapter titles not mentioned or known.

User message:
"""${t.slice(0, 3200)}"""`;

  let parsed = null;
  if (env?.GEMINI_API_KEY) {
    try {
      parsed = await callGeminiJson(env, rawPrompt, { mode: "fast", maxOutputTokens: 2048 });
    } catch (err) {
      logError("parseFreeformBookPrompt gemini fallback", err);
    }
  }

  const allowedIntents = new Set(["draft_book_now", "queue_book", "tweak_active", "pillar_research"]);
  const llmIntent = allowedIntents.has(parsed?.intent) ? parsed.intent : null;
  const fallbackIntent = matchedBook || chNumMatch
    ? (isQueueCue ? "queue_book" : "draft_book_now")
    : "pillar_research";
  const intent = llmIntent || fallbackIntent;

  // Deterministic syllabus re-match & combine safety lock
  const bookTitle = String(parsed?.book_title || matchedBook?.title || "").trim().slice(0, 160);
  const reMatched = (parsed?.matched_syllabus_id
    ? (syllabus || []).find((b) => b.id === parsed.matched_syllabus_id)
    : null)
    || matchedBook
    || (bookTitle ? matchBookInSyllabus(bookTitle, syllabus) : null);

  const author = String(parsed?.author || reMatched?.author || "").trim().slice(0, 120);
  const parsedCh = Number.isFinite(Number(parsed?.chapter_number)) && Number(parsed?.chapter_number) > 0
    ? Number.parseInt(String(parsed.chapter_number), 10)
    : chapterNum;
  const parsedChTitle = typeof parsed?.chapter_title === "string" && parsed.chapter_title.trim()
    ? parsed.chapter_title.trim().slice(0, 160)
    : null;
  const resolvedLang = ["hinglish", "english"].includes(String(parsed?.language_override || "").toLowerCase())
    ? String(parsed.language_override).toLowerCase()
    : langOverride;

  // Keep pasted context if LLM left it empty and prompt is substantive (>140 chars or multiline)
  let rawContext = String(parsed?.raw_context || "").trim().slice(0, 3200);
  if (!rawContext && (t.length > 140 || t.includes("\n"))) {
    rawContext = t.slice(0, 3200);
  }
  const visualLookOverride = String(parsed?.visual_look_override || lookOverride || "").trim().slice(0, 180);
  const specialInstructions = String(parsed?.special_instructions || "").trim().slice(0, 1200);

  return {
    intent,
    book_title: reMatched?.title || bookTitle,
    author: reMatched?.author || author,
    chapter_number: parsedCh,
    chapter_title: parsedChTitle,
    raw_context: rawContext,
    visual_look_override: visualLookOverride,
    special_instructions: specialInstructions,
    language_override: resolvedLang,
    matched_syllabus_id: reMatched?.id || null,
    // HARD ISOLATION GUARD: only true when user text explicitly requested merging with active draft!
    combine_with_active_draft: Boolean(explicitCombine),
  };
}

async function dispatchBookChapterJob(env, origin, {
  book,
  chapterNumber = 1,
  chapterTitle = null,
  rawContext = "",
  visualLookOverride = "",
  specialInstructions = "",
  languageOverride = null,
  combineWithActiveDraft = false,
  activeDraftContext = null,
  isScheduled = false,
  advancesCursor = false,
  cursorAlreadyAdvanced = false,
  triggerSource = "extra_syllabus_chapter",
  forceWebLookup = false,
  tavilyCreditsBudget = 0,
} = {}) {
  let masterMap = null;
  if (!book?.is_custom_book && env?.VIDEO_DRAFTS) {
    try {
      const rawMap = await env.VIDEO_DRAFTS.get(`book_master_map:${book.id}`);
      masterMap = rawMap ? JSON.parse(rawMap) : null;
    } catch { masterMap = null; }
  }

  const pat = trimEnv(env.GITHUB_PAT);
  const owner = encodeURIComponent(trimEnv(env.GITHUB_OWNER));
  const repo = encodeURIComponent(trimEnv(env.GITHUB_REPO));
  if (!pat || !owner || !repo) {
    return { ok: false, message: "Book Studio requires GitHub Actions bindings (GITHUB_PAT/OWNER/REPO)." };
  }

  const resolvedTheme = visualLookOverride
    ? resolveVisualTheme(visualLookOverride, 2)
    : getDefaultBookTheme(book);
  const resolvedLang = languageOverride === "english" ? "english" : DEFAULT_LANGUAGE;
  const [personaMem, visualHist] = await Promise.all([
    loadPersonaMemory(env, "hidden_library"),
    loadVisualHistory(env, "hidden_library"),
  ]);
  const jobId = `bk_${formatIstDateKey()}_${crypto.randomUUID().slice(0, 6)}`;

  const jobObj = {
    job_id: jobId,
    mode: "book_chapter",
    creation_mode: "book_chapter",
    content_kind: "book_chapter",
    niche: "hidden_library",
    aspect: "16:9",
    resolution: "1920x1080",
    pillar_id: null,
    persona_profile: getNichePersona("hidden_library"),
    persona_memory: personaMem,
    visual_history: visualHist,
    format_archetype: selectFormatArchetype("hidden_library", personaMem),
    book,
    is_custom_book: Boolean(book?.is_custom_book),
    advances_cursor: Boolean(advancesCursor),
    cursor_already_advanced: Boolean(cursorAlreadyAdvanced),
    trigger_source: String(triggerSource || "extra_syllabus_chapter"),
    force_web_lookup: Boolean(forceWebLookup),
    tavily_credits_budget: Math.max(0, Number(tavilyCreditsBudget) || 0),
    target_duration_sec: { min: 180, max: 270, hard_cap: 285 },
    target_words: { min: 420, max: 650 },
    target_scenes: { min: 8, max: 12 },
    chapter_number: Math.max(1, Number(chapterNumber) || 1),
    chapter_title: chapterTitle || null,
    book_master_map: masterMap,
    raw_context: String(rawContext || "").slice(0, 3200),
    visual_look_override: String(visualLookOverride || "").slice(0, 180),
    resolved_theme: resolvedTheme,
    special_instructions: String(specialInstructions || "").slice(0, 1200),
    language: resolvedLang,
    language_override: languageOverride || null,
    combine_with_active_draft: Boolean(combineWithActiveDraft),
    // STRICT ISOLATION: never attach daytime news draft unless explicitly requested!
    active_draft_context: combineWithActiveDraft && activeDraftContext ? activeDraftContext : null,
    is_scheduled: Boolean(isScheduled),
    worker_origin: origin || "https://video.peacefulife0.workers.dev",
  };

  const payload = {
    event_type: "research_reel",
    client_payload: { job: jobObj },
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
  await appendBookDailyLog(env, {
    book_number: book?.is_custom_book ? null : (book?.reading_sequence || null),
    book_id: book?.id || "",
    book_title: book?.title || "Untitled Book",
    author: book?.author || "Unverified Author",
    chapter_number: jobObj.chapter_number,
    trigger_source: jobObj.trigger_source,
    aspect: "16:9",
    status: "dispatched",
    news_id: "",
  });
  return {
    ok: true,
    job_id: jobId,
    mode: "book_chapter",
    aspect: "16:9",
    tavily_credits_budget: jobObj.tavily_credits_budget,
    advances_cursor: jobObj.advances_cursor,
    cursor_already_advanced: jobObj.cursor_already_advanced,
    trigger_source: jobObj.trigger_source,
    is_custom_book: jobObj.is_custom_book,
    book_id: book.id,
    book_number: book.is_custom_book ? null : (book.reading_sequence || null),
    title: book.title,
    author: book.author,
    domain: book.domain,
    chapter_number: jobObj.chapter_number,
    chapter_title: jobObj.chapter_title,
    resolved_theme: resolvedTheme,
    language: resolvedLang,
    target_duration_sec: jobObj.target_duration_sec,
    status: resp.status,
  };
}

async function startNextBookChapterJob(env, origin, {
  overrideChapter = null,
  isScheduled = true,
  triggerSource = null,
} = {}) {
  const [books, cur] = await Promise.all([
    loadBookSyllabus(env),
    loadBookCursor(env),
  ]);
  if (!books.length) {
    return {
      ok: false,
      message:
        "9:00 PM Book Studio paused: book syllabus has no queued books.\n" +
        "Send any book prompt naturally or use:\nAdd book: Title | Author | ChapterCount | Domain",
    };
  }
  const safeIdx = Math.max(0, Math.min(cur.book_index, books.length - 1));
  const book = books[safeIdx];
  const chapterNumber = overrideChapter || cur.chapter_index || 1;
  const effTrigger = triggerSource || (isScheduled ? "scheduled_9pm" : "extra_syllabus_chapter");
  // Part 7: Single-source cursor advancement — NEVER advance on dispatch so failed jobs never skip chapters!
  return dispatchBookChapterJob(env, origin, {
    book,
    chapterNumber,
    isScheduled,
    advancesCursor: true,
    cursorAlreadyAdvanced: false,
    triggerSource: effTrigger,
    forceWebLookup: false,
    tavilyCreditsBudget: 0,
  });
}

async function startOnDemandBookChapterJob(env, origin, parsed, currentDraft = null, { mutateSyllabus = false, advancesCursor = false } = {}) {
  const books = await loadBookSyllabus(env);
  if (parsed?.out_of_range) {
    return {
      ok: false,
      message: `Book #${parsed.book_number} is out of range (1-${books.length}). Use /books to view the syllabus.`,
    };
  }
  let targetBook = null;
  if (parsed?.book_number) {
    const numHit = findSyllabusBookByNumber(parsed.book_number, books);
    if (!numHit.book) {
      return {
        ok: false,
        message: `Book #${parsed.book_number} is out of range (1-${books.length}). Use /books to view the syllabus.`,
      };
    }
    targetBook = numHit.book;
  }
  if (!targetBook && parsed?.matched_syllabus_id) {
    targetBook = books.find((b) => b.id === parsed.matched_syllabus_id) || null;
  }
  if (!targetBook && parsed?.book_title) {
    targetBook = matchBookInSyllabus(parsed.book_title, books);
  }
  if (!targetBook) {
    const cleanTitle = String(parsed?.book_title || "Untitled Book").trim().slice(0, 140);
    const cleanAuthor = String(parsed?.author || "Unverified Author").trim().slice(0, 100);
    const slug = `custom_${cleanTitle.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "").slice(0, 28) || "book"}_${crypto.randomUUID().slice(0, 4)}`;
    targetBook = {
      id: slug,
      reading_sequence: mutateSyllabus ? (books.length + 1) : null,
      title: cleanTitle,
      author: cleanAuthor,
      edition: null,
      domain: BOOK_DOMAINS[5] || BOOK_DOMAINS[0],
      default_theme: extractVisualLookHint(parsed?.visual_look_override) || "mindset_agency",
      priority: 1,
      difficulty: "intermediate",
      prerequisites: [],
      learning_objectives: [],
      chapter_count: null,
      chapters: parsed?.chapter_number && parsed?.chapter_title
        ? [{ number: parsed.chapter_number, title: parsed.chapter_title, key_concepts: [] }]
        : [],
      lifecycle_stage: "selected",
      selection_status: "selected",
      is_custom_book: !mutateSyllabus,
    };
    if (mutateSyllabus) {
      books.push(targetBook);
      if (env?.VIDEO_DRAFTS) {
        await env.VIDEO_DRAFTS.put("book_syllabus", JSON.stringify(books));
      }
    }
  } else if (mutateSyllabus && targetBook.lifecycle_stage === "candidate") {
    targetBook = await updateBookInSyllabus(env, targetBook.id, (b) => transitionBookLifecycle(b, "selected")) || targetBook;
  }

  const activeNewsCtx = parsed?.combine_with_active_draft && currentDraft
    ? {
      news_id: currentDraft.news_id,
      headline: currentDraft.editorial?.headline || "",
      summary: String(currentDraft.editorial?.summary || "").slice(0, 500),
    }
    : null;

  return dispatchBookChapterJob(env, origin, {
    book: targetBook,
    chapterNumber: Math.max(1, Number(parsed?.chapter_number) || 1),
    chapterTitle: parsed?.chapter_title || null,
    rawContext: parsed?.raw_context || "",
    visualLookOverride: parsed?.visual_look_override || "",
    specialInstructions: parsed?.special_instructions || "",
    languageOverride: parsed?.language_override || null,
    combineWithActiveDraft: Boolean(parsed?.combine_with_active_draft),
    activeDraftContext: activeNewsCtx,
    isScheduled: false,
    advancesCursor: Boolean(advancesCursor),
    triggerSource: "specific_book_demand",
    forceWebLookup: false,
    tavilyCreditsBudget: 0,
  });
}

function parseAddBookCommand(text) {
  const m = String(text || "").trim().match(/^(?:\/add_book|add\s+book)\s*[:\s]+(.+)$/i);
  if (!m) return null;
  const parts = m[1].split("|").map((x) => x.trim()).filter(Boolean);
  if (parts.length < 2) return null;
  const title = parts[0].slice(0, 140);
  const author = parts[1].slice(0, 100);
  const chParsed = parts[2] ? Number.parseInt(parts[2], 10) : NaN;
  const chapterCount = Number.isFinite(chParsed) && chParsed > 0 ? Math.min(80, chParsed) : null;
  const domain = matchDomainLabel(parts[3] || "");
  const slug = `${title.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "").slice(0, 28)}_${crypto.randomUUID().slice(0, 4)}`;
  return {
    id: slug,
    reading_sequence: 1,
    title,
    author,
    edition: null,
    domain,
    default_theme: BOOK_DEFAULT_THEME_BY_DOMAIN[domain] || "mindset_agency",
    priority: 1,
    difficulty: "intermediate",
    prerequisites: [],
    learning_objectives: [],
    chapter_count: chapterCount,
    chapters: [],
    lifecycle_stage: "selected",
    selection_status: "selected",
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
  const resolvedNiche = matchCur ? resolveNicheFromDraft(cur) : "unknown";
  const entry = {
    news_id: resolvedId,
    views: Math.max(0, Number(views) || 0),
    saves: Math.max(0, Number(saves) || 0),
    shares: Math.max(0, Number(shares) || 0),
    score: Math.max(0, Number(saves) || 0) * 3 + Math.max(0, Number(shares) || 0) * 4 + Math.round(Math.max(0, Number(views) || 0) / 100),
    niche: resolvedNiche,
    visual_theme: matchCur ? (cur.visual_theme || "infra_tech") : "unknown",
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
  const byNiche = {
    automation_edge: { count: 0, views: 0, saves: 0, shares: 0, score_sum: 0, avg_score: 0 },
    capital_code: { count: 0, views: 0, saves: 0, shares: 0, score_sum: 0, avg_score: 0 },
    hidden_library: { count: 0, views: 0, saves: 0, shares: 0, score_sum: 0, avg_score: 0 },
  };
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
    const nk = NICHES[e.niche]
      ? e.niche
      : (Number(e.pillar_id) === 1 ? "automation_edge" : (Number(e.pillar_id) === 2 ? "capital_code" : (Number(e.pillar_id) === 3 ? "hidden_library" : null)));
    if (nk && byNiche[nk]) {
      byNiche[nk].count += 1;
      byNiche[nk].views += Number(e.views) || 0;
      byNiche[nk].saves += Number(e.saves) || 0;
      byNiche[nk].shares += Number(e.shares) || 0;
      byNiche[nk].score_sum += Number(e.score) || 0;
      byNiche[nk].avg_score = Number((byNiche[nk].score_sum / byNiche[nk].count).toFixed(1));
    }
  }
  const topTheme = [...byTheme.entries()].sort((a, b) => (b[1].sum / b[1].n) - (a[1].sum / a[1].n))[0]?.[0] || null;
  const topPillar = [...byPillar.entries()].sort((a, b) => (b[1].sum / b[1].n) - (a[1].sum / a[1].n))[0]?.[0] || null;
  return {
    count: log.length,
    top_theme: topTheme,
    top_pillar: topPillar,
    top_hook: best?.hook_preview || "",
    by_niche: byNiche,
    hint: topTheme || topPillar
      ? `Audience signal (${log.length} tracked): top theme=${topTheme || "n/a"}, top niche=${topPillar ? PILLARS[topPillar - 1]?.niche || topPillar : "n/a"}, strong hook="${best?.hook_preview || ""}".`
      : "",
  };
}

function parseStatsCommand(text) {
  const clean = String(text || "").trim();
  if (/^\/?stats?$/i.test(clean)) return { summary_only: true };
  const m = clean.match(/^\/?stats?\s+(\S+)\s+(\d+)\s+(\d+)\s+(\d+)$/i);
  if (!m) return null;
  return {
    summary_only: false,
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
  const sceneMatch = t.match(/^(?:tweak|patch|fix|edit)\s+scene\s*([1-6])\s*[:\-]\s*(.+)$/i);
  if (sceneMatch) return { kind: "scene", patch_scenes: sceneMatch[1], instruction: sceneMatch[2].trim() };
  // v5.4: auto-map natural tweak phrases when user omits the "Tweak scene N:" prefix!
  const natScene = t.match(/^(?:please\s+)?(?:make|change|fix|edit|rewrite|shorten|sharpen|tighten|update|tweak|improve)\s+(?:scene|beat)\s*([1-6])\b[:\-\s]*(.+)$/i);
  if (natScene) return { kind: "scene", patch_scenes: natScene[1], instruction: natScene[2].trim() || t };
  if (/^(?:please\s+)?(?:sharpen|tighten|rewrite|fix|change|make)\s+(?:the\s+)?hook\b/i.test(t) && t.length < 180) {
    return { kind: "scene", patch_scenes: "1", instruction: t };
  }
  if (/^(?:please\s+)?(?:sharpen|tighten|rewrite|fix|change|shorten|update)\s+(?:the\s+)?(?:ending|cta|last\s+line|closing)\b/i.test(t) && t.length < 180) {
    return { kind: "scene", patch_scenes: "5", instruction: t };
  }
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

function detectOnDemandNicheCommand(userText) {
  const t = String(userText || "").trim();
  if (!t) return null;
  // Direct slash commands: /automation <topic>, /capital <topic>, /library [book/ch | reel <topic>]
  const slash = t.match(/^\/(automation|capital|library)(?:@\w+)?(?:\s+([\s\S]+))?$/i);
  if (slash) {
    const key = slash[1].toLowerCase();
    const topic = (slash[2] || "").trim();
    if (key === "library") {
      if (/^skip\s+chapter$/i.test(topic)) return { type: "SKIP_CHAPTER" };
      if (/^skip\s+book$/i.test(topic)) return { type: "SKIP_BOOK" };
      if (/^(?:status|progress|list)$/i.test(topic)) return { type: "BOOKS_STATUS" };
      const libSet = topic.match(/^set\s+([\s\S]+)$/i);
      if (libSet) return { type: "SET_BOOK", query: libSet[1].trim() };
      // Only route /library to MODE: topic (9:16) when user explicitly includes `reel` or `9:16`
      const wantReel = /\b(?:9\s*:\s*16|reel)\b/i.test(topic);
      const cleanTopic = wantReel
        ? topic.replace(/\b(?:9\s*:\s*16|reel)\b/gi, "").replace(/\s{2,}/g, " ").trim()
        : topic;
      return {
        type: "ON_DEMAND_NICHE",
        niche: "hidden_library",
        topic: cleanTopic,
        force_reel: wantReel,
        content_kind: wantReel ? "reel" : "book_chapter",
        mode: wantReel ? "topic" : "book_chapter",
        aspect: wantReel ? "9:16" : "16:9",
        tavily_credits_budget: wantReel ? 3 : 0,
        source: "slash",
      };
    }
    const nicheId = key === "automation" ? "automation_edge" : "capital_code";
    return {
      type: "ON_DEMAND_NICHE",
      niche: nicheId,
      topic,
      force_reel: false,
      content_kind: NICHES[nicheId].content_kind,
      mode: "topic",
      aspect: NICHES[nicheId].aspect,
      source: "slash",
    };
  }
  // Natural-language niche routing ("Make a Capital Code reel on...", "Automation Edge video on...", "Hidden Library video on...")
  const nl = t.match(/\b(?:make|create|draft|research|do|write|build)?\s*(?:a|an|the)?\s*(automation\s*edge|capital\s*code|hidden\s*library)\s*(?:reel|video|short|chapter|episode|deep[\s-]*dive)?\s*(?:on|about|for|covering|explaining|:)?\s*([\s\S]+)?$/i);
  if (nl) {
    const rawNiche = nl[1].toLowerCase().replace(/\s+/g, "_");
    const nicheId = NICHES[rawNiche] ? rawNiche : null;
    if (nicheId) {
      const rawTopic = String(nl[2] || "").trim();
      if (rawTopic.length >= 2) {
        const wantReel = nicheId === "hidden_library" && /\b(?:9\s*:\s*16|reel)\b/i.test(t);
        return {
          type: "ON_DEMAND_NICHE",
          niche: nicheId,
          topic: rawTopic,
          force_reel: wantReel,
          content_kind: wantReel ? "reel" : NICHES[nicheId].content_kind,
          mode: wantReel ? "topic" : (nicheId === "hidden_library" ? "book_chapter" : "topic"),
          aspect: wantReel ? "9:16" : NICHES[nicheId].aspect,
          tavily_credits_budget: nicheId === "hidden_library" && !wantReel ? 0 : 3,
          source: "natural",
        };
      }
    }
  }
  return null;
}

function quickCommandMatch(userText) {
  const t = userText.trim();
  const lower = t.toLowerCase();
  if (/^\/?start(?:@\w+)?$/i.test(t)) return { type: "START" };
  const onDemand = detectOnDemandNicheCommand(t);
  if (onDemand) return onDemand;
  if (/^(?:\/)?status\??$/i.test(t)) return { type: "STATUS" };
  if (/^\/?undo$/i.test(t)) return { type: "UNDO" };
  if (/^\/?(?:research|research\s+now)$/i.test(t)) return { type: "RESEARCH_NOW" };
  if (/^\/?generate$/i.test(t)) return { type: "APPROVE_VIDEO" };
  if (/^(?:\/books(?:@\w+)?|\/?book[_\s]+progress|\/?book[_\s]+status|\/?library[_\s]+status|show\s+books|which\s+book(?:\s+is\s+(?:next|active))?|what\s+book\s+am\s+i\s+on)\??$/i.test(t)) return { type: "BOOKS_STATUS" };
  const bookLogMatch = t.match(/^\/?book[_\s]+log(?:@\w+)?(?:\s+(\d{4}-\d{2}-\d{2}))?$/i);
  if (bookLogMatch) return { type: "BOOK_LOG", date_ist: bookLogMatch[1] || "" };
  if (/^\/slots(?:@\w+)?$/i.test(t)) return { type: "SLOTS_STATUS" };
  const runSlotSlash = t.match(/^\/run[_\s]+slot(?:@\w+)?\s+([a-z0-9_]+)$/i);
  if (runSlotSlash) return { type: "RUN_SLOT", slot_hint: runSlotSlash[1] };
  const runSlotNat = t.match(/^run\s+(?:today'?s\s+)?(9\s*am|3\s*pm|9\s*pm|automation(?:\s+edge)?|capital(?:\s+code)?|hidden\s+library|library)\s+slot(?:\s+(?:now|early))?$/i);
  if (runSlotNat) return { type: "RUN_SLOT", slot_hint: runSlotNat[1] };
  const cancelSlotSlash = t.match(/^\/cancel[_\s]+slot(?:@\w+)?\s+([a-z0-9_]+)$/i);
  if (cancelSlotSlash) return { type: "CANCEL_SLOT", slot_hint: cancelSlotSlash[1] };
  const uncancelSlotSlash = t.match(/^\/uncancel[_\s]+slot(?:@\w+)?\s+([a-z0-9_]+)$/i);
  if (uncancelSlotSlash) return { type: "UNCANCEL_SLOT", slot_hint: uncancelSlotSlash[1] };
  if (/^(?:\/skip_chapter(?:@\w+)?|skip\s+(?:this\s+|current\s+)?chapter)$/i.test(t)) return { type: "SKIP_CHAPTER" };
  if (/^(?:\/skip_book(?:@\w+)?|skip\s+(?:this\s+|current\s+)?book|move\s+to\s+next\s+book)$/i.test(t)) return { type: "SKIP_BOOK" };
  const setBookMatch = t.match(/^(?:\/set_book(?:@\w+)?|(?:set|switch|jump|move)\s+book(?:\s+to)?)\s+([\s\S]+)$/i);
  if (setBookMatch) return { type: "SET_BOOK", query: setBookMatch[1].trim() };
  if (/^\/?next[_\s]+chapter$/i.test(t)) return { type: "NEXT_CHAPTER" };
  if (/^\/?repeat[_\s]+chapter$/i.test(t)) return { type: "REPEAT_CHAPTER" };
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
    // Single idempotent approval-gated cursor progression for active-syllabus Book Studio episodes ONLY.
    const curRes = await advanceBookCursorOnceForDraft(env, currentDraft);
    const bookNote = curRes.note ? `\n${curRes.note}` : "";
    if (currentDraft.content_kind === "book_chapter") {
      await appendBookDailyLog(env, {
        book_number: currentDraft.is_custom_book ? null : (currentDraft.reading_sequence || null),
        book_id: currentDraft.book_id || "",
        book_title: currentDraft.book_title || "Book",
        author: currentDraft.book_author || "Author",
        chapter_number: currentDraft.chapter_number || 1,
        trigger_source: currentDraft.trigger_source || (currentDraft.advances_cursor ? "scheduled_9pm" : "specific_book_demand"),
        aspect: "16:9",
        status: "approved",
        news_id: currentDraft.news_id || "",
      });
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
  if (data.startsWith("niche_run:")) {
    const nicheId = data.slice("niche_run:".length);
    if (!NICHES[nicheId]) {
      await answer("Unknown niche");
      return;
    }
    const nObj = NICHES[nicheId];
    await answer(`Starting ${nObj.name}`);
    if (nicheId === "hidden_library") {
      const res = await startNextBookChapterJob(env, origin, { isScheduled: false });
      await sendTelegramText(
        env,
        res.ok
          ? `Book Studio (16:9 · 180-270s · 0 Tavily): drafting "${res.title}" by ${res.author} — Ch ${res.chapter_number}...`
          : res.message,
      );
      return;
    }
    const personaMem = await loadPersonaMemory(env, nicheId);
    await startResearchJob(env, {
      creation_mode: nObj.content_kind === "book_chapter" ? "book_chapter" : "pillar",
      content_kind: nObj.content_kind,
      niche: nicheId,
      pillar_id: nObj.pillar_id,
      visual_theme: nObj.default_theme,
      topic: null,
      user_instructions: "",
      source_urls: [],
      custom_script: "",
      script_mode: null,
      persona_profile: getNichePersona(nicheId),
      persona_memory: personaMem,
      origin,
      prefer_sync_fallback: true,
      is_scheduled: false,
    });
    await sendTelegramText(env, `On-demand ${nObj.name} (${nObj.persona_name} · ${nObj.aspect}) dispatched with isolated persona memory.`);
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
        `Engine 1 v6.0 — Verified Dark Systems is live (${BRAND_HANDLE}).\n\n` +
        "Schedule:\n" +
        "• 9:00 AM IST -> THE AUTOMATION EDGE (9:16 · infra_tech)\n" +
        "• 3:00 PM IST -> THE CAPITAL CODE (9:16 · markets_capital)\n" +
        "• 9:00 PM IST -> THE HIDDEN LIBRARY (16:9 Book Studio · 180-270s masterclass)\n\n" +
        `Default language: ${DEFAULT_LANGUAGE} (/hinglish or /english · Chai-Tapri Plain Hinglish)\n` +
        "On-demand niches: /automation <topic> · /capital <topic> · /library [book # or name] [ch N] · /library reel <topic>\n" +
        "Book controls: /books · /skip_chapter · /skip_book · /set_book <book> [ch N]\n" +
        "Themes: /theme (editorial_news · infra_tech · markets_capital · policy_power · mindset_agency)\n\n" +
        "Just type any natural prompt — auto-routes to the exact niche with strict isolation!\n" +
        "Controls: /research · /generate · /undo · /stats · /stats latest 1200 45 18 · /status", {
          reply_markup: {
            inline_keyboard: [[
              { text: "Automation Edge", callback_data: "niche_run:automation_edge" },
              { text: "Capital Code", callback_data: "niche_run:capital_code" },
              { text: "Hidden Library", callback_data: "niche_run:hidden_library" },
            ]],
          },
        });
      return;
    }

    if (direct?.type === "ON_DEMAND_NICHE") {
      const nObj = NICHES[direct.niche] || NICHES.automation_edge;
      const personaMem = await loadPersonaMemory(env, nObj.id);
      if (nObj.id === "hidden_library" && !direct.force_reel) {
        if (!direct.topic) {
          const res = await startNextBookChapterJob(env, origin, { isScheduled: false });
          await sendTelegramText(
            env,
            res.ok
              ? `Hidden Library Book Studio (16:9 · 180-270s · 0 Tavily): drafting "${res.title}" by ${res.author} — Ch ${res.chapter_number}...`
              : res.message,
          );
          return;
        }
        const syllabusList = await loadBookSyllabus(env);
        const parsedRef = parseBookCommandTarget(direct.topic, syllabusList);
        const rawCurDraft = await env.VIDEO_DRAFTS.get("current_draft");
        const curDraftObj = rawCurDraft ? (() => { try { return JSON.parse(rawCurDraft); } catch { return null; } })() : null;
        const res = await startOnDemandBookChapterJob(env, origin, parsedRef, curDraftObj, {
          mutateSyllabus: false,
          advancesCursor: false,
        });
        await sendTelegramText(
          env,
          res.ok
            ? `Book Studio on-demand (16:9 · 180-270s · 0 Tavily · cursor untouched):\n"${res.title}" by ${res.author} — Ch ${res.chapter_number}${res.is_custom_book ? " (custom book outside syllabus)" : ""}`
            : res.message,
        );
        return;
      }
      await sendTelegramText(
        env,
        `On-demand ${nObj.name} started (${nObj.persona_name} · ${direct.force_reel ? "9:16 Reel" : nObj.aspect} · isolated persona memory)...`,
      );
      await startResearchJob(env, {
        creation_mode: direct.topic ? "topic" : "pillar",
        content_kind: direct.force_reel ? "reel" : (direct.content_kind || nObj.content_kind),
        niche: nObj.id,
        pillar_id: nObj.pillar_id,
        visual_theme: nObj.default_theme,
        topic: direct.topic || null,
        user_instructions: direct.force_reel ? "Format explicitly requested as 9:16 vertical Reel using Hidden Library persona." : "",
        source_urls: extractUrlsFromText(direct.topic || ""),
        custom_script: "",
        script_mode: null,
        persona_profile: getNichePersona(nObj.id),
        persona_memory: personaMem,
        origin,
        prefer_sync_fallback: true,
        is_scheduled: false,
      });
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
      const chTxt = nextBook.chapter_count ? `${nextBook.chapter_count} chapters` : "TOC unverified";
      await sendTelegramText(env, `Book queued (#${books.length}): "${nextBook.title}" by ${nextBook.author} (${chTxt} · ${nextBook.domain}). Use /next_chapter or wait for 9 PM IST.`);
      return;
    }

    if (direct?.type === "BOOKS_STATUS" || direct?.type === "BOOK_PROGRESS") {
      const [books, cur, todayLog] = await Promise.all([loadBookSyllabus(env), loadBookCursor(env), loadBookDailyLog(env)]);
      await sendTelegramText(env, formatBooksStatusReply(books, cur, todayLog.chapters_today_count));
      return;
    }

    if (direct?.type === "BOOK_LOG") {
      const dateIst = direct.date_ist || formatIstDateKey();
      await sendTelegramText(env, await formatBookLogReply(env, dateIst));
      return;
    }

    if (direct?.type === "SLOTS_STATUS") {
      await sendTelegramText(env, await formatSlotsStatusReply(env));
      return;
    }

    if (direct?.type === "CANCEL_SLOT") {
      const def = resolveSlotDef(direct.slot_hint);
      if (!def) {
        await sendTelegramText(env, "Usage: /cancel_slot <9am|3pm|9pm>");
        return;
      }
      const dateIst = formatIstDateKey();
      await writeSlotLock(env, def.slot_id, {
        fulfilled_by: "cancelled",
        triggered_at_ist: formatIstTimestamp(),
        slot_id: def.slot_id,
        niche: def.niche,
      }, dateIst);
      await sendTelegramText(env, `Cancelled ${def.name} slot for today (${dateIst}). Today's ${def.time_label} cron will be skipped.`);
      return;
    }

    if (direct?.type === "UNCANCEL_SLOT") {
      const def = resolveSlotDef(direct.slot_hint);
      if (!def) {
        await sendTelegramText(env, "Usage: /uncancel_slot <9am|3pm|9pm>");
        return;
      }
      const dateIst = formatIstDateKey();
      await clearSlotLock(env, def.slot_id, dateIst);
      await sendTelegramText(env, `Restored ${def.name} slot for today (${dateIst}). The scheduled ${def.time_label} cron will run normally.`);
      return;
    }

    if (direct?.type === "RUN_SLOT") {
      const def = resolveSlotDef(direct.slot_hint);
      if (!def) {
        await sendTelegramText(env, "Usage: /run_slot <9am|3pm|9pm|automation|capital|library>");
        return;
      }
      const dateIst = formatIstDateKey();
      let jobId = `${dateIst}_${def.slot_id}_early`;
      if (def.niche === "hidden_library") {
        // Part 7: cursor advances strictly once on confirmed approval, never on dispatch!
        const res = await startNextBookChapterJob(env, origin, {
          isScheduled: false,
          triggerSource: "early_slot_9pm",
        });
        if (!res.ok) {
          await sendTelegramText(env, res.message);
          return;
        }
        jobId = res.job_id || jobId;
      } else {
        const jobRes = await startResearchJob(env, {
          creation_mode: "niche",
          niche: def.niche,
          pillar_id: def.pillar_id,
          visual_theme: NICHES[def.niche].default_theme,
          topic: null,
          user_instructions: "",
          source_urls: [],
          custom_script: "",
          script_mode: null,
          origin,
          prefer_sync_fallback: true,
          is_scheduled: false,
        });
        jobId = jobRes?.news_id || jobId;
      }
      await writeSlotLock(env, def.slot_id, {
        fulfilled_by: "early_manual",
        triggered_at_ist: formatIstTimestamp(),
        job_id: jobId,
        slot_id: def.slot_id,
        niche: def.niche,
      }, dateIst);
      await sendTelegramText(
        env,
        `Triggered ${def.name} slot early. Today's automatic ${def.time_label} cron for this slot is now cancelled.`,
      );
      return;
    }

    if (direct?.type === "SKIP_CHAPTER") {
      const adv = await advanceBookCursor(env, { skipBook: false });
      if (!adv.activeBook) {
        await sendTelegramText(env, "Book Studio syllabus is empty.");
        return;
      }
      const chLbl = adv.activeBook.chapter_count ? `Ch ${adv.cursor.chapter_index}/${adv.activeBook.chapter_count}` : `Ch ${adv.cursor.chapter_index}`;
      const prefix = adv.at_end
        ? "Already at end of syllabus — active:"
        : (adv.rolled ? "Chapter complete — rolled to next book:" : "Skipped chapter — now active:");
      await sendTelegramText(env, `${prefix}\n#${adv.book_number} "${adv.activeBook.title}" by ${adv.activeBook.author} — ${chLbl}. Send /library to draft.`);
      return;
    }

    if (direct?.type === "SET_BOOK") {
      const setRes = await setBookCursorToTarget(env, direct.query || "");
      if (!setRes.ok) {
        await sendTelegramText(env, setRes.message);
        return;
      }
      const chLbl = setRes.book.chapter_count ? `Ch ${setRes.cursor.chapter_index}/${setRes.book.chapter_count}` : `Ch ${setRes.cursor.chapter_index}`;
      const clampNote = setRes.chapter_clamped ? " (clamped to book chapter count)" : "";
      await sendTelegramText(
        env,
        `Syllabus cursor updated:\n#${setRes.book_number} "${setRes.book.title}" by ${setRes.book.author} — ${chLbl}${clampNote}.\nSend /library to draft now.`,
      );
      return;
    }

    if (direct?.type === "NEXT_CHAPTER") {
      const res = await startNextBookChapterJob(env, origin, { isScheduled: false });
      await sendTelegramText(env, res.ok ? `Drafting "${res.title}" by ${res.author} — Ch ${res.chapter_number} (16:9 · 180-270s masterclass · 0 Tavily)...` : res.message);
      return;
    }

    if (direct?.type === "REPEAT_CHAPTER") {
      // Part 7: Re-draft the most recently drafted/current book chapter with advances_cursor: false!
      const [rawCurDraft, rawLastBook] = env.VIDEO_DRAFTS
        ? await Promise.all([env.VIDEO_DRAFTS.get("current_draft"), env.VIDEO_DRAFTS.get("last_book_draft")])
        : [null, null];
      const curDraftObj = rawCurDraft ? (() => { try { return JSON.parse(rawCurDraft); } catch { return null; } })() : null;
      const lastBook = (rawLastBook ? (() => { try { return JSON.parse(rawLastBook); } catch { return null; } })() : null)
        || (curDraftObj?.content_kind === "book_chapter" ? curDraftObj : null);
      if (lastBook && (lastBook.book_title || lastBook.book_id)) {
        const books = await loadBookSyllabus(env);
        const targetBook = books.find((b) => b.id === lastBook.book_id) || {
          id: lastBook.book_id || "repeat_book",
          reading_sequence: lastBook.reading_sequence || null,
          title: lastBook.book_title || "Untitled Book",
          author: lastBook.book_author || "Unverified Author",
          domain: lastBook.domain || BOOK_DOMAINS[0],
          default_theme: lastBook.visual_theme || "mindset_agency",
          is_custom_book: Boolean(lastBook.is_custom_book),
          chapters: [],
        };
        const repRes = await dispatchBookChapterJob(env, origin, {
          book: targetBook,
          chapterNumber: Math.max(1, Number(lastBook.chapter_number) || 1),
          chapterTitle: lastBook.chapter_title || "",
          isScheduled: false,
          advancesCursor: false,
          cursorAlreadyAdvanced: false,
          triggerSource: "repeat_chapter",
          forceWebLookup: false,
          tavilyCreditsBudget: 0,
        });
        await sendTelegramText(
          env,
          repRes.ok
            ? `Re-drafting "${repRes.title}" by ${repRes.author} — Ch ${repRes.chapter_number} (16:9 · 180-270s · 0 Tavily · cursor unchanged)...`
            : repRes.message,
        );
        return;
      }
      const books = await loadBookSyllabus(env);
      const cur = await loadBookCursor(env);
      if (!books.length) {
        await sendTelegramText(env, "Book Studio syllabus is empty — nothing to repeat.");
        return;
      }
      const safeIdx = Math.max(0, Math.min(cur.book_index, books.length - 1));
      const repRes = await dispatchBookChapterJob(env, origin, {
        book: books[safeIdx],
        chapterNumber: Math.max(1, Number(cur.chapter_index) || 1),
        isScheduled: false,
        advancesCursor: false,
        cursorAlreadyAdvanced: false,
        triggerSource: "repeat_chapter",
        forceWebLookup: false,
        tavilyCreditsBudget: 0,
      });
      await sendTelegramText(
        env,
        repRes.ok
          ? `Re-drafting "${repRes.title}" by ${repRes.author} — Ch ${repRes.chapter_number} (16:9 · 180-270s · 0 Tavily · cursor unchanged)...`
          : repRes.message,
      );
      return;
    }

    if (direct?.type === "SKIP_BOOK" || direct?.type === "NEXT_BOOK") {
      const adv = await advanceBookCursor(env, { skipBook: true });
      if (!adv.activeBook) {
        await sendTelegramText(env, "No books in syllabus queue.");
        return;
      }
      const chLbl = adv.activeBook.chapter_count ? `Ch 1/${adv.activeBook.chapter_count}` : "Ch 1";
      const prefix = adv.at_end ? "Already at final syllabus book:" : "Moved to next book:";
      await sendTelegramText(env, `${prefix}\n#${adv.book_number} "${adv.activeBook.title}" by ${adv.activeBook.author} — ${chLbl}. Send /library to draft now.`);
      return;
    }

    if (direct?.type === "STATS") {
      if (direct.summary_only) {
        const perf = summarizePerfLog(await loadPerfLog(env));
        if (!perf) {
          await sendTelegramText(env, "No performance stats logged yet. Use: /stats latest <views> <saves> <shares>");
          return;
        }
        const rows = NICHE_IDS.map((id) => {
          const b = perf.by_niche[id];
          return `• ${NICHES[id].name}: ${b.count} logged · ${b.views} views · ${b.saves} saves · ${b.shares} shares (avg ${b.avg_score})`;
        });
        await sendTelegramText(env, [`PER-NICHE STATS (${perf.count} total)`, ...rows].join("\n"));
        return;
      }
      const saved = await appendPerfStat(env, direct);
      const perf = summarizePerfLog(await loadPerfLog(env));
      const nb = perf?.by_niche?.[saved.niche];
      await sendTelegramText(env,
        `Stats logged for ${saved.news_id} [${saved.niche}]: ${saved.views} views · ${saved.saves} saves · ${saved.shares} shares (theme=${saved.visual_theme}).\n` +
        (nb ? `${saved.niche} totals: ${nb.count} items · ${nb.views} views · avg score ${nb.avg_score}.\n` : "") +
        "Use /stats for full 3-niche breakdown or /status anytime.");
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
      const bookChLbl = activeBook?.chapter_count ? `Ch ${bookCur.chapter_index}/${activeBook.chapter_count}` : `Ch ${bookCur.chapter_index}`;
      const lines = [
        "ENGINE 1 v6.0 STATUS",
        "Schedule: 9 AM Automation Edge (9:16) · 3 PM Capital Code (9:16) · 9 PM Hidden Library (16:9)",
        `Book Studio: ${books.length} in syllabus · ${bookCur.completed_books.length} done` +
          (activeBook ? ` · "${activeBook.title}" ${bookChLbl}` : " · empty"),
        `Longform bridge queue: ${queue.length} pending`,
      ];
      if (perf) {
        const ae = perf.by_niche.automation_edge;
        const cc = perf.by_niche.capital_code;
        const hl = perf.by_niche.hidden_library;
        lines.push(
          `Stats (${perf.count}): AE=${ae.count} (avg ${ae.avg_score}) · CC=${cc.count} (avg ${cc.avg_score}) · HL=${hl.count} (avg ${hl.avg_score})`,
          `Top theme=${perf.top_theme || "n/a"}` + (perf.top_hook ? ` · best hook="${perf.top_hook}"` : ""),
        );
      }
      const patWarn = maybeGithubPatExpiryWarning();
      if (patWarn) lines.push("", patWarn);
      if (draft) {
        const isBookDraft = draft.content_kind === "book_chapter";
        lines.push(
          "",
          `Active draft (${isBookDraft ? "16:9 Book Studio" : "9:16 Reel"}): ${draft.editorial?.headline || "Untitled"}`,
          isBookDraft
            ? `${draft.book_title || "Book"} — ${draft.book_author || ""} · Ch ${draft.chapter_number || 1} · v${draft.lifecycle?.version || 1} · Theme: ${draft.visual_theme || "mindset_agency"} · Lang: ${draft.video_config?.language || DEFAULT_LANGUAGE}`
            : `Pillar ${draft.pillar_id || "?"} · v${draft.lifecycle?.version || 1} · Theme: ${draft.visual_theme || "editorial_news"} · Lang: ${draft.video_config?.language || DEFAULT_LANGUAGE}`,
          `Voice: ${draft.video_config?.voice_id || "default"}`,
          `Cover title: ${draft.cover_config?.title || "Pending"}`,
          'Reply naturally to tweak, "Switch theme to ...", or "Generate video" to render.',
        );
      } else {
        lines.push("", "No active draft yet. Send any book prompt, news topic, guided brief, or your own script anytime.");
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
      const visHistTheme = await loadVisualHistory(env, currentDraft.niche);
      currentDraft.cover_spec = selectDynamicCoverSpec(currentDraft, visHistTheme);
      currentDraft.cover_config = { ...(currentDraft.cover_config || {}), flux_prompt: currentDraft.cover_spec.flux_prompt };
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
      const expectedSc = Array.isArray(currentDraft.video_script) && currentDraft.video_script.length
        ? currentDraft.video_script.length
        : (currentDraft.content_kind === "book_chapter" ? 10 : 8);
      await sendTelegramText(env, `Applying 2-second patch (${direct.patch_scenes ? `scene ${direct.patch_scenes}` : direct.patch_range})...`);
      const editPrompt = `Apply ONLY this targeted tweak to the draft JSON and return the COMPLETE updated draft JSON (EXACTLY ${expectedSc} scenes, keep untouched scenes verbatim):
Tweak target: ${direct.patch_scenes ? `Scene ${direct.patch_scenes}` : `Time range ${direct.patch_range}`}
Instruction: ${direct.instruction}
Current draft: ${JSON.stringify(compactDraftForRouter(currentDraft))}`;
      const editedRaw = await callGeminiJson(env, editPrompt, { mode: "fast", maxOutputTokens: 8192 });
      const updated = normalizeDraft(editedRaw, currentDraft.research_sources || [], {
        pillarId: currentDraft.content_kind === "book_chapter" ? null : (currentDraft.pillar_id || 1),
        previousDraft: currentDraft,
        editNote: `${direct.kind} patch: ${direct.instruction}`,
        brandHandle: normalizeBrandHandle(trimEnv(env.BRAND_HANDLE)),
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

    // Free-form Dual-Mode Book Router (10s timeout guard so replies never stall/drop silently!)
    const syllabus = await loadBookSyllabus(env);
    if (shouldCheckFreeformBookRouter(userText, syllabus)) {
      let parsedBook = null;
      try {
        parsedBook = await withTimeout(parseFreeformBookPrompt(env, userText, syllabus, currentDraft), 10000, "book_router_timeout");
      } catch (err) {
        logError("book router timed out or failed", err);
        await sendTelegramText(env, "Book routing took too long just now — your active draft is safe. Try again in a moment (or use /next_chapter).");
        return;
      }
      if (parsedBook.intent === "draft_book_now" && parsedBook.book_title) {
        const res = await startOnDemandBookChapterJob(env, origin, parsedBook, currentDraft, { mutateSyllabus: false, advancesCursor: false });
        if (res.ok) {
          const overrideBits = [
            parsedBook.visual_look_override ? `Look: ${res.resolved_theme}` : "",
            parsedBook.language_override ? `Lang: ${res.language}` : "",
            parsedBook.raw_context ? "Custom context attached" : "",
            parsedBook.special_instructions ? "Custom instructions attached" : "",
          ].filter(Boolean).join(" · ");
          await sendTelegramText(
            env,
            `Hidden Library Book Studio started (isolated 16:9 · 180-270s · 0 Tavily):\n` +
            `"${res.title}" — ${res.author} · Chapter ${res.chapter_number}${res.chapter_title ? ` (${res.chapter_title})` : ""}\n` +
            `Domain: ${res.domain}` +
            (overrideBits ? `\n${overrideBits}` : "") +
            `\nActive news draft untouched (${parsedBook.combine_with_active_draft ? "merged per request" : "strictly isolated"}). ` +
            "You'll get the script preview + clean A4 Book Dossier PDF first — video renders only after you approve.",
          );
        } else {
          await sendTelegramText(env, res.message);
        }
        return;
      }
      if (parsedBook.intent === "queue_book" && parsedBook.book_title) {
        const existing = parsedBook.matched_syllabus_id
          ? syllabus.find((b) => b.id === parsedBook.matched_syllabus_id)
          : matchBookInSyllabus(parsedBook.book_title, syllabus);
        if (existing) {
          await updateBookInSyllabus(env, existing.id, (b) => transitionBookLifecycle(b, "selected"));
          await sendTelegramText(env, `"${existing.title}" by ${existing.author} is marked selected in the ${syllabus.length}-book syllabus (#${existing.reading_sequence} · ${existing.domain}). Send a chapter prompt anytime to draft it.`);
        } else {
          const slug = `${parsedBook.book_title.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "").slice(0, 28) || "book"}_${crypto.randomUUID().slice(0, 4)}`;
          const newBook = {
            id: slug,
            reading_sequence: syllabus.length + 1,
            title: parsedBook.book_title,
            author: parsedBook.author || "Unverified Author",
            edition: null,
            domain: BOOK_DOMAINS[0],
            default_theme: extractVisualLookHint(parsedBook.visual_look_override) || "mindset_agency",
            priority: 1,
            difficulty: "intermediate",
            prerequisites: [],
            learning_objectives: [],
            chapter_count: null,
            chapters: [],
            lifecycle_stage: "selected",
            selection_status: "selected",
          };
          syllabus.push(newBook);
          await env.VIDEO_DRAFTS.put("book_syllabus", JSON.stringify(syllabus));
          await sendTelegramText(env, `Book added & selected (#${syllabus.length}): "${newBook.title}" by ${newBook.author}.`);
        }
        return;
      }
      // If parsedBook.intent is tweak_active or pillar_research, fall through seamlessly!
    }

    // Conversational/command router with strict 10s guard (NEVER drops silently on slow Gemini!)
    let intent = null;
    try {
      intent = await withTimeout(interpretUserPrompt(env, userText, currentDraft), 10000, "router_timeout");
    } catch (err) {
      logError("interpretUserPrompt timed out or failed", err);
      const hint = currentDraft
        ? `Quick reply timed out (Gemini slow). Your draft "${currentDraft.editorial?.headline || "active"}" is safe! You can say "Tweak scene 1: ...", "Switch theme to ...", "Status", or "Generate video".`
        : "Quick reply timed out (Gemini slow). Try sending your topic again, or use /research, /next_chapter, or /status.";
      await sendTelegramText(env, hint);
      return;
    }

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

    // Handle all 3 On-Demand creation modes with strict One-Topic-One-Niche locking!
    if (["NEW_TOPIC", "GUIDED_TOPIC", "SCRIPT_VERBATIM", "SCRIPT_POLISH"].includes(intent.action)) {
      const nicheCls = classifyNichePrompt(userText, syllabus);
      const lockedNicheId = nicheCls.niche === "hidden_library" ? "capital_code" : nicheCls.niche;
      const lockedNiche = NICHES[lockedNicheId] || NICHES.capital_code;
      const selectedPillar = PILLARS[lockedNiche.pillar_id - 1];
      const lookOverride = extractVisualLookHint(userText);
      const urls = extractUrlsFromText(userText);
      const modeMap = {
        NEW_TOPIC: "topic",
        GUIDED_TOPIC: "guided",
        SCRIPT_VERBATIM: "script_verbatim",
        SCRIPT_POLISH: "script_polish",
      };
      const creationMode = modeMap[intent.action];
      const topicLabel = (intent.topic_query || userText).replace(/\s+/g, " ").slice(0, 70);

      const ackMap = {
        topic: `Deep research started on ${lockedNiche.name} (${lockedNiche.default_theme}): "${topicLabel}" — gathering web, video captions & primary sources (~1-3 min)...`,
        guided: `Guided deep research started on ${lockedNiche.name} (${lockedNiche.default_theme}) — following your angle & links (~1-3 min)...`,
        script_verbatim: `Locking your exact script verbatim on ${lockedNiche.name} — finding authentic cutouts & FLUX cover visual (~1 min)...`,
        script_polish: `Polishing your script on ${lockedNiche.name} (Plain Hinglish, keeping your ideas & voice) — fact-checking & cutouts (~1-2 min)...`,
      };
      await sendTelegramText(env, ackMap[creationMode]);

      await startResearchJob(env, {
        creation_mode: creationMode,
        niche: lockedNiche.id,
        pillar_id: selectedPillar.id,
        visual_theme: lookOverride || lockedNiche.default_theme,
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
        pillarId: currentDraft.content_kind === "book_chapter" ? null : (currentDraft.pillar_id || 1),
        previousDraft: currentDraft,
        editNote: intent.reply_summary || userText.slice(0, 140),
        brandHandle: normalizeBrandHandle(trimEnv(env.BRAND_HANDLE)),
      });

      const titleChanged = (
        String(updated.editorial?.headline || "").trim() !== String(currentDraft.editorial?.headline || "").trim()
        || String(updated.cover_config?.title || "").trim() !== String(currentDraft.cover_config?.title || "").trim()
      );
      if (titleChanged) {
        const visHistEdit = await loadVisualHistory(env, updated.niche);
        updated.cover_spec = selectDynamicCoverSpec({ ...updated, cover_spec: {} }, visHistEdit);
        updated.cover_config.flux_prompt = updated.cover_spec.flux_prompt;
      }
      // Regenerate FLUX cover only if cover prompt/title/visual meaningfully changed
      if (
        updated.cover_config.flux_prompt &&
        updated.cover_config.flux_prompt !== currentDraft.cover_config?.flux_prompt
      ) {
        const cover = await generateFluxCoverAsset(env, updated.news_id, updated.cover_config.flux_prompt, origin, updated.niche);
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

async function advanceBookCursorOnceForDraft(env, draft) {
  if (!draft || draft.content_kind !== "book_chapter") {
    return { advanced: false, note: "" };
  }
  if (draft.cursor_advanced === true) {
    return { advanced: false, note: "(Cursor already advanced for this chapter.)" };
  }
  if (draft.advances_cursor === false || draft.is_custom_book) {
    return { advanced: false, note: "(On-demand / repeat chapter — daily syllabus cursor unchanged.)" };
  }
  const adv = await advanceBookCursor(env, { skipBook: false });
  draft.cursor_advanced = true;
  if (env.VIDEO_DRAFTS) {
    await env.VIDEO_DRAFTS.put("current_draft", JSON.stringify(draft));
  }
  const note = adv.rolled
    ? (adv.at_end
      ? `Reached end of syllabus (stays at #${adv.book_number} "${adv.activeBook?.title || ""}" Ch 1).`
      : `Book complete! Next queued: #${adv.book_number} "${adv.activeBook?.title || ""}" Ch 1.`)
    : `Book Studio advanced to #${adv.book_number} "${adv.activeBook?.title || ""}" Chapter ${adv.cursor.chapter_index}.`;
  return { advanced: true, adv, note };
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
    const isBook = currentDraft.content_kind === "book_chapter";
    let bookCursorNote = "";
    if (isBook) {
      const curRes = await advanceBookCursorOnceForDraft(env, currentDraft);
      if (curRes.note) bookCursorNote = `\n${curRes.note}`;
      await appendBookDailyLog(env, {
        book_number: currentDraft.is_custom_book ? null : (currentDraft.reading_sequence || null),
        book_id: currentDraft.book_id || "",
        book_title: currentDraft.book_title || "Book",
        author: currentDraft.book_author || "Author",
        chapter_number: currentDraft.chapter_number || 1,
        trigger_source: currentDraft.trigger_source || (currentDraft.advances_cursor ? "scheduled_9pm" : "specific_book_demand"),
        aspect: "16:9",
        status: "approved_render",
        news_id: currentDraft.news_id || "",
      });
    }
    const fmtLabel = isBook ? "16:9 Book Video (1920x1080)" : "9:16 Reel (1080x1920)";
    const deliverDesc = isBook
      ? "Minimal Slot-3 delivery when finished: (1) Title, (2) 16:9 Cover JPG, (3) 16:9 Masterclass MP4 (180-270s)."
      : "You'll receive 3 clean messages when finished: (1) 1080p MP4 Reel, (2) 9:16 Cover JPG, (3) Copy-ready Publishing Pack.";
    await sendTelegramText(env,
      `Approved — rendering started on GitHub Actions (HTTP ${dispatch.status}).\n` +
      `Title: ${currentDraft.editorial?.headline || "Untitled"}\n` +
      `Format: ${fmtLabel} · v${currentDraft.lifecycle?.version || 1}\n` +
      `Voice: ${VOICE_PRESETS[currentDraft.video_config?.voice_id] || currentDraft.video_config?.voice_id}\n` +
      `Payload: ${Math.round(dispatch.payload_bytes / 1024)} KB · FLUX cover: ${currentDraft.cover_config?.cover_asset_url ? "ready" : "fallback"}${bookCursorNote}\n\n` +
      deliverDesc);
  } catch (error) {
    logError("github render dispatch failed", error);
    const detail = sanitizeError(error, 260);
    await sendTelegramText(env,
      `GitHub render dispatch failed — NO workflow run started.\nDetail: ${detail}\nCheck your GitHub PAT (Actions/Contents RW) and render_video.yml, then reply "Generate video" again.`);
  }
}

async function interpretUserPrompt(env, userText, currentDraft) {
  const prompt = `${CREATOR_PERSONA_PROMPT}

You are the fast natural-language command router for Engine 1 v5.3 (3-Niche Media Ecosystem).
Return STRICT JSON only with keys:
action, niche, pillar_id, topic_query, instructions, custom_script, reply_summary, updated_draft.

Niches (strict One-Topic-One-Niche isolation):
- automation_edge (pillar_id: 1): AI tools, agents, autonomous workflows, automation, open-source/zero-cost tools, robotics.
- capital_code (pillar_id: 2): Indian/global economics, how an AI company makes money, RBI/SEBI/policy, unit economics, M&A, wealth.
- hidden_library (pillar_id: 3): Books, chapters, psychology, power, philosophy, mental models (handled by Book Studio).

Actions:
- NEW_TOPIC: User wants deep research on a fresh topic (e.g. "Automation Edge reel on n8n agents" or "Capital Code reel on how OpenAI makes money").
- GUIDED_TOPIC: User gives a topic PLUS specific angle, tone, target audience, or URLs to follow (e.g. "Make a Reel on X, argue Y angle, use [link]").
- SCRIPT_VERBATIM: User pasted their own script and wants exact words kept untouched ("use my exact script: ...").
- SCRIPT_POLISH: User pasted their own script and wants light tightening/polish/fact-check ("polish my script: ...").
- EDIT_DRAFT: User wants a text edit on the current draft (sharpen hook, tweak scene, switch voice, change cover title, toggle ambient audio). Return COMPLETE updated_draft JSON preserving all scenes and real source_id values!
  Supported voice_id values:
  * hi-IN-MadhurNeural (default Hinglish strategist)
  * en-IN-PrabhatNeural (Indian crisp)
  * en-US-AndrewMultilingualNeural (Indian-US crisp)
  * en-US-ChristopherNeural (deep US strategist)
- CURSOR_UPDATE: User wants to change the pillar queue cursor (pillar_id: 1, 2, or 3).
- APPROVE_VIDEO: ONLY when user explicitly commands video rendering right now.
- CHAT_OR_EXPLAIN: Questions, discussion, or unclear requests.

Rules:
- Avoid robotic AI clichés: ${BANNED_CLICHES.join(", ")}.
- CRITICAL: NEVER say "Triggering video render", "Rendering started", or claim a video was dispatched/rendered in reply_summary — the Worker sends its own verified status only after GitHub returns HTTP 204.
- Set updated_draft to null unless action is EDIT_DRAFT.
- niche: automation_edge | capital_code | hidden_library | null.
- pillar_id: 1 (Automation Edge), 2 (Capital Code), 3 (Hidden Library), or null.

User message: ${userText}
Current draft: ${JSON.stringify(currentDraft ? compactDraftForRouter(currentDraft) : null)}
JSON:`;
  const result = await callGeminiJson(env, prompt, { mode: "fast", maxOutputTokens: 8192 });
  const allowed = new Set([
    "NEW_TOPIC", "GUIDED_TOPIC", "SCRIPT_VERBATIM", "SCRIPT_POLISH",
    "EDIT_DRAFT", "CURSOR_UPDATE", "APPROVE_VIDEO", "CHAT_OR_EXPLAIN",
  ]);
  const rawNiche = String(result?.niche || "").trim().toLowerCase();
  return {
    action: allowed.has(result?.action) ? result.action : "CHAT_OR_EXPLAIN",
    niche: NICHES[rawNiche] ? rawNiche : null,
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
  const resolvedNiche = job.niche || resolveNicheById(null, job.pillar_id, job.content_kind).id;
  const [personaMem, visualHist] = await Promise.all([
    job.persona_memory ? Promise.resolve(job.persona_memory) : loadPersonaMemory(env, resolvedNiche),
    job.visual_history ? Promise.resolve(job.visual_history) : loadVisualHistory(env, resolvedNiche),
  ]);
  const personaProfile = job.persona_profile || getNichePersona(resolvedNiche);
  const payload = {
    event_type: "research_reel",
    client_payload: {
      job: {
        creation_mode: job.creation_mode,
        content_kind: job.content_kind || personaProfile?.content_kind || "reel",
        niche: resolvedNiche,
        pillar_id: job.pillar_id,
        visual_theme: job.visual_theme || personaProfile?.visual_world?.theme || "",
        persona_profile: personaProfile,
        persona_memory: personaMem,
        visual_history: visualHist,
        format_archetype: selectFormatArchetype(resolvedNiche, personaMem, job.format_archetype || ""),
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
  if (newsSignals || (["pillar", "niche"].includes(creationMode) && [1, 2].includes(Number(pillar?.id)))) {
    const tr = weekSignal ? "week" : "month";
    return { mode: "news", tavily_topic: "news", time_range: tr, filter_by_published_date: true, label: `Recency mode: News (fresh dated reporting · ${tr})` };
  }
  return { mode: "deep_research", tavily_topic: "general", time_range: null, filter_by_published_date: false, label: "Recency mode: Deep Research — foundational dates allowed" };
}

const MONTH_SHORT_JS = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const MONTH_MAP_JS = { jan: 1, january: 1, feb: 2, february: 2, mar: 3, march: 3, apr: 4, april: 4, may: 5, jun: 6, june: 6, jul: 7, july: 7, aug: 8, august: 8, sep: 9, sept: 9, september: 9, oct: 10, october: 10, nov: 11, november: 11, dec: 12, december: 12 };

function isBogusOrEpochDate(raw, url = "") {
  const s = String(raw || "").trim();
  if (!s) return true;
  if (/^(?:1\s+jan(?:uary)?\s+2000|2000[-/.]0?1[-/.]0?1|2001[-/.]0?1[-/.]0?1|1970[-/.]0?1[-/.]0?1|1\s+jan(?:uary)?\s+1970|1999[-/.]11[-/.]30|1999[-/.]0?1[-/.]0?1)$/i.test(s)) {
    return true;
  }
  const yrMatch = s.match(/\b(19\d{2}|20\d{2})\b/);
  if (!yrMatch) return false;
  const yr = Number.parseInt(yrMatch[1], 10);
  if (yr < 1990 || yr > maxValidPubYear()) return true;
  const host = publisherFromUrl(url).toLowerCase();
  if (/(instagram\.com)/.test(host) && yr < 2010) return true;
  if (/(twitter\.com|x\.com)/.test(host) && yr < 2006) return true;
  if (/(youtube\.com|youtu\.be)/.test(host) && yr < 2005) return true;
  if (/(tiktok\.com)/.test(host) && yr < 2016) return true;
  if (/(threads\.net)/.test(host) && yr < 2023) return true;
  if (/(substack\.com)/.test(host) && yr < 2017) return true;
  if (/(linkedin\.com)/.test(host) && yr < 2003) return true;
  return false;
}

function extractCleanDateFromText(raw, url = "") {
  const s = String(raw || "").trim();
  const maxYear = maxValidPubYear();
  if (!s || /^(date not provided|date unverified|user provided|video transcript|recent|none|null|na|n\/a)$/i.test(s)) return null;
  let candidate = null;
  let m = s.match(/\b(19\d{2}|20\d{2})[-/_.](\d{1,2})[-/_.](\d{1,2})\b/);
  if (m && +m[1] >= 1990 && +m[1] <= maxYear && +m[2] >= 1 && +m[2] <= 12 && +m[3] >= 1 && +m[3] <= 31) {
    candidate = `${+m[3]} ${MONTH_SHORT_JS[+m[2]]} ${m[1]}`;
  }
  if (!candidate) {
    m = s.match(/\b(\d{1,2})[- /\s]+(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)[- /\s,]+(19\d{2}|20\d{2})\b/i);
    if (m && +m[3] >= 1990 && +m[3] <= maxYear) {
      candidate = `${+m[1]} ${MONTH_SHORT_JS[MONTH_MAP_JS[m[2].toLowerCase()]]} ${m[3]}`;
    }
  }
  if (!candidate) {
    m = s.match(/\b(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)[- /\s,]+(19\d{2}|20\d{2})\b/i);
    if (m && +m[2] >= 1990 && +m[2] <= maxYear) {
      candidate = `${MONTH_SHORT_JS[MONTH_MAP_JS[m[1].toLowerCase()]]} ${m[2]}`;
    }
  }
  if (!candidate) {
    m = s.match(/(?:^|[^\d])(19\d{2}|20\d{2})[-/](0[1-9]|1[0-2])(?:[^\d]|$)/);
    if (m && +m[1] >= 1990 && +m[1] <= maxYear) {
      candidate = `${MONTH_SHORT_JS[+m[2]]} ${m[1]}`;
    }
  }
  if (!candidate) {
    m = s.match(/(?:^|[^\d])(20[0-2]\d)(0[1-9]|1[0-2])(?:[^\d]|$)/);
    if (m && +m[1] >= 1990 && +m[1] <= maxYear) {
      candidate = `${MONTH_SHORT_JS[+m[2]]} ${m[1]}`;
    }
  }
  if (!candidate || isBogusOrEpochDate(candidate, url)) return null;
  return candidate;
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
  const fromMeta = extractCleanDateFromText(rawDate, url);
  if (fromMeta) return fromMeta;
  const fromUrl = extractCleanDateFromText(url, url);
  if (fromUrl) return fromUrl;
  const ytPub = String(excerpt || "").match(/Published:\s*([0-9]{4}-[0-9]{2}-[0-9]{2})/i);
  if (ytPub) {
    const d = extractCleanDateFromText(ytPub[1], url);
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
  const resolvedNiche = resolveNicheById(job.niche, pillar.id, "reel");
  if (job.visual_theme && !rawDraft.visual_theme) rawDraft.visual_theme = job.visual_theme;
  return finalizeAndDeliverDraft(env, {
    draft: rawDraft,
    sources: combined,
    niche: resolvedNiche.id,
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
  const depth = options.searchDepth === "advanced" ? "advanced" : "basic";
  const payload = {
    api_key: apiKey,
    query: String(query || "").slice(0, 380),
    topic,
    search_depth: depth,
    max_results: Math.min(Math.max(Number(options.maxResults) || 6, 1), 10),
    include_answer: false,
    include_raw_content: options.includeRawContent === "markdown" ? "markdown" : Boolean(options.includeRawContent),
    include_published_date: options.includePublishedDate !== false,
    include_usage: options.includeUsage !== false,
  };
  if (Array.isArray(options.includeDomains) && options.includeDomains.length) {
    payload.include_domains = options.includeDomains;
  }
  if (Array.isArray(options.excludeDomains) && options.excludeDomains.length) {
    payload.exclude_domains = options.excludeDomains;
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
  if (response.status === 400 && (payload.filter_by_published_date || payload.include_raw_content === "markdown" || payload.include_published_date)) {
    delete payload.filter_by_published_date;
    if (payload.include_raw_content === "markdown") payload.include_raw_content = true;
    delete payload.include_published_date;
    response = await fetch("https://api.tavily.com/search", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(payload),
    });
  }
  if (!response.ok) throw new Error(`Tavily search failed (${response.status})`);
  const data = await response.json();
  const results = (data.results || []).filter((item) => item?.url && item?.title).map((item, idx) => {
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
      raw_content: item.raw_content ? String(item.raw_content).slice(0, 3000) : "",
    };
  });
  const usageCredits = Number(data?.usage?.credits) || (depth === "advanced" ? 2 : 1);
  return options.returnMeta ? { results, usage_credits: usageCredits } : results;
}

async function extractTavilyUrls(env, urls, options = {}) {
  const apiKey = trimEnv(env.TAVILY_API_KEY);
  const valid = urls.filter((u) => /^https?:\/\//i.test(u)).slice(0, 5);
  if (!valid.length) return options.returnMeta ? { results: [], usage_credits: 0 } : [];
  const response = await fetch("https://api.tavily.com/extract", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({
      api_key: apiKey,
      urls: valid,
      extract_depth: options.extractDepth === "advanced" ? "advanced" : "basic",
      include_usage: options.includeUsage !== false,
    }),
  });
  if (!response.ok) return options.returnMeta ? { results: [], usage_credits: 0 } : [];
  const data = await response.json();
  const results = (data.results || []).map((item) => ({
    url: String(item.url || ""),
    raw_content: String(item.raw_content || "").slice(0, 4500),
  }));
  const usageCredits = Number(data?.usage?.credits) || 1;
  return options.returnMeta ? { results, usage_credits: usageCredits } : results;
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
  const activeNicheId = pillar.niche || (pillar.id === 2 ? "capital_code" : "automation_edge");
  const activePersona = getNichePersona(activeNicheId);
  const activeFmt = selectFormatArchetype(activeNicheId, ctx.persona_memory || history);
  const verbatimRule = script_mode === "verbatim"
    ? `CRITICAL VERBATIM LOCK: Preserve the user's EXACT spoken words below inside video_script[].spoken_text (split neatly across 6-12 scenes <=142s, DO NOT rewrite or invent words!). Custom script: """${custom_script}"""`
    : (script_mode === "polish"
      ? `POLISH MODE: Keep the user's core ideas, voice, and structure across 6-12 dynamic scenes (50-142s, hard ceiling <=148.0s) and verify every claim. Custom script: """${custom_script}"""`
      : "Write an original Verified Dark Systems deep-dive script across **6-12 dynamic scenes** (`140-360+` spoken words, target `50-142s`, hard ceiling `<=148.0s`). Take the full room verified proof earns.");

  const scriptPrompt = `${CREATOR_PERSONA_PROMPT}
${formatIsolatedPersonaPrompt(activeNicheId)}
${VOICE_STYLE_CARD_HINT}

ACTIVE IDENTITY: ${pillar.short_name} — ${activePersona?.persona_name || pillar.tone_hint}
FORMAT ARCHETYPE: ${activeFmt}
PER-SCENE VOICE CUE (REQUIRED): set video_script[].voice_cue on every scene using one of: dark_hook | tension_drop | origin_reveal | proof_cold | leverage_punch | debate_cta.
RECENCY CONTEXT: ${recencyLabel} (current date: ${currentMonthYear()}). Label prior-year baselines explicitly.
ZERO AI CLICHÉS (${BANNED_CLICHES.join(", ")}).
4-BEAT SHADOW-TO-LEVERAGE ARC (9:16 Reel, dynamic 6-12 scenes, hard ceiling <= 148.0s):
- Beat 1 — The Illusion (0-5s): Attack the comfortable norm or surface narrative immediately (zero bulletin intros).
- Beat 2 — The Origin & Hidden Mechanism (middle scenes): Verified numbers, named entities, 2-4 real/ivory cutouts + 1 format card (${activeFmt}).
- Beat 3 — The Unseen Cost & Verified Counter-Reality: Who pays the bill, honestly reconciling counter-evidence strictly relevant to THIS topic ONLY.
- Beat 4 — The System-Cracking Lever & Blunt Debate: 1 concrete lever + Law Card + spoken "Neeche comment mein 1 word likho." + full 1-sentence PINNED COMMENT.

${verbatimRule}

AUDITED EVIDENCE: ${JSON.stringify(audit)}
SOURCES (use real source_id only!): ${JSON.stringify(sources)}

Return STRICT JSON:
{
  "domain": "${pillar.name}",
  "subdomain": "specific sub-angle",
  "category": "pillar_${pillar.id}",
  "mode": "Investigation",
  "format_archetype": "${activeFmt}",
  "event": { "title": "", "description": "", "event_date": "", "event_location": "Global/India", "entities": [], "geographic_scope": "" },
  "editorial": { "headline": "", "summary": "", "why_it_matters": "", "implications": [], "limitations": [], "future_outlook": "" },
  "cross_domain_chain": ["A", "B", "C", "Leverage"],
  "verification": {
    "verified_claims": [], "unverified_claims": [], "contradictions": [],
    "limitations_and_uncertainty": [], "confidence": "Medium — rationale", "review_required": true
  },
  "cover_config": {
    "title": "2-4 WORD BOLD TITLE",
    "accent_word": "1 word from title for niche-colored highlight",
    "tone_badge": "ice_blue|gold|antique_gold",
    "flux_prompt": "Macro editorial studio photograph (85mm lens, f/2.0 shallow depth of field), ONE bespoke tactile real-world physical object derived directly from THIS video's exact title and tension (never wheat, coins, or generic templates), dramatic directional rim light matching active niche palette (automation_edge: matte graphite/midnight-slate with cool cobalt rim light; capital_code: matte deep emerald/obsidian with warm platinum/gold rim light; hidden_library: matte obsidian/walnut with antique candlelight/bronze rim light), hero object edge-framed in lower-left, lower-right, or side third with clean matte dark negative space in center for typography, NO empty striped walls, NO flat grids, NO 90% pitch-black void, NO neon cyberpunk clutter, NO faces, NO text, NO letters, NO numbers, NO watermarks, vertical 9:16 composition"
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
      "voice_cue": "dark_hook|tension_drop|origin_reveal|proof_cold|leverage_punch|debate_cta",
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

const COVER_STUDIO_PALETTES = {
  automation_edge: {
    surface: "matte graphite and midnight-slate surface",
    rim: "cool cobalt and electric ice-blue directional studio rim light",
    accent_hex: "#38BDF8",
  },
  capital_code: {
    surface: "matte deep emerald and dark obsidian stone surface",
    rim: "restrained warm platinum and brushed-gold directional studio rim light",
    accent_hex: "#D4AF37",
  },
  hidden_library: {
    surface: "matte obsidian and dark walnut wood surface",
    rim: "warm antique candlelight and aged bronze directional studio rim light",
    accent_hex: "#C9A45C",
  },
};

function _titleHash(str) {
  let h = 2166136261;
  const s = String(str || "");
  for (let i = 0; i < s.length; i += 1) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return Math.abs(h >>> 0);
}

function deriveCoverHeroObject(title, contextText = "", nicheId = "automation_edge") {
  const combined = `${title || ""} ${contextText || ""}`.toLowerCase();
  const h = _titleHash(`${title || ""}|${nicheId}`);
  const placements = ["lower-right third", "lower-left third", "right side third", "left side third"];
  const placement = placements[h % placements.length];

  const rules = [
    [/\b(excel|sheet|spreadsheet|copy[- ]?paste|manual|workflow|automate|automation|task|hours?|time|schedule|cron|pipeline)\b/, [
      "macro brushed-steel interlocking gears beside a milled aluminum toggle lever",
      "precision CNC-machined matte-titanium stopwatch mechanism partially open with exposed steel springs",
      "heavy anodized-graphite mechanical relay switch paired with brushed stainless steel rods",
    ]],
    [/\b(fiber|fibre|optic|network|agent|cloud|server|api|code|terminal|llm|prompt|model|gpu|chip|silicon|wafer|data|software|app)\b/, [
      "macro translucent fiber-optic cable bundle tipped with cool refracted light points",
      "micro-etched raw silicon wafer die angled sharply on dark anodized aluminum",
      "machined matte-black server heatsink fins catching razor-thin directional rim light",
    ]],
    [/\b(robot|robotics|factory|hardware|drone|humanoid|actuator|sensor|manufacturing)\b/, [
      "articulated matte-titanium robotic joint piston with fine knurled steel rings",
      "precision harmonic-drive actuator gear resting on dark slate stone",
    ]],
    [/\b(prism|fracture|break|shatter|bubble|crash|trap|illusion|myth|risk|blind|error|mistake|fail|crisis|shock|disrupt)\b/, [
      "fractured smoked-glass optical prism splitting a single crisp studio beam",
      "cracked tempered architectural glass slab standing upright in directional rim light",
    ]],
    [/\b(bank|rbi|sebi|sec|fed|interest|rate|liquidity|vault|credit|loan|debt|deposit|lock|safe|policy|law|rule|regulation|court|circular|tax|tariff)\b/, [
      "heavy brushed-brass vault locking wheel showing fine machined grooves",
      "carved dark marble seal stamp resting beside thick folded cotton-rag ledger sheets",
      "machined steel padlock shackle illuminated along one crisp chamfered edge",
    ]],
    [/\b(margin|revenue|profit|price|pricing|valuation|equity|ipo|merger|m&a|acquisition|capital|market|economy|economic|wealth|money|billion|crore|fund|investor|earnings|unit)\b/, [
      "stacked matte-obsidian architectural ledger blocks balanced across a brushed platinum fulcrum",
      "precision brass balance scale beam holding a dark slate counterweight block",
      "tiered frosted-glass and dark-emerald architectural monolith bars catching subtle rim highlights",
    ]],
    [/\b(chess|power|strategy|war|statecraft|machiavelli|kautilya|sun\s+tzu|monopoly|zero\s+to\s+one|compete|competition|leverage|game|moat|outsider)\b/, [
      "weighted matte-bronze king chess piece casting a long crisp angled shadow",
      "sculpted dark obsidian rook piece beside a tarnished brass compass dial",
    ]],
    [/\b(mind|psychology|bias|habit|focus|attention|decision|think|thinking|brain|ego|patience|execution|calm|discipline|stoic|philosophy)\b/, [
      "open antique brass pocket-watch escapement showing crisp balance wheel geometry",
      "heavy smoked-quartz hourglass half-filled with fine matte charcoal sand",
    ]],
    [/\b(book|chapter|library|pages?|author|story|essay|history|letter|manuscript|note|archive)\b/, [
      "macro leather-bound hardcover spine corner with deckled cream page edges and aged brass bookmark",
      "stack of matte clothbound archival volumes with textured linen fibers catching warm rim light",
    ]],
  ];

  for (const [re, options] of rules) {
    if (re.test(combined)) {
      return { hero_object: options[h % options.length], placement };
    }
  }

  // Dynamic title-hashed fallback pool (never a single static object!)
  const poolByNiche = {
    automation_edge: [
      "machined anodized-aluminum rotary dial with subtle chamfered light edge",
      "precision brushed-steel caliper jaws resting on dark graphite plate",
      "bundled braided matte-black coaxial cables terminating in brushed steel connectors",
    ],
    capital_code: [
      "heavy brushed-platinum domino slab poised upright beside dark marble blocks",
      "architectural fluted obsidian column fragment lit along its carved ridges",
      "machined solid-brass drafting compass angled over dark emerald matte slate",
    ],
    hidden_library: [
      "vintage brass magnifying glass rim resting over textured linen-bound book edge",
      "weathered bronze astrolabe ring angled on dark walnut wood grain",
      "carved smoked-walnut chess knight positioned against textured parchment folds",
    ],
  };
  const pool = poolByNiche[nicheId] || poolByNiche.capital_code;
  return { hero_object: pool[h % pool.length], placement };
}

function buildDefaultFluxPrompt(draft) {
  const isBook = draft?.content_kind === "book_chapter";
  const nicheId = isBook
    ? "hidden_library"
    : resolveNicheById(draft?.niche, draft?.pillar_id || 1, "reel").id;
  const pal = COVER_STUDIO_PALETTES[nicheId] || COVER_STUDIO_PALETTES.capital_code;
  const titleSeed = isBook
    ? `${draft?.book_title || draft?.book_master_map?.title || ""} ${draft?.chapter_title || ""} ${draft?.cover_config?.title || ""}`
    : `${draft?.cover_config?.title || ""} ${draft?.editorial?.headline || ""}`;
  const tensionSeed = isBook
    ? `${draft?.narrative_trap || ""} ${draft?.domain || ""}`
    : `${draft?.narrative_trap || ""} ${draft?.editorial?.summary || ""} ${draft?.signal || ""}`;
  const { hero_object, placement } = deriveCoverHeroObject(titleSeed, tensionSeed, nicheId);
  const cleanSubject = String(titleSeed || draft?.domain || "editorial insight").replace(/\s+/g, " ").trim().slice(0, 72);
  const compClause = isBook
    ? `landscape 16:9 widescreen composition, hero object edge-framed in the right third leaving generous clean matte dark negative space across the left and center thirds for typography`
    : `vertical 9:16 composition, hero object edge-framed in the ${placement} leaving generous clean matte dark negative space across the center for typography`;

  return [
    `Macro editorial studio photograph inspired by "${cleanSubject}"`,
    `featuring ${hero_object}`,
    `shot on 85mm macro lens, shallow depth of field (f/2.0 soft bokeh), rich tactile real-world material textures`,
    `dramatic directional studio rim light (${pal.rim}) on a ${pal.surface}`,
    compClause,
    `STRICTLY NO empty striped walls, NO generic flat grids, NO 90% pitch-black void, NO neon cyberpunk clutter, NO faces, NO text, NO letters, NO numbers, NO watermarks`,
  ].join(", ");
}

async function generateFluxCoverAsset(env, newsId, fluxPrompt, origin, nicheId = "") {
  if (!env.AI || !env.VIDEO_DRAFTS) return null;
  try {
    const pal = COVER_STUDIO_PALETTES[nicheId] || COVER_STUDIO_PALETTES.capital_code;
    const cleanPrompt = `${String(fluxPrompt || "").slice(0, 900)}, 85mm macro editorial studio lighting, ${pal.rim}, ${pal.surface}, edge-framed composition with clean matte dark negative space for typography, NO empty striped walls, NO flat grids, NO 90% pitch-black void, NO neon cyberpunk clutter, NO faces, NO text, NO words, NO letters, NO numbers, NO logo, NO watermark`;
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
  const isBookPayload = String(payload.content_kind || payload.creation_mode || payload.draft?.content_kind || "").toLowerCase() === "book_chapter";
  const pillarId = isBookPayload ? null : ([1, 2, 3].includes(Number(payload.pillar_id)) ? Number(payload.pillar_id) : 1);
  const sources = Array.isArray(payload.sources) ? payload.sources : [];
  const newsId = `${new Date().toISOString().slice(0, 10)}_${crypto.randomUUID().slice(0, 8)}`;

  const draft = normalizeDraft(payload.draft || {}, sources, {
    pillarId,
    niche: payload.niche || payload.draft?.niche || (isBookPayload ? "hidden_library" : null),
    newsId,
    creationMode: isBookPayload ? "book_chapter" : (payload.creation_mode || "topic"),
    recencyMode: payload.recency_mode || payload.draft?.recency_mode || "deep_research",
    recencyLabel: payload.recency_label || payload.draft?.recency_label || "",
    runner: payload.runner || (isBookPayload ? "github_book_studio_v6.0" : "github_deep_research_v6.0"),
    brandHandle: normalizeBrandHandle(trimEnv(env.BRAND_HANDLE)),
  });
  draft.research_sources = sources;

  // Universal Dynamic Cover Spec + Per-Niche Anti-Repeat Visual History
  const visHist = await loadVisualHistory(env, draft.niche);
  const dynCoverSpec = selectDynamicCoverSpec(draft, visHist);
  draft.cover_spec = dynCoverSpec;
  draft.cover_config.flux_prompt = dynCoverSpec.flux_prompt;
  draft.cover_config.title = draft.cover_config.title || dynCoverSpec.hook_headline;

  // Generate minimalist FLUX background art on Cloudflare Workers AI ($0, 10k neurons/day)
  const cover = await generateFluxCoverAsset(
    env,
    draft.news_id,
    dynCoverSpec.flux_prompt || draft.cover_config.flux_prompt || buildDefaultFluxPrompt(draft),
    origin,
    draft.niche,
  );
  if (cover) {
    draft.cover_config.cover_asset_url = cover.url;
    draft.cover_config.cover_exp = cover.exp;
  }
  await appendVisualHistory(env, draft.niche, {
    layout_archetype: dynCoverSpec.layout_archetype,
    camera_angle: dynCoverSpec.camera_angle,
    focal_motif: dynCoverSpec.focal_subject,
    pexels_ids: Array.isArray(payload.pexels_ids_used) ? payload.pexels_ids_used : [],
  });
  if (isBookPayload) {
    await appendBookDailyLog(env, {
      book_number: draft.is_custom_book ? null : (draft.reading_sequence || null),
      book_id: draft.book_id || "",
      book_title: draft.book_title || "Book",
      author: draft.book_author || "Author",
      chapter_number: draft.chapter_number || 1,
      trigger_source: payload.trigger_source || draft.trigger_source || (draft.advances_cursor ? "scheduled_9pm" : "specific_book_demand"),
      aspect: "16:9",
      status: "generated",
      news_id: draft.news_id,
    });
  }

  // P1-13: Deterministic duplicate warning against recent story history (only for non-book Reels!)
  if (!isBookPayload) {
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
  }

  if (payload.book_master_map && payload.book_id && env.VIDEO_DRAFTS) {
    await env.VIDEO_DRAFTS.put(`book_master_map:${payload.book_id}`, JSON.stringify(payload.book_master_map));
    draft.book_master_map = payload.book_master_map;
  }
  if (isBookPayload && !draft.is_custom_book && (payload.book_id || draft.book_id) && env.VIDEO_DRAFTS) {
    const targetBookId = payload.book_id || draft.book_id;
    const updatedBook = await updateBookInSyllabus(env, targetBookId, (b) => {
      const mapped = b.lifecycle_stage === "candidate"
        ? transitionBookLifecycle(transitionBookLifecycle(b, "selected"), "mapped")
        : transitionBookLifecycle(b, "mapped");
      const inProg = transitionBookLifecycle(mapped, "in_progress");
      const nextChapters = Array.isArray(inProg.chapters) ? [...inProg.chapters] : [];
      const chMap = Array.isArray(payload.book_master_map?.chapter_map) ? payload.book_master_map.chapter_map : [];
      if (!nextChapters.length && chMap.length) {
        return {
          ...inProg,
          chapter_count: inProg.chapter_count || chMap.length,
          chapters: chMap.map((c) => ({ number: Number(c.number) || 1, title: String(c.title || ""), key_concepts: [] })),
        };
      }
      return inProg;
    });
    if (updatedBook) draft.lifecycle_stage = updatedBook.lifecycle_stage;
  }

  const prevRaw = await env.VIDEO_DRAFTS.get("current_draft");
  const prevObj = prevRaw ? (() => { try { return JSON.parse(prevRaw); } catch { return null; } })() : null;
  await saveCurrentDraftWithUndo(env, draft, prevObj);
  if (env.VIDEO_DRAFTS) {
    await appendPersonaMemory(env, draft.niche, {
      format_archetype: draft.format_archetype || "",
      hook_style: String(draft.video_script?.[0]?.on_screen_text || draft.editorial?.headline || "").slice(0, 60),
      music_track: draft.video_config?.music_track || "",
    });
  }
  if (isBookPayload && env.VIDEO_DRAFTS) {
    await env.VIDEO_DRAFTS.put("last_book_draft", JSON.stringify(draft));
  } else if (env.VIDEO_DRAFTS) {
    await env.VIDEO_DRAFTS.put("last_pillar_draft", JSON.stringify(draft));
    await appendStoryHistory(env, draft);
  }

  // Send Executive Scannable Card + styled A4 PDF
  const card = buildExecutiveCard(draft, { isUpdate: false });
  const pdf = buildBriefPdf(draft);
  await sendTelegramText(env, card);
  const pdfCaption = isBookPayload
    ? `Book Chapter Dossier PDF · ${draft.book_title || "Book Studio"} Ch ${draft.chapter_number || 1}\n` +
      (cover ? "FLUX 16:9 cover background generated & ready.\n" : "") +
      'Reply "Generate video" only when approved.'
    : `Research Dossier PDF · ${draft.niche_label || resolveNicheById(draft.niche, pillarId || 1, "reel").name} · ${draft.editorial.headline}\n` +
      (cover ? "FLUX 9:16 cover background generated & ready.\n" : "") +
      'Reply "Generate video" only when approved.';
  await sendTelegramPdf(env, pdf, buildDossierFilename(draft), pdfCaption);

  return {
    news_id: draft.news_id,
    content_kind: draft.content_kind,
    niche: draft.niche,
    pillar_id: draft.pillar_id,
    book_id: draft.book_id || null,
    chapter_number: draft.chapter_number || null,
    headline: draft.editorial.headline,
    sources_count: sources.length,
    cover_generated: Boolean(cover),
    runner: draft.metadata.runner,
  };
}

function trimCleanBoundary(text, maxLen = 360) {
  const s = String(text || "").replace(/\s+/g, " ").trim();
  if (!s || s.length <= maxLen) return s;
  const slice = s.slice(0, maxLen);
  const sentIdx = Math.max(slice.lastIndexOf(". "), slice.lastIndexOf("? "), slice.lastIndexOf("! "));
  if (sentIdx >= Math.floor(maxLen * 0.55)) return slice.slice(0, sentIdx + 1).trim();
  const wordIdx = slice.lastIndexOf(" ");
  if (wordIdx >= Math.floor(maxLen * 0.45)) return slice.slice(0, wordIdx).replace(/[,;:\-]+$/, "").trim();
  return slice.replace(/[,;:\-]+$/, "").trim();
}

function normalizeStringArray(value, limit = 16, maxLen = 360) {
  if (!Array.isArray(value)) return [];
  return value.slice(0, limit).map((v) => trimCleanBoundary(String(v ?? ""), maxLen)).filter(Boolean);
}

function extractLawCardFromScenes(scenes = []) {
  for (const sc of Array.isArray(scenes) ? scenes : []) {
    const exp = sc?.explainer;
    if (exp && typeof exp === "object" && String(exp.type || "").toLowerCase() === "law_card") {
      return {
        name: String(exp.name || "").trim(),
        rule: String(exp.rule || "").trim(),
        move: String(exp.execution_move_24h || "").trim(),
      };
    }
  }
  return null;
}

function isPacingOrVideoLeak(line) {
  const s = String(line || "").trim();
  if (!s) return true;
  return /(?:pacing\s+note|spoken\s+words?\s+may\s+run|may\s+run\s+over\s+\d+s|target\s+\d{2,3}\s*[-–]\s*\d{2,3}\s*words|\bscene\s*[1-6]\b|\bspoken_text\b|\btts_script\b|\bvisual_query\b|\bon_screen_text\b|\bflux_prompt\b)/i.test(s);
}

function deduplicateCaveats(items = []) {
  const out = [];
  const normList = [];
  const stop = new Set(["the", "and", "for", "with", "that", "from", "this", "are", "was", "has", "have", "not", "but", "into", "may", "can", "per"]);
  const tokenize = (str) => new Set((String(str || "").toLowerCase().match(/[a-z0-9]{3,}/g) || []).filter((w) => !stop.has(w)));
  for (const raw of Array.isArray(items) ? items : []) {
    const clean = String(raw || "").replace(/\s+/g, " ").trim();
    if (!clean || isPacingOrVideoLeak(clean)) continue;
    const norm = clean.toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
    if (!norm) continue;
    const toks = tokenize(norm);
    let isDup = false;
    for (const prev of normList) {
      if (prev.norm === norm || (prev.norm.length > 24 && norm.includes(prev.norm)) || (norm.length > 24 && prev.norm.includes(norm))) {
        isDup = true;
        break;
      }
      if (toks.size >= 4 && prev.toks.size >= 4) {
        let inter = 0;
        for (const t of toks) if (prev.toks.has(t)) inter += 1;
        const union = new Set([...toks, ...prev.toks]).size;
        if (union && (inter / union) >= 0.72) {
          isDup = true;
          break;
        }
      }
    }
    if (!isDup) {
      normList.push({ norm, toks });
      out.push(clean);
    }
  }
  return out;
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
    niche = null,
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

  const explicitKind = String(input.content_kind || previousDraft?.content_kind || creationMode || "").toLowerCase();
  const isBook = explicitKind === "book_chapter" || Boolean(input.book_id || input.book_title || previousDraft?.book_id);
  const resolvedPillarId = isBook
    ? null
    : ([1, 2, 3].includes(Number(input.pillar_id || previousDraft?.pillar_id || pillarId))
      ? Number(input.pillar_id || previousDraft?.pillar_id || pillarId)
      : 1);
  const pillar = isBook ? null : PILLARS[resolvedPillarId - 1];
  const nowIso = new Date().toISOString();

  const rawIncoming = Array.isArray(input.video_script) ? input.video_script : [];
  const incomingScenes = rawIncoming.slice(0, 12);
  if (isBook && (incomingScenes.length < 5 || incomingScenes.length > 12)) {
    throw new Error(`Book chapter draft must contain 5-12 scenes, got ${incomingScenes.length}`);
  }
  if (!isBook && (incomingScenes.length < 5 || incomingScenes.length > 12)) {
    throw new Error(`Reel draft must contain 6-12 scenes (or 5 legacy), got ${incomingScenes.length}`);
  }

  const sourceList = Array.isArray(sources) ? sources : [];
  const sourceById = new Map(sourceList.map((s) => [String(s.source_id), s]));
  const defaultRanges = isBook ? BOOK_TIME_RANGES : DEFAULT_TIME_RANGES;

  const normalizedScenes = incomingScenes.map((scene, index) => {
    const cutout = scene?.article_cutout || {};
    const reqId = String(cutout.source_id || "").trim();
    const src = reqId ? sourceById.get(reqId) : null;
    const srcKind = src ? classifySourceKind(src, resolvedRecencyMode) : "WEB";
    const srcHost = src ? publisherFromUrl(src.url || "").toLowerCase() : "";
    const isNonArticleCutout = Boolean(
      src && (
        srcKind === "VIDEO"
        || /(youtube\.com|youtu\.be|dev\.to|linkedin\.com|reddit\.com|quora\.com|medium\.com|github\.io|plainenglish\.io|facebook\.com|instagram\.com|x\.com|twitter\.com|tiktok\.com|threads\.net|substack\.com|maliktimes\.in|heynatively\.com|satpudametro\.com|murtimall\.com|papersadda\.com)/i.test(srcHost)
      ),
    );
    const showCutout = Boolean(src && cutout.show !== false && !isNonArticleCutout);
    const quote = normalizeExcerptText(String(cutout.highlight_quote || src?.excerpt || "")).slice(0, 280);
    const phrase = normalizeExcerptText(String(cutout.highlight_phrase || "")).slice(0, 100);
    const pubDate = src ? (
      src.published_date && !/^date not provided$/i.test(String(src.published_date)) && !isBogusOrEpochDate(src.published_date, src.url)
        ? String(src.published_date)
        : normalizeSourceDate(src.published_date, src.url, src.excerpt, resolvedRecencyMode)
    ) : "Date unverified";
    const dateUpdated = String(src?.date_updated || cutout.date_updated || "").slice(0, 40);
    const datePill = isBogusOrEpochDate(src?.date_pill || cutout.date_pill || pubDate, src?.url || "")
      ? pubDate
      : String(src?.date_pill || cutout.date_pill || pubDate).slice(0, 40);
    const spokenDisplay = String(scene?.spoken_display || scene?.spoken_text || "").slice(0, 900);
    const ttsScript = String(scene?.tts_script || spokenDisplay).slice(0, 1200);
    return {
      scene: index + 1,
      time_range: normalizeTimeRangeMMSS(String(scene?.time_range || defaultRanges[index] || "0:00-0:15").slice(0, 24)),
      spoken_text: String(scene?.spoken_text || spokenDisplay).slice(0, 900),
      spoken_display: spokenDisplay,
      tts_script: ttsScript,
      on_screen_text: String(scene?.on_screen_text || "").slice(0, 90),
      accent_word: String(scene?.accent_word || "").slice(0, 40),
      visual_query: String(scene?.visual_query || "editorial documentary architecture").slice(0, 200),
      voice_cue: VALID_VOICE_CUES.has(String(scene?.voice_cue || "").trim().toLowerCase())
        ? String(scene.voice_cue).trim().toLowerCase()
        : (isBook
          ? (index === 0 ? "dark_hook" : (index === incomingScenes.length - 1 ? "leverage_punch" : (index < Math.max(2, Math.floor(incomingScenes.length / 2)) ? "origin_reveal" : "proof_cold")))
          : (index === 0 ? "dark_hook" : (index === incomingScenes.length - 1 ? "debate_cta" : "proof_cold"))),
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
    const src = sourceList.find((cand) => {
      const k = classifySourceKind(cand, resolvedRecencyMode);
      const h = publisherFromUrl(cand?.url || "").toLowerCase();
      return k !== "VIDEO"
        && authorityTierRank(cand?.url || "") < 3
        && !/(youtube\.com|youtu\.be|dev\.to|linkedin\.com|reddit\.com|quora\.com|medium\.com|github\.io|plainenglish\.io|facebook\.com|instagram\.com|x\.com|twitter\.com|tiktok\.com|threads\.net|substack\.com|maliktimes\.in|heynatively\.com|satpudametro\.com|murtimall\.com|papersadda\.com)/i.test(h);
    });
    if (src) {
      const srcKind = classifySourceKind(src, resolvedRecencyMode);
      const pubDate = src.published_date && !/^date not provided$/i.test(String(src.published_date)) && !isBogusOrEpochDate(src.published_date, src.url)
        ? String(src.published_date)
        : normalizeSourceDate(src.published_date, src.url, src.excerpt, resolvedRecencyMode);
      const attachIdx = isBook ? 3 : 1;
      normalizedScenes[attachIdx].article_cutout = {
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
        date_pill: isBogusOrEpochDate(src.date_pill || pubDate, src.url) ? pubDate : String(src.date_pill || pubDate),
        date_layer: String(src.date_layer || ""),
        url: src.url,
        highlight_quote: normalizeExcerptText(String(src.excerpt || "")).slice(0, 260),
        highlight_phrase: "",
        callout_value: "",
        callout_label: "",
      };
    }
  }
  // v6.0: Allow 2-4 cutout scenes on deeper Reels (>=7 scenes), 1-2 on shorter 5-6 scene Reels
  if (!isBook) {
    const maxCuts = normalizedScenes.length >= 7 ? 4 : 2;
    let seenCuts = 0;
    for (const sc of normalizedScenes) {
      if (sc.article_cutout?.show) {
        seenCuts += 1;
        if (seenCuts > maxCuts) sc.article_cutout = { show: false };
      }
    }
  }

  const spokenAll = normalizedScenes.map((s) => s.spoken_display || s.spoken_text).join(" ");
  const lowerAll = `${input.editorial?.headline || ""} ${spokenAll}`.toLowerCase();
  const clicheHits = BANNED_CLICHES.filter((c) => lowerAll.includes(c));
  const rawVer = input.verification && typeof input.verification === "object" ? input.verification : {};
  const rawLimList = normalizeStringArray(rawVer.limitations_and_uncertainty ?? previousDraft?.verification?.limitations_and_uncertainty, 20, 320);
  // Bug 1 + Bug 2 fix: keep pacing notes strictly OUT of PDF limitations, and dedup caveats!
  const limitations = deduplicateCaveats(rawLimList);
  if (clicheHits.length) {
    limitations.push(`Style check: detected cliché(s) (${clicheHits.join(", ")}) — consider tweaking.`);
  }
  const wordCount = countWords(spokenAll);
  let pacingNote = "";
  if (isBook) {
    const notes = [];
    if (incomingScenes.length < 8 || incomingScenes.length > 12) {
      notes.push(`${incomingScenes.length} scenes (target 8-12 scenes)`);
    }
    if (wordCount < 420) notes.push(`${wordCount} words may land under 180s (target 420-650 words for 180-270s masterclass)`);
    else if (wordCount > 650) notes.push(`${wordCount} words may approach/exceed 285s hard cap (target 420-650 words)`);
    if (notes.length) pacingNote = `Pacing note: ${notes.join(" · ")}.`;
  } else if (wordCount > 410) {
    pacingNote = `Pacing note: ${wordCount} spoken words may approach the 148.0s Reel ceiling (target 140-360 words).`;
  }

  const lawFromScene = extractLawCardFromScenes(normalizedScenes);
  const resolvedTactical = (input.tactical_teaching && typeof input.tactical_teaching === "object" && (input.tactical_teaching.name || input.tactical_teaching.rule))
    ? { name: trimCleanBoundary(input.tactical_teaching.name || "", 90), rule: trimCleanBoundary(input.tactical_teaching.rule || "", 280) }
    : (previousDraft?.tactical_teaching && (previousDraft.tactical_teaching.name || previousDraft.tactical_teaching.rule))
      ? previousDraft.tactical_teaching
      : (lawFromScene && (lawFromScene.name || lawFromScene.rule)
        ? { name: trimCleanBoundary(lawFromScene.name, 90), rule: trimCleanBoundary(lawFromScene.rule, 280) }
        : null);
  const resolvedMove24h = trimCleanBoundary(
    input.execution_move_24h || previousDraft?.execution_move_24h || lawFromScene?.move || "",
    280,
  );

  const resolvedNicheObj = resolveNicheById(niche || input.niche || previousDraft?.niche, resolvedPillarId || 1, isBook ? "book_chapter" : "reel");
  const bookDomain = isBook
    ? matchDomainLabel(input.domain || input.book_domain || previousDraft?.domain || "")
    : resolvedNicheObj.name;
  const themeFallbackPillar = isBook ? 3 : resolvedNicheObj.pillar_id;
  const bookThemeHint = isBook
    ? (input.visual_look_override || input.visual_theme || previousDraft?.visual_theme || BOOK_DEFAULT_THEME_BY_DOMAIN[bookDomain] || "mindset_agency")
    : (input.visual_theme || previousDraft?.visual_theme || resolvedNicheObj.default_theme);
  const rawVoiceCfg = input.video_config && typeof input.video_config === "object" ? input.video_config : {};
  const language = String(rawVoiceCfg.language || input.language || previousDraft?.video_config?.language || DEFAULT_LANGUAGE).toLowerCase() === "english" ? "english" : "hinglish";
  const visualTheme = resolveVisualTheme(bookThemeHint || rawVoiceCfg.visual_theme, themeFallbackPillar);
  const voiceId = normalizeVoiceId(rawVoiceCfg.voice_id || previousDraft?.video_config?.voice_id, language);
  const rawCover = input.cover_config && typeof input.cover_config === "object" ? input.cover_config : {};
  const prevCover = previousDraft?.cover_config || {};

  const prevLifecycle = previousDraft?.lifecycle || {};
  const prevVersion = Number.isInteger(prevLifecycle.version) ? prevLifecycle.version : 1;
  const nextVersion = previousDraft ? prevVersion + 1 : 1;
  const prevHist = Array.isArray(prevLifecycle.correction_history) ? prevLifecycle.correction_history : [];

  const resolvedBookTitle = isBook ? String(input.book_title || input.book_master_map?.title || previousDraft?.book_title || "").slice(0, 140) : "";
  const resolvedBookAuthor = isBook ? String(input.book_author || input.book_master_map?.author || previousDraft?.book_author || "").slice(0, 120) : "";
  const resolvedBookEdition = isBook ? (input.book_edition ?? previousDraft?.book_edition ?? null) : null;
  const resolvedReadingSeq = isBook ? (Number(input.reading_sequence || previousDraft?.reading_sequence || 0) || null) : null;

  const musicPick = selectMusicTrack(
    resolvedNicheObj.id,
    `${input.editorial?.headline || ""} ${input.editorial?.summary || ""} ${input.music_mood || ""}`,
    rawVoiceCfg.music_track || input.music_track || previousDraft?.video_config?.music_track || "",
  );
  const lastSpokenForPin = String(normalizedScenes[normalizedScenes.length - 1]?.spoken_display || normalizedScenes[normalizedScenes.length - 1]?.spoken_text || "");
  const ctaPairForPin = [...lastSpokenForPin.matchAll(/['"]([A-Z]{2,12})['"]/g)].map((m) => m[1]);
  const fullPinnedComment = ensureFullPinnedComment(
    input.social_metadata?.pinned_comment || previousDraft?.social_metadata?.pinned_comment || "",
    ctaPairForPin,
    { headline: input.editorial?.headline || previousDraft?.editorial?.headline || "", isBook },
  );

  const normalizedDraftObj = {
    news_id: String(previousDraft?.news_id || newsId || `${nowIso.slice(0, 10)}_${crypto.randomUUID().slice(0, 8)}`).slice(0, 80),
    content_kind: isBook ? "book_chapter" : "reel",
    niche: resolvedNicheObj.id,
    niche_label: resolvedNicheObj.name,
    persona_name: String(input.persona_name || previousDraft?.persona_name || resolvedNicheObj.persona_name || "").slice(0, 80),
    format_archetype: FORMAT_ARCHETYPES.includes(String(input.format_archetype || previousDraft?.format_archetype || "").toLowerCase())
      ? String(input.format_archetype || previousDraft?.format_archetype).toLowerCase()
      : "",
    music_track: musicPick.music_track,
    music_mood: musicPick.music_mood,
    tavily_credits_used: Number(input.tavily_credits_used ?? input.tavily_credits_est ?? previousDraft?.tavily_credits_used ?? 0) || 0,
    inspector_audit: (input.inspector_audit && typeof input.inspector_audit === "object") ? input.inspector_audit : (previousDraft?.inspector_audit || null),
    target_official_domains: Array.isArray(input.target_official_domains)
      ? input.target_official_domains.slice(0, 24).map(String)
      : (Array.isArray(previousDraft?.target_official_domains) ? previousDraft.target_official_domains : []),
    comparison_rows: Array.isArray(input.comparison_rows) ? input.comparison_rows.slice(0, 6) : (Array.isArray(previousDraft?.comparison_rows) ? previousDraft.comparison_rows : []),
    viewer_takeaway_6_12m: trimCleanBoundary(input.viewer_takeaway_6_12m || previousDraft?.viewer_takeaway_6_12m || "", 420),
    pillar_id: isBook ? null : resolvedPillarId,
    slot_ist: isBook ? "9:00 PM IST (The Hidden Library)" : resolvedNicheObj.slot_ist,
    narrative_trap: trimCleanBoundary(input.narrative_trap || previousDraft?.narrative_trap || "", 280),
    surface_cliche: trimCleanBoundary(input.surface_cliche || previousDraft?.surface_cliche || "", 260),
    hidden_plumbing: trimCleanBoundary(input.hidden_plumbing || previousDraft?.hidden_plumbing || "", 380),
    silent_beneficiary_and_payer: trimCleanBoundary(input.silent_beneficiary_and_payer || previousDraft?.silent_beneficiary_and_payer || "", 380),
    cold_asymmetric_lever: trimCleanBoundary(input.cold_asymmetric_lever || previousDraft?.cold_asymmetric_lever || "", 340),
    signal: trimCleanBoundary(input.signal || previousDraft?.signal || "", 360),
    untangled_reality: trimCleanBoundary(input.untangled_reality || previousDraft?.untangled_reality || "", 420),
    tactical_teaching: resolvedTactical,
    execution_move_24h: resolvedMove24h,
    self_assessment_cta: isBook ? "" : String(input.self_assessment_cta || previousDraft?.self_assessment_cta || "").slice(0, 140),
    advances_cursor: isBook ? (typeof input.advances_cursor === "boolean" ? input.advances_cursor : (typeof previousDraft?.advances_cursor === "boolean" ? previousDraft.advances_cursor : false)) : false,
    cursor_already_advanced: isBook ? Boolean(input.cursor_already_advanced ?? previousDraft?.cursor_already_advanced ?? false) : false,
    cursor_advanced: isBook ? Boolean(input.cursor_advanced ?? previousDraft?.cursor_advanced ?? false) : false,
    trigger_source: isBook ? String(input.trigger_source || previousDraft?.trigger_source || "") : "",
    is_custom_book: isBook ? Boolean(input.is_custom_book ?? previousDraft?.is_custom_book ?? false) : false,
    book_studio_validation: isBook ? (input.book_studio_validation || previousDraft?.book_studio_validation || null) : undefined,
    book_id: String(input.book_id || previousDraft?.book_id || "").slice(0, 80),
    book_title: resolvedBookTitle,
    book_author: resolvedBookAuthor,
    book_edition: resolvedBookEdition,
    reading_sequence: resolvedReadingSeq,
    lifecycle_stage: isBook ? String(input.lifecycle_stage || previousDraft?.lifecycle_stage || "in_progress") : undefined,
    chapter_number: isBook ? (Number(input.chapter_number || previousDraft?.chapter_number || 1) || 1) : undefined,
    chapter_title: isBook ? String(input.chapter_title || previousDraft?.chapter_title || "").slice(0, 160) : undefined,
    raw_context: isBook ? String(input.raw_context || previousDraft?.raw_context || "").slice(0, 1200) : undefined,
    visual_look_override: isBook ? String(input.visual_look_override || previousDraft?.visual_look_override || "").slice(0, 180) : undefined,
    special_instructions: isBook ? String(input.special_instructions || previousDraft?.special_instructions || "").slice(0, 800) : undefined,
    author_arguments: isBook ? normalizeStringArray(input.author_arguments ?? previousDraft?.author_arguments, 10, 320) : undefined,
    editorial_commentary: isBook ? normalizeStringArray(input.editorial_commentary ?? previousDraft?.editorial_commentary, 10, 320) : undefined,
    key_concepts: isBook ? normalizeStringArray(input.key_concepts ?? previousDraft?.key_concepts, 10, 140) : undefined,
    psychological_principles: isBook ? normalizeStringArray(input.psychological_principles ?? previousDraft?.psychological_principles, 13, 180) : undefined,
    transformative_examples: isBook ? normalizeStringArray(input.transformative_examples ?? previousDraft?.transformative_examples, 6, 300) : undefined,
    disputed_claims: isBook ? deduplicateCaveats(normalizeStringArray(input.disputed_claims ?? previousDraft?.disputed_claims, 10, 300)) : undefined,
    domain: bookDomain,
    subdomain: String(input.subdomain || previousDraft?.subdomain || (isBook ? (resolvedBookTitle || "Book Chapter") : pillar.short_name)).slice(0, 100),
    category: isBook ? "book_chapter" : `pillar_${resolvedPillarId}`,
    mode: String(input.mode || previousDraft?.mode || (isBook ? "Book Analysis" : "Analysis")).slice(0, 60),
    visual_theme: visualTheme,
    creation_mode: String(previousDraft?.creation_mode || (isBook ? "book_chapter" : creationMode)).slice(0, 40),
    recency_mode: resolvedRecencyMode,
    recency_label: resolvedRecencyLabel,
    event: {
      title: String(input.event?.title || input.editorial?.headline || previousDraft?.event?.title || "").slice(0, 220),
      description: trimCleanBoundary(input.event?.description || previousDraft?.event?.description || "", 700),
      event_date: String(input.event?.event_date || previousDraft?.event?.event_date || (isBook ? "Classic Text" : "Recent")).slice(0, 60),
      event_location: String(input.event?.event_location || previousDraft?.event?.event_location || "Global / India").slice(0, 120),
      entities: normalizeStringArray(input.event?.entities ?? previousDraft?.event?.entities, 12, 80),
      geographic_scope: String(input.event?.geographic_scope || previousDraft?.event?.geographic_scope || "global").slice(0, 60),
    },
    editorial: {
      headline: String(input.editorial?.headline || previousDraft?.editorial?.headline || (isBook ? `${resolvedBookTitle || "Book"} — Ch ${input.chapter_number || 1}` : "Daily Intelligence Reel")).slice(0, 180),
      summary: trimCleanBoundary(input.editorial?.summary || previousDraft?.editorial?.summary || "", 900),
      why_it_matters: trimCleanBoundary(input.editorial?.why_it_matters || previousDraft?.editorial?.why_it_matters || "", 600),
      implications: normalizeStringArray(input.editorial?.implications ?? previousDraft?.editorial?.implications, 8, 280),
      limitations: deduplicateCaveats(normalizeStringArray(input.editorial?.limitations ?? previousDraft?.editorial?.limitations, 8, 280)),
      future_outlook: trimCleanBoundary(input.editorial?.future_outlook || previousDraft?.editorial?.future_outlook || "", 600),
    },
    // Bug 3 fix: generous 360-char clean word-boundary trim (zero mid-word slicing!)
    cross_domain_chain: normalizeStringArray(input.cross_domain_chain ?? previousDraft?.cross_domain_chain, 6, 360),
    verification: {
      sources: sourceList.map((s) => {
        const kind = classifySourceKind(s, resolvedRecencyMode);
        const pub = s.published_date && !/^date not provided$/i.test(String(s.published_date)) && !isBogusOrEpochDate(s.published_date, s.url)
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
          date_pill: isBogusOrEpochDate(s.date_pill || pub, s.url) ? pub : String(s.date_pill || pub),
        };
      }),
      verified_claims: (() => {
        const rawClaims = rawVer.verified_claims ?? previousDraft?.verification?.verified_claims;
        if (!Array.isArray(rawClaims)) return [];
        return rawClaims
          .map((item) => (item && typeof item === "object" ? (item.claim || item.fact || item.text || "") : item))
          .map((x) => trimCleanBoundary(String(x || ""), 320))
          .filter(Boolean)
          .slice(0, 15);
      })(),
      verified_claim_sources: (() => {
        const explicitMaps = Array.isArray(rawVer.verified_claim_sources)
          ? rawVer.verified_claim_sources
          : (Array.isArray(previousDraft?.verification?.verified_claim_sources) ? previousDraft.verification.verified_claim_sources : []);
        const objMaps = Array.isArray(rawVer.verified_claims)
          ? rawVer.verified_claims
            .filter((item) => item && typeof item === "object" && (item.claim || item.fact || item.text))
            .map((item) => ({
              claim: trimCleanBoundary(String(item.claim || item.fact || item.text || ""), 320),
              source_id: String(item.source_id || "").trim(),
              publisher: String(item.publisher || "").trim(),
              url: String(item.url || item.source_url || "").trim(),
              published_date: String(item.published_date || item.date || "").trim(),
            }))
          : [];
        return (explicitMaps.length ? explicitMaps : objMaps).slice(0, 15).map((m) => ({
          claim: trimCleanBoundary(String(m?.claim || ""), 320),
          source_id: String(m?.source_id || "").trim(),
          publisher: String(m?.publisher || "").trim(),
          url: String(m?.url || m?.source_url || "").trim(),
          published_date: String(m?.published_date || m?.date || "").trim(),
        })).filter((m) => m.claim);
      })(),
      unverified_claims: normalizeStringArray(rawVer.unverified_claims ?? previousDraft?.verification?.unverified_claims, 10, 260),
      contradictions: deduplicateCaveats(normalizeStringArray(rawVer.contradictions ?? previousDraft?.verification?.contradictions, 8, 280)),
      limitations_and_uncertainty: limitations,
      confidence: String(rawVer.confidence || previousDraft?.verification?.confidence || "Medium — pending human review").slice(0, 180),
      review_required: (() => {
        if (input.review_required === true || rawVer.review_required === true) return true;
        if (input.review_required === false || rawVer.review_required === false) return false;
        const inspObj = input.inspector || input.inspector_audit || previousDraft?.inspector_audit || {};
        const inspScore = Number(inspObj.confidence_score ?? inspObj.score ?? 0);
        const inspVerdict = String(inspObj.verdict || "").toUpperCase();
        const gatesOk = inspObj.all_gates_passed !== false;
        if (inspScore >= 8.0 && ["VERIFIED", "PASS"].includes(inspVerdict) && gatesOk && sourceList.length >= 2) {
          return false;
        }
        return true;
      })(),
      pipeline_status: "human_review_required",
    },
    inspector: input.inspector || previousDraft?.inspector || null,
    cover_spec: (input.cover_spec && typeof input.cover_spec === "object")
      ? input.cover_spec
      : (previousDraft?.cover_spec || selectDynamicCoverSpec({
        ...input,
        content_kind: isBook ? "book_chapter" : "reel",
        niche: resolvedNicheObj.id,
        pillar_id: resolvedPillarId,
        book_author: resolvedBookAuthor,
        book_title: resolvedBookTitle,
        chapter_number: input.chapter_number || previousDraft?.chapter_number || 1,
        cover_config: rawCover,
      })),
    cover_config: {
      title: String(rawCover.title || prevCover.title || "WATCH CLOSER").toUpperCase().slice(0, 42),
      accent_word: String(rawCover.accent_word || prevCover.accent_word || "").toUpperCase().slice(0, 24),
      tone_badge: rawCover.tone_badge === "crimson" ? "crimson" : (resolvedNicheObj.id === "automation_edge" ? "ice_blue" : (resolvedNicheObj.id === "hidden_library" ? "antique_gold" : "gold")),
      flux_prompt: String(rawCover.flux_prompt || prevCover.flux_prompt || buildDefaultFluxPrompt({ ...input, niche: resolvedNicheObj.id, pillar_id: resolvedPillarId, content_kind: isBook ? "book_chapter" : "reel", book_title: resolvedBookTitle, domain: bookDomain })).slice(0, 950),
      cover_asset_url: rawCover.cover_asset_url || prevCover.cover_asset_url || "",
      cover_exp: rawCover.cover_exp || prevCover.cover_exp || 0,
    },
    video_config: {
      format: isBook ? "landscape_1080p" : "reel_1080p",
      language,
      visual_theme: visualTheme,
      voice_id: voiceId,
      voice_style: VOICE_PRESETS[voiceId] || "Hinglish Strategist",
      voice_rate: /^[+-]?\d{1,2}%$/.test(String(rawVoiceCfg.voice_rate || "")) ? String(rawVoiceCfg.voice_rate) : (previousDraft?.video_config?.voice_rate || resolvedNicheObj.default_voice_rate || (isBook ? "+2%" : "+7%")),
      voice_pitch: /^[+-]?\d{1,2}Hz$/i.test(String(rawVoiceCfg.voice_pitch || "")) ? String(rawVoiceCfg.voice_pitch) : (previousDraft?.video_config?.voice_pitch || (isBook ? "+0Hz" : "-1Hz")),
      ambient_audio: typeof rawVoiceCfg.ambient_audio === "boolean" ? rawVoiceCfg.ambient_audio : (previousDraft?.video_config?.ambient_audio ?? true),
      music_track: musicPick.music_track,
      music_mood: musicPick.music_mood,
      brand_handle: normalizeBrandHandle(rawVoiceCfg.brand_handle || previousDraft?.video_config?.brand_handle || brandHandle || BRAND_HANDLE).slice(0, 40),
    },
    video_script: normalizedScenes,
    social_metadata: isBook ? {
      youtube_title: String(resolvedBookTitle && input.chapter_title ? `${resolvedBookTitle} — Ch. ${String(input.chapter_number || 1).padStart(2, "0")}: ${input.chapter_title}` : (input.social_metadata?.youtube_title || input.editorial?.headline || resolvedBookTitle)).slice(0, 100),
      caption: "",
      pinned_comment: "",
      tags: [],
    } : {
      youtube_title: String(input.social_metadata?.youtube_title || previousDraft?.social_metadata?.youtube_title || input.editorial?.headline || "").slice(0, 100),
      caption: String(input.social_metadata?.caption || previousDraft?.social_metadata?.caption || input.editorial?.summary || "").slice(0, 1500),
      pinned_comment: fullPinnedComment.slice(0, 500),
      tags: normalizeStringArray(input.social_metadata?.tags ?? previousDraft?.social_metadata?.tags, 7, 36),
    },
    metadata: {
      author: isBook ? "AI Video Intelligence Engine 1 — Book Studio" : "AI Video Intelligence Engine 1",
      runner: String(previousDraft?.metadata?.runner || runner).slice(0, 40),
      spoken_words: wordCount,
      pacing_note: pacingNote,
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
  const isVerbatimMode = String(creationMode || "").toLowerCase() === "script_verbatim" || String(input.script_mode || "").toLowerCase() === "verbatim";
  normalizedDraftObj.plain_hinglish_audit = auditAndSimplifyPlainHinglish(normalizedDraftObj, { isVerbatim: isVerbatimMode });
  return normalizedDraftObj;
}

function buildExecutiveCard(draft, { isUpdate = false, note = "" } = {}) {
  const isBook = draft?.content_kind === "book_chapter";
  const version = draft.lifecycle?.version || 1;
  const hook = draft.video_script?.[0]?.spoken_display || draft.video_script?.[0]?.spoken_text || "";
  const pacingLine = draft.metadata?.pacing_note ? `\n${draft.metadata.pacing_note}` : "";

  if (isBook) {
    // STRICT ISOLATION: ZERO PILLAR tags on Book Studio cards!
    const sceneLines = (draft.video_script || []).map((s) => {
      const gist = String(s.on_screen_text || s.spoken_display || s.spoken_text || "").slice(0, 54);
      return `• ${normalizeTimeRangeMMSS(s.time_range)} — ${gist}`;
    });
    const overrides = [
      draft.visual_look_override ? `Look: ${draft.visual_theme}` : "",
      draft.video_config?.language ? `Lang: ${draft.video_config.language}` : "",
      draft.special_instructions ? "Custom instructions applied" : "",
    ].filter(Boolean).join(" · ");
    const header = isUpdate
      ? `[UPDATED v${version} · KNOWLEDGE BOOK STUDIO · 16:9]`
      : `[KNOWLEDGE BOOK STUDIO · 16:9 · CH ${String(draft.chapter_number || 1).padStart(2, "0")}]`;
    const lines = [
      header,
      `${draft.book_title || "Book"} — ${draft.book_author || "Author"}`,
      `Ch ${draft.chapter_number || 1}${draft.chapter_title ? `: ${draft.chapter_title}` : ""} | ${draft.domain || ""}`,
      ...(overrides ? [overrides] : []),
      ...(isUpdate && note ? [`Change: ${note}`] : []),
      "",
      `HOOK (0–5s):\n${hook}`,
      "",
      `5-BEAT MASTERCLASS FLOW (${draft.metadata?.spoken_words || 0} words · 16:9 · 180-270s target):${pacingLine}\n${sceneLines.join("\n")}`,
      ...(draft.tactical_teaching?.name ? ["", `LAW CARD: ${draft.tactical_teaching.name} — ${draft.tactical_teaching.rule || ""}`] : []),
      ...(draft.execution_move_24h ? [`24H MOVE: ${draft.execution_move_24h}`] : []),
      "",
      `COVER CONCEPT (16:9 FLUX):\n"${draft.cover_config?.title || ""}" (${draft.cover_config?.tone_badge || "gold"})`,
      "",
      'Reply naturally to tweak (e.g. "Sharpen Beat 1", "Switch theme to espresso", "english") — or reply "Generate video" to render.',
    ];
    return lines.join("\n").slice(0, 3850);
  }

  const pillar = PILLARS[(draft.pillar_id || 1) - 1] || PILLARS[0];
  const chain = (draft.cross_domain_chain || []).slice(0, 4).join(" -> ");
  const sceneLines = (draft.video_script || []).map((s) => {
    const gist = String(s.on_screen_text || s.spoken_text || "").slice(0, 52);
    const cutout = s.article_cutout?.show
      ? ` [${s.article_cutout.source_type === "video" ? "YT" : "SRC"}: ${s.article_cutout.publisher}]`
      : "";
    return `• ${normalizeTimeRangeMMSS(s.time_range)} — ${gist}${cutout}`;
  });
  const caution = draft.verification?.limitations_and_uncertainty?.[0] || "Human review required before posting.";
  const nicheObj = resolveNicheById(draft.niche, draft.pillar_id || 1, "reel");
  const header = isUpdate
    ? `[UPDATED v${version} · ${nicheObj.name}]`
    : `[${nicheObj.slot_ist} · ${nicheObj.name}]`;

  const insp = draft.inspector_audit || {};
  const confStr = typeof insp.score === "number" ? `${insp.score.toFixed(1)}/10` : (draft.verification?.confidence || "Pending");
  const depthStr = typeof insp.insight_depth_score === "number" ? `${insp.insight_depth_score.toFixed(1)}/10` : "n/a";
  const modelLine = `Step A: ${insp.step_a_model || "unset"} | Step B: ${insp.step_b_model || "deterministic"} | Tavily: ${Number(draft.tavily_credits_used ?? insp.tavily_credits_used ?? 0)}/3`;
  const lines = [
    header,
    `${draft.editorial?.headline || "Daily Reel Brief"}`,
    ...(isUpdate && note ? [`Change: ${note}`] : []),
    "",
    `3-SEC HOOK:\n${hook}`,
    "",
    `CHAIN OF CONSEQUENCE:\n${chain || "Direct insight synthesis"}`,
    ...(draft.hidden_plumbing ? ["", `HIDDEN PLUMBING:\n${draft.hidden_plumbing}`] : []),
    ...(draft.cold_asymmetric_lever ? [`COLD LEVER:\n${draft.cold_asymmetric_lever}`] : []),
    "",
    `5-SCENE FLOW (${draft.metadata?.spoken_words || 0} words · ~50-56s):${pacingLine}\n${sceneLines.join("\n")}`,
    "",
    `COVER CONCEPT (9:16 FLUX · ${draft.cover_spec?.layout_archetype || "dynamic"}):\n"${draft.cover_config?.title || ""}" (${draft.cover_config?.tone_badge || "gold"})`,
    "",
    `INTERNAL AUDIT:\nInspector Score: ${confStr} | Insight Depth: ${depthStr}\n${modelLine}\nCaution: ${caution}`,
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
  const scLen = Array.isArray(compact?.video_script) ? compact.video_script.length : 0;
  if (scLen < 5 || scLen > 12) {
    throw new Error(`Current draft must have 5-12 valid video scenes (got ${scLen}).`);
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
  const { mode = "deep", responseJson = true, maxOutputTokens = 8192, googleSearchGrounding = false } = options;
  const effectiveMaxTokens = responseJson ? Math.max(8192, maxOutputTokens) : maxOutputTokens;
  const useSearchTool = Boolean(googleSearchGrounding && !responseJson);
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
            ...(useSearchTool ? { tools: [{ google_search: {} }] } : {}),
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
    .slice(0, maxLen)
    .replace(/[-_]+$/g, "") || "dossier";
}

function buildDossierFilename(draft) {
  const datePart = String(draft?.metadata?.created_at || new Date().toISOString()).slice(0, 10);
  if (draft?.content_kind === "book_chapter") {
    const bookSlug = slugifyFilename(draft.book_title || draft.book_id || draft.editorial?.headline || "book", 34);
    const chNum = String(draft.chapter_number || 1).padStart(2, "0");
    return `${datePart}_${bookSlug}_ch${chNum}_dossier.pdf`;
  }
  const slug = slugifyFilename(draft?.editorial?.headline || draft?.event?.title || draft?.news_id || "topic", 38);
  return `${datePart}_${slug}_research-dossier.pdf`;
}

function authorityTierLabel(url) {
  const host = publisherFromUrl(url).toLowerCase();
  if (/(citigroup|citi|jpmorgan|bseindia\.com|nseindia\.com|rbi\.org\.in|sebi\.gov\.in|pib\.gov\.in|meity\.gov\.in|mospi\.gov\.in|niti\.gov\.in|imf\.org|oecd\.org|worldbank\.org|weforum\.org|bis\.org|who\.int|sec\.gov|federalreserve|nber\.org|cea\.nic\.in|iea\.org|arxiv\.org|\.gov$|\.gov\.in$|\.nic\.in$|\.edu$)/i.test(host)) {
    return "Tier 1 Primary";
  }
  if (/(reuters|bloomberg|ft\.com|economist|livemint|business-standard|thehindu|economictimes|cnbc|apnews|wsj|bbc|theguardian|techcrunch|theverge|wired|arstechnica|technologyreview|financialexpress|indianexpress|the-ken|inc42|entrackr|mckinsey|bcg|bain|deloitte|pwc|ey\.com|kpmg|gartner|nasscom|icrier|goldmansachs|morganstanley|hbr\.org|stanford\.edu|mitpress|\.org$)/i.test(host)) {
    return "Tier 2 Institutional";
  }
  if (/(youtube\.com|youtu\.be|dev\.to|x\.com|twitter\.com|instagram\.com|facebook\.com|tiktok\.com|threads\.net|reddit\.com|quintedge|note\.com|linkedin|medium|github\.io|plainenglish\.io|substack\.com|scribd|quora|ensureias|legacyias|maliktimes\.in|heynatively\.com|satpudametro\.com|murtimall\.com|papersadda\.com|tech\.getinfotoyou\.com)/i.test(host)) {
    return "Tier 3 Demoted";
  }
  return "General Web";
}

function authorityTierRank(url) {
  const label = authorityTierLabel(url);
  if (label === "Tier 1 Primary") return 0;
  if (label === "Tier 2 Institutional") return 1;
  if (label === "General Web") return 2;
  return 3;
}

function sortSourcesByAuthority(sources = []) {
  return [...(Array.isArray(sources) ? sources : [])].sort((a, b) => {
    const rA = authorityTierRank(a?.url || "");
    const rB = authorityTierRank(b?.url || "");
    if (rA !== rB) return rA - rB;
    const dA = (a?.published_date || a?.date || "Date unverified");
    const dB = (b?.published_date || b?.date || "Date unverified");
    const vA = isBogusOrEpochDate(dA, a?.url || "") || /unverified/i.test(dA) ? 1 : 0;
    const vB = isBogusOrEpochDate(dB, b?.url || "") || /unverified/i.test(dB) ? 1 : 0;
    return vA - vB;
  });
}

function safeDisplaySourceDate(source) {
  const raw = source?.published_date || source?.date || "Date unverified";
  if (!raw || /date unverified|date not provided/i.test(String(raw)) || isBogusOrEpochDate(raw, source?.url || "")) {
    return "Date unverified";
  }
  return String(raw);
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

// Public, Publish-Ready Institutional A4 Research Brief PDF (ZERO internal/AI/bot/production footprints!)
function buildBriefPdf(draft) {
  const PAGE_W = 595;
  const PAGE_H = 842;
  const MX = 42;
  const CW = PAGE_W - MX * 2;
  const FOOTER_Y = 36;
  const isBook = draft?.content_kind === "book_chapter";
  const pages = [];
  let stream = "";
  let annots = [];
  let y = PAGE_H - 40;

  const rawSources = Array.isArray(draft.verification?.sources) ? draft.verification.sources : [];
  const sources = sortSourcesByAuthority(rawSources);
  const deskName = isBook
    ? "THE HIDDEN LIBRARY"
    : String(draft.niche_label || resolveNicheById(draft.niche, draft.pillar_id || 1, "reel").name || "RESEARCH DESK").toUpperCase();
  const formatPubDate = (isoStr) => {
    try {
      const d = new Date(isoStr || Date.now());
      const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
      return `${String(d.getUTCDate()).padStart(2, "0")} ${months[d.getUTCMonth()]} ${d.getUTCFullYear()}`;
    } catch {
      return "2026";
    }
  };
  const pubDateLabel = formatPubDate(draft.metadata?.created_at);

  const pushPage = () => {
    if (stream) pages.push({ stream, annots });
    stream = "";
    annots = [];
  };

  const newPage = (first = false) => {
    pushPage();
    if (first) {
      stream += "0.055 0.125 0.106 rg\n0 726 595 116 re f\n0.831 0.686 0.216 rg\n0 723 595 3 re f\n";
      const kicker = `${BRAND_NAME} | ${BRAND_HANDLE}  |  ${deskName}`;
      stream += pdfText("/F2", 7.9, MX, 810, sanitizePdfText(kicker).slice(0, 96), [0.831, 0.686, 0.216]);
      const hLines = wrapText(sanitizePdfText(draft.editorial?.headline || (isBook ? (draft.book_title || "Book Chapter Analysis") : "Institutional Research Brief")), 48).slice(0, 2);
      let hy = 782;
      for (const line of hLines) {
        stream += pdfText("/F2", 15.6, MX, hy, line, [1, 1, 1]);
        hy -= 20;
      }
      const subMeta = isBook
        ? `${draft.book_title || "Archive"}${draft.book_author ? ` - ${draft.book_author}` : ""}  |  Chapter ${draft.chapter_number || 1}  |  ${pubDateLabel}  |  Primary Sources Cited: ${sources.length}`
        : `Published: ${pubDateLabel}  |  Primary Sources Cited: ${sources.length}`;
      stream += pdfText("/F1", 7.7, MX, 736, sanitizePdfText(subMeta).slice(0, 108), [0.84, 0.88, 0.86]);
      y = 702;
    } else {
      stream += "0.055 0.125 0.106 rg\n0 812 595 30 re f\n0.831 0.686 0.216 rg\n0 810 595 2 re f\n";
      const hdr = `${BRAND_NAME} | ${BRAND_HANDLE}  |  ${deskName}`;
      stream += pdfText("/F2", 7.8, MX, 823, sanitizePdfText(hdr), [0.831, 0.686, 0.216]);
      stream += pdfText("/F1", 7.4, 456, 823, sanitizePdfText(pubDateLabel), [0.82, 0.86, 0.84]);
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

  const isVerifiedBrief = !(draft?.review_required === true || draft?.verification?.review_required === true)
    && Number(draft?.inspector?.confidence_score ?? draft?.inspector_audit?.score ?? 0) >= 8.0
    && sources.length >= 2;

  const lawFromScene = extractLawCardFromScenes(draft.video_script || []);
  const tacticalObj = (draft.tactical_teaching && (draft.tactical_teaching.name || draft.tactical_teaching.rule))
    ? draft.tactical_teaching
    : (lawFromScene && (lawFromScene.name || lawFromScene.rule) ? { name: lawFromScene.name, rule: lawFromScene.rule } : null);
  const move24h = String(draft.cold_asymmetric_lever || draft.execution_move_24h || lawFromScene?.move || "").trim();
  newPage(true);

  if (isBook) {
    const mm = draft.book_master_map || {};
    const bTitle = draft.book_title || mm.title || draft.event?.title || draft.editorial?.headline || "Untitled";
    const bAuthor = draft.book_author || mm.author || "Unverified Author";
    const bDomain = draft.domain || "General Knowledge";
    const bCh = draft.chapter_number || 1;
    stream += `0.955 0.949 0.922 rg\n${MX} ${y - 40} ${CW} 46 re f\n0.831 0.686 0.216 RG\n0.7 w\n${MX} ${y - 40} ${CW} 46 re S\n`;
    stream += pdfText("/F2", 7.9, MX + 10, y - 10, sanitizePdfText(`BOOK: ${bTitle}  |  AUTHOR: ${bAuthor}  |  CHAPTER ${String(bCh).padStart(2, "0")}${draft.chapter_title ? `: ${draft.chapter_title}` : ""}`).slice(0, 96), [0.08, 0.12, 0.10]);
    stream += pdfText("/F1", 7.3, MX + 10, y - 24, sanitizePdfText(`Field: ${bDomain}  |  Published: ${pubDateLabel}  |  Primary Sources Cited: ${sources.length}`).slice(0, 108), [0.24, 0.26, 0.25]);
    y -= 58;

    section("1. WHOLE-BOOK THESIS & CHAPTER CONTEXT");
    para(mm.core_thesis || draft.editorial?.summary || "", { label: "Thesis" });
    para(`Previous: ${bCh > 1 ? `Chapter ${bCh - 1}` : "Opening chapter"} | Current: Chapter ${bCh}${draft.chapter_title ? ` (${draft.chapter_title})` : ""} | Next: Chapter ${bCh + 1}`, { label: "Continuity", font: "/F2", size: 8.1 });
    if (mm.argument_arc) para(mm.argument_arc, { label: "Argument Arc", size: 8.1 });
    y -= 4;

    section("2. AUTHOR'S CORE ARGUMENTS");
    const authArgs = Array.isArray(draft.author_arguments) && draft.author_arguments.length
      ? draft.author_arguments
      : (draft.verification?.verified_claims || []);
    if (draft.signal) para(draft.signal, { label: "Primary Claim" });
    for (const arg of authArgs) {
      if (!isPacingOrVideoLeak(arg)) para(`- ${arg}`, { indent: 6, size: 8.2 });
    }
    y -= 4;

    section("3. STRUCTURAL COMMENTARY & MODERN MECHANISM");
    if (draft.hidden_plumbing) para(draft.hidden_plumbing, { label: "Underlying Mechanism" });
    if (draft.silent_beneficiary_and_payer) para(draft.silent_beneficiary_and_payer, { label: "Who Gains vs. Who Pays" });
    if (draft.untangled_reality) para(draft.untangled_reality, { label: "Assessment" });
    for (const cm of draft.editorial_commentary || []) {
      if (!isPacingOrVideoLeak(cm)) para(`- ${cm}`, { indent: 6, size: 8.2 });
    }
    y -= 4;

    section("4. KEY CONCEPTS & HISTORICAL EXAMPLES");
    const concepts = Array.isArray(draft.key_concepts) && draft.key_concepts.length
      ? draft.key_concepts
      : (Array.isArray(mm.core_concepts) ? mm.core_concepts : []);
    if (concepts.length) para(concepts.slice(0, 10).join(" | "), { label: "Concepts", size: 8.1 });
    for (const ex of draft.transformative_examples || []) {
      if (!isPacingOrVideoLeak(ex)) para(ex, { label: "Example", indent: 6, size: 8.1 });
    }
    y -= 4;

    section("5. STRATEGIC PRINCIPLE & ACTION PROTOCOL");
    if (tacticalObj && (tacticalObj.name || tacticalObj.rule)) {
      para(`${tacticalObj.name || "Operating Principle"} - ${tacticalObj.rule || ""}`, { label: "Core Principle", font: "/F2", size: 8.2 });
    }
    if (move24h) para(move24h, { label: "Action Protocol" });
    y -= 4;

    section("6. COUNTER-EVIDENCE & LIMITATIONS");
    const bookCaveats = deduplicateCaveats([
      ...(mm.uncertainty_note ? [mm.uncertainty_note] : []),
      ...(draft.disputed_claims || []),
      ...(draft.verification?.contradictions || []),
      ...(draft.verification?.limitations_and_uncertainty || []),
      ...(draft.editorial?.limitations || []),
    ]).filter(Boolean);
    for (const lim of bookCaveats.slice(0, 10)) {
      para(`- ${lim}`, { indent: 6, size: 8.0, color: [0.42, 0.24, 0.08] });
    }
    if (!bookCaveats.length) para("Verify edition-specific numbering before citing directly.", { size: 8.0 });
    y -= 4;

    section("7. METHODOLOGY & SOURCE VERIFICATION");
    for (const [idx, s] of sources.entries()) {
      const pubDate = safeDisplaySourceDate(s);
      para(`[${idx + 1}] ${s.publisher || "Reference"} (${pubDate}) - ${s.title || ""}`, { font: "/F2", size: 7.7, leading: 10.6 });
      if (s.url) para(s.url, { size: 7.0, leading: 9.4, color: [0.12, 0.32, 0.62], indent: 10, linkUrl: s.url });
    }
    y -= 4;
    const bkFill = isVerifiedBrief ? "0.935 0.968 0.945" : "0.985 0.962 0.920";
    const bkStroke = isVerifiedBrief ? "0.18 0.46 0.28" : "0.68 0.44 0.14";
    const bkText = isVerifiedBrief ? [0.08, 0.22, 0.12] : [0.42, 0.24, 0.06];
    const bkStatusLine = isVerifiedBrief
      ? `STATUS: PRIMARY-SOURCE VERIFIED | ${BRAND_NAME} Research Desk (${BRAND_HANDLE})`
      : "STATUS: WORKING RESEARCH BRIEF - EDITORIAL VERIFICATION PENDING";
    stream += `${bkFill} rg\n${MX} ${y - 44} ${CW} 46 re f\n${bkStroke} RG\n0.9 w\n${MX} ${y - 44} ${CW} 46 re S\n`;
    stream += pdfText("/F2", 7.8, MX + 10, y - 13, sanitizePdfText(bkStatusLine), bkText);
    stream += pdfText("/F1", 7.1, MX + 10, y - 27, sanitizePdfText("All quantitative claims and primary excerpts in this brief are cross-referenced against the cited official filings,"), [0.22, 0.26, 0.23]);
    stream += pdfText("/F1", 7.1, MX + 10, y - 37, sanitizePdfText("institutional datasets, and Tier-1 publications."), [0.22, 0.26, 0.23]);
    y -= 54;
  } else {
    // Public Publish-Ready 7-Section Research Brief PDF (internal metadata blocks omitted; body prose NEVER word-blanked!)
    section("1. EXECUTIVE THESIS & MECHANISM");
    para(draft.editorial?.summary || "", { label: "Executive Thesis" });
    if (draft.signal) para(draft.signal, { label: "Core Signal" });
    if (draft.hidden_plumbing) para(draft.hidden_plumbing, { label: "Underlying Mechanism" });
    if (draft.silent_beneficiary_and_payer) para(draft.silent_beneficiary_and_payer, { label: "Who Gains vs. Who Pays" });
    if (draft.untangled_reality || draft.editorial?.why_it_matters) {
      para(draft.untangled_reality || draft.editorial.why_it_matters, { label: "Structural Reality" });
    }
    if (Array.isArray(draft.cross_domain_chain) && draft.cross_domain_chain.length) {
      const cleanChain = draft.cross_domain_chain.map((step) => trimCleanBoundary(step, 260)).filter(Boolean);
      if (cleanChain.length) para(cleanChain.join(" -> "), { label: "Causal Chain", font: "/F2", size: 8.0 });
    }
    y -= 4;

    // SECTION 2: COMPARATIVE ANALYSIS (full wrapping — NO row text truncation!)
    section("2. COMPARATIVE ANALYSIS");
    const compRows = Array.isArray(draft.comparison_rows) && draft.comparison_rows.length
      ? draft.comparison_rows.slice(0, 6)
      : [
        {
          dimension: "Primary Indicator",
          baseline_2023_2025: "Prior-period baseline (see Primary Sources)",
          current_2026: String(draft.signal || draft.editorial?.headline || "Current period shift"),
          india_angle: String(draft.event?.event_location || "India lens"),
          global_angle: "Global benchmark",
        },
      ];
    const colW = [96, 106, 106, 100, CW - 408];
    const colX = [MX, MX + colW[0], MX + colW[0] + colW[1], MX + colW[0] + colW[1] + colW[2], MX + colW[0] + colW[1] + colW[2] + colW[3]];
    ensureSpace(26 + compRows.length * 24);
    stream += `0.075 0.145 0.122 rg\n${MX} ${y - 16} ${CW} 18 re f\n`;
    const headers = ["Dimension", "2023-25 Baseline", "2026 Live", "India Angle", "Global Angle"];
    headers.forEach((h, ci) => {
      stream += pdfText("/F2", 7.0, colX[ci] + 4, y - 10, h, [1, 1, 1]);
    });
    y -= 18;
    compRows.forEach((row, ri) => {
      const cells = [
        sanitizePdfText(row.dimension || row.metric || "Factor"),
        sanitizePdfText(row.baseline_2023_2025 || row.baseline_or_old || row.baseline || "Baseline N/A"),
        sanitizePdfText(row.current_2026 || row.current || "2026 N/A"),
        sanitizePdfText(row.india_angle || row.delta_or_takeaway || row.india || "India N/A"),
        sanitizePdfText(row.global_angle || row.global || "Global N/A"),
      ];
      // Dynamic font-aware wrapping with ZERO .slice(0, 3) clipping!
      const wrapped = cells.map((c, ci) => wrapText(c, Math.max(10, Math.floor((colW[ci] - 8) / 3.9))));
      const maxL = Math.max(1, ...wrapped.map((w) => w.length));
      const rowH = maxL * 9.5 + 9;
      ensureSpace(rowH + 6);
      if (ri % 2 === 1) stream += `0.955 0.960 0.950 rg\n${MX} ${y - rowH + 2} ${CW} ${rowH} re f\n`;
      stream += `0.78 0.80 0.79 RG\n0.4 w\n${MX} ${y - rowH + 2} ${CW} ${rowH} re S\n`;
      wrapped.forEach((lines, ci) => {
        lines.forEach((ln, li) => {
          stream += pdfText(ci === 0 ? "/F2" : "/F1", 6.8, colX[ci] + 4, y - 8 - li * 9.3, ln, [0.14, 0.16, 0.15]);
        });
      });
      y -= rowH;
    });
    y -= 8;

    // SECTION 3: VERIFIED FINDINGS & PRIMARY SOURCES (bulleted findings separated from numbered Source Directory!)
    section("3. VERIFIED FINDINGS & PRIMARY SOURCES");
    const canonClaimUrl = (u) => {
      const raw = String(u || "").trim();
      if (!/^https?:\/\//i.test(raw)) return "";
      try {
        const p = new URL(raw);
        return `${p.hostname.toLowerCase().replace(/^www\./, "")}${p.pathname.replace(/\/+$/, "")}`;
      } catch {
        return raw.toLowerCase().replace(/\/+$/, "");
      }
    };
    const claimMappings = Array.isArray(draft.verification?.verified_claim_sources)
      ? draft.verification.verified_claim_sources
      : [];
    const resolveClaimSourceIndex = (claimEntry) => {
      const cText = String(claimEntry && typeof claimEntry === "object" ? (claimEntry.claim || claimEntry.fact || claimEntry.text || "") : claimEntry || "").trim();
      const normC = cText.toLowerCase().replace(/\s+/g, " ");
      const explicitMap = claimMappings.find((m) => String(m?.claim || "").trim().toLowerCase().replace(/\s+/g, " ") === normC) || null;
      const reqUrl = String((claimEntry && typeof claimEntry === "object" ? (claimEntry.url || claimEntry.source_url) : "") || explicitMap?.url || "").trim();
      const reqId = String((claimEntry && typeof claimEntry === "object" ? claimEntry.source_id : "") || explicitMap?.source_id || "").trim();
      if (reqUrl) {
        const target = canonClaimUrl(reqUrl);
        const uIdx = sources.findIndex((s) => canonClaimUrl(s?.url || "") === target);
        if (uIdx >= 0) return uIdx;
      }
      if (reqId) {
        const idIdx = sources.findIndex((s) => String(s?.source_id || "").trim() === reqId);
        if (idIdx >= 0) return idIdx;
      }
      const lowC = cText.toLowerCase();
      for (const um of (lowC.match(/https?:\/\/[^\s)\]>]+/g) || [])) {
        const target = canonClaimUrl(um.replace(/[.,;:]+$/, ""));
        const uIdx = sources.findIndex((s) => canonClaimUrl(s?.url || "") === target);
        if (uIdx >= 0) return uIdx;
      }
      const hostHits = [];
      sources.forEach((s, sIdx) => {
        const pub = String(s?.publisher || "").trim().toLowerCase().replace(/^www\./, "");
        const host = publisherFromUrl(s?.url || "").toLowerCase().replace(/^www\./, "");
        const toks = [...new Set([pub, host].filter((t) => t.length >= 4))];
        for (const tok of toks) {
          if (lowC.includes(tok)) {
            hostHits.push({ len: tok.length, idx: sIdx });
            break;
          }
        }
      });
      if (hostHits.length) {
        hostHits.sort((a, b) => b.len - a.len);
        const topLen = hostHits[0].len;
        const winners = hostHits.filter((h) => h.len === topLen);
        if (winners.length === 1) return winners[0].idx;
      }
      return -1;
    };
    const vClaims = draft.verification?.verified_claims || [];
    if (vClaims.length) {
      para("Key Quantitative Findings", { font: "/F2", size: 8.1, color: [0.08, 0.14, 0.11] });
      vClaims.slice(0, 10).forEach((c) => {
        const cLabel = typeof c === "object" ? (c.claim || c.fact || c.text || "") : String(c || "");
        const matchedIdx = resolveClaimSourceIndex(c);
        const sMatch = matchedIdx >= 0 ? sources[matchedIdx] : null;
        const pubTag = sMatch
          ? `Ref #${matchedIdx + 1}: ${sMatch.publisher || "Source"} (${safeDisplaySourceDate(sMatch)})`
          : "Source unlinked";
        para(`* ${cLabel} - [${pubTag}]`, { indent: 6, size: 7.9, linkUrl: sMatch?.url || "" });
      });
    }
    y -= 4;
    para("Primary Source Directory", { font: "/F2", size: 8.1, color: [0.08, 0.14, 0.11] });
    for (const [idx, s] of sources.slice(0, 10).entries()) {
      const pubDate = safeDisplaySourceDate(s);
      const tier = authorityTierLabel(s.url || "");
      para(`[${idx + 1}] ${s.publisher || "Source"} (${pubDate} | ${tier}) - ${s.title || ""}`, { font: "/F2", size: 7.5, leading: 10.2 });
      if (s.url) para(s.url, { size: 6.9, leading: 9.2, color: [0.12, 0.32, 0.62], indent: 10, linkUrl: s.url });
      if (s.excerpt) para(`"${trimCleanBoundary(s.excerpt, 200)}"`, { size: 7.0, leading: 9.4, color: [0.28, 0.30, 0.29], indent: 10 });
      y -= 2;
    }

    // SECTION 4: COUNTER-EVIDENCE & LIMITATIONS (deduplicated, zero EDITOR LENS)
    const contras = deduplicateCaveats(draft.verification?.contradictions || []).filter(Boolean);
    const lims = deduplicateCaveats([...(draft.verification?.limitations_and_uncertainty || []), ...(draft.editorial?.limitations || [])]).filter(Boolean);
    const riskLines = deduplicateCaveats([
      ...contras.map((c) => `Counter-Evidence: ${c}`),
      ...lims.slice(0, 6).map((l) => `Limitation: ${l}`),
    ]);
    if (!riskLines.length) riskLines.push("Monitor denominators, base rates, incentives, and policy shifts before claiming finality.");
    const riskWrapped = riskLines.slice(0, 8).flatMap((rl) => wrapText(sanitizePdfText(`- ${rl}`), 92));
    const boxH = Math.max(28, riskWrapped.length * 10.8 + 14);
    ensureSpace(boxH + 40);
    section("4. COUNTER-EVIDENCE & LIMITATIONS");
    stream += `0.988 0.955 0.935 rg\n${MX} ${y - boxH + 6} ${CW} ${boxH} re f\n0.72 0.26 0.18 RG\n0.9 w\n${MX} ${y - boxH + 6} ${CW} ${boxH} re S\n`;
    riskWrapped.forEach((ln, li) => {
      stream += pdfText("/F1", 7.6, MX + 10, y - 8 - li * 10.8, ln, [0.44, 0.16, 0.10]);
    });
    y -= boxH + 6;

    // SECTION 5: STRATEGIC IMPLICATIONS & ACTION PROTOCOL (zero VIEWER LENS)
    ensureSpace(112);
    section("5. STRATEGIC IMPLICATIONS & ACTION PROTOCOL");
    if (draft.viewer_takeaway_6_12m) para(draft.viewer_takeaway_6_12m, { label: "6-12 Month Implication", font: "/F2", size: 8.2 });
    else if (draft.editorial?.why_it_matters) para(draft.editorial.why_it_matters, { label: "Strategic Significance" });
    if (tacticalObj && (tacticalObj.name || tacticalObj.rule)) {
      para(`${tacticalObj.name || "Operating Principle"} - ${tacticalObj.rule || ""}`, { label: "Operating Rule", font: "/F2", size: 8.1 });
    }
    if (move24h) para(move24h, { label: "Action Protocol", size: 8.1 });
    if (draft.editorial?.future_outlook) para(draft.editorial.future_outlook, { label: "What to Monitor", size: 8.0 });
    y -= 4;

    // SECTION 6: KEY PRIMARY EXCERPTS (zero Scene/timestamp/production markers!)
    section("6. KEY PRIMARY EXCERPTS");
    let excerptCount = 0;
    const seenExcerptUrls = new Set();
    for (const sc of draft.video_script || []) {
      const cut = sc?.article_cutout;
      if (!cut?.show) continue;
      const key = `${cut.url || ""}|${cut.highlight_quote || cut.highlight_phrase || ""}`;
      if (seenExcerptUrls.has(key)) continue;
      seenExcerptUrls.add(key);
      excerptCount += 1;
      const dLabel = safeDisplaySourceDate(cut);
      para(`${cut.publisher || "Primary Source"} (${dLabel})`, { font: "/F2", size: 7.9 });
      if (cut.highlight_quote || cut.highlight_phrase) {
        para(`"${trimCleanBoundary(cut.highlight_quote || cut.highlight_phrase, 240)}"`, { indent: 10, size: 7.4, color: [0.16, 0.22, 0.19] });
      }
      if (cut.url) para(cut.url, { indent: 10, size: 7.0, color: [0.12, 0.32, 0.62], linkUrl: cut.url });
      y -= 2;
    }
    if (!excerptCount) {
      for (const s of sources.slice(0, 3)) {
        if (!s.excerpt) continue;
        excerptCount += 1;
        para(`${s.publisher || "Primary Source"} (${safeDisplaySourceDate(s)})`, { font: "/F2", size: 7.9 });
        para(`"${trimCleanBoundary(s.excerpt, 240)}"`, { indent: 10, size: 7.4, color: [0.16, 0.22, 0.19] });
        if (s.url) para(s.url, { indent: 10, size: 7.0, color: [0.12, 0.32, 0.62], linkUrl: s.url });
      }
    }
    y -= 4;

    // SECTION 7: METHODOLOGY & SOURCE VERIFICATION (truthful editorial sign-off!)
    const signLine1 = sanitizePdfText(
      isVerifiedBrief
        ? `STATUS: PRIMARY-SOURCE VERIFIED  |  ${BRAND_NAME} Research Desk (${BRAND_HANDLE})`
        : "STATUS: WORKING RESEARCH BRIEF - EDITORIAL VERIFICATION PENDING",
    );
    const signBodyLines = wrapText(
      sanitizePdfText(
        isVerifiedBrief
          ? "All quantitative claims and primary excerpts in this brief are cross-referenced against the cited official filings, institutional datasets, and Tier-1 publications."
          : "This brief compiles preliminary primary-source links and findings. Final quantitative verification is pending editorial sign-off prior to publication.",
      ),
      96,
    );
    const box7H = 22 + signBodyLines.length * 10.4 + 10;
    ensureSpace(box7H + 50);
    section("7. METHODOLOGY & SOURCE VERIFICATION");
    const box7Fill = isVerifiedBrief ? "0.935 0.968 0.945" : "0.985 0.962 0.920";
    const box7Stroke = isVerifiedBrief ? "0.18 0.46 0.28" : "0.68 0.44 0.14";
    const box7Color = isVerifiedBrief ? [0.08, 0.22, 0.12] : [0.42, 0.24, 0.06];
    stream += `${box7Fill} rg\n${MX} ${y - box7H + 6} ${CW} ${box7H} re f\n${box7Stroke} RG\n1.0 w\n${MX} ${y - box7H + 6} ${CW} ${box7H} re S\n`;
    let sy = y - 10;
    stream += pdfText("/F2", 8.0, MX + 12, sy, signLine1, box7Color);
    sy -= 14;
    for (const ln of signBodyLines) {
      stream += pdfText("/F1", 7.3, MX + 12, sy, ln, [0.22, 0.26, 0.23]);
      sy -= 10.4;
    }
    y -= box7H + 8;
  }

  pushPage();
  const total = pages.length;
  const finalPages = pages.map((pg, idx) => ({
    annots: pg.annots,
    stream:
      pg.stream +
      `0.82 0.84 0.83 RG\n0.5 w\n${MX} ${FOOTER_Y + 12} m ${PAGE_W - MX} ${FOOTER_Y + 12} l S\n` +
      pdfText("/F1", 7.2, MX, FOOTER_Y, sanitizePdfText(`${BRAND_NAME} (${BRAND_HANDLE}) | Primary-Source Research Brief`), [0.34, 0.36, 0.35]) +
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
    .replace(/₹\s*/g, "Rs ")
    .normalize("NFKD").replace(/[\u0300-\u036f]/g, "")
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
