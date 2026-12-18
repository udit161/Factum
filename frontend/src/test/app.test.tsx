import { describe, expect, it, vi, beforeEach } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { DisputeQueue } from "../components/DisputeQueue";
import { DisputeDetailDrawer } from "../components/DisputeDetailDrawer";
import { WebhookSimulatorModal } from "../components/WebhookSimulatorModal";
import { api, setAuthToken, setUnauthorizedHandler } from "../services/api";
import type { DisputeCase, OrderRecord } from "../types";

const sampleOrder: OrderRecord = {
  order_id: "ORD-TEST-9001",
  gateway_id: "gw_stripe_prod",
  customer_id: "CUST-1",
  customer_name: "Marcus Vance",
  customer_email: "marcus@example.com",
  amount: 489.0,
  currency: "USD",
  product_name: "ProStudio Interface",
  product_type: "physical_and_digital",
  checkout_ip: "73.162.44.19",
  checkout_location: "Austin, TX, US",
  device_fingerprint: "fp_mac_01",
  historical_ips: ["73.162.44.19"],
  historical_devices: ["fp_mac_01"],
  otp_verified: true,
  three_ds_status: "3ds2_verified",
  avs_result: "full_match",
  cvv_match: true,
  shipping_address: "1408 Congress Ave",
  courier_name: "UPS",
  tracking_number: "1Z999",
  delivery_status: "delivered",
  delivered_at: "2026-12-10T00:00:00Z",
  delivery_proof: {},
  post_purchase_logs: [],
  purchased_at: "2026-12-08T00:00:00Z",
};

const sampleDispute: DisputeCase = {
  dispute_id: "DSP-TEST-1001",
  order_id: "ORD-TEST-9001",
  gateway_provider: "stripe",
  reason_code: "10.4_UNAUTHORIZED",
  reason_category: "unauthorized",
  buyer_claim: "Cardholder claims transaction was unauthorized.",
  claimed_amount: 489.0,
  currency: "USD",
  status: "arbitrated",
  contradiction_score: 92,
  risk_level: "HIGH_CONTRADICTION",
  recommended_action: "SUBMIT_REPRESENTMENT",
  proof_flags: [
    {
      rule_id: "AUTH_3DS_OTP_VERIFIED",
      category: "authentication",
      severity: "critical",
      contradicts_claim: true,
      weight: 30,
      summary: "3DS2 and OTP verified.",
      evidence_refs: ["auth.three_ds_status"],
    },
  ],
  collected_evidence: {
    telemetry: { checkout_ip: "73.162.44.19", checkout_location: "Austin, TX, US", device_fingerprint: "fp_mac_01" },
    authentication: { otp_verified: true, three_ds_status: "3ds2_verified", avs_result: "full_match", cvv_match: true },
    fulfillment: { courier_name: "UPS", tracking_number: "1Z999", delivery_status: "delivered" },
    post_purchase_logs: [],
  },
  rebuttal_narrative: "Strong contradiction verified via 3DS2 and device telemetry.",
  rebuttal_source: "deterministic_grounded",
  agent_trace: [
    {
      node: "ingest_dispute",
      status: "completed",
      started_at: "2026-12-12T00:00:00Z",
      completed_at: "2026-12-12T00:00:01Z",
      summary: "Ingested dispute",
      details: {},
    },
  ],
  packet_manifest: {},
  uploaded_evidence: [],
  disputed_at: "2026-12-12T00:00:00Z",
  updated_at: "2026-12-12T00:00:01Z",
  customer_name: "Marcus Vance",
  product_name: "ProStudio Interface",
};

describe("Factum Frontend Components & API Client", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    setAuthToken(null);
    setUnauthorizedHandler(null);
  });

  it("renders DisputeQueue and triggers onSelect when a dispute row is clicked", () => {
    const onSelect = vi.fn();
    render(<DisputeQueue disputes={[sampleDispute]} selectedId={null} onSelect={onSelect} />);

    expect(screen.getByText("DSP-TEST-1001")).toBeInTheDocument();
    expect(screen.getByText("Marcus Vance")).toBeInTheDocument();
    fireEvent.click(screen.getByText("DSP-TEST-1001"));
    expect(onSelect).toHaveBeenCalledWith(sampleDispute);
  });

  it("renders DisputeDetailDrawer and handles outcome recording", async () => {
    const updatedDispute = { ...sampleDispute, outcome_status: "WON", status: "won" };
    vi.spyOn(api, "recordOutcome").mockResolvedValue(updatedDispute);
    const onUpdated = vi.fn();

    render(<DisputeDetailDrawer dispute={sampleDispute} onClose={vi.fn()} onUpdated={onUpdated} />);

    expect(screen.getByText("DSP-TEST-1001")).toBeInTheDocument();
    expect(screen.getByText(/Strong contradiction verified/)).toBeInTheDocument();

    fireEvent.click(screen.getByText("Mark WON"));
    await waitFor(() => {
      expect(api.recordOutcome).toHaveBeenCalledWith("DSP-TEST-1001", "WON", "");
      expect(onUpdated).toHaveBeenCalledWith(updatedDispute);
    });
  });

  it("renders WebhookSimulatorModal and submits simulated dispute", async () => {
    vi.spyOn(api, "simulateDispute").mockResolvedValue(sampleDispute);
    const onSimulated = vi.fn();
    const onClose = vi.fn();

    render(
      <WebhookSimulatorModal
        open={true}
        orders={[sampleOrder]}
        initialOrder={sampleOrder}
        onClose={onClose}
        onSimulated={onSimulated}
      />
    );

    fireEvent.click(screen.getByText("Trigger Signed Webhook"));
    await waitFor(() => {
      expect(api.simulateDispute).toHaveBeenCalledTimes(1);
      expect(onSimulated).toHaveBeenCalledWith(sampleDispute);
      expect(onClose).toHaveBeenCalled();
    });
  });

  it("attaches Authorization Bearer header and triggers 401 unauthorized handler", async () => {
    setAuthToken("jwt_test_token_123");
    const onUnauth = vi.fn();
    setUnauthorizedHandler(onUnauth);

    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ detail: "Token expired" }), {
        status: 401,
        headers: { "Content-Type": "application/json" },
      })
    );
    vi.stubGlobal("fetch", fetchMock);

    await expect(api.listDisputes()).rejects.toThrow("Token expired");
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/disputes"),
      expect.objectContaining({
        headers: expect.objectContaining({
          Authorization: "Bearer jwt_test_token_123",
        }),
      })
    );
    expect(onUnauth).toHaveBeenCalledTimes(1);
  });

  it("opens Inspect cleanly when clicking Inspect button on a newly simulated dispute", () => {
    const simulatedDispute: DisputeCase = {
      ...sampleDispute,
      dispute_id: "DSP-SIM-NEW999",
      order_id: "ORD-SIM-999",
      agent_trace: [],
      proof_flags: [],
    };
    const onSelect = vi.fn();
    render(
      <DisputeQueue
        disputes={[simulatedDispute, sampleDispute]}
        selectedId={null}
        onSelect={onSelect}
      />
    );

    const inspectButtons = screen.getAllByRole("button", { name: /Inspect/i });
    fireEvent.click(inspectButtons[0]);
    expect(onSelect).toHaveBeenCalledWith(simulatedDispute);

    render(
      <DisputeDetailDrawer
        mode="page"
        dispute={simulatedDispute}
        onBack={vi.fn()}
        onClose={vi.fn()}
        onUpdated={vi.fn()}
      />
    );
    expect(screen.getAllByText("DSP-SIM-NEW999").length).toBeGreaterThan(0);
  });
});
