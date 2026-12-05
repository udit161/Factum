import type {
  ConnectGatewayInput,
  DisputeCase,
  GatewayConnector,
  OrderRecord,
  SimulateDisputeInput,
} from "../types";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(options?.headers || {}),
    },
    ...options,
  });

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
  listDisputes: () => request<DisputeCase[]>("/disputes"),
  getDispute: (disputeId: string) => request<DisputeCase>(`/disputes/${disputeId}`),
  rerunArbitration: (disputeId: string) =>
    request<DisputeCase>(`/disputes/${disputeId}/arbitrate`, { method: "POST" }),
  getPacketPdfUrl: (disputeId: string) => `${API_BASE}/disputes/${disputeId}/packet/pdf`,
  getPacketJsonUrl: (disputeId: string) => `${API_BASE}/disputes/${disputeId}/packet/json`,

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
