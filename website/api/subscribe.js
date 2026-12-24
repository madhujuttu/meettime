const {
  SUBS_SET_KEY,
  DUE_ZSET_KEY,
  SUB_KEY,
  REM_KEY,
  SUB_REMS_KEY,
  getRedis,
  getMissingEnv,
  isPushConfigured,
  hashEndpoint,
  isValidUrl,
  readJsonBody,
  sendJson
} = require("./_lib");

module.exports = async function handler(req, res) {
  if (!isPushConfigured()) {
    return sendJson(res, 503, {
      error: "Web Push is not configured on the server yet.",
      missing: getMissingEnv()
    });
  }

  const redis = getRedis();

  try {
    if (req.method === "POST") {
      const body = readJsonBody(req);
      const sub = body.subscription;
      if (!sub || !isValidUrl(sub.endpoint) || !sub.keys || !sub.keys.p256dh || !sub.keys.auth) {
        return sendJson(res, 400, { error: "Invalid push subscription payload." });
      }

      const subId = hashEndpoint(sub.endpoint);
      await redis.set(SUB_KEY(subId), JSON.stringify({
        endpoint: sub.endpoint,
        keys: {
          p256dh: sub.keys.p256dh,
          auth: sub.keys.auth
        },
        updatedAt: Date.now()
      }));
      await redis.sadd(SUBS_SET_KEY, subId);

      return sendJson(res, 200, { ok: true, subId });
    }

    if (req.method === "DELETE") {
      const body = readJsonBody(req);
      const subId = String(body.subId || (req.query && req.query.subId) || "").trim();
      if (!subId) {
        return sendJson(res, 400, { error: "Missing subId." });
      }

      const members = (await redis.smembers(SUB_REMS_KEY(subId))) || [];
      for (const member of members) {
        await redis.zrem(DUE_ZSET_KEY, member);
        await redis.del(REM_KEY(member));
      }
      await redis.del(SUB_REMS_KEY(subId));
      await redis.del(SUB_KEY(subId));
      await redis.srem(SUBS_SET_KEY, subId);

      return sendJson(res, 200, { ok: true, removedReminders: members.length });
    }

    return sendJson(res, 405, { error: "Method not allowed" });
  } catch (err) {
    console.error("subscribe error:", err);
    return sendJson(res, 500, { error: "Failed to update push subscription." });
  }
};
