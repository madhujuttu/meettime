const { readJsonBody, sendJson } = require("./_lib");

const ALLOWED_MIME_TYPES = new Set([
  "image/jpeg",
  "image/jpg",
  "image/png",
  "image/webp",
  "image/heic",
  "image/heif"
]);

const MAX_BASE64_LENGTH = 4_200_000; // ~3 MB binary image

async function callGemini(apiKey, model, mimeType, imageBase64, mode) {
  const prompt = mode === "summary"
    ? "This image may be rotated or handwritten. Read all text accurately and format it as clean, concise meeting prep notes with bullet points. Preserve any code blocks exactly."
    : "This image may be rotated or handwritten. Extract ALL text and code verbatim, preserving line breaks and indentation as accurately as possible. Output only the extracted text (no extra commentary).";

  const endpoint = `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(model)}:generateContent`;
  const resp = await fetch(endpoint, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "x-goog-api-key": apiKey
    },
    body: JSON.stringify({
      contents: [
        {
          parts: [
            { text: prompt },
            {
              inline_data: {
                mime_type: mimeType === "image/jpg" ? "image/jpeg" : mimeType,
                data: imageBase64
              }
            }
          ]
        }
      ]
    })
  });

  const data = await resp.json().catch(() => ({}));
  return { status: resp.status, ok: resp.ok, data };
}

module.exports = async function handler(req, res) {
  if (req.method !== "POST") {
    return sendJson(res, 405, { error: "Method not allowed" });
  }

  const apiKey = (process.env.GEMINI_API_KEY || "").trim();
  if (!apiKey) {
    return sendJson(res, 503, {
      error: "GEMINI_API_KEY is not configured in Vercel Environment Variables yet."
    });
  }

  try {
    const body = readJsonBody(req);
    const rawMime = String(body.mimeType || "image/jpeg").toLowerCase().trim();
    const rawBase64 = String(body.imageBase64 || "").replace(/^data:[^;]+;base64,/, "").trim();
    const mode = body.mode === "summary" ? "summary" : "exact";

    if (!ALLOWED_MIME_TYPES.has(rawMime)) {
      return sendJson(res, 400, { error: "Unsupported image type. Use JPG, PNG, WebP, or HEIC." });
    }
    if (!rawBase64) {
      return sendJson(res, 400, { error: "No image data provided." });
    }
    if (rawBase64.length > MAX_BASE64_LENGTH) {
      return sendJson(res, 413, { error: "Image is too large. Please use an image under 3 MB." });
    }

    const primaryModel = (process.env.GEMINI_MODEL || "gemini-3.8-flash").trim();
    const fallbackModel = primaryModel === "gemini-3.5-flash-lite" ? "gemini-2.5-flash" : "gemini-3.5-flash-lite";

    let result = await callGemini(apiKey, primaryModel, rawMime, rawBase64, mode);
    if (!result.ok && result.status === 404 && fallbackModel !== primaryModel) {
      result = await callGemini(apiKey, fallbackModel, rawMime, rawBase64, mode);
    }

    if (!result.ok) {
      if (result.status === 429) {
        return sendJson(res, 429, { error: "Gemini free tier rate limit reached. Please wait a minute and try again." });
      }
      const msg = (result.data && result.data.error && result.data.error.message) || "Gemini API request failed.";
      return sendJson(res, result.status || 502, { error: msg });
    }

    const parts = result.data?.candidates?.[0]?.content?.parts || [];
    const text = parts.map((p) => p.text || "").join("").trim();
    if (!text) {
      return sendJson(res, 200, { ok: true, text: "", message: "No readable text found in the image." });
    }

    return sendJson(res, 200, { ok: true, text });
  } catch (err) {
    console.error("extract-text error:", err);
    return sendJson(res, 500, { error: "Failed to scan image." });
  }
};
