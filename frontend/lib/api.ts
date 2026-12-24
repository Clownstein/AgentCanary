export const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") || "";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export function csrfToken() {
  if (typeof window === "undefined") return "";
  return localStorage.getItem("alderline-csrf") || "";
}

export async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body && !headers.has("content-type")) headers.set("content-type", "application/json");
  const csrf = csrfToken();
  if (csrf && !headers.has("x-csrf-token")) headers.set("x-csrf-token", csrf);
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
    credentials: "include",
    cache: "no-store",
  });
  if (!response.ok) {
    let message = response.statusText;
    try {
      const data = await response.json();
      message = data.detail || data.message || message;
      if (typeof message !== "string") message = JSON.stringify(message);
    } catch {
      // Keep status text.
    }
    throw new ApiError(response.status, message);
  }
  return response.json() as Promise<T>;
}

export async function login(email: string, password: string) {
  const result = await apiFetch<{ csrf_token: string; user: { email: string; role: string } }>("/api/v1/admin/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  localStorage.setItem("alderline-csrf", result.csrf_token);
  return result;
}

export async function logout() {
  try {
    await apiFetch("/api/v1/admin/logout", { method: "POST", body: JSON.stringify({}) });
  } finally {
    localStorage.removeItem("alderline-csrf");
  }
}
