// Thin client for the FastAPI backend.
export const BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

async function request(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, options);
  if (!res.ok) {
    const detail = await res.json().catch(() => ({}));
    throw new Error(detail.detail || `${res.status} ${res.statusText}`);
  }
  return res.json();
}

export const api = {
  health: () => request("/health"),
  system: () => request("/system"),

  upload: (file) => {
    const form = new FormData();
    form.append("file", file);
    return request("/upload", { method: "POST", body: form });
  },

  search: (q, { k = 8, department, docType } = {}) => {
    const params = new URLSearchParams({ q, k });
    if (department) params.set("department", department);
    if (docType) params.set("doc_type", docType);
    return request(`/search?${params}`);
  },

  similar: (docId, k = 4) =>
    request(`/documents/${docId}/similar?k=${k}`),

  documents: (department, docType) => {
    const params = new URLSearchParams();
    if (department) params.set("department", department);
    if (docType) params.set("doc_type", docType);
    const qs = params.toString();
    return request(`/documents${qs ? `?${qs}` : ""}`);
  },

  document: (docId) => request(`/documents/${docId}`),

  ask: (question, { department, docType, k = 6 } = {}) =>
    request("/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question,
        department: department || null,
        doc_type: docType || null,
        k,
      }),
    }),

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
