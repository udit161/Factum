import type {
  AnalyticsSummary,
  AuthTokenResponse,
  ConnectGatewayInput,
  DisputeCase,
  GatewayConnector,
  OrderRecord,
  SimulateDisputeInput,
} from "../types";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";

let authToken: string | null = null;
let unauthorizedHandler: (() => void) | null = null;

export function setAuthToken(token: string | null): void {
  authToken = token;
}

export function getAuthToken(): string | null {
  return authToken;
}

export function setUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler;
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const isFormData = typeof FormData !== "undefined" && options?.body instanceof FormData;
  const headers: Record<string, string> = {
    ...(isFormData ? {} : { "Content-Type": "application/json" }),
    ...(authToken ? { Authorization: `Bearer ${authToken}` } : {}),
    ...((options?.headers as Record<string, string>) || {}),
  };

  const isAuthCall = path.startsWith("/auth/login") || path.startsWith("/auth/register");
  const controller = !options?.signal ? new AbortController() : null;
  const timeoutId =
    controller && isAuthCall ? window.setTimeout(() => controller.abort(), 2500) : null;

  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers,
      signal: options?.signal ?? controller?.signal,
    });
  } finally {
    if (timeoutId !== null) window.clearTimeout(timeoutId);
  }

  if (res.status === 401 && !path.startsWith("/auth/login") && !path.startsWith("/auth/register")) {
    authToken = null;
    unauthorizedHandler?.();
  }

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      message = err.detail || message;
    } catch {
      // ignore non-json error body
    }
    throw new Error(message);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export const api = {
  login: (email: string, password: string) =>
    request<AuthTokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  register: (payload: { email: string; password: string; merchant_name: string }) =>
    request<AuthTokenResponse>("/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getMe: () => request<AuthTokenResponse["user"]>("/auth/me"),
  logout: (refreshToken: string) =>
    request<void>("/auth/logout", {
      method: "POST",
      body: JSON.stringify({ refresh_token: refreshToken }),
    }),

  listDisputes: () => request<DisputeCase[]>("/disputes"),
  getDispute: (disputeId: string) => request<DisputeCase>(`/disputes/${disputeId}`),
  rerunArbitration: (disputeId: string) =>
    request<DisputeCase>(`/disputes/${disputeId}/arbitrate`, { method: "POST" }),
  uploadEvidence: (disputeId: string, file: File, evidenceType: string, description: string) => {
    const form = new FormData();
    form.append("file", file);
    form.append("evidence_type", evidenceType);
    form.append("description", description);
    return request<DisputeCase>(`/disputes/${disputeId}/evidence`, {
      method: "POST",
      body: form,
    });
  },
  submitRepresentment: (disputeId: string, notes = "") =>
    request<DisputeCase>(`/disputes/${disputeId}/submit`, {
      method: "POST",
      body: JSON.stringify({ notes }),
    }),
  recordOutcome: (disputeId: string, outcome: "WON" | "LOST" | "EXPIRED", notes = "") =>
    request<DisputeCase>(`/disputes/${disputeId}/outcome`, {
      method: "POST",
      body: JSON.stringify({ outcome, notes }),
    }),
  getAnalyticsSummary: () => request<AnalyticsSummary>("/analytics/summary"),
  getPacketPdfUrl: (disputeId: string) => `${API_BASE}/disputes/${disputeId}/packet/pdf`,
  getPacketJsonUrl: (disputeId: string) => `${API_BASE}/disputes/${disputeId}/packet/json`,
  downloadPacket: async (disputeId: string, format: "pdf" | "json") => {
    const res = await fetch(`${API_BASE}/disputes/${disputeId}/packet/${format}`, {
      headers: authToken ? { Authorization: `Bearer ${authToken}` } : {},
    });
    if (res.status === 401) {
      authToken = null;
      unauthorizedHandler?.();
      throw new Error("Authentication required");
    }
    if (!res.ok) {
      throw new Error(`Download failed (${res.status})`);
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `representment_${disputeId}.${format}`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  },

  listGateways: () => request<GatewayConnector[]>("/gateways"),
  connectGateway: (payload: ConnectGatewayInput) =>
    request<GatewayConnector>("/gateways", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteGateway: (id: string) => request<void>(`/gateways/${id}`, { method: "DELETE" }),

  listOrders: () => request<OrderRecord[]>("/orders"),

  simulateDispute: (payload: SimulateDisputeInput) =>
    request<DisputeCase>("/simulator/dispute", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  seedDemo: () =>
    request<{ status: string; gateways_created: number; orders_created: number; disputes_created: number }>(
      "/simulator/seed",
      { method: "POST" }
    ),
};
