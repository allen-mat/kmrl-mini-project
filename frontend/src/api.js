// Thin client for the FastAPI backend.
export const BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

const TOKEN_KEY = "kmrl.token";
export const getToken = () => localStorage.getItem(TOKEN_KEY);
export const setToken = (t) =>
  t ? localStorage.setItem(TOKEN_KEY, t) : localStorage.removeItem(TOKEN_KEY);

export function authHeaders() {
  const t = getToken();
  return t ? { Authorization: `Bearer ${t}` } : {};
}

// FastAPI sends `detail` as a string for our own errors but as a list of
// {loc, msg} objects when a request fails validation; `new Error(list)`
// showed people "[object Object]".
export function errorText(detail, fallback) {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length) {
    return detail
      .map((d) => {
        const field = d?.loc?.[d.loc.length - 1];
        const msg = (d?.msg || "is not valid").replace(/^Value error, /, "");
        return field && typeof field === "string"
          ? `${field.replace(/_/g, " ")}: ${msg.charAt(0).toLowerCase()}${msg.slice(1)}`
          : msg;
      })
      .join("; ");
  }
  return fallback;
}

async function request(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, {
    ...options,
    headers: { ...authHeaders(), ...(options.headers || {}) },
  });
  if (res.status === 401) {
    setToken(null);
    window.dispatchEvent(new Event("kmrl:logout"));
  }
  if (!res.ok) {
    const detail = await res.json().catch(() => ({}));
    throw new Error(errorText(detail.detail, `${res.status} ${res.statusText}`));
  }
  return res.json();
}

