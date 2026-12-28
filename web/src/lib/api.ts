import type { ChatResponse, LoginResponse, TicketRow } from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

async function request<T>(path: string, options: RequestInit = {}, token?: string): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) headers.Authorization = `Bearer ${token}`;
  const resp = await fetch(`${API_BASE}${path}`, { ...options, headers });
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    const detail = (data as { detail?: string }).detail || "Something went wrong. Please try again.";
    const error = new Error(detail) as Error & { status?: number };
    error.status = resp.status;
    throw error;
  }
  return data as T;
}

export const api = {
  login(customer_id: string, last4: string) {
    return request<LoginResponse>("/api/login", {
      method: "POST",
      body: JSON.stringify({ customer_id, last4 }),
    });
  },
  logout(token: string) {
    return request<{ ok: boolean }>("/api/logout", { method: "POST" }, token);
  },
  chat(token: string, chat_id: string, message: string) {
    return request<ChatResponse>(
      "/api/chat",
      { method: "POST", body: JSON.stringify({ chat_id, message }) },
      token,
    );
  },
  getTickets(token: string) {
    return request<{ tickets: TicketRow[] }>("/api/tickets", { method: "GET" }, token);
  },
  health() {
    return request<{ status: string }>("/api/health", { method: "GET" });
  },
};
