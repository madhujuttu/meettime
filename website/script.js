// GitHub Release link for the Windows desktop package
const RELEASE_DOWNLOAD_URL = "https://github.com/madhujuttu/meettime/releases/tag/v2.0.0";

const STORAGE_KEY = "meettime_mobile_meetings_v1";
const SOUND_KEY = "meettime_mobile_sound_v1";
const TONE_KEY = "meettime_mobile_tone_v1";
const PUSH_SUB_KEY = "meettime_push_sub_id_v1";

// --- Toast helper ---
const toastEl = document.getElementById("toast");
let toastTimer = null;

function showToast(message) {
  if (!toastEl) return;
  toastEl.textContent = message;
  toastEl.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toastEl.classList.remove("show"), 4200);
}

// --- Windows release download links ---
document.querySelectorAll(".js-download-btn").forEach((btn) => {
  if (RELEASE_DOWNLOAD_URL) {
    btn.setAttribute("href", RELEASE_DOWNLOAD_URL);
    btn.setAttribute("target", "_blank");
    btn.setAttribute("rel", "noopener noreferrer");
  }
});

// --- Hero preview subtle live animation ---
const previewHeroTimerEl = document.getElementById("hero-countdown");
const previewPopupCountdownEl = document.getElementById("popup-countdown");
const previewPopupBarEl = document.getElementById("popup-progress-bar");
let previewHeroSeconds = 14 * 60 + 28;
let previewPopupSeconds = 15;

function pad(n) {
  return String(n).padStart(2, "0");
}

setInterval(() => {
  if (previewHeroTimerEl) {
    previewHeroSeconds = previewHeroSeconds > 0 ? previewHeroSeconds - 1 : 14 * 60 + 28;
    const h = Math.floor(previewHeroSeconds / 3600);
    const m = Math.floor((previewHeroSeconds % 3600) / 60);
    const s = previewHeroSeconds % 60;
    previewHeroTimerEl.textContent = `${pad(h)}:${pad(m)}:${pad(s)}`;
  }
  if (previewPopupCountdownEl && previewPopupBarEl) {
    previewPopupSeconds = previewPopupSeconds > 1 ? previewPopupSeconds - 1 : 15;
    previewPopupCountdownEl.textContent = `Opening in ${previewPopupSeconds} second${previewPopupSeconds === 1 ? "" : "s"}`;
    previewPopupBarEl.style.width = `${Math.round((previewPopupSeconds / 15) * 100)}%`;
  }
}, 1000);

// --- Register PWA Service Worker ---
let swRegistration = null;
if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker
      .register("./sw.js")
      .then((reg) => {
        swRegistration = reg;
      })
      .catch(() => {});
  });
}

// --- PWA Install prompt ---
let deferredInstallPrompt = null;
const installBtn = document.getElementById("btn-install-pwa");

const isStandalone = window.matchMedia("(display-mode: standalone)").matches || window.navigator.standalone === true;
if (isStandalone && installBtn) {
  installBtn.classList.add("hidden");
}

window.addEventListener("beforeinstallprompt", (e) => {
  e.preventDefault();
  deferredInstallPrompt = e;
  if (installBtn && !isStandalone) installBtn.classList.remove("hidden");
});

window.addEventListener("appinstalled", () => {
  deferredInstallPrompt = null;
  if (installBtn) installBtn.classList.add("hidden");
  showToast("MeetTime installed to your home screen!");
});

if (installBtn) {
  installBtn.addEventListener("click", async () => {
    if (deferredInstallPrompt) {
      deferredInstallPrompt.prompt();
      const choice = await deferredInstallPrompt.userChoice;
      deferredInstallPrompt = null;
      if (choice && choice.outcome === "accepted") {
        installBtn.classList.add("hidden");
      }
      return;
    }

    const ua = navigator.userAgent || "";
    const isIOS = /iPad|iPhone|iPod/.test(ua) && !window.MSStream;
    if (isIOS) {
      showToast("iPhone/iPad: Tap the Share button (↑), then tap 'Add to Home Screen' → 'Add'.");
    } else {
      showToast("Android/Desktop: Open browser menu (⋮) → tap 'Install app' or 'Add to Home screen'.");
    }
  });
}

// --- Utilities ---
function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function isValidMeetingUrl(raw) {
  try {
    const parsed = new URL(raw.trim());
    return parsed.protocol === "https:" || parsed.protocol === "http:";
  } catch {
    return false;
  }
}

function detectPlatform(url) {
  const lower = String(url || "").toLowerCase();
  if (lower.includes("meet.google.com")) {
    return { key: "google_meet", name: "Google Meet", badge: "badge-meet" };
  }
  if (lower.includes("zoom.us")) {
    return { key: "zoom", name: "Zoom", badge: "badge-zoom" };
  }
  if (lower.includes("teams.microsoft.com") || lower.includes("teams.live.com")) {
    return { key: "teams", name: "Microsoft Teams", badge: "badge-teams" };
  }
  return { key: "web", name: "Web Meeting", badge: "badge-web" };
}

