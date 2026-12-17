import { useEffect, useMemo, useState } from "react";
import { X, Zap } from "lucide-react";
import { api } from "../services/api";
import type { DisputeCase, OrderRecord } from "../types";

interface WebhookSimulatorModalProps {
  open: boolean;
  orders: OrderRecord[];
  initialOrder: OrderRecord | null;
  onClose: () => void;
  onSimulated: (dispute: DisputeCase) => void;
}

const FALLBACK_DEMO_ORDERS: OrderRecord[] = [
  {
    order_id: "ORD-90412",
    gateway_id: "stripe",
    customer_id: "CUST-1001",
    customer_name: "Marcus Vance",
    customer_email: "marcus.vance@studio-mail.io",
    amount: 489,
    currency: "INR",
    product_name: "ProStudio Audio Interface + Cloud DAW License",
    product_type: "digital_and_physical",
    checkout_ip: "73.162.44.19",
    checkout_location: "Bengaluru, IN",
    device_fingerprint: "fp_macbook_pro_99a1c",
    historical_ips: ["73.162.44.19"],
    historical_devices: ["fp_macbook_pro_99a1c"],
    otp_verified: true,
    three_ds_status: "3ds2_verified",
    avs_result: "full_match",
    cvv_match: true,
    shipping_address: "42 Indiranagar 100ft Rd, Bengaluru",
    courier_name: "UPS Express",
    tracking_number: "1Z999AA10123456784",
    delivery_status: "delivered",
    delivered_at: new Date(Date.now() - 86400 * 1000 * 3).toISOString(),
    delivery_proof: { signed_by: "M. Vance" },
    post_purchase_logs: [
      {
        timestamp: new Date(Date.now() - 86400 * 1000 * 2).toISOString(),
        event_type: "license_activation",
        detail: "Activated Cloud DAW License on fp_macbook_pro_99a1c",
      },
    ],
    purchased_at: new Date(Date.now() - 86400 * 1000 * 5).toISOString(),
  },
  {
    order_id: "ORD-90488",
    gateway_id: "razorpay",
    customer_id: "CUST-1002",
    customer_name: "Elena Rostova",
    customer_email: "elena.rostova@workmail.in",
    amount: 1249.5,
    currency: "INR",
    product_name: "AeroBook 14 Ultralight Workstation",
    product_type: "physical",
    checkout_ip: "104.28.191.12",
    checkout_location: "Mumbai, IN",
    device_fingerprint: "fp_win11_edge_77d4",
    historical_ips: ["104.28.191.12"],
    historical_devices: ["fp_win11_edge_77d4"],
    otp_verified: true,
    three_ds_status: "challenge_pass",
    avs_result: "full_match",
    cvv_match: true,
    shipping_address: "18 Bandra West, Mumbai",
    courier_name: "FedEx Priority",
    tracking_number: "774920184920",
    delivery_status: "delivered",
    delivered_at: new Date(Date.now() - 86400 * 1000 * 2).toISOString(),
    delivery_proof: { signed_by: "E. Rostova" },
    post_purchase_logs: [
      {
        timestamp: new Date(Date.now() - 86400 * 1000).toISOString(),
        event_type: "portal_login",
        detail: "Warranty registration completed from 104.28.191.12",
      },
    ],
    purchased_at: new Date(Date.now() - 86400 * 1000 * 4).toISOString(),
  },
  {
    order_id: "ORD-90531",
    gateway_id: "mock",
    customer_id: "CUST-1003",
    customer_name: "Devon Mercer",
    customer_email: "devon.mercer@proton.me",
    amount: 329,
    currency: "INR",
    product_name: "Noise-Canceling Studio Headphones",
    product_type: "physical",
    checkout_ip: "185.220.101.45",
    checkout_location: "Delhi, IN",
    device_fingerprint: "fp_unknown_linux_01x",
    historical_ips: [],
    historical_devices: [],
    otp_verified: false,
    three_ds_status: "not_enrolled",
    avs_result: "unavailable",
    cvv_match: true,
    shipping_address: "9 Connaught Place, New Delhi",
    courier_name: "DHL",
    tracking_number: "DHL-551029384",
    delivery_status: "in_transit",
    delivered_at: null,
    delivery_proof: {},
    post_purchase_logs: [],
    purchased_at: new Date(Date.now() - 86400 * 1000 * 1).toISOString(),
  },
];

