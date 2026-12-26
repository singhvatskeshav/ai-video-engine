#!/usr/bin/env node
/**
 * Word-level Hinglish forced alignment helper backed by `mms-forced-align` (ONNX Runtime).
 * Safely spells out digits & strips unsupported symbols before alignment so VocabError never occurs.
 * Falls back cleanly (exit 2 + JSON payload) if the package/model is unavailable offline.
 */
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

const ONES = [
  "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
  "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
  "seventeen", "eighteen", "nineteen",
];
const TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"];

export function numberToEnglishWords(rawNum) {
  const cleaned = String(rawNum ?? "").replace(/,/g, "").trim();
  if (!/^\d+$/.test(cleaned)) return cleaned;
  let n = Number.parseInt(cleaned, 10);
  if (!Number.isFinite(n) || n < 0) return cleaned;
  if (n < 20) return ONES[n];
  if (n < 100) {
    const t = TENS[Math.floor(n / 10)];
    const r = n % 10;
    return r ? `${t} ${ONES[r]}` : t;
  }
  if (n < 1000) {
    const h = `${ONES[Math.floor(n / 100)]} hundred`;
    const r = n % 100;
    return r ? `${h} ${numberToEnglishWords(r)}` : h;
  }
  if (n < 1000000) {
    const th = `${numberToEnglishWords(Math.floor(n / 1000))} thousand`;
    const r = n % 1000;
    return r ? `${th} ${numberToEnglishWords(r)}` : th;
  }
  // Very large numbers: spell digits pairwise/individually so MMS vocab never overflows
  return cleaned.split("").map((d) => ONES[Number(d)] || d).join(" ");
}

