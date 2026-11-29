export const BACKEND_URL = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/+$/, "");
export const API_BASE = `${BACKEND_URL}/api`;

export function getAuthToken(): string | null {
  return localStorage.getItem("agent_studio_token");
}

export function setAuthToken(token: string) {
  localStorage.setItem("agent_studio_token", token);
}

export function clearAuthToken() {
  localStorage.removeItem("agent_studio_token");
}

async function request(path: string, options: RequestInit = {}) {
  const token = getAuthToken();
  const headers = new Headers(options.headers || {});
  headers.set("Content-Type", "application/json");
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (res.status === 401) {
    clearAuthToken();
    window.location.href = "/login";
    throw new Error("Unauthorized");
  }
  if (!res.ok) {
    const errorData = await res.json().catch(() => ({}));
    throw new Error(errorData.detail || errorData.message || `Request failed (${res.status})`);
  }
  if (res.status === 204) {
    return null;
  }
  return res.json();
}

export const api = {
  login: (data: { email: string; password: string }) =>
    request("/auth/login", { method: "POST", body: JSON.stringify(data) }),

  getAgents: () => request("/agents"),

  getAgent: (id: string) => request(`/agents/${id}`),

  createAgent: (data: { name: string; slug: string; instructions: string; description?: string }) =>
    request("/agents", { method: "POST", body: JSON.stringify(data) }),

  updateAgent: (id: string, data: { name?: string; description?: string; draft_config?: any }) =>
    request(`/agents/${id}`, { method: "PUT", body: JSON.stringify(data) }),

  deleteAgent: (id: string) =>
    request(`/agents/${id}`, { method: "DELETE" }),
};
