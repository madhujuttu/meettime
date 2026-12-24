const {
  DUE_ZSET_KEY,
  SUB_KEY,
  REM_KEY,
  SUB_REMS_KEY,
  getRedis,
  getMissingEnv,
  isPushConfigured,
  isValidUrl,
  readJsonBody,
  sendJson
} = require("./_lib");

const ALLOWED_RECURRENCE = new Set(["none", "daily", "weekdays", "weekly"]);

module.exports = async function handler(req, res) {
  if (!isPushConfigured()) {
    return sendJson(res, 503, {
      error: "Web Push is not configured on the server yet.",
      missing: getMissingEnv()
    });
  }

  const redis = getRedis();

  try {
    if (req.method === "GET") {
      const subId = String((req.query && req.query.subId) || "").trim();
      if (!subId) {
        return sendJson(res, 400, { error: "Missing subId." });
      }
      const members = (await redis.smembers(SUB_REMS_KEY(subId))) || [];
      return sendJson(res, 200, { ok: true, count: members.length });
    }

    if (req.method === "POST") {
      const body = readJsonBody(req);
      const subId = String(body.subId || "").trim();
      const meetingId = String(body.meetingId || "").trim().slice(0, 80);

      if (!subId || !meetingId) {
        return sendJson(res, 400, { error: "Missing subId or meetingId." });
      }

      const member = `${subId}::${meetingId}`;

      // If marked disabled/completed, remove any scheduled push
      if (body.status === "completed" || body.remove === true) {
        await redis.zrem(DUE_ZSET_KEY, member);
        await redis.del(REM_KEY(member));
        await redis.srem(SUB_REMS_KEY(subId), member);
        return sendJson(res, 200, { ok: true, removed: true });
      }

      const subExists = await redis.get(SUB_KEY(subId));
      if (!subExists) {
        return sendJson(res, 404, { error: "Subscription not found. Re-enable alerts on this device." });
      }

      const name = String(body.name || "").trim().slice(0, 120);
      const url = String(body.url || "").trim();
      const rawTriggerMs = Number(body.triggerAtMs);
      const leadMinutes = Math.max(0, Math.min(180, Number(body.leadMinutes) || 0));
      const startAtMs = Number.isFinite(Number(body.startAtMs))
        ? Number(body.startAtMs)
        : rawTriggerMs + leadMinutes * 60 * 1000;
      const recurrence = ALLOWED_RECURRENCE.has(body.recurrence) ? body.recurrence : "none";
      const tzOffsetMinutes = Math.max(-840, Math.min(840, Number(body.tzOffsetMinutes) || 0));
      const platformName = String(body.platformName || "Meeting").slice(0, 40);
      const isSnooze = body.isSnooze === true;

      if (!name || !isValidUrl(url) || !Number.isFinite(rawTriggerMs)) {
        return sendJson(res, 400, { error: "Invalid reminder fields (name, https URL, triggerAtMs)." });
      }

      const nowMs = Date.now();
      let triggerAtMs = rawTriggerMs;
      let stage = "start";

      if (isSnooze) {
        stage = "snooze";
      } else if (leadMinutes > 0 && rawTriggerMs > nowMs - 60 * 1000) {
        stage = "lead";
      } else if (leadMinutes > 0 && startAtMs >= nowMs - 10 * 60 * 1000) {
        // Early reminder already elapsed — jump cleanly to exact start-time push
        triggerAtMs = startAtMs;
        stage = "start";
      }

      // Skip reminders already far in the past (> 10 minutes after start)
      if (triggerAtMs < nowMs - 10 * 60 * 1000 && recurrence === "none") {
        await redis.zrem(DUE_ZSET_KEY, member);
        await redis.del(REM_KEY(member));
        await redis.srem(SUB_REMS_KEY(subId), member);
        return sendJson(res, 200, { ok: true, skippedPast: true });
      }

      const payload = {
        subId,
        meetingId,
        name,
        url,
        platformName,
        triggerAtMs,
        startAtMs,
        stage,
        leadMinutes,
        recurrence,
        tzOffsetMinutes,
        updatedAt: nowMs
      };

      await redis.set(REM_KEY(member), JSON.stringify(payload));
      await redis.zadd(DUE_ZSET_KEY, { score: triggerAtMs, member });
      await redis.sadd(SUB_REMS_KEY(subId), member);

      return sendJson(res, 200, { ok: true, scheduledFor: triggerAtMs, stage });
    }

    if (req.method === "DELETE") {
      const body = readJsonBody(req);
      const subId = String(body.subId || (req.query && req.query.subId) || "").trim();
      const meetingId = String(body.meetingId || (req.query && req.query.meetingId) || "").trim();

      if (!subId || !meetingId) {
        return sendJson(res, 400, { error: "Missing subId or meetingId." });
      }

      const member = `${subId}::${meetingId}`;
      await redis.zrem(DUE_ZSET_KEY, member);
      await redis.del(REM_KEY(member));
      await redis.srem(SUB_REMS_KEY(subId), member);

      return sendJson(res, 200, { ok: true, removed: true });
    }

    return sendJson(res, 405, { error: "Method not allowed" });
  } catch (err) {
    console.error("reminders error:", err);
    return sendJson(res, 500, { error: "Failed to sync reminder." });
  }
};
