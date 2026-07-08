const BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

async function request(path, options = {}) {
  const res = await fetch(`${BASE_URL}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `Request failed: ${res.status}`);
  }
  return res.json();
}

export const api = {
  listHCPs: (search = "") => request(`/api/hcps${search ? `?search=${encodeURIComponent(search)}` : ""}`),
  getHCP: (id) => request(`/api/hcps/${id}`),

  listInteractions: (hcpId) => request(`/api/interactions${hcpId ? `?hcp_id=${hcpId}` : ""}`),
  createInteraction: (payload) =>
    request("/api/interactions", { method: "POST", body: JSON.stringify(payload) }),
  updateInteraction: (id, payload) =>
    request(`/api/interactions/${id}`, { method: "PATCH", body: JSON.stringify(payload) }),

  sendChatMessage: (payload) => request("/api/chat", { method: "POST", body: JSON.stringify(payload) }),
  resetChatSession: (sessionId) => request(`/api/chat/${sessionId}/reset`, { method: "POST" }),
};