// Upload with byte-level progress (fetch can't report upload progress).
export function uploadWithProgress(file, onProgress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${BASE}/upload`);
    const h = authHeaders();
    Object.entries(h).forEach(([k, v]) => xhr.setRequestHeader(k, v));
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) onProgress?.(e.loaded / e.total);
    };
    xhr.onload = () => {
      let body = {};
      try {
        body = JSON.parse(xhr.responseText);
      } catch {
        /* non-JSON error page */
      }
      if (xhr.status === 401) {
        setToken(null);
        window.dispatchEvent(new Event("kmrl:logout"));
      }
      if (xhr.status >= 200 && xhr.status < 300) resolve(body);
      else reject(new Error(errorText(body.detail, `${xhr.status} ${xhr.statusText}`)));
    };
    xhr.onerror = () => reject(new Error("Could not reach the server"));
    const form = new FormData();
    form.append("file", file);
    xhr.send(form);
  });
}

// Fetch an authenticated file and hand it to the browser as a download.
export async function downloadFile(path, filename) {
  const res = await fetch(`${BASE}${path}`, { headers: authHeaders() });
  if (!res.ok) {
    const detail = await res.json().catch(() => ({}));
    throw new Error(errorText(detail.detail, `${res.status} ${res.statusText}`));
  }
  const url = URL.createObjectURL(await res.blob());
  const a = Object.assign(document.createElement("a"), {
    href: url,
    download: filename,
  });
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// Read a Server-Sent Events response body, calling onMessage per event.
// Resolves when the server closes the stream or `signal` aborts.
export async function readEventStream(path, { onMessage, signal }) {
  const res = await fetch(`${BASE}${path}`, {
    headers: authHeaders(),
    signal,
  });
  if (!res.ok) {
    const err = new Error(`${res.status} ${res.statusText}`);
    err.status = res.status;
    throw err;
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buf = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) return;
    buf += decoder.decode(value, { stream: true });
    const events = buf.split("\n\n");
    buf = events.pop();
    for (const ev of events) {
      const line = ev.trim();
      if (line.startsWith("data: ")) onMessage(JSON.parse(line.slice(6)));
    }
  }
}

export const api = {
  health: () => request("/health"),
  system: () => request("/system"),

  login: (username, password) =>
    request("/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password }),
    }),
  me: () => request("/auth/me"),
  audit: (limit = 200) => request(`/auth/audit?limit=${limit}`),

  upload: (file) => {
    const form = new FormData();
    form.append("file", file);
    return request("/upload", { method: "POST", body: form });
  },

  voiceStatus: () => request("/ask/voice"),
  transcribe: (blob) => {
    const form = new FormData();
    const ext = blob.type.includes("mp4") ? "m4a" : "webm";
    form.append("audio", blob, `question.${ext}`);
    return request("/ask/transcribe", { method: "POST", body: form });
  },

  search: (q, { k = 8, department, docType } = {}) => {
    const params = new URLSearchParams({ q, k });
    if (department) params.set("department", department);
    if (docType) params.set("doc_type", docType);
    return request(`/search?${params}`);
  },

  similar: (docId, k = 4) => request(`/documents/${docId}/similar?k=${k}`),

  documents: (department, docType) => {
    const params = new URLSearchParams();
    if (department) params.set("department", department);
    if (docType) params.set("doc_type", docType);
    const qs = params.toString();
    return request(`/documents${qs ? `?${qs}` : ""}`);
  },

  document: (docId) => request(`/documents/${docId}`),
  removeDocument: (docId) =>
    request(`/documents/${docId}/remove`, { method: "POST" }),
  restoreDocument: (docId) =>
    request(`/documents/${docId}/restore`, { method: "POST" }),
  removedDocuments: () => request("/documents/removed"),
  reprocessDocument: (docId) =>
    request(`/documents/${docId}/reprocess`, { method: "POST" }),

  ask: (question, { department, docType, k = 6, conversationId } = {}) =>
    request("/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question,
        conversation_id: conversationId || null,
        department: department || null,
        doc_type: docType || null,
        k,
      }),
    }),

  conversations: () => request("/ask/conversations"),
  conversation: (id) => request(`/ask/conversations/${id}`),
  deleteConversation: (id) =>
    request(`/ask/conversations/${id}`, { method: "DELETE" }),

  actions: () => request("/documents/actions"),
  references: (docId) => request(`/documents/${docId}/references`),
  noting: (docId) => request(`/documents/${docId}/noting`, { method: "POST" }),
  rtiDraft: (requestText) =>
    request("/rti/draft", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ request_text: requestText }),
    }),
  reviewQueue: (threshold = 0.7) =>
    request(`/documents/review?threshold=${threshold}`),

  updateLabels: (docId, { department, docType } = {}) =>
    request(`/documents/${docId}/labels`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        department: department || null,
        doc_type: docType || null,
      }),
    }),

  stats: () => request("/documents/stats"),
  duplicates: (threshold = 0.9) =>
    request(`/documents/duplicates?threshold=${threshold}`),

  calendarLinks: () => request("/calendar/links"),
  uploadLimits: () => request("/upload/limits"),
  organizeFolders: () => request("/organize/folders"),
  organizePlan: (folder) =>
    request("/organize/plan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ folder: folder || null }),
    }),

  organizeApply: (folder) =>
    request("/organize/apply", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ folder: folder || null }),
    }),
};

// Streamed ask: POSTs to /ask/stream and invokes callbacks as SSE events
// arrive. Returns when the stream closes.
export const askStream = (payload, handlers) =>
  sseStream("/ask/stream", payload, handlers);
export const rtiStream = (payload, handlers) =>
  sseStream("/rti/stream", payload, handlers);

async function sseStream(
  path,
  payload,
  { onSources, onToken, onDone, onError, signal },
) {
  const res = await fetch(`${BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify(payload),
    signal,
  });
  if (!res.ok) {
    const detail = await res.json().catch(() => ({}));
    throw new Error(errorText(detail.detail, `${res.status} ${res.statusText}`));
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buf = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buf += decoder.decode(value, { stream: true });
    const events = buf.split("\n\n");
    buf = events.pop(); // trailing partial
    for (const ev of events) {
      const line = ev.trim();
      if (!line.startsWith("data: ")) continue;
      const msg = JSON.parse(line.slice(6));
      if (msg.type === "sources") onSources?.(msg);
      else if (msg.type === "token") onToken?.(msg.text);
      else if (msg.type === "done") onDone?.(msg);
      else if (msg.type === "error") onError?.(new Error(msg.detail));
    }
  }
}
