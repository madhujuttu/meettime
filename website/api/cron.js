const crypto = require("crypto");
const {
  SUBS_SET_KEY,
  DUE_ZSET_KEY,
  SUB_KEY,
  REM_KEY,
  SUB_REMS_KEY,
  getRedis,
  getWebPush,
  getMissingEnv,
  isPushConfigured,
  sendJson,
  computeNextTriggerMs,
  safeParse
} = require("./_lib");

const GRACE_WINDOW_MS = 20 * 60 * 1000;

function isAuthorized(req) {
  const secret = process.env.CRON_SECRET;
  if (!secret) return false;

  const authHeader = req.headers && (req.headers.authorization || req.headers.Authorization);
  let provided = "";
  if (typeof authHeader === "string" && authHeader.startsWith("Bearer ")) {
    provided = authHeader.slice(7).trim();
  } else if (req.query && req.query.secret) {
    provided = String(req.query.secret).trim();
  }

  if (!provided || provided.length !== secret.length) return false;
  return crypto.timingSafeEqual(Buffer.from(provided), Buffer.from(secret));
}

module.exports = async function handler(req, res) {
  if (req.method !== "GET" && req.method !== "POST") {
    return sendJson(res, 405, { error: "Method not allowed" });
  }

  if (!isPushConfigured()) {
    return sendJson(res, 503, {
      error: "Web Push is not configured on the server yet.",
      missing: getMissingEnv()
    });
  }

  if (!isAuthorized(req)) {
    return sendJson(res, 401, { error: "Unauthorized" });
  }

  const redis = getRedis();
  const webpush = getWebPush();
  const nowMs = Date.now();

  let sent = 0;
  let expired = 0;
  let rescheduled = 0;
  let cleanedSubs = 0;

  try {
    const dueMembers = (await redis.zrange(DUE_ZSET_KEY, 0, nowMs, { byScore: true })) || [];

    for (const member of dueMembers) {
      const remRaw = await redis.get(REM_KEY(member));
      const reminder = safeParse(remRaw);

      if (!reminder) {
        await redis.zrem(DUE_ZSET_KEY, member);
        continue;
      }

      const subId = reminder.subId;
      const subRaw = await redis.get(SUB_KEY(subId));
      const subscription = safeParse(subRaw);

      if (!subscription) {
        await redis.zrem(DUE_ZSET_KEY, member);
        await redis.del(REM_KEY(member));
        await redis.srem(SUB_REMS_KEY(subId), member);
        continue;
      }

      // Skip sending very stale alerts (e.g. if cron was paused for hours)
      const isTooOld = nowMs - Number(reminder.triggerAtMs) > GRACE_WINDOW_MS;

      if (!isTooOld) {
        let subtitle = "Starting now — tap to join";
        if (reminder.stage === "lead" && reminder.leadMinutes > 0) {
          subtitle = `Starts in ${reminder.leadMinutes} min — get ready`;
        } else if (reminder.stage === "snooze") {
          subtitle = "Snooze ended — tap to join";
        }
        const pushPayload = JSON.stringify({
          title: `MeetTime: ${reminder.name}`,
          body: `${reminder.platformName || "Meeting"} • ${subtitle}`,
          url: reminder.url,
          meetingId: reminder.meetingId,
          tag: `meettime-${reminder.meetingId}-${reminder.stage || "start"}`
        });

        try {
          await webpush.sendNotification(subscription, pushPayload, { TTL: 300, urgency: "high" });
          sent += 1;
        } catch (pushErr) {
          const status = pushErr && pushErr.statusCode;
          console.error(`Push failed for ${member} (status ${status}):`, pushErr.message);

          if (status === 404 || status === 410) {
            // Subscription is no longer valid — clean up device & all its reminders
            const subMembers = (await redis.smembers(SUB_REMS_KEY(subId))) || [];
            for (const sm of subMembers) {
              await redis.zrem(DUE_ZSET_KEY, sm);
              await redis.del(REM_KEY(sm));
            }
            await redis.del(SUB_REMS_KEY(subId));
            await redis.del(SUB_KEY(subId));
            await redis.srem(SUBS_SET_KEY, subId);
            cleanedSubs += 1;
            continue;
          }
        }
      } else {
        expired += 1;
      }

      // Remove current occurrence
      await redis.zrem(DUE_ZSET_KEY, member);

      // If this was the early lead alert, schedule the exact start-time alert next
      const startAtMs = Number(reminder.startAtMs);
      if (reminder.stage === "lead" && Number.isFinite(startAtMs) && startAtMs > nowMs - 5 * 60 * 1000) {
        const updated = { ...reminder, triggerAtMs: startAtMs, stage: "start", updatedAt: nowMs };
        await redis.set(REM_KEY(member), JSON.stringify(updated));
        await redis.zadd(DUE_ZSET_KEY, { score: startAtMs, member });
        rescheduled += 1;
        continue;
      }

      // Otherwise reschedule recurring meeting for the next occurrence
      const baseForNext = Number.isFinite(startAtMs) ? startAtMs : Number(reminder.triggerAtMs);
      const leadMs = Math.max(0, Number(reminder.leadMinutes) || 0) * 60 * 1000;
      const nextStartMs = computeNextTriggerMs({ ...reminder, triggerAtMs: baseForNext }, nowMs);
      if (nextStartMs) {
        const nextLeadMs = nextStartMs - leadMs;
        const nextStage = leadMs > 0 && nextLeadMs > nowMs ? "lead" : "start";
        const nextTriggerMs = nextStage === "lead" ? nextLeadMs : nextStartMs;
        const updated = {
          ...reminder,
          triggerAtMs: nextTriggerMs,
          startAtMs: nextStartMs,
          stage: nextStage,
          updatedAt: nowMs
        };
        await redis.set(REM_KEY(member), JSON.stringify(updated));
        await redis.zadd(DUE_ZSET_KEY, { score: nextTriggerMs, member });
        rescheduled += 1;
      } else {
        await redis.del(REM_KEY(member));
        await redis.srem(SUB_REMS_KEY(subId), member);
      }
    }

    return sendJson(res, 200, {
      ok: true,
      checked: dueMembers.length,
      sent,
      expired,
      rescheduled,
      cleanedSubs,
      timestamp: new Date(nowMs).toISOString()
    });
  } catch (err) {
    console.error("cron error:", err);
    return sendJson(res, 500, { error: "Cron dispatch failed." });
  }
};