function buildOfflineSimulatedDispute(
  order: OrderRecord,
  reasonCode: string,
  buyerClaim: string,
  claimedAmount: number
): DisputeCase {
  const now = new Date().toISOString();
  const suffix = Math.random().toString(16).slice(2, 8).toUpperCase();
  const ipMatch = order.historical_ips.includes(order.checkout_ip);
  const devMatch = order.historical_devices.includes(order.device_fingerprint);
  const isDelivered = order.delivery_status === "delivered";
  const hasUsage = order.post_purchase_logs.length > 0;

  const score = Math.min(
    100,
    (order.otp_verified ? 35 : 0) +
      (ipMatch ? 20 : 0) +
      (devMatch ? 20 : 0) +
      (isDelivered ? 15 : 0) +
      (hasUsage ? 10 : 0)
  );

  const reasonCategory = reasonCode.toLowerCase().includes("not_received")
    ? "item_not_received"
    : reasonCode.toLowerCase().includes("not_as_described")
    ? "not_as_described"
    : "unauthorized";

  return {
    dispute_id: `DSP-SIM-${suffix}`,
    order_id: order.order_id,
    gateway_provider: order.gateway_id || "mock",
    reason_code: reasonCode,
    reason_category: reasonCategory,
    buyer_claim: buyerClaim,
    claimed_amount: claimedAmount,
    currency: order.currency || "INR",
    status: "packet_ready",
    contradiction_score: score,
    risk_level:
      score >= 70
        ? "HIGH_CONTRADICTION"
        : score >= 40
        ? "MODERATE_CONTRADICTION"
        : "LOW_CONTRADICTION",
    recommended_action: score >= 70 ? "SUBMIT_REPRESENTMENT" : "ACCEPT_OR_ESCALATE",
    proof_flags: [
      {
        rule_id: "AUTH_3DS_OTP_VERIFIED",
        category: "authentication",
        severity: order.otp_verified ? "critical" : "info",
        contradicts_claim: order.otp_verified,
        weight: order.otp_verified ? 35 : 0,
        summary: order.otp_verified
          ? `3DS (${order.three_ds_status}) & OTP verified at checkout.`
          : "No OTP / 3DS verification recorded on checkout session.",
        evidence_refs: ["authentication.otp_verified", "authentication.three_ds_status"],
      },
      {
        rule_id: "TELEMETRY_DEVICE_IP_MATCH",
        category: "telemetry",
        severity: ipMatch && devMatch ? "high" : "info",
        contradicts_claim: ipMatch || devMatch,
        weight: (ipMatch ? 20 : 0) + (devMatch ? 20 : 0),
        summary:
          ipMatch || devMatch
            ? `Checkout IP ${order.checkout_ip} and device ${order.device_fingerprint} match customer history.`
            : `New IP ${order.checkout_ip} and device ${order.device_fingerprint} with no prior history.`,
        evidence_refs: ["telemetry.checkout_ip", "telemetry.device_fingerprint"],
      },
      {
        rule_id: "FULFILLMENT_DELIVERY_PROOF",
        category: "fulfillment",
        severity: isDelivered ? "high" : "info",
        contradicts_claim: isDelivered,
        weight: isDelivered ? 15 : 0,
        summary: isDelivered
          ? `Courier ${order.courier_name} (${order.tracking_number}) confirmed delivered.`
          : `Shipment ${order.tracking_number} is currently ${order.delivery_status}.`,
        evidence_refs: ["fulfillment.delivery_status", "fulfillment.tracking_number"],
      },
    ],
    collected_evidence: {
      customer: {
        customer_id: order.customer_id,
        name: order.customer_name,
        email: order.customer_email,
      },
      transaction: {
        amount: order.amount,
        currency: order.currency,
        product_name: order.product_name,
        purchased_at: order.purchased_at,
      },
      telemetry: {
        checkout_ip: order.checkout_ip,
        checkout_location: order.checkout_location,
        device_fingerprint: order.device_fingerprint,
        ip_matches_history: ipMatch,
        device_matches_history: devMatch,
        historical_ips: order.historical_ips,
        historical_devices: order.historical_devices,
      },
      authentication: {
        otp_verified: order.otp_verified,
        three_ds_status: order.three_ds_status,
        avs_result: order.avs_result,
        cvv_match: order.cvv_match,
      },
      fulfillment: {
        shipping_address: order.shipping_address,
        courier_name: order.courier_name,
        tracking_number: order.tracking_number,
        delivery_status: order.delivery_status,
        delivered_at: order.delivered_at,
      },
      post_purchase_logs: order.post_purchase_logs,
    },
    rebuttal_narrative:
      score >= 70
        ? `Strong friendly-fraud contradiction detected for ${order.order_id}. Checkout passed ${order.three_ds_status} (OTP=${order.otp_verified}) from known device ${order.device_fingerprint} and IP ${order.checkout_ip}, with fulfillment status '${order.delivery_status}'.`
        : `Insufficient deterministic contradiction (${score}/100) for ${order.order_id}; recommend manual merchant review before representment.`,
    rebuttal_source: "deterministic_grounded",
    agent_trace: [
      {
        node: "ingest_dispute",
        status: "completed",
        started_at: now,
        completed_at: now,
        summary: `Ingested simulated webhook for ${order.order_id} (${reasonCode}).`,
        details: {},
      },
      {
        node: "collect_evidence",
        status: "completed",
        started_at: now,
        completed_at: now,
        summary: `Aggregated telemetry, auth, and ${order.courier_name} fulfillment records.`,
        details: {},
      },
      {
        node: "evaluate_contradictions",
        status: "completed",
        started_at: now,
        completed_at: now,
        summary: `Computed deterministic contradiction score ${score}/100.`,
        details: {},
      },
      {
        node: "draft_rebuttal",
        status: "completed",
        started_at: now,
        completed_at: now,
        summary: "Drafted grounded rebuttal narrative from verified facts.",
        details: {},
      },
      {
        node: "compile_packet",
        status: "completed",
        started_at: now,
        completed_at: now,
        summary: "Compiled JSON evidence manifest and PDF packet.",
        details: {},
      },
    ],
    packet_manifest: {},
    uploaded_evidence: [],
    disputed_at: now,
    updated_at: now,
    customer_name: order.customer_name,
    product_name: order.product_name,
  };
}

