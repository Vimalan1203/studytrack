// Shared core for every StudyTrack page: base URL, one fetch wrapper, and the
// on-page error banner. Each page then loads its own script on top of this.

// Run mode: single-process (FastAPI serves these files), so requests are relative.
// For the two-process mode set this to "http://localhost:8000".
const API_BASE = "";

const errorBanner = document.getElementById("error-banner");
const statStatus = document.getElementById("stat-status");

function setStatus(isUp) {
  if (!statStatus) {
    return;
  }
  statStatus.className = `status-dot ${isUp ? "status-ok" : "status-down"}`;
  statStatus.textContent = isUp ? "connected" : "unreachable";
}

function showError(message) {
  errorBanner.textContent = message;
  errorBanner.hidden = false;
  setStatus(false);
}

function clearError() {
  errorBanner.hidden = true;
  errorBanner.textContent = "";
  setStatus(true);
}

async function apiRequest(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, options);
  if (!response.ok) {
    let detail = `${response.status} ${response.statusText}`;
    try {
      const body = await response.json();
      if (body.detail) {
        detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
      }
    } catch (err) {
      // Response had no JSON body; the status line above is the best detail available.
    }
    throw new Error(detail);
  }
  if (response.status === 204) {
    return null;
  }
  return response.json();
}

// Shows a "working..." label on a button while its request is in flight.
async function withBusy(button, work) {
  const original = button.textContent;
  button.disabled = true;
  button.textContent = "Working…";
  try {
    return await work();
  } finally {
    button.disabled = false;
    button.textContent = original;
  }
}
