import { useState } from "react";
import { KeyRound, Lock, Plus, Zap } from "lucide-react";
import { api } from "../services/api";
import type { GatewayConnector, OrderRecord } from "../types";

interface GatewayOrderMonitorProps {
  gateways: GatewayConnector[];
  orders: OrderRecord[];
  onGatewayConnected: (gw: GatewayConnector) => void;
  onSimulateForOrder: (order: OrderRecord) => void;
}

export function GatewayOrderMonitor({
  gateways,
  orders,
  onGatewayConnected,
  onSimulateForOrder,
}: GatewayOrderMonitorProps) {
  const [showAdd, setShowAdd] = useState(false);
  const [name, setName] = useState("");
  const [provider, setProvider] = useState<"stripe" | "adyen" | "razorpay" | "mock">("stripe");
  const [environment, setEnvironment] = useState<"sandbox" | "production">("sandbox");
  const [apiKey, setApiKey] = useState("");
  const [webhookSecret, setWebhookSecret] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const handleConnect = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError("");
    try {
      const created = await api.connectGateway({
        name: name || `${provider.toUpperCase()} Merchant`,
        provider,
        environment,
        credentials: {
          api_key: apiKey || "sk_test_demo_key_123456",
          webhook_secret: webhookSecret || "whsec_demo_secret_987654",
        },
      });
      onGatewayConnected(created);
      setShowAdd(false);
      setName("");
      setApiKey("");
      setWebhookSecret("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to connect gateway");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Connected Gateways */}
      <div className="bb-card p-6">
        <i className="bb-corner bb-corner--tl" aria-hidden="true" />
        <i className="bb-corner bb-corner--tr" aria-hidden="true" />
        <i className="bb-corner bb-corner--bl" aria-hidden="true" />
        <i className="bb-corner bb-corner--br" aria-hidden="true" />

        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2 text-[11px] uppercase tracking-[0.14em] text-[#F2E3E0]/60">
              <span className="h-1.5 w-1.5 bg-[#F2E3E0]" />
              <span>01 — Connected Payment Gateways</span>
            </div>
            <p className="mt-1 text-xs text-[#F2E3E0]/65">
              Credentials are envelope-encrypted at rest using <span className="font-mono text-[#F2E3E0]">AES-256-GCM</span>.
            </p>
          </div>
          <button onClick={() => setShowAdd((v) => !v)} className="bb-btn">
            <Plus className="h-3.5 w-3.5" />
            <span>Connect Gateway *</span>
          </button>
        </div>

        {showAdd && (
          <form onSubmit={handleConnect} className="mt-4 grid grid-cols-1 gap-3 border border-[var(--hair)] bg-[#0c0302] p-4 md:grid-cols-5">
            <input
              type="text"
              placeholder="Connector Name (e.g. Stripe EU)"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="border border-[var(--hair)] bg-[#1a0805] px-3 py-2 text-xs text-[#F2E3E0] placeholder:text-[#F2E3E0]/40 focus:border-[#F2E3E0]/60 focus:outline-none"
              required
            />
            <select
              value={provider}
              onChange={(e) => setProvider(e.target.value as typeof provider)}
              className="border border-[var(--hair)] bg-[#1a0805] px-3 py-2 text-xs text-[#F2E3E0] focus:border-[#F2E3E0]/60 focus:outline-none"
            >
              <option value="stripe">Stripe</option>
              <option value="adyen">Adyen</option>
              <option value="razorpay">Razorpay</option>
              <option value="mock">Mock Gateway</option>
            </select>
            <select
              value={environment}
              onChange={(e) => setEnvironment(e.target.value as typeof environment)}
              className="border border-[var(--hair)] bg-[#1a0805] px-3 py-2 text-xs text-[#F2E3E0] focus:border-[#F2E3E0]/60 focus:outline-none"
            >
              <option value="sandbox">Sandbox</option>
              <option value="production">Production</option>
            </select>
            <input
              type="password"
              placeholder="API Key (sk_...)"
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
              className="border border-[var(--hair)] bg-[#1a0805] px-3 py-2 text-xs text-[#F2E3E0] placeholder:text-[#F2E3E0]/40 focus:border-[#F2E3E0]/60 focus:outline-none"
              required
            />
            <div className="flex gap-2">
              <input
                type="password"
                placeholder="Webhook Secret"
                value={webhookSecret}
                onChange={(e) => setWebhookSecret(e.target.value)}
                className="w-full border border-[var(--hair)] bg-[#1a0805] px-3 py-2 text-xs text-[#F2E3E0] placeholder:text-[#F2E3E0]/40 focus:border-[#F2E3E0]/60 focus:outline-none"
              />
              <button type="submit" disabled={saving} className="bb-btn bb-btn--solid shrink-0 disabled:opacity-50">
                {saving ? "..." : "Save *"}
              </button>
            </div>
            {error && <p className="col-span-full text-xs text-[#ff4d3d]">{error}</p>}
          </form>
        )}

        <div className="mt-5 grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
          {gateways.map((gw) => (
            <div key={gw.id} className="border border-[var(--hair)] bg-[#0c0302] p-4">
              <div className="flex items-start justify-between">
                <div>
                  <div className="font-medium text-[#F2E3E0]">{gw.name}</div>
                  <div className="mt-0.5 flex items-center gap-2 text-xs text-[#F2E3E0]/55">
                    <span className="uppercase font-mono">{gw.provider}</span>
                    <span>/</span>
                    <span>{gw.environment}</span>
                  </div>
                </div>
                <span className="inline-flex items-center gap-1 border border-[#F2E3E0]/35 px-2 py-0.5 font-mono text-[10px] text-[#F2E3E0]">
                  <Lock className="h-2.5 w-2.5" />
                  {gw.encryption_algorithm}
                </span>
              </div>

              <div className="mt-3 space-y-1 border-t border-[var(--hair)] pt-2.5 font-mono text-[11px] text-[#F2E3E0]/65">
                {Object.entries(gw.masked_preview || {}).map(([k, v]) => (
                  <div key={k} className="flex items-center justify-between">
                    <span className="flex items-center gap-1 text-[#F2E3E0]/45">
                      <KeyRound className="h-3 w-3" />
                      {k}
                    </span>
                    <span className="text-[#F2E3E0]/90">{v}</span>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Monitored Orders */}
      <div className="bb-card">
        <i className="bb-corner bb-corner--tl" aria-hidden="true" />
        <i className="bb-corner bb-corner--tr" aria-hidden="true" />
        <i className="bb-corner bb-corner--bl" aria-hidden="true" />
        <i className="bb-corner bb-corner--br" aria-hidden="true" />

        <div className="border-b border-[var(--hair)] bg-[#1a0805]/60 px-6 py-4">
          <div className="flex items-center gap-2 text-[11px] uppercase tracking-[0.14em] text-[#F2E3E0]/60">
            <span className="h-1.5 w-1.5 bg-[#F2E3E0]" />
            <span>02 — Monitored Orders &amp; Telemetry</span>
          </div>
          <p className="mt-1 text-xs text-[#F2E3E0]/60">
            Live order records with IP/device history, 3DS/OTP verification, courier POD, and post-purchase usage logs.
          </p>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[var(--hair)] bg-[#0c0302] text-[11px] uppercase tracking-[0.14em] text-[#F2E3E0]/55">
              <tr>
                <th className="px-4 py-3">Order ID</th>
                <th className="px-4 py-3">Cardholder</th>
                <th className="px-4 py-3">IP &amp; Device</th>
                <th className="px-4 py-3">Auth / 3DS</th>
                <th className="px-4 py-3">Fulfillment</th>
                <th className="px-4 py-3 text-right">Amount</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--hair)]">
              {orders.map((o) => (
                <tr key={o.order_id} className="hover:bg-[#F2E3E0]/[0.05]">
                  <td className="px-4 py-3.5">
                    <div className="font-mono font-medium text-[#F2E3E0]">{o.order_id}</div>
                    <div className="text-[11px] text-[#F2E3E0]/50">{o.post_purchase_logs.length} usage log(s)</div>
                  </td>
                  <td className="px-4 py-3.5">
                    <div className="font-medium text-[#F2E3E0]">{o.customer_name}</div>
                    <div className="text-[11px] text-[#F2E3E0]/55">{o.product_name}</div>
                  </td>
                  <td className="px-4 py-3.5 font-mono text-[11px]">
                    <div className="text-[#F2E3E0]/90">{o.checkout_ip}</div>
                    <div className="text-[#F2E3E0]/50">{o.device_fingerprint}</div>
                  </td>
                  <td className="px-4 py-3.5">
                    <span
                      className={`inline-block border px-1.5 py-0.5 font-mono text-[10px] ${
                        o.otp_verified
                          ? "border-[#F2E3E0]/40 bg-[#F2E3E0]/10 text-[#F2E3E0]"
                          : "border-[#ff4d3d]/60 bg-[#ff4d3d]/15 text-[#ff4d3d]"
                      }`}
                    >
                      OTP: {o.otp_verified ? "PASS" : "NONE"}
                    </span>
                    <div className="mt-1 font-mono text-[10px] text-[#F2E3E0]/55">{o.three_ds_status}</div>
                  </td>
                  <td className="px-4 py-3.5">
                    <div className="text-[#F2E3E0]/85">
                      {o.courier_name} / {o.delivery_status}
                    </div>
                    <div className="font-mono text-[10px] text-[#F2E3E0]/50">{o.tracking_number}</div>
                  </td>
                  <td className="px-4 py-3.5 text-right font-mono font-medium text-[#F2E3E0]">
                    {o.currency} {o.amount.toFixed(2)}
                  </td>
                  <td className="px-4 py-3.5 text-right">
                    <button
                      onClick={() => onSimulateForOrder(o)}
                      className="inline-flex items-center gap-1 border border-[#F2E3E0]/35 px-2.5 py-1 text-[11px] font-medium text-[#F2E3E0] hover:bg-[#F2E3E0] hover:text-[#0c0302]"
                    >
                      <Zap className="h-3 w-3" />
                      Simulate *
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
