"""
OCR / Handwritten Note Extraction Service using Google Gemini Flash API.
Uses Python stdlib (urllib + base64 + json) so no extra packages are required.
"""
import os
import json
import base64
import logging
import mimetypes
import urllib.request
import urllib.error
from io import BytesIO
from typing import Tuple

logger = logging.getLogger("MeetTime.OCR")

DEFAULT_GEMINI_MODEL = "gemini-3.8-flash"
FALLBACK_GEMINI_MODEL = "gemini-3.5-flash-lite"


def _encode_image(image_path: str, max_side: int = 1600) -> Tuple[str, str]:
    """Read an image file, downscale large photos via Pillow if available, and base64-encode."""
    if not image_path or not os.path.exists(image_path):
        raise FileNotFoundError(f"Image not found: {image_path}")

    try:
        from PIL import Image, ImageOps
        with Image.open(image_path) as img:
            img = ImageOps.exif_transpose(img).convert("RGB")
            if max(img.size) > max_side:
                img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
            buf = BytesIO()
            img.save(buf, format="JPEG", quality=85)
            return "image/jpeg", base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:
        mime, _ = mimetypes.guess_type(image_path)
        mime = mime or "image/jpeg"
        with open(image_path, "rb") as f:
            return mime, base64.b64encode(f.read()).decode("ascii")


def _call_gemini(api_key: str, model: str, mime_type: str, b64_data: str, mode: str) -> Tuple[bool, int, dict]:
    prompt = (
        "This image may be rotated or handwritten. Read all text accurately and format it as "
        "clean meeting prep notes with bullet points. Preserve any code blocks exactly."
        if mode == "summary"
        else "This image may be rotated or handwritten. Extract ALL text and code verbatim, "
        "preserving line breaks and indentation as accurately as possible. Output only the "
        "extracted text with no extra commentary."
    )

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    payload = json.dumps({
        "contents": [
            {
                "parts": [
                    {"text": prompt},
                    {"inline_data": {"mime_type": mime_type, "data": b64_data}}
                ]
            }
        ]
    }).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=payload,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key
        }
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return True, resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", errors="ignore")
        try:
            data = json.loads(raw)
        except Exception:
            data = {"error": {"message": raw[:300]}}
        return False, e.code, data


def extract_text_from_image(
    image_path: str,
    api_key: str = "",
    mode: str = "exact",
    model: str = ""
) -> Tuple[bool, str]:
    """
    Extract handwritten or printed text from an image using Gemini Flash.
    Returns (success, extracted_text_or_error_message).
    """
    key = (api_key or os.environ.get("GEMINI_API_KEY", "")).strip()
    if not key:
        return False, "Gemini API key is required. Get a free key at https://aistudio.google.com/"

    try:
        mime_type, b64_data = _encode_image(image_path)
    except Exception as e:
        logger.error(f"Failed to read image for OCR: {e}")
        return False, f"Could not load image: {e}"

    primary = (model or os.environ.get("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)).strip()
    try:
        ok, status, data = _call_gemini(key, primary, mime_type, b64_data, mode)
        if not ok and status == 404 and primary != FALLBACK_GEMINI_MODEL:
            ok, status, data = _call_gemini(key, FALLBACK_GEMINI_MODEL, mime_type, b64_data, mode)

        if not ok:
            if status == 429:
                return False, "Gemini free tier rate limit reached. Wait a minute and try again."
            msg = data.get("error", {}).get("message", f"HTTP {status}")
            return False, f"Gemini API error: {msg}"

        parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
        text = "".join(p.get("text", "") for p in parts).strip()
        if not text:
            return True, ""
        return True, text
    except Exception as e:
        logger.error(f"Gemini OCR request failed: {e}")
        return False, f"Network error calling Gemini API: {e}"
