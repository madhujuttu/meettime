const { getMissingEnv, isPushConfigured, sendJson } = require("./_lib");

module.exports = async function handler(req, res) {
  if (req.method !== "GET") {
    return sendJson(res, 405, { error: "Method not allowed" });
  }

  const configured = isPushConfigured();
  return sendJson(res, 200, {
    configured,
    vapidPublicKey: configured ? process.env.VAPID_PUBLIC_KEY : null,
    missing: configured ? [] : getMissingEnv()
  });
};
