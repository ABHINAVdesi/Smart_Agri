export const API_BASE = import.meta.env.VITE_API_URL || (import.meta.env.PROD ? "" : "http://127.0.0.1:8000");

function readCookie(name) {
  const prefix = `${name}=`;
  const match = document.cookie.split("; ").find((item) => item.startsWith(prefix));
  return match ? decodeURIComponent(match.slice(prefix.length)) : "";
}

function errorMessage(detail, fallback) {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const messages = detail.map((item) => item?.msg).filter((message) => typeof message === "string");
    if (messages.length) return messages.join(" ");
  }
  return fallback;
}

async function ensureCsrf() {
  if (readCookie("sa_csrf")) return;
  const response = await fetch(`${API_BASE}/api/auth/csrf`, { credentials: "include" });
  if (!response.ok) throw new Error("Could not start a secure session. Refresh and try again.");
}

async function request(path, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const headers = new Headers(options.headers || {});
  if (method !== "GET" && method !== "HEAD") {
    await ensureCsrf();
    headers.set("X-CSRF-Token", readCookie("sa_csrf"));
    if (options.body && !(options.body instanceof FormData)) {
      headers.set("Content-Type", "application/json");
    }
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    method,
    headers,
    credentials: "include",
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(errorMessage(data.detail, "Request failed. Please try again."));
    error.status = response.status;
    throw error;
  }
  return data;
}

export const api = {
  currentUser: () => request("/api/auth/me"),
  signup: (payload) => request("/api/auth/signup", { method: "POST", body: JSON.stringify(payload) }),
  login: (payload) => request("/api/auth/login", { method: "POST", body: JSON.stringify(payload) }),
  logout: () => request("/api/auth/logout", { method: "POST" }),
  listScans: ({ limit = 12, offset = 0 } = {}) => request(`/api/scans?limit=${limit}&offset=${offset}`),
  deleteScan: (id) => request(`/api/scans/${id}`, { method: "DELETE" }),
  analyzeScan: (id) => request(`/api/scans/${id}/analyze`, { method: "POST" }),
  scanImageUrl: (id) => `${API_BASE}/api/scans/${id}/image`,
  uploadScan(formData, onProgress) {
    return ensureCsrf().then(() => new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", `${API_BASE}/api/scans`);
      xhr.withCredentials = true;
      xhr.setRequestHeader("X-CSRF-Token", readCookie("sa_csrf"));
      xhr.upload.addEventListener("progress", (event) => {
        if (event.lengthComputable) onProgress(Math.round((event.loaded / event.total) * 100));
      });
      xhr.addEventListener("load", () => {
        let data = {};
        try { data = JSON.parse(xhr.responseText); } catch { /* handled as a generic error below */ }
        if (xhr.status >= 200 && xhr.status < 300) resolve(data);
        else reject(new Error(errorMessage(data.detail, "Upload failed. Please try again.")));
      });
      xhr.addEventListener("error", () => reject(new Error("Network error while uploading the image.")));
      xhr.addEventListener("abort", () => reject(new Error("Upload was cancelled.")));
      xhr.send(formData);
    }));
  },
};