function toLocalDateStr(d) {
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function toLocalTimeStr(d) {
  return `${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function getMeetingStartDate(m) {
  const [y, mo, da] = m.date.split("-").map(Number);
  const [h, mi] = m.time.split(":").map(Number);
  return new Date(y, (mo || 1) - 1, da || 1, h || 0, mi || 0, 0, 0);
}

function formatReadableDateTime(m) {
  const dt = getMeetingStartDate(m);
  const today = new Date();
  const tomorrow = new Date();
  tomorrow.setDate(today.getDate() + 1);

  let dayLabel = dt.toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" });
  if (toLocalDateStr(dt) === toLocalDateStr(today)) dayLabel = "Today";
  else if (toLocalDateStr(dt) === toLocalDateStr(tomorrow)) dayLabel = "Tomorrow";

  const timeLabel = dt.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
  return `${dayLabel} at ${timeLabel}`;
}

function formatDurationLeft(ms) {
  if (ms <= 0) return "Now";
  const totalSec = Math.floor(ms / 1000);
  const d = Math.floor(totalSec / 86400);
  const h = Math.floor((totalSec % 86400) / 3600);
  const m = Math.floor((totalSec % 3600) / 60);
  const s = totalSec % 60;
  if (d > 0) return `${d}d ${pad(h)}h ${pad(m)}m`;
  return `${pad(h)}:${pad(m)}:${pad(s)}`;
}

function recurrenceLabel(type) {
  if (type === "daily") return "Daily";
  if (type === "weekdays") return "Weekdays";
  if (type === "weekly") return "Weekly";
  return "";
}

function computeNextOccurrence(m) {
  const dt = getMeetingStartDate(m);
  const next = new Date(dt.getTime());
  const now = new Date();

  if (m.recurrence === "daily") {
    do { next.setDate(next.getDate() + 1); } while (next <= now);
  } else if (m.recurrence === "weekdays") {
    do {
      next.setDate(next.getDate() + 1);
    } while (next.getDay() === 0 || next.getDay() === 6 || next <= now);
  } else if (m.recurrence === "weekly") {
    do { next.setDate(next.getDate() + 7); } while (next <= now);
  } else {
    return null;
  }
  return { date: toLocalDateStr(next), time: toLocalTimeStr(next) };
}

// --- Shared Web Audio Notify Tone Engine (auto-unlocked on first tap) ---
let sharedAudioCtx = null;

function getAudioContext() {
  const AudioCtx = window.AudioContext || window.webkitAudioContext;
  if (!AudioCtx) return null;
  if (!sharedAudioCtx) {
    sharedAudioCtx = new AudioCtx();
  }
  if (sharedAudioCtx.state === "suspended") {
    sharedAudioCtx.resume().catch(() => {});
  }
  return sharedAudioCtx;
}

function unlockAudio() {
  try {
    getAudioContext();
  } catch {
    // ignore
  }
}

["pointerdown", "touchstart", "click", "keydown"].forEach((evt) => {
  window.addEventListener(evt, unlockAudio, { once: true, passive: true });
});

function scheduleToneNote(ctx, freq, startOffset, duration, type = "sine", peakGain = 0.2) {
  const osc = ctx.createOscillator();
  const gain = ctx.createGain();
  osc.type = type;
  osc.frequency.setValueAtTime(freq, ctx.currentTime + startOffset);
  gain.gain.setValueAtTime(0.0001, ctx.currentTime + startOffset);
  gain.gain.exponentialRampToValueAtTime(peakGain, ctx.currentTime + startOffset + 0.02);
  gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + startOffset + duration);
  osc.connect(gain);
  gain.connect(ctx.destination);
  osc.start(ctx.currentTime + startOffset);
  osc.stop(ctx.currentTime + startOffset + duration + 0.02);
}

function playAlertChime(force = false, toneOverride = null) {
  if (!force && !soundEnabled) return;
  const tone = toneOverride || selectedTone || "bell";
  try {
    const ctx = getAudioContext();
    if (ctx) {
      if (tone === "bell") {
        // Warm harmonic crystal bell
        scheduleToneNote(ctx, 880, 0.0, 0.7, "sine", 0.22);
        scheduleToneNote(ctx, 1760, 0.0, 0.45, "sine", 0.08);
        scheduleToneNote(ctx, 1174.66, 0.28, 0.75, "sine", 0.2);
        scheduleToneNote(ctx, 2349.32, 0.28, 0.45, "sine", 0.07);
      } else if (tone === "chime") {
        // Soft ascending triad
        [523.25, 659.25, 783.99, 1046.5].forEach((freq, i) => {
          scheduleToneNote(ctx, freq, i * 0.13, 0.45, "sine", 0.18);
        });
      } else if (tone === "classic") {
        // Crisp double ding
        scheduleToneNote(ctx, 1046.5, 0.0, 0.28, "triangle", 0.24);
        scheduleToneNote(ctx, 1046.5, 0.28, 0.36, "triangle", 0.22);
      } else if (tone === "urgent") {
        // Attention-grabbing repeating alarm beeps
        for (let i = 0; i < 4; i++) {
          scheduleToneNote(ctx, 980, i * 0.22, 0.14, "square", 0.14);
          scheduleToneNote(ctx, 740, i * 0.22 + 0.1, 0.1, "square", 0.1);
        }
      } else if (tone === "marimba") {
        // Bright playful marimba sequence
        [587.33, 783.99, 659.25, 880, 1046.5].forEach((freq, i) => {
          scheduleToneNote(ctx, freq, i * 0.11, 0.22, "triangle", 0.24);
        });
      }
    }
    if (navigator.vibrate) {
      navigator.vibrate(tone === "urgent" ? [280, 90, 280, 90, 280] : [180, 80, 180]);
    }
  } catch {
    // Audio blocked before user gesture; ignore gracefully
  }
}

// Listen for push notifications forwarded by Service Worker to play selected custom tone
if ("serviceWorker" in navigator) {
  navigator.serviceWorker.addEventListener("message", (event) => {
    if (event.data && event.data.type === "PLAY_ALERT_TONE") {
      playAlertChime(false);
    }
  });
}

// --- State ---
let meetings = loadMeetings();
let currentFilter = "upcoming";
let soundEnabled = localStorage.getItem(SOUND_KEY) !== "false";
let selectedTone = localStorage.getItem(TONE_KEY) || "bell";
let activeModalMeeting = null;
let modalQueue = [];
let modalCountdownTimer = null;
let modalRepeatTimer = null;
let modalRemaining = 15;
let modalTotal = 15;

function loadMeetings() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function saveMeetings() {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(meetings));
  } catch {
    showToast("Could not save to browser storage.");
  }
}

// --- DOM refs ---
const formEl = document.getElementById("meeting-form");
const formTitleEl = document.getElementById("form-title");
const idInput = document.getElementById("meeting-id");
const nameInput = document.getElementById("meeting-name");
const urlInput = document.getElementById("meeting-url");
const dateInput = document.getElementById("meeting-date");
const timeInput = document.getElementById("meeting-time");
const leadInput = document.getElementById("meeting-lead");
const recurrenceInput = document.getElementById("meeting-recurrence");
const durationInput = document.getElementById("meeting-duration");
const countdownInput = document.getElementById("meeting-countdown");
const notesInput = document.getElementById("meeting-notes");
const detectedPlatformEl = document.getElementById("detected-platform");
const listEl = document.getElementById("meetings-list");
const soundToggle = document.getElementById("toggle-sound");
const toneSelect = document.getElementById("tone-select");
const testToneBtn = document.getElementById("btn-test-tone");
const alertsBtn = document.getElementById("btn-enable-alerts");
const testPushBtn = document.getElementById("btn-test-push");
const pushStatusBanner = document.getElementById("push-status-banner");
const nextTitleEl = document.getElementById("next-meeting-title");
const nextMetaEl = document.getElementById("next-meeting-meta");
const nextTimerEl = document.getElementById("next-meeting-timer");
const nextJoinEl = document.getElementById("next-meeting-join");

// Modal refs
const modalEl = document.getElementById("reminder-modal");
const modalPillEl = document.getElementById("modal-platform-pill");
const modalNameEl = document.getElementById("modal-meeting-name");
const modalTimeEl = document.getElementById("modal-meeting-time");
const modalCountdownEl = document.getElementById("modal-countdown-text");
const modalBarEl = document.getElementById("modal-progress-bar");
const modalNotesEl = document.getElementById("modal-meeting-notes");
const modalUrlEl = document.getElementById("modal-meeting-url");
const modalJoinBtn = document.getElementById("modal-join-btn");
const modalSnoozeBtn = document.getElementById("modal-snooze-btn");
const modalDismissBtn = document.getElementById("modal-dismiss-btn");

if (soundToggle) {
  soundToggle.checked = soundEnabled;
  soundToggle.addEventListener("change", () => {
    soundEnabled = soundToggle.checked;
    localStorage.setItem(SOUND_KEY, String(soundEnabled));
    if (soundEnabled) playAlertChime(true);
  });
}

if (toneSelect) {
  toneSelect.value = selectedTone;
  toneSelect.addEventListener("change", () => {
    selectedTone = toneSelect.value;
    localStorage.setItem(TONE_KEY, selectedTone);
    playAlertChime(true, selectedTone);
  });
}

if (testToneBtn) {
  testToneBtn.addEventListener("click", () => {
    playAlertChime(true, selectedTone);
    showToast(`Playing "${toneSelect?.selectedOptions?.[0]?.text || selectedTone}" tone`);
  });
}

// --- Notification permission & Background Web Push ---
let pushServerConfig = { configured: false, vapidPublicKey: null, missing: [] };
let pushSubId = localStorage.getItem(PUSH_SUB_KEY) || "";

function urlBase64ToUint8Array(base64String) {
  const padding = "=".repeat((4 - (base64String.length % 4)) % 4);
  const base64 = (base64String + padding).replace(/-/g, "+").replace(/_/g, "/");
  const rawData = atob(base64);
  const outputArray = new Uint8Array(rawData.length);
  for (let i = 0; i < rawData.length; ++i) {
    outputArray[i] = rawData.charCodeAt(i);
  }
  return outputArray;
}

function updatePushBanner() {
  if (!pushStatusBanner) return;
  if (pushServerConfig.configured && pushSubId && Notification.permission === "granted") {
    pushStatusBanner.innerHTML =
      "<strong>Background Push Active:</strong> Notifications will arrive even if you close or remove MeetTime from Recents. Tap <strong>Test Push</strong> to verify.";
    testPushBtn?.classList.remove("hidden");
  } else if (pushServerConfig.configured) {
    pushStatusBanner.innerHTML =
      "<strong>Background Push Ready:</strong> Tap <strong>Enable Alerts</strong> to receive notifications even when MeetTime is closed from Recents. <em>(iPhone requires Add to Home Screen.)</em>";
    testPushBtn?.classList.add("hidden");
  } else {
    pushStatusBanner.innerHTML =
      "<strong>Background Push setup pending:</strong> Add Redis + VAPID env vars in Vercel to wake your phone when closed from Recents. Until then, in-app alerts &amp; <strong>.ics Alarm</strong> work right now.";
    testPushBtn?.classList.add("hidden");
  }
}

async function initPushConfig() {
  try {
    const resp = await fetch("./api/config", { cache: "no-store" });
    if (!resp.ok) throw new Error("config fetch failed");
    const data = await resp.json();
    pushServerConfig = data;
    updatePushBanner();

    if (data.configured && "Notification" in window && Notification.permission === "granted" && "PushManager" in window) {
      if (!pushSubId) {
        await subscribeToServerPush(false);
      } else {
        await syncAllUpcomingToServer();
      }
    }
  } catch {
    updatePushBanner();
  }
}

async function getReadyServiceWorker() {
  if (swRegistration) return swRegistration;
  if (!("serviceWorker" in navigator)) return null;
  try {
    swRegistration = await navigator.serviceWorker.ready;
    return swRegistration;
  } catch {
    return null;
  }
}

async function subscribeToServerPush(notifyUser = true) {
  if (!pushServerConfig.configured || !pushServerConfig.vapidPublicKey) return false;
  if (!("PushManager" in window)) {
    if (notifyUser) showToast("This browser does not support Web Push. Use .ics Alarm instead.");
    return false;
  }
  const reg = await getReadyServiceWorker();
  if (!reg) return false;

  try {
    let sub = await reg.pushManager.getSubscription();
    if (!sub) {
      sub = await reg.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: urlBase64ToUint8Array(pushServerConfig.vapidPublicKey)
      });
    }

    const resp = await fetch("./api/subscribe", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ subscription: sub.toJSON() })
    });
    if (!resp.ok) return false;
    const data = await resp.json();
    if (data && data.subId) {
      pushSubId = data.subId;
      localStorage.setItem(PUSH_SUB_KEY, pushSubId);
      updatePushBanner();
      await syncAllUpcomingToServer();
      if (notifyUser) showToast("Background Push enabled! Alerts will fire even when removed from Recents.");
      return true;
    }
  } catch (err) {
    console.warn("Push subscribe error:", err);
    if (notifyUser) showToast("Could not enable Background Push. Check browser permissions or add to Home Screen on iOS.");
  }
  return false;
}

async function syncReminderToServer(m, remove = false, isSnooze = false) {
  if (!pushServerConfig.configured || !pushSubId || !m || !m.id) return;
  try {
    const startMs = getMeetingStartDate(m).getTime();
    const snoozing = isSnooze || (m.snoozeUntil && m.snoozeUntil > Date.now());
    const triggerAtMs = snoozing
      ? m.snoozeUntil
      : startMs - (m.leadMinutes || 0) * 60 * 1000;

    const resp = await fetch("./api/reminders", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        subId: pushSubId,
        meetingId: m.id,
        name: m.name,
        url: m.url,
        platformName: detectPlatform(m.url).name,
        triggerAtMs,
        startAtMs: startMs,
        isSnooze: Boolean(snoozing),
        leadMinutes: m.leadMinutes || 0,
        recurrence: m.recurrence || "none",
        tzOffsetMinutes: new Date().getTimezoneOffset(),
        status: m.status || "upcoming",
        remove: remove === true
      })
    });

    if (resp.status === 404) {
      // Subscription was cleaned up on server; reset locally so user can re-enable
      pushSubId = "";
      localStorage.removeItem(PUSH_SUB_KEY);
      updatePushBanner();
    }
  } catch {
    // Offline or network hiccup — local alerts still work
  }
}

async function syncAllUpcomingToServer() {
  if (!pushServerConfig.configured || !pushSubId) return;
  for (const m of meetings) {
    if (m.status !== "completed") {
      await syncReminderToServer(m, false);
    }
  }
}

function updateAlertsButton() {
  if (!alertsBtn) return;
  if (!("Notification" in window)) {
    alertsBtn.textContent = "Alerts Unavailable";
    alertsBtn.disabled = true;
    return;
  }
  if (Notification.permission === "granted") {
    alertsBtn.textContent = pushSubId ? "✓ Push Enabled" : "✓ Alerts Enabled";
    alertsBtn.classList.add("btn-success");
    alertsBtn.classList.remove("btn-ghost");
  } else if (Notification.permission === "denied") {
    alertsBtn.textContent = "Alerts Blocked";
  } else {
    alertsBtn.textContent = "🔔 Enable Alerts";
  }
}

updateAlertsButton();
initPushConfig();

if (alertsBtn) {
  alertsBtn.addEventListener("click", async () => {
    if (!("Notification" in window)) {
      showToast("Your browser does not support notifications. Use .ics Alarm on any meeting instead.");
      return;
    }
    try {
      const perm = await Notification.requestPermission();
      updateAlertsButton();
      if (perm === "granted") {
        if (pushServerConfig.configured) {
          const ok = await subscribeToServerPush(true);
          updateAlertsButton();
          if (ok) return;
        }
        showToast("Browser alerts enabled! Add server env vars for closed-app push notifications.");
        sendBrowserNotification({
          title: "MeetTime Alerts Ready",
          body: "You'll be notified when your meetings are about to start.",
          url: ""
        });
      } else {
        showToast("Notifications blocked — use the .ics Alarm button to add reminders to your phone's Calendar.");
      }
    } catch {
      showToast("Enable notifications in browser settings or use .ics Calendar alarms.");
    }
  });
}

if (testPushBtn) {
  testPushBtn.addEventListener("click", async () => {
    if (!pushSubId) {
      showToast("Tap Enable Alerts first to register this device.");
      return;
    }
    testPushBtn.disabled = true;
    try {
      const resp = await fetch("./api/test-push", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ subId: pushSubId })
      });
      if (resp.ok) {
        showToast("Test push sent! Lock your phone or check the notification shade.");
      } else {
        const err = await resp.json().catch(() => ({}));
        showToast(err.error || "Could not send test push.");
      }
    } catch {
      showToast("Network error sending test push.");
    } finally {
      testPushBtn.disabled = false;
    }
  });
}

function sendBrowserNotification({ title, body, url }) {
  if (!("Notification" in window) || Notification.permission !== "granted") return;
  const options = {
    body,
    icon: "./icon-192.png",
    badge: "./icon-192.png",
    tag: `meettime-${Date.now()}`,
    renotify: true,
    requireInteraction: true,
    data: { url: url || "" },
    actions: url ? [{ action: "join", title: "Join Meeting" }] : []
  };
  try {
    if (swRegistration && swRegistration.showNotification) {
      swRegistration.showNotification(title, options);
    } else {
      const n = new Notification(title, { body, icon: "./icon-192.png" });
      if (url) {
        n.onclick = () => {
          window.open(url, "_blank", "noopener,noreferrer");
          n.close();
        };
      }
    }
  } catch {
    // Silent fallback — in-app modal still shows
  }
}

// --- Form controls ---
function setDefaultDateTime() {
  const soon = new Date(Date.now() + 10 * 60 * 1000);
  if (dateInput) dateInput.value = toLocalDateStr(soon);
  if (timeInput) timeInput.value = toLocalTimeStr(soon);
}

function openForm(meeting = null) {
  if (!formEl) return;
  if (meeting) {
    formTitleEl.textContent = "Edit Meeting Reminder";
    idInput.value = meeting.id;
    nameInput.value = meeting.name;
    urlInput.value = meeting.url;
    dateInput.value = meeting.date;
    timeInput.value = meeting.time;
    leadInput.value = String(meeting.leadMinutes ?? 5);
    recurrenceInput.value = meeting.recurrence || "none";
    durationInput.value = meeting.durationMinutes ? String(meeting.durationMinutes) : "";
    countdownInput.value = String(meeting.countdownSeconds || 15);
    notesInput.value = meeting.notes || "";
  } else {
    formTitleEl.textContent = "Schedule New Meeting";
    formEl.reset();
    idInput.value = "";
    leadInput.value = "5";
    durationInput.value = "30";
    countdownInput.value = "15";
    setDefaultDateTime();
  }
  updateDetectedPlatform();
  formEl.classList.remove("hidden");
  formEl.scrollIntoView({ behavior: "smooth", block: "nearest" });
  nameInput.focus();
}

function closeForm() {
  if (formEl) formEl.classList.add("hidden");
}

function updateDetectedPlatform() {
  if (!detectedPlatformEl || !urlInput) return;
  const val = urlInput.value.trim();
  if (!val) {
    detectedPlatformEl.textContent = "Platform auto-detected from URL";
    return;
  }
  if (!isValidMeetingUrl(val)) {
    detectedPlatformEl.textContent = "Enter a valid https:// meeting URL";
    return;
  }
  detectedPlatformEl.textContent = `Detected: ${detectPlatform(val).name}`;
}

document.getElementById("btn-add-meeting")?.addEventListener("click", () => openForm(null));
document.getElementById("btn-close-form")?.addEventListener("click", closeForm);
document.getElementById("btn-cancel-form")?.addEventListener("click", closeForm);
urlInput?.addEventListener("input", updateDetectedPlatform);

formEl?.addEventListener("submit", (e) => {
  e.preventDefault();
  const name = nameInput.value.trim();
  const url = urlInput.value.trim();
  const date = dateInput.value;
  const time = timeInput.value;

  if (!name) {
    showToast("Please enter a meeting title.");
    nameInput.focus();
    return;
  }
  if (!isValidMeetingUrl(url)) {
    showToast("Please enter a valid meeting link starting with https://");
    urlInput.focus();
    return;
  }
  if (!date || !time) {
    showToast("Please pick both a date and start time.");
    return;
  }

  const existingId = idInput.value;
  const data = {
    id: existingId || `mtg_${Date.now()}_${Math.random().toString(36).slice(2, 7)}`,
    name,
    url,
    platform: detectPlatform(url).key,
    date,
    time,
    leadMinutes: Math.max(0, parseInt(leadInput.value, 10) || 0),
    recurrence: recurrenceInput.value || "none",
    durationMinutes: durationInput.value ? parseInt(durationInput.value, 10) : null,
    countdownSeconds: Math.min(120, Math.max(5, parseInt(countdownInput.value, 10) || 15)),
    notes: notesInput.value.trim(),
    status: "upcoming",
    alertedKey: null,
    startAlertedKey: null,
    snoozeUntil: null
  };

  if (existingId) {
    const idx = meetings.findIndex((m) => m.id === existingId);
    if (idx >= 0) meetings[idx] = data;
    showToast(pushSubId ? "Reminder updated & synced for background push." : "Meeting reminder updated.");
  } else {
    meetings.push(data);
    showToast(pushSubId ? "Reminder saved & scheduled for background push!" : "Reminder saved! Tap .ics Alarm for a locked-phone calendar alert.");
  }

  saveMeetings();
  syncReminderToServer(data, false);
  closeForm();
  renderMeetings();
});

// --- Filter tabs ---
document.querySelectorAll(".filter-tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    currentFilter = tab.dataset.filter || "upcoming";
    document.querySelectorAll(".filter-tab").forEach((t) => t.classList.toggle("active", t === tab));
    renderMeetings();
  });
});

// --- RFC 5545 .ics calendar export (works offline on iOS & Android) ---
function escapeIcs(text) {
  return String(text || "")
    .replace(/\\/g, "\\\\")
    .replace(/;/g, "\\;")
    .replace(/,/g, "\\,")
    .replace(/\r?\n/g, "\\n");
}

function formatIcsLocal(d) {
  return `${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}T${pad(d.getHours())}${pad(d.getMinutes())}00`;
}

function downloadIcsAlarm(m) {
  const start = getMeetingStartDate(m);
  const end = new Date(start.getTime() + (m.durationMinutes || 30) * 60 * 1000);
  const nowUtc = new Date().toISOString().replace(/[-:]/g, "").split(".")[0] + "Z";
  const lead = Math.max(0, m.leadMinutes || 0);
  const descParts = [`Join meeting: ${m.url}`];
  if (m.notes) descParts.push("", m.notes);

  const lines = [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//MeetTime//Mobile Reminder PWA//EN",
    "CALSCALE:GREGORIAN",
    "METHOD:PUBLISH",
    "BEGIN:VEVENT",
    `UID:${m.id}@meettime.app`,
    `DTSTAMP:${nowUtc}`,
    `DTSTART:${formatIcsLocal(start)}`,
    `DTEND:${formatIcsLocal(end)}`,
    `SUMMARY:${escapeIcs(m.name)}`,
    `DESCRIPTION:${escapeIcs(descParts.join("\n"))}`,
    `LOCATION:${escapeIcs(m.url)}`,
    `URL:${m.url}`
  ];

  if (m.recurrence === "daily") lines.push("RRULE:FREQ=DAILY");
  else if (m.recurrence === "weekdays") lines.push("RRULE:FREQ=WEEKLY;BYDAY=MO,TU,WE,TH,FR");
  else if (m.recurrence === "weekly") lines.push("RRULE:FREQ=WEEKLY");

  lines.push(
    "BEGIN:VALARM",
    "ACTION:DISPLAY",
    `DESCRIPTION:${escapeIcs(`Starting soon: ${m.name}`)}`,
    `TRIGGER:-PT${lead}M`,
    "END:VALARM",
    "END:VEVENT",
    "END:VCALENDAR"
  );

  const blob = new Blob([lines.join("\r\n")], { type: "text/calendar;charset=utf-8" });
  const a = document.createElement("a");
  const safeFile = m.name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "meeting";
  a.href = URL.createObjectURL(blob);
  a.download = `${safeFile}.ics`;
  document.body.appendChild(a);
  a.click();
  setTimeout(() => {
    URL.revokeObjectURL(a.href);
    a.remove();
  }, 500);

  showToast(`Calendar alarm exported (${lead === 0 ? "at start time" : `${lead}m before`}). Open the .ics file to save it.`);
}

// --- Reminder Popup Modal ---
function showReminderModal(meeting, isTest = false, subtitleOverride = null) {
  if (activeModalMeeting && !isTest) {
    // Queue so simultaneous meetings are never dropped
    if (!modalQueue.some((q) => q.meeting.id === meeting.id && q.subtitle === subtitleOverride)) {
      modalQueue.push({ meeting, subtitle: subtitleOverride });
    }
    return;
  }

  activeModalMeeting = isTest ? { ...meeting, isTest: true } : meeting;
  const plat = detectPlatform(meeting.url);
  modalPillEl.textContent = `${plat.name.toUpperCase()} REMINDER`;
  modalNameEl.textContent = meeting.name;
  modalTimeEl.textContent = subtitleOverride
    || (isTest ? "Preview reminder popup • Ready to join" : formatReadableDateTime(meeting));
  modalUrlEl.textContent = meeting.url;
  modalJoinBtn.setAttribute("href", meeting.url);

  if (meeting.notes) {
    modalNotesEl.textContent = meeting.notes;
    modalNotesEl.classList.remove("hidden");
  } else {
    modalNotesEl.classList.add("hidden");
  }

  modalTotal = Math.max(5, meeting.countdownSeconds || 15);
  modalRemaining = modalTotal;
  updateModalCountdown();

  clearInterval(modalCountdownTimer);
  modalCountdownTimer = setInterval(() => {
    if (modalRemaining > 0) {
      modalRemaining -= 1;
      updateModalCountdown();
    } else {
      clearInterval(modalCountdownTimer);
      modalCountdownEl.textContent = "Time to join! Tap Join Meeting below.";
    }
  }, 1000);

  // Play notify tone immediately & repeat gently up to 3 times while open
  clearInterval(modalRepeatTimer);
  playAlertChime(false);
  let repeats = 0;
  modalRepeatTimer = setInterval(() => {
    repeats += 1;
    if (!activeModalMeeting || repeats >= 3) {
      clearInterval(modalRepeatTimer);
      return;
    }
    playAlertChime(false);
  }, 4000);

  modalEl.classList.remove("hidden");
}

function updateModalCountdown() {
  modalCountdownEl.textContent = modalRemaining > 0
    ? `Join ready in ${modalRemaining} second${modalRemaining === 1 ? "" : "s"}`
    : "Time to join! Tap Join Meeting below.";
  modalBarEl.style.width = `${Math.round((modalRemaining / Math.max(1, modalTotal)) * 100)}%`;
}

function closeReminderModal() {
  clearInterval(modalCountdownTimer);
  clearInterval(modalRepeatTimer);
  modalEl.classList.add("hidden");
  activeModalMeeting = null;

  // Show next queued meeting alert if another fired simultaneously
  if (modalQueue.length > 0) {
    const nextItem = modalQueue.shift();
    setTimeout(() => showReminderModal(nextItem.meeting, false, nextItem.subtitle), 200);
  }
}

modalDismissBtn?.addEventListener("click", () => {
  if (activeModalMeeting && !activeModalMeeting.isTest) {
    const target = meetings.find((m) => m.id === activeModalMeeting.id);
    if (target) {
      const triggerKey = `${target.date}T${target.time}`;
      target.alertedKey = triggerKey;
      target.snoozeUntil = null;
      saveMeetings();
    }
  }
  closeReminderModal();
  renderMeetings();
});

modalSnoozeBtn?.addEventListener("click", () => {
  if (activeModalMeeting && !activeModalMeeting.isTest) {
    const target = meetings.find((m) => m.id === activeModalMeeting.id);
    if (target) {
      target.snoozeUntil = Date.now() + 5 * 60 * 1000;
      saveMeetings();
      syncReminderToServer(target, false, true);
      showToast(`Snoozed "${target.name}" for 5 minutes.`);
    }
  } else {
    showToast("Preview snoozed for 5 minutes.");
  }
  closeReminderModal();
  renderMeetings();
});

modalJoinBtn?.addEventListener("click", () => {
  if (activeModalMeeting && !activeModalMeeting.isTest) {
    const target = meetings.find((m) => m.id === activeModalMeeting.id);
    if (target) {
      const triggerKey = `${target.date}T${target.time}`;
      target.alertedKey = triggerKey;
      target.startAlertedKey = triggerKey;
      target.snoozeUntil = null;
      saveMeetings();
    }
  }
  closeReminderModal();
  renderMeetings();
});

document.getElementById("btn-test-alert")?.addEventListener("click", () => {
  const sample = {
    id: "preview",
    name: "Client Strategy Meeting",
    url: "https://meet.google.com/new",
    date: toLocalDateStr(new Date()),
    time: toLocalTimeStr(new Date()),
    countdownSeconds: 15,
    notes: "Sample agenda: Review roadmap & share demo link."
  };
  showReminderModal(sample, true);
  sendBrowserNotification({
    title: "MeetTime Test Reminder",
    body: "Client Strategy Meeting • Tap to join",
    url: sample.url
  });
});

// --- Render meetings list & next banner ---
function getFilteredMeetings() {
  const todayStr = toLocalDateStr(new Date());
  const sorted = [...meetings].sort((a, b) => getMeetingStartDate(a) - getMeetingStartDate(b));

  if (currentFilter === "upcoming") return sorted.filter((m) => m.status !== "completed");
  if (currentFilter === "today") return sorted.filter((m) => m.date === todayStr && m.status !== "completed");
  if (currentFilter === "completed") return sorted.filter((m) => m.status === "completed");
  return sorted;
}

function renderMeetings() {
  if (!listEl) return;
  const filtered = getFilteredMeetings();

  if (filtered.length === 0) {
    const msg = currentFilter === "completed"
      ? "Completed meetings will appear here."
      : "Tap <strong>+ Schedule Meeting</strong> to add your first reminder with one-tap Join and .ics Calendar alarm.";
    listEl.innerHTML = `<div class="empty-state"><h3>No meetings here</h3><p>${msg}</p></div>`;
    updateLiveCountdowns();
    return;
  }

  listEl.innerHTML = filtered.map((m) => {
    const plat = detectPlatform(m.url);
    const recur = recurrenceLabel(m.recurrence);
    const dur = m.durationMinutes ? ` • ${m.durationMinutes}m` : "";
    const leadText = m.leadMinutes > 0 ? ` • Alert ${m.leadMinutes}m before` : " • Alert at start";
    const isDone = m.status === "completed";

    return `
      <article class="meeting-card ${isDone ? "completed" : ""}" data-id="${escapeHtml(m.id)}">
        <div class="mc-top">
          <div>
            <div class="mc-title-row">
              <h3 class="mc-title">${escapeHtml(m.name)}</h3>
              <span class="badge ${plat.badge}">${escapeHtml(plat.name)}</span>
              ${recur ? `<span class="badge badge-recur">${escapeHtml(recur)}</span>` : ""}
              ${isDone ? `<span class="badge badge-done">Completed</span>` : ""}
            </div>
            <div class="mc-meta">${escapeHtml(formatReadableDateTime(m))}${escapeHtml(dur)}${escapeHtml(leadText)}</div>
          </div>
          <span class="mc-countdown" data-countdown-id="${escapeHtml(m.id)}">${isDone ? "Done" : "--:--:--"}</span>
        </div>

        ${m.notes ? `<p class="mc-notes">${escapeHtml(m.notes)}</p>` : ""}

        <div class="mc-actions">
          <a href="${escapeHtml(m.url)}" class="btn btn-xs btn-primary" target="_blank" rel="noopener noreferrer">Join</a>
          <button type="button" class="btn btn-xs btn-ghost" data-action="ics" data-id="${escapeHtml(m.id)}">&#128197; .ics Alarm</button>
          <button type="button" class="btn btn-xs btn-ghost" data-action="edit" data-id="${escapeHtml(m.id)}">Edit</button>
          <button type="button" class="btn btn-xs btn-ghost" data-action="toggle-done" data-id="${escapeHtml(m.id)}">${isDone ? "Restore" : "Done"}</button>
          <button type="button" class="btn btn-xs btn-danger-outline" data-action="delete" data-id="${escapeHtml(m.id)}">Delete</button>
        </div>
      </article>
    `;
  }).join("");

  updateLiveCountdowns();
}

listEl?.addEventListener("click", (e) => {
  const btn = e.target.closest("button[data-action]");
  if (!btn) return;
  const id = btn.dataset.id;
  const action = btn.dataset.action;
  const m = meetings.find((x) => x.id === id);
  if (!m) return;

  if (action === "ics") {
    downloadIcsAlarm(m);
  } else if (action === "edit") {
    openForm(m);
  } else if (action === "toggle-done") {
    if (m.status === "completed") {
      m.status = "upcoming";
      m.alertedKey = null;
      m.startAlertedKey = null;
    } else if (m.recurrence && m.recurrence !== "none") {
      const next = computeNextOccurrence(m);
      if (next) {
        m.date = next.date;
        m.time = next.time;
        m.alertedKey = null;
        m.startAlertedKey = null;
        m.snoozeUntil = null;
        showToast(`Advanced recurring meeting to ${formatReadableDateTime(m)}.`);
      }
    } else {
      m.status = "completed";
    }
    saveMeetings();
    syncReminderToServer(m, m.status === "completed");
    renderMeetings();
  } else if (action === "delete") {
    meetings = meetings.filter((x) => x.id !== id);
    saveMeetings();
    syncReminderToServer(m, true);
    showToast("Meeting deleted.");
    renderMeetings();
  }
});

// --- Live countdown tick + reminder trigger engine ---
function updateLiveCountdowns() {
  const now = Date.now();
  const upcoming = meetings
    .filter((m) => m.status !== "completed")
    .sort((a, b) => getMeetingStartDate(a) - getMeetingStartDate(b));

  // Update Next Meeting Banner
  const next = upcoming[0];
  if (next && nextTitleEl && nextMetaEl && nextTimerEl && nextJoinEl) {
    const startMs = getMeetingStartDate(next).getTime();
    const diff = startMs - now;
    const plat = detectPlatform(next.url);
    nextTitleEl.textContent = next.name;
    nextMetaEl.textContent = `${plat.name} • ${formatReadableDateTime(next)}`;
    nextTimerEl.textContent = diff <= 0 ? "NOW" : formatDurationLeft(diff);
    nextJoinEl.setAttribute("href", next.url);
    nextJoinEl.classList.remove("hidden");
  } else if (nextTitleEl && nextMetaEl && nextTimerEl && nextJoinEl) {
    nextTitleEl.textContent = "No upcoming meetings";
    nextMetaEl.textContent = "Tap \"+ Schedule Meeting\" to set your first reminder.";
    nextTimerEl.textContent = "--:--:--";
    nextJoinEl.classList.add("hidden");
  }

  // Update individual card countdowns & check reminder triggers
  for (const m of meetings) {
    if (m.status === "completed") continue;
    const startMs = getMeetingStartDate(m).getTime();
    const diff = startMs - now;
    const badgeEl = listEl?.querySelector(`[data-countdown-id="${m.id}"]`);
    const cardEl = listEl?.querySelector(`.meeting-card[data-id="${m.id}"]`);

    if (badgeEl) {
      if (m.snoozeUntil && m.snoozeUntil > now) {
        badgeEl.textContent = `Snoozed ${formatDurationLeft(m.snoozeUntil - now)}`;
      } else if (diff <= 0 && diff > -60 * 60 * 1000) {
        badgeEl.textContent = "Live / Join";
        badgeEl.classList.add("live");
      } else if (diff < -60 * 60 * 1000) {
        badgeEl.textContent = "Past";
      } else {
        badgeEl.textContent = formatDurationLeft(diff);
        badgeEl.classList.remove("live");
      }
    }

    const triggerMs = startMs - (m.leadMinutes || 0) * 60 * 1000;
    const isDueSoon = now >= triggerMs && diff > -15 * 60 * 1000;
    if (cardEl) cardEl.classList.toggle("due-soon", isDueSoon);

    const triggerKey = `${m.date}T${m.time}`;

    // 1. Snooze alert fired (never blocked by another open modal!)
    if (m.snoozeUntil && now >= m.snoozeUntil) {
      m.snoozeUntil = null;
      saveMeetings();
      showReminderModal(m, false, "Snooze ended • Ready to join");
      sendBrowserNotification({
        title: `Reminder: ${m.name}`,
        body: `${detectPlatform(m.url).name} • Snooze ended — tap to join`,
        url: m.url
      });
      continue;
    }

    if (m.snoozeUntil) continue;

    // 2. Final alert at EXACT start time (always fires even if early lead alert already fired)
    if (m.startAlertedKey !== triggerKey && now >= startMs && now <= startMs + 15 * 60 * 1000) {
      m.alertedKey = triggerKey;
      m.startAlertedKey = triggerKey;
      saveMeetings();
      showReminderModal(m, false, "Starting now • Tap Join Meeting");
      sendBrowserNotification({
        title: `Starting NOW: ${m.name}`,
        body: `${detectPlatform(m.url).name} • Tap to join`,
        url: m.url
      });
      continue;
    }

    // 3. Early lead reminder (e.g., 5 min before start)
    if (
      (m.leadMinutes || 0) > 0 &&
      m.alertedKey !== triggerKey &&
      now >= triggerMs &&
      now < startMs
    ) {
      m.alertedKey = triggerKey;
      saveMeetings();
      showReminderModal(m, false, `Starts in ${m.leadMinutes} min • ${formatReadableDateTime(m)}`);
      sendBrowserNotification({
        title: `Starting soon: ${m.name}`,
        body: `${detectPlatform(m.url).name} • ${formatReadableDateTime(m)}`,
        url: m.url
      });
    }
  }
}

// Init + immediate catch-up when returning to tab or unlocking phone
renderMeetings();
setInterval(updateLiveCountdowns, 1000);
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) updateLiveCountdowns();
});
window.addEventListener("focus", updateLiveCountdowns);

// --- Handwritten Notes & Image Scanner (Gemini Flash API) ---
const scannerCardEl = document.getElementById("notes-scanner");
const openScannerBtn = document.getElementById("btn-open-scanner");
const closeScannerBtn = document.getElementById("btn-close-scanner");
const scannerFileInput = document.getElementById("scanner-file-input");
const scannerModeEl = document.getElementById("scanner-mode");
const scannerStatusEl = document.getElementById("scanner-status");
const scannerOutputEl = document.getElementById("scanner-output");
const copyScanBtn = document.getElementById("btn-copy-scan");
const useScanNotesBtn = document.getElementById("btn-use-scan-notes");
const formScanInput = document.getElementById("form-scan-input");

function compressImageToBase64(file, maxSide = 1600, quality = 0.85) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error("Could not read image file."));
    reader.onload = () => {
      const img = new Image();
      img.onerror = () => reject(new Error("Unsupported image format."));
      img.onload = () => {
        const scale = Math.min(1, maxSide / Math.max(img.width, img.height));
        const w = Math.max(1, Math.round(img.width * scale));
        const h = Math.max(1, Math.round(img.height * scale));
        const canvas = document.createElement("canvas");
        canvas.width = w;
        canvas.height = h;
        const ctx = canvas.getContext("2d");
        ctx.drawImage(img, 0, 0, w, h);
        const dataUrl = canvas.toDataURL("image/jpeg", quality);
        resolve({
          mimeType: "image/jpeg",
          imageBase64: dataUrl.split(",")[1] || ""
        });
      };
      img.src = reader.result;
    };
    reader.readAsDataURL(file);
  });
}

async function scanImageFile(file, mode = "exact") {
  const { mimeType, imageBase64 } = await compressImageToBase64(file);
  const resp = await fetch("./api/extract-text", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ mimeType, imageBase64, mode })
  });
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    throw new Error(data.error || "Could not extract text from image.");
  }
  return data.text || "";
}

openScannerBtn?.addEventListener("click", () => {
  if (!scannerCardEl) return;
  const hidden = scannerCardEl.classList.toggle("hidden");
  if (!hidden) scannerCardEl.scrollIntoView({ behavior: "smooth", block: "nearest" });
});

closeScannerBtn?.addEventListener("click", () => {
  scannerCardEl?.classList.add("hidden");
});

scannerFileInput?.addEventListener("change", async () => {
  const file = scannerFileInput.files && scannerFileInput.files[0];
  scannerFileInput.value = "";
  if (!file) return;

  if (scannerStatusEl) scannerStatusEl.textContent = "Scanning with Gemini AI…";
  try {
    const text = await scanImageFile(file, scannerModeEl?.value || "exact");
    if (scannerOutputEl) scannerOutputEl.value = text;
    if (scannerStatusEl) {
      scannerStatusEl.textContent = text ? "Done! Review or copy extracted text." : "No readable text found.";
    }
    showToast(text ? "Handwriting extracted!" : "No readable text found in image.");
  } catch (err) {
    if (scannerStatusEl) scannerStatusEl.textContent = err.message;
    showToast(err.message);
  }
});

copyScanBtn?.addEventListener("click", async () => {
  const text = scannerOutputEl?.value || "";
  if (!text) {
    showToast("Nothing to copy yet — scan an image first.");
    return;
  }
  try {
    await navigator.clipboard.writeText(text);
    showToast("Extracted text copied!");
  } catch {
    scannerOutputEl?.select();
    showToast("Select and copy the text manually.");
  }
});

useScanNotesBtn?.addEventListener("click", () => {
  const text = (scannerOutputEl?.value || "").trim();
  if (!text) {
    showToast("Scan an image first to extract notes.");
    return;
  }
  scannerCardEl?.classList.add("hidden");
  openForm(null);
  if (notesInput) notesInput.value = text;
  showToast("Extracted text added to Prep Notes!");
});

formScanInput?.addEventListener("change", async () => {
  const file = formScanInput.files && formScanInput.files[0];
  formScanInput.value = "";
  if (!file) return;

  showToast("Scanning image into Prep Notes…");
  try {
    const text = await scanImageFile(file, "exact");
    if (!text) {
      showToast("No readable text found in image.");
      return;
    }
    if (notesInput) {
      notesInput.value = notesInput.value.trim()
        ? `${notesInput.value.trim()}\n\n${text}`
        : text;
    }
    showToast("Image text added to Prep Notes!");
  } catch (err) {
    showToast(err.message);
  }
});