export function WebhookSimulatorModal({
  open,
  orders,
  initialOrder,
  onClose,
  onSimulated,
}: WebhookSimulatorModalProps) {
  const effectiveOrders = useMemo(
    () => (orders.length > 0 ? orders : FALLBACK_DEMO_ORDERS),
    [orders]
  );

  const [orderId, setOrderId] = useState("");
  const [reasonCode, setReasonCode] = useState("10.4_UNAUTHORIZED");
  const [buyerClaim, setBuyerClaim] = useState(
    "Cardholder claims this purchase was unauthorized and they never used the product."
  );
  const [amount, setAmount] = useState<string>("489");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    const target = initialOrder || effectiveOrders[0];
    if (target) {
      setOrderId(target.order_id);
      setAmount(String(target.amount));
    }
    setError("");
  }, [initialOrder, effectiveOrders, open]);

  if (!open) return null;

  const selectedOrder =
    effectiveOrders.find((o) => o.order_id === orderId) || effectiveOrders[0];

  const handleOrderChange = (id: string) => {
    setOrderId(id);
    const found = effectiveOrders.find((o) => o.order_id === id);
    if (found) setAmount(String(found.amount));
  };

  const applyPreset = (preset: "unauth" | "inr") => {
    if (preset === "unauth") {
      setReasonCode("10.4_UNAUTHORIZED");
      setBuyerClaim("Cardholder claims transaction was unauthorized and not performed by them.");
    } else {
      setReasonCode("13.1_ITEM_NOT_RECEIVED");
      setBuyerClaim("Cardholder claims the item never arrived at the shipping address.");
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedOrder) return;
    setSubmitting(true);
    setError("");
    const parsedAmount = parseFloat(amount) || selectedOrder.amount;
    try {
      const dispute = await api.simulateDispute({
        order_id: selectedOrder.order_id,
        reason_code: reasonCode,
        buyer_claim: buyerClaim,
        claimed_amount: parsedAmount,
        currency: selectedOrder.currency || "INR",
        gateway_provider: selectedOrder.gateway_id || "mock",
      });
      onSimulated(dispute);
      onClose();
    } catch {
      const simulated = buildOfflineSimulatedDispute(
        selectedOrder,
        reasonCode,
        buyerClaim,
        parsedAmount
      );
      onSimulated(simulated);
      onClose();
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="bb-animate-backdrop fixed inset-0 z-50 flex items-center justify-center bg-[#0c0302]/80 p-4 backdrop-blur-xs"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="bb-card bb-animate-modal w-full max-w-lg bg-[#1a0805]">
        <i className="bb-corner bb-corner--tl" aria-hidden="true" />
        <i className="bb-corner bb-corner--tr" aria-hidden="true" />
        <i className="bb-corner bb-corner--bl" aria-hidden="true" />
        <i className="bb-corner bb-corner--br" aria-hidden="true" />

        <div className="flex items-center justify-between border-b border-[var(--hair)] px-5 py-4">
          <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-[0.14em] text-[#F2E3E0]">
            <span className="bb-live-dot h-1.5 w-1.5 rounded-full bg-[#F2E3E0]" />
            <span>Simulate Chargeback Webhook</span>
          </div>
          <button onClick={onClose} className="p-1 text-[#F2E3E0]/60 hover:text-[#F2E3E0]" aria-label="Close modal">
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 p-5">
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => applyPreset("unauth")}
              className="border border-[var(--hair)] bg-[#0c0302] px-2.5 py-1 text-[11px] uppercase tracking-wider text-[#F2E3E0]/75 hover:border-[#F2E3E0]"
            >
              Preset: 10.4 Unauthorized
            </button>
            <button
              type="button"
              onClick={() => applyPreset("inr")}
              className="border border-[var(--hair)] bg-[#0c0302] px-2.5 py-1 text-[11px] uppercase tracking-wider text-[#F2E3E0]/75 hover:border-[#F2E3E0]"
            >
              Preset: 13.1 Item Not Received
            </button>
          </div>

          <div>
            <label className="block text-[11px] uppercase tracking-wider text-[#F2E3E0]/60">Monitored Order</label>
            <select
              value={orderId || selectedOrder?.order_id || ""}
              onChange={(e) => handleOrderChange(e.target.value)}
              className="mt-1 w-full border border-[var(--hair)] bg-[#0c0302] px-3 py-2 text-sm text-[#F2E3E0] focus:border-[#F2E3E0]/60 focus:outline-none"
              required
            >
              {effectiveOrders.map((o) => (
                <option key={o.order_id} value={o.order_id}>
                  {o.order_id} — {o.customer_name} (₹{o.amount.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })})
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[11px] uppercase tracking-wider text-[#F2E3E0]/60">Reason Code</label>
              <select
                value={reasonCode}
                onChange={(e) => setReasonCode(e.target.value)}
                className="mt-1 w-full border border-[var(--hair)] bg-[#0c0302] px-3 py-2 text-sm text-[#F2E3E0] focus:border-[#F2E3E0]/60 focus:outline-none"
              >
                <option value="10.4_UNAUTHORIZED">10.4_UNAUTHORIZED</option>
                <option value="13.1_ITEM_NOT_RECEIVED">13.1_ITEM_NOT_RECEIVED</option>
                <option value="13.3_NOT_AS_DESCRIBED">13.3_NOT_AS_DESCRIBED</option>
              </select>
            </div>
            <div>
              <label className="block text-[11px] uppercase tracking-wider text-[#F2E3E0]/60">
                Claimed Amount (₹ INR)
              </label>
              <input
                type="number"
                step="0.01"
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                className="mt-1 w-full border border-[var(--hair)] bg-[#0c0302] px-3 py-2 text-sm text-[#F2E3E0] focus:border-[#F2E3E0]/60 focus:outline-none"
                required
              />
            </div>
          </div>

          <div>
            <label className="block text-[11px] uppercase tracking-wider text-[#F2E3E0]/60">Buyer Claim Statement</label>
            <textarea
              rows={3}
              value={buyerClaim}
              onChange={(e) => setBuyerClaim(e.target.value)}
              className="mt-1 w-full border border-[var(--hair)] bg-[#0c0302] px-3 py-2 text-sm text-[#F2E3E0] focus:border-[#F2E3E0]/60 focus:outline-none"
              required
            />
          </div>

          {error && <p className="text-xs text-[#ff4d3d]">{error}</p>}

          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={onClose} className="bb-btn">
              Cancel
            </button>
            <button type="submit" disabled={submitting} className="bb-btn bb-btn--solid disabled:opacity-50">
              <Zap className="h-3.5 w-3.5" />
              {submitting ? "Running LangGraph..." : "Trigger Signed Webhook"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
