import { useEffect, useState } from "react";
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

export function WebhookSimulatorModal({
  open,
  orders,
  initialOrder,
  onClose,
  onSimulated,
}: WebhookSimulatorModalProps) {
  const [orderId, setOrderId] = useState("");
  const [reasonCode, setReasonCode] = useState("10.4_UNAUTHORIZED");
  const [buyerClaim, setBuyerClaim] = useState(
    "Cardholder claims this purchase was unauthorized and they never used the product."
  );
  const [amount, setAmount] = useState<string>("489");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    const target = initialOrder || orders[0];
    if (target) {
      setOrderId(target.order_id);
      setAmount(String(target.amount));
    }
  }, [initialOrder, orders, open]);

  if (!open) return null;

  const handleOrderChange = (id: string) => {
    setOrderId(id);
    const found = orders.find((o) => o.order_id === id);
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
    setSubmitting(true);
    setError("");
    try {
      const dispute = await api.simulateDispute({
        order_id: orderId,
        reason_code: reasonCode,
        buyer_claim: buyerClaim,
        claimed_amount: parseFloat(amount) || undefined,
        currency: "USD",
        gateway_provider: "mock",
      });
      onSimulated(dispute);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Simulation failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="bb-animate-backdrop fixed inset-0 z-50 flex items-center justify-center bg-[#0c0302]/80 p-4 backdrop-blur-xs">
      <div className="bb-card bb-animate-modal w-full max-w-lg bg-[#1a0805]">
        <i className="bb-corner bb-corner--tl" aria-hidden="true" />
        <i className="bb-corner bb-corner--tr" aria-hidden="true" />
        <i className="bb-corner bb-corner--bl" aria-hidden="true" />
        <i className="bb-corner bb-corner--br" aria-hidden="true" />

        <div className="flex items-center justify-between border-b border-[var(--hair)] px-5 py-4">
          <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-[0.14em] text-[#F2E3E0]">
            <span className="h-1.5 w-1.5 bg-[#F2E3E0]" />
            <span>Simulate Chargeback Webhook</span>
          </div>
          <button onClick={onClose} className="p-1 text-[#F2E3E0]/60 hover:text-[#F2E3E0]" aria-label="Close modal">
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 p-5">
          <div className="flex gap-2">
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
              value={orderId}
              onChange={(e) => handleOrderChange(e.target.value)}
              className="mt-1 w-full border border-[var(--hair)] bg-[#0c0302] px-3 py-2 text-sm text-[#F2E3E0] focus:border-[#F2E3E0]/60 focus:outline-none"
              required
            >
              {orders.map((o) => (
                <option key={o.order_id} value={o.order_id}>
                  {o.order_id} — {o.customer_name} ({o.currency} {o.amount.toFixed(2)})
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
              <label className="block text-[11px] uppercase tracking-wider text-[#F2E3E0]/60">Claimed Amount (USD)</label>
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
