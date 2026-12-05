import { useState } from "react";
import { KeyRound, Lock, Plus, Server, ShieldCheck, Zap } from "lucide-react";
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
      <div className="rounded-xl border border-slate-800 bg-[#11141B] p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-100">
              <Server className="h-4 w-4 text-emerald-400" />
              Connected Payment Gateways
            </h2>
            <p className="mt-0.5 text-xs text-slate-400">
              Credentials are envelope-encrypted at rest using <span className="font-mono text-emerald-400">AES-256-GCM</span>.
            </p>
          </div>
          <button
            onClick={() => setShowAdd((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800/80 px-3 py-1.5 text-xs font-medium text-slate-100 hover:border-emerald-500/50"
          >
            <Plus className="h-3.5 w-3.5 text-emerald-400" />
            Connect Gateway
          </button>
        </div>

        {showAdd && (
          <form onSubmit={handleConnect} className="mt-4 grid grid-cols-1 gap-3 rounded-lg border border-slate-800 bg-[#0B0D12] p-4 md:grid-cols-5">
            <input
              type="text"
              placeholder="Connector Name (e.g. Stripe EU)"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="rounded-lg border border-slate-800 bg-[#11141B] px-3 py-2 text-xs text-slate-100 focus:border-emerald-500/60 focus:outline-none"
              required
            />
            <select
              value={provider}
              onChange={(e) => setProvider(e.target.value as typeof provider)}
              className="rounded-lg border border-slate-800 bg-[#11141B] px-3 py-2 text-xs text-slate-100 focus:border-emerald-500/60 focus:outline-none"
            >
              <option value="stripe">Stripe</option>
              <option value="adyen">Adyen</option>
              <option value="razorpay">Razorpay</option>
              <option value="mock">Mock Gateway</option>
            </select>
            <select
              value={environment}
              onChange={(e) => setEnvironment(e.target.value as typeof environment)}
              className="rounded-lg border border-slate-800 bg-[#11141B] px-3 py-2 text-xs text-slate-100 focus:border-emerald-500/60 focus:outline-none"
            >
              <option value="sandbox">Sandbox</option>
              <option value="production">Production</option>
            </select>
            <input
              type="password"
              placeholder="API Key (sk_...)"
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
              className="rounded-lg border border-slate-800 bg-[#11141B] px-3 py-2 text-xs text-slate-100 focus:border-emerald-500/60 focus:outline-none"
              required
            />
            <div className="flex gap-2">
              <input
                type="password"
                placeholder="Webhook Secret"
                value={webhookSecret}
                onChange={(e) => setWebhookSecret(e.target.value)}
                className="w-full rounded-lg border border-slate-800 bg-[#11141B] px-3 py-2 text-xs text-slate-100 focus:border-emerald-500/60 focus:outline-none"
              />
              <button
                type="submit"
                disabled={saving}
                className="shrink-0 rounded-lg bg-emerald-500 px-3 py-2 text-xs font-semibold text-slate-950 hover:bg-emerald-400 disabled:opacity-50"
              >
                {saving ? "..." : "Save"}
              </button>
            </div>
            {error && <p className="col-span-full text-xs text-rose-400">{error}</p>}
          </form>
        )}

        <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
          {gateways.map((gw) => (
            <div key={gw.id} className="rounded-lg border border-slate-800/90 bg-[#0B0D12] p-4">
              <div className="flex items-start justify-between">
                <div>
                  <div className="font-medium text-slate-100">{gw.name}</div>
                  <div className="mt-0.5 flex items-center gap-2 text-xs text-slate-400">
                    <span className="uppercase font-mono">{gw.provider}</span>
                    <span>•</span>
                    <span>{gw.environment}</span>
                  </div>
                </div>
                <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-[10px] font-semibold text-emerald-400">
                  <Lock className="h-2.5 w-2.5" />
                  {gw.encryption_algorithm}
                </span>
              </div>

              <div className="mt-3 space-y-1 border-t border-slate-800/80 pt-2.5 font-mono text-[11px] text-slate-400">
                {Object.entries(gw.masked_preview || {}).map(([k, v]) => (
                  <div key={k} className="flex items-center justify-between">
                    <span className="flex items-center gap-1 text-slate-500">
                      <KeyRound className="h-3 w-3" />
                      {k}
                    </span>
                    <span className="text-slate-300">{v}</span>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Monitored Orders */}
      <div className="rounded-xl border border-slate-800 bg-[#11141B]">
        <div className="border-b border-slate-800 px-5 py-4">
          <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-100">
            <ShieldCheck className="h-4 w-4 text-sky-400" />
            Monitored Orders & Telemetry
          </h2>
          <p className="mt-0.5 text-xs text-slate-400">
            Live order records with IP/device history, 3DS/OTP verification, courier POD, and post-purchase usage logs.
          </p>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 bg-[#0E1117] text-[11px] uppercase tracking-wider text-slate-400">
              <tr>
                <th className="px-4 py-3">Order ID</th>
                <th className="px-4 py-3">Customer</th>
                <th className="px-4 py-3">IP & Device</th>
                <th className="px-4 py-3">Auth / 3DS</th>
                <th className="px-4 py-3">Fulfillment</th>
                <th className="px-4 py-3 text-right">Amount</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {orders.map((o) => (
                <tr key={o.order_id} className="hover:bg-slate-800/30">
                  <td className="px-4 py-3">
                    <div className="font-mono font-semibold text-slate-100">{o.order_id}</div>
                    <div className="text-[11px] text-slate-500">{o.post_purchase_logs.length} usage log(s)</div>
                  </td>
                  <td className="px-4 py-3">
                    <div className="font-medium text-slate-200">{o.customer_name}</div>
                    <div className="text-[11px] text-slate-500">{o.product_name}</div>
                  </td>
                  <td className="px-4 py-3 font-mono text-[11px]">
                    <div className="text-slate-200">{o.checkout_ip}</div>
                    <div className="text-slate-500">{o.device_fingerprint}</div>
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`inline-block rounded border px-1.5 py-0.5 font-mono text-[10px] ${
                        o.otp_verified
                          ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-400"
                          : "border-rose-500/30 bg-rose-500/10 text-rose-400"
                      }`}
                    >
                      OTP: {o.otp_verified ? "PASS" : "NONE"}
                    </span>
                    <div className="mt-1 font-mono text-[10px] text-slate-400">{o.three_ds_status}</div>
                  </td>
                  <td className="px-4 py-3">
                    <div className="text-slate-200">
                      {o.courier_name} • {o.delivery_status}
                    </div>
                    <div className="font-mono text-[10px] text-slate-500">{o.tracking_number}</div>
                  </td>
                  <td className="px-4 py-3 text-right font-mono font-semibold text-slate-100">
                    {o.currency} {o.amount.toFixed(2)}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      onClick={() => onSimulateForOrder(o)}
                      className="inline-flex items-center gap-1 rounded-md border border-amber-500/30 bg-amber-500/10 px-2.5 py-1 text-[11px] font-medium text-amber-300 hover:bg-amber-500/20"
                    >
                      <Zap className="h-3 w-3" />
                      Simulate Dispute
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