export function normalizeWordForMms(word) {
  let w = String(word ?? "").trim();
  if (!w) return [];
  // Expand currency and common symbols BEFORE stripping punctuation
  w = w
    .replace(/₹/g, " rupees ")
    .replace(/\$/g, " dollars ")
    .replace(/%/g, " percent ")
    .replace(/&/g, " and ")
    .replace(/->|→/g, " to ")
    .replace(/[\u2018\u2019]/g, "'")
    .replace(/[\u2013\u2014/\\|:;_]+/g, " ")
    .replace(/(\d)\.(\d)/g, "$1 point $2")
    .replace(/(\d),(\d)/g, "$1$2");

  // Spell out integer groups cleanly
  w = w.replace(/\b\d+\b/g, (m) => ` ${numberToEnglishWords(m)} `);

  // Strip accented Latin marks while preserving Devanagari/Indic letters (uroman tables in mms-forced-align handle them)
  const parts = w
    .replace(/[^\p{L}\p{M}'\s]+/gu, " ")
    .replace(/\s+/g, " ")
    .trim()
    .toLowerCase()
    .split(" ")
    .map((p) => p.replace(/^'+|'+$/g, ""))
    .filter((p) => p.length > 0 && /[\p{L}]/u.test(p));
  return parts;
}

export function sanitizeTranscriptWords(input) {
  const rawTokens = Array.isArray(input)
    ? input.map((x) => String(x ?? "").trim()).filter(Boolean)
    : String(input ?? "").split(/\s+/).map((x) => x.trim()).filter(Boolean);

  const displayTokens = [];
  const alignedWords = [];
  const tokenToSpan = [];

  for (const raw of rawTokens) {
    const pieces = normalizeWordForMms(raw);
    if (!pieces.length) continue;
    const startIdx = alignedWords.length;
    for (const p of pieces) alignedWords.push(p);
    const endIdx = alignedWords.length - 1;
    displayTokens.push(raw);
    tokenToSpan.push([startIdx, endIdx]);
  }
  return { displayTokens, alignedWords, tokenToSpan };
}

export function decodeMono16kWav(wavPath) {
  const buf = fs.readFileSync(wavPath);
  if (buf.length < 44 || buf.toString("ascii", 0, 4) !== "RIFF" || buf.toString("ascii", 8, 12) !== "WAVE") {
    throw new Error("Invalid WAV header (expected RIFF/WAVE).");
  }
  let offset = 12;
  let audioFormat = 0;
  let channels = 0;
  let sampleRate = 0;
  let bitsPerSample = 0;
  let dataStart = -1;
  let dataSize = 0;

  while (offset + 8 <= buf.length) {
    const chunkId = buf.toString("ascii", offset, offset + 4);
    const chunkSize = buf.readUInt32LE(offset + 4);
    const next = offset + 8 + chunkSize + (chunkSize % 2);
    if (chunkId === "fmt ") {
      audioFormat = buf.readUInt16LE(offset + 8);
      channels = buf.readUInt16LE(offset + 10);
      sampleRate = buf.readUInt32LE(offset + 12);
      bitsPerSample = buf.readUInt16LE(offset + 22);
    } else if (chunkId === "data") {
      dataStart = offset + 8;
      dataSize = Math.min(chunkSize, buf.length - dataStart);
      break;
    }
    offset = next;
  }
  if (dataStart < 0 || dataSize <= 0) {
    throw new Error("WAV missing audio data chunk.");
  }
  if (sampleRate !== 16000 || channels !== 1) {
    throw new Error(`Expected mono 16kHz PCM WAV (got ${channels}ch @ ${sampleRate}Hz).`);
  }
  if (audioFormat === 1 && bitsPerSample === 16) {
    const samples = Math.floor(dataSize / 2);
    const out = new Float32Array(samples);
    for (let i = 0; i < samples; i += 1) {
      out[i] = buf.readInt16LE(dataStart + i * 2) / 32768.0;
    }
    return { waveform: out, sampleRate };
  }
  if (audioFormat === 3 && bitsPerSample === 32) {
    const samples = Math.floor(dataSize / 4);
    const out = new Float32Array(samples);
    for (let i = 0; i < samples; i += 1) {
      out[i] = Math.max(-1, Math.min(1, buf.readFloatLE(dataStart + i * 4)));
    }
    return { waveform: out, sampleRate };
  }
  throw new Error(`Unsupported WAV encoding format=${audioFormat} bits=${bitsPerSample}.`);
}

export function mapAlignedTimingsToDisplay(alignedTimings, displayTokens, tokenToSpan, leadMs = 70) {
  const leadSec = Math.max(0, Number(leadMs) || 0) / 1000.0;
  const results = [];
  for (let i = 0; i < displayTokens.length; i += 1) {
    const [a, b] = tokenToSpan[i];
    const first = alignedTimings[a];
    const last = alignedTimings[b];
    if (!first || !last) continue;
    const rawStart = Number(first.start ?? 0);
    const rawEnd = Number(last.end ?? rawStart + 0.08);
    const start = Math.max(0, rawStart - leadSec);
    const end = Math.max(start + 0.05, rawEnd - leadSec * 0.5);
    results.push({
      word: displayTokens[i],
      start: Number(start.toFixed(3)),
      end: Number(end.toFixed(3)),
      score: Number(((Number(first.score ?? 0) + Number(last.score ?? 0)) / 2).toFixed(3)),
    });
  }
  return results;
}

function parseArgs(argv) {
  const args = {};
  for (let i = 0; i < argv.length; i += 1) {
    const k = argv[i];
    if (k.startsWith("--") && i + 1 < argv.length) {
      args[k.slice(2)] = argv[i + 1];
      i += 1;
    }
  }
  return args;
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  if (!args.wav || !args.transcript) {
    console.error("Usage: node scripts/align_captions.mjs --wav <mono16k.wav> --transcript <text_or_json_path> [--out <out.json>] [--lead-ms 70]");
    process.exit(1);
  }
  const quantized = String(process.env.MMS_QUANTIZED || "false").toLowerCase() === "true";
  const leadMs = Number.parseFloat(args["lead-ms"] ?? "70");
  const rawTranscript = fs.existsSync(args.transcript)
    ? fs.readFileSync(args.transcript, "utf8")
    : args.transcript;

  let parsedInput = rawTranscript;
  try {
    const maybeJson = JSON.parse(rawTranscript);
    if (Array.isArray(maybeJson) || typeof maybeJson === "string") parsedInput = maybeJson;
  } catch {
    // Plain text transcript
  }

  const sanitized = sanitizeTranscriptWords(parsedInput);
  if (!sanitized.alignedWords.length) {
    const payload = { ok: false, fallback_required: true, error: "Empty transcript after MMS sanitization." };
    if (args.out) fs.writeFileSync(args.out, JSON.stringify(payload, null, 2));
    console.log(JSON.stringify(payload));
    process.exit(2);
  }

  let aligner = null;
  try {
    const { waveform, sampleRate } = decodeMono16kWav(args.wav);
    const mod = await import("mms-forced-align");
    const createAligner = mod.createAligner || mod.default?.createAligner;
    if (typeof createAligner !== "function") {
      throw new Error("mms-forced-align did not export createAligner()");
    }
    aligner = await createAligner({ quantized });
    const rawTimings = await aligner.align(waveform, sampleRate, sanitized.alignedWords);
    const timings = mapAlignedTimingsToDisplay(rawTimings, sanitized.displayTokens, sanitized.tokenToSpan, leadMs);
    const payload = {
      ok: true,
      engine: "mms-forced-align",
      quantized,
      word_count: timings.length,
      timings,
    };
    if (args.out) {
      fs.mkdirSync(path.dirname(path.resolve(args.out)), { recursive: true });
      fs.writeFileSync(args.out, JSON.stringify(payload, null, 2));
    }
    console.log(JSON.stringify(payload));
  } catch (err) {
    const payload = {
      ok: false,
      fallback_required: true,
      engine: "mms-forced-align",
      error: String(err?.message || err),
    };
    if (args.out) {
      fs.mkdirSync(path.dirname(path.resolve(args.out)), { recursive: true });
      fs.writeFileSync(args.out, JSON.stringify(payload, null, 2));
    }
    console.log(JSON.stringify(payload));
    process.exit(2);
  } finally {
    if (aligner && typeof aligner.dispose === "function") {
      await aligner.dispose().catch(() => {});
    }
  }
}

const isEntrypoint = process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href;
if (isEntrypoint) {
  main();
}
