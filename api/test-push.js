const {
  SUB_KEY,
  getRedis,
  getWebPush,
  getMissingEnv,
  isPushConfigured,
  readJsonBody,
  sendJson,
  safeParse
} = require("./_lib");

module.exports = async function handler(req, res) {
  if (req.method !== "POST") {
    return sendJson(res, 405, { error: "Method not allowed" });
  }

  if (!isPushConfigured()) {
    return sendJson(res, 503, {
      error: "Web Push is not configured on the server yet.",
      missing: getMissingEnv()
    });
  }

  try {
    const body = readJsonBody(req);
    const subId = String(body.subId || "").trim();
    if (!subId) {
      return sendJson(res, 400, { error: "Missing subId." });
    }

    const redis = getRedis();
    const subscription = safeParse(await redis.get(SUB_KEY(subId)));
    if (!subscription) {
      return sendJson(res, 404, { error: "Subscription not found. Tap Enable Alerts again." });
    }

    const webpush = getWebPush();
    await webpush.sendNotification(
      subscription,
      JSON.stringify({
        title: "MeetTime Push Active!",
        body: "Background alerts work even when you remove the app from Recents.",
        url: "https://meet.google.com/new",
        meetingId: "test",
        tag: "meettime-test-push"
      }),
      { TTL: 120, urgency: "high" }
    );

    return sendJson(res, 200, { ok: true });
  } catch (err) {
    console.error("test-push error:", err);
    return sendJson(res, 500, { error: "Failed to send test push notification." });
  }
};
