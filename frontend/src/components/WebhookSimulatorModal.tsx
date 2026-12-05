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
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-xs">
      <div className="w-full max-w-lg rounded-xl border border-slate-800 bg-[#11141B] shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
          <div className="flex items-center gap-2">
            <Zap className="h-4 w-4 text-amber-400" />
            <h2 className="text-sm font-semibold text-slate-100">Simulate Chargeback Webhook</h2>
          </div>
          <button onClick={onClose} className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-slate-100">
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 p-5">
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => applyPreset("unauth")}
              className="rounded-md border border-slate-700 bg-slate-800/70 px-2.5 py-1 text-[11px] text-slate-300 hover:border-emerald-500/50"
            >
              Preset: 10.4 Unauthorized
            </button>
            <button
              type="button"
              onClick={() => applyPreset("inr")}
              className="rounded-md border border-slate-700 bg-slate-800/70 px-2.5 py-1 text-[11px] text-slate-300 hover:border-emerald-500/50"
            >
              Preset: 13.1 Item Not Received
            </button>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-400">Monitored Order</label>
            <select
              value={orderId}
              onChange={(e) => handleOrderChange(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-800 bg-[#0B0D12] px-3 py-2 text-sm text-slate-100 focus:border-emerald-500/60 focus:outline-none"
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
              <label className="block text-xs font-medium text-slate-400">Reason Code</label>
              <select
                value={reasonCode}
                onChange={(e) => setReasonCode(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-800 bg-[#0B0D12] px-3 py-2 text-sm text-slate-100 focus:border-emerald-500/60 focus:outline-none"
              >
                <option value="10.4_UNAUTHORIZED">10.4_UNAUTHORIZED</option>
                <option value="13.1_ITEM_NOT_RECEIVED">13.1_ITEM_NOT_RECEIVED</option>
                <option value="13.3_NOT_AS_DESCRIBED">13.3_NOT_AS_DESCRIBED</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-400">Claimed Amount (USD)</label>
              <input
                type="number"
                step="0.01"
                value={amount}
                onChange={(e) => setAmount(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-800 bg-[#0B0D12] px-3 py-2 text-sm text-slate-100 focus:border-emerald-500/60 focus:outline-none"
                required
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-400">Buyer Claim Statement</label>
            <textarea
              rows={3}
              value={buyerClaim}
              onChange={(e) => setBuyerClaim(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-800 bg-[#0B0D12] px-3 py-2 text-sm text-slate-100 focus:border-emerald-500/60 focus:outline-none"
              required
            />
          </div>

          {error && <p className="text-xs text-rose-400">{error}</p>}

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-700 px-4 py-2 text-xs font-medium text-slate-300 hover:bg-slate-800"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-emerald-400 disabled:opacity-50"
            >
              <Zap className="h-3.5 w-3.5" />
              {submitting ? "Running LangGraph..." : "Trigger Signed Webhook"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
