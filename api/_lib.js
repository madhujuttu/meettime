const crypto = require("crypto");
const { Redis } = require("@upstash/redis");
const webpush = require("web-push");

const SUBS_SET_KEY = "mt:subs";
const DUE_ZSET_KEY = "mt:due";
const SUB_KEY = (id) => `mt:sub:${id}`;
const REM_KEY = (member) => `mt:rem:${member}`;
const SUB_REMS_KEY = (id) => `mt:subrems:${id}`;

function getRedisConfig() {
  const url = process.env.UPSTASH_REDIS_REST_URL || process.env.KV_REST_API_URL || "";
  const token = process.env.UPSTASH_REDIS_REST_TOKEN || process.env.KV_REST_API_TOKEN || "";
  return { url, token };
}

function getMissingEnv() {
  const missing = [];
  const { url, token } = getRedisConfig();
  if (!url) missing.push("UPSTASH_REDIS_REST_URL (or KV_REST_API_URL)");
  if (!token) missing.push("UPSTASH_REDIS_REST_TOKEN (or KV_REST_API_TOKEN)");
  if (!process.env.VAPID_PUBLIC_KEY) missing.push("VAPID_PUBLIC_KEY");
  if (!process.env.VAPID_PRIVATE_KEY) missing.push("VAPID_PRIVATE_KEY");
  if (!process.env.CRON_SECRET) missing.push("CRON_SECRET");
  return missing;
}

function isPushConfigured() {
  return getMissingEnv().length === 0;
}

let cachedRedis = null;
function getRedis() {
  if (cachedRedis) return cachedRedis;
  const { url, token } = getRedisConfig();
  if (!url || !token) {
    throw new Error("Redis environment variables are not configured.");
  }
  cachedRedis = new Redis({ url, token });
  return cachedRedis;
}

let vapidReady = false;
function getWebPush() {
  if (!vapidReady) {
    const publicKey = process.env.VAPID_PUBLIC_KEY;
    const privateKey = process.env.VAPID_PRIVATE_KEY;
    const subject = process.env.VAPID_SUBJECT || "mailto:alerts@meettime.app";
    if (!publicKey || !privateKey) {
      throw new Error("VAPID keys are not configured.");
    }
    webpush.setVapidDetails(subject, publicKey, privateKey);
    vapidReady = true;
  }
  return webpush;
}

function hashEndpoint(endpoint) {
  return crypto.createHash("sha256").update(String(endpoint)).digest("hex").slice(0, 24);
}

function isValidUrl(raw) {
  try {
    const parsed = new URL(String(raw || "").trim());
    return parsed.protocol === "https:" || parsed.protocol === "http:";
  } catch {
    return false;
  }
}

function readJsonBody(req) {
  if (!req.body) return {};
  if (typeof req.body === "object") return req.body;
  try {
    return JSON.parse(req.body);
  } catch {
    return {};
  }
}

function sendJson(res, status, data) {
  res.statusCode = status;
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  res.setHeader("Cache-Control", "no-store");
  res.end(JSON.stringify(data));
}

function computeNextTriggerMs(reminder, nowMs) {
  const rec = reminder.recurrence;
  if (!rec || rec === "none") return null;

  const baseMs = Number(reminder.triggerAtMs);
  if (!Number.isFinite(baseMs)) return null;

  // tzOffsetMinutes matches JS Date.getTimezoneOffset() (e.g. -330 for IST UTC+5:30)
  const offsetMs = (Number(reminder.tzOffsetMinutes) || 0) * 60 * 1000;
  // Shift into a pseudo-UTC date that reflects the user's local calendar day
  const local = new Date(baseMs - offsetMs);

  const stepDays = rec === "weekly" ? 7 : 1;
  let guard = 0;
  do {
    local.setUTCDate(local.getUTCDate() + stepDays);
    guard += 1;
    if (guard > 400) return null;
  } while (
    (rec === "weekdays" && (local.getUTCDay() === 0 || local.getUTCDay() === 6)) ||
    local.getTime() + offsetMs <= nowMs
  );

  return local.getTime() + offsetMs;
}

function safeParse(value) {
  if (!value) return null;
  if (typeof value === "object") return value;
  try {
    return JSON.parse(value);
  } catch {
    return null;
  }
}

module.exports = {
  SUBS_SET_KEY,
  DUE_ZSET_KEY,
  SUB_KEY,
  REM_KEY,
  SUB_REMS_KEY,
  getMissingEnv,
  isPushConfigured,
  getRedis,
  getWebPush,
  hashEndpoint,
  isValidUrl,
  readJsonBody,
  sendJson,
  computeNextTriggerMs,
  safeParse
};
