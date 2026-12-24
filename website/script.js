// Set this URL after uploading MeetTime-Windows.zip to your GitHub Release.
// Example: "https://github.com/your-username/meet-time/releases/latest/download/MeetTime-Windows.zip"
const RELEASE_DOWNLOAD_URL = "https://github.com/madhujuttu/meettime/releases/tag/v2.0.0";

const toastEl = document.getElementById("toast");
let toastTimer = null;

function showToast(message) {
  if (!toastEl) return;
  toastEl.textContent = message;
  toastEl.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toastEl.classList.remove("show"), 4200);
}

// Configure download buttons
document.querySelectorAll(".js-download-btn").forEach((btn) => {
  if (RELEASE_DOWNLOAD_URL) {
    btn.setAttribute("href", RELEASE_DOWNLOAD_URL);
    btn.setAttribute("target", "_blank");
    btn.setAttribute("rel", "noopener noreferrer");
  } else {
    btn.addEventListener("click", (e) => {
      if (btn.id === "primary-download-link") {
        e.preventDefault();
        showToast("Set RELEASE_DOWNLOAD_URL in website/script.js to your GitHub Release link for MeetTime-Windows.zip.");
      }
    });
  }
});

// Subtle live countdown simulation in hero preview
const heroTimerEl = document.getElementById("hero-countdown");
const popupCountdownEl = document.getElementById("popup-countdown");
const popupBarEl = document.getElementById("popup-progress-bar");

let heroSeconds = 14 * 60 + 28;
let popupSeconds = 15;

function pad(n) {
  return String(n).padStart(2, "0");
}

setInterval(() => {
  if (heroTimerEl) {
    heroSeconds = heroSeconds > 0 ? heroSeconds - 1 : 14 * 60 + 28;
    const h = Math.floor(heroSeconds / 3600);
    const m = Math.floor((heroSeconds % 3600) / 60);
    const s = heroSeconds % 60;
    heroTimerEl.textContent = `${pad(h)}:${pad(m)}:${pad(s)}`;
  }

  if (popupCountdownEl && popupBarEl) {
    popupSeconds = popupSeconds > 1 ? popupSeconds - 1 : 15;
    popupCountdownEl.textContent = `Opening in ${popupSeconds} second${popupSeconds === 1 ? "" : "s"}`;
    popupBarEl.style.width = `${Math.round((popupSeconds / 15) * 100)}%`;
  }
}, 1000);
