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
    <div className="space-y-8 pt-3 pr-3">
      {/* 01 — Connected Gateways (3D Box + Separate Rounded Cards) */}
      <div className="bb-3d-stage">
        <div className="bb-card bb-3d-box" style={{ transform: "rotateX(0.8deg) rotateY(-1.2deg)" }}>
          <div className="bb-3d-box-sm__top" aria-hidden="true">
            <div className="mx-auto h-full w-16 border-x border-[#F2E3E0]/30 bg-[#F2E3E0]/10" />
          </div>
          <div className="bb-3d-box-sm__side" aria-hidden="true" />

          <div className="relative bg-[#1a0805]/92 backdrop-blur-sm">
            <div
              className="pointer-events-none absolute top-0 left-1/2 h-3 w-16 -translate-x-1/2 border-x border-b border-[#F2E3E0]/35 bg-[#F2E3E0]/10"
              aria-hidden="true"
            />

            <div className="bb-dots flex flex-wrap items-center justify-between gap-3 border-b border-[var(--hair)] px-6 py-4">
              <div>
                <div className="flex items-center gap-2 text-[11px] uppercase tracking-[0.14em] text-[#F2E3E0]/70">
                  <span className="h-1.5 w-1.5 bg-[#F2E3E0]" />
                  <span>01 — Connected Payment Gateways</span>
                </div>
                <p className="mt-1 text-xs text-[#F2E3E0]/60">
                  Credentials are envelope-encrypted at rest using{" "}
                  <span className="font-mono text-[#F2E3E0]">AES-256-GCM</span>.
                </p>
              </div>
              <button onClick={() => setShowAdd((v) => !v)} className="bb-btn rounded-lg">
                <Plus className="h-3.5 w-3.5" />
                <span>Connect Gateway</span>
              </button>
            </div>

            <div className="p-5">
              {showAdd && (
                <form
                  onSubmit={handleConnect}
                  className="bb-animate-fade-up mb-5 grid grid-cols-1 gap-3 rounded-xl border border-[var(--hair)] bg-[#0c0302]/90 p-4 md:grid-cols-5"
                >
                  <input
                    type="text"
                    placeholder="Connector Name (e.g. Stripe EU)"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    className="bb-3d-input rounded-lg border border-[var(--hair)] bg-[#1a0805] px-3 py-2 text-xs text-[#F2E3E0] placeholder:text-[#F2E3E0]/40 focus:border-[#F2E3E0]/60 focus:outline-none"
                    required
                  />
                  <select
                    value={provider}
                    onChange={(e) => setProvider(e.target.value as typeof provider)}
                    className="rounded-lg border border-[var(--hair)] bg-[#1a0805] px-3 py-2 text-xs text-[#F2E3E0] focus:border-[#F2E3E0]/60 focus:outline-none"
                  >
                    <option value="stripe">Stripe</option>
                    <option value="adyen">Adyen</option>
                    <option value="razorpay">Razorpay</option>
                    <option value="mock">Mock Gateway</option>
                  </select>
                  <select
                    value={environment}
                    onChange={(e) => setEnvironment(e.target.value as typeof environment)}
                    className="rounded-lg border border-[var(--hair)] bg-[#1a0805] px-3 py-2 text-xs text-[#F2E3E0] focus:border-[#F2E3E0]/60 focus:outline-none"
                  >
                    <option value="sandbox">Sandbox</option>
                    <option value="production">Production</option>
                  </select>
                  <input
                    type="password"
                    placeholder="API Key (sk_...)"
                    value={apiKey}
                    onChange={(e) => setApiKey(e.target.value)}
                    className="bb-3d-input rounded-lg border border-[var(--hair)] bg-[#1a0805] px-3 py-2 text-xs text-[#F2E3E0] placeholder:text-[#F2E3E0]/40 focus:border-[#F2E3E0]/60 focus:outline-none"
                    required
                  />
                  <div className="flex gap-2">
                    <input
                      type="password"
                      placeholder="Webhook Secret"
                      value={webhookSecret}
                      onChange={(e) => setWebhookSecret(e.target.value)}
                      className="bb-3d-input w-full rounded-lg border border-[var(--hair)] bg-[#1a0805] px-3 py-2 text-xs text-[#F2E3E0] placeholder:text-[#F2E3E0]/40 focus:border-[#F2E3E0]/60 focus:outline-none"
                    />
                    <button
                      type="submit"
                      disabled={saving}
                      className="bb-btn bb-btn--solid shrink-0 rounded-lg disabled:opacity-50"
                    >
                      {saving ? "..." : "Save"}
                    </button>
                  </div>
                  {error && <p className="col-span-full text-xs text-[#ff4d3d]">{error}</p>}
                </form>
              )}

              <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
                {gateways.map((gw, idx) => (
                  <div
                    key={gw.id}
                    style={{ animationDelay: `${Math.min(idx * 60, 300)}ms` }}
                    className="bb-animate-fade-up bb-spotlight rounded-xl border border-[var(--hair)] bg-[#0c0302]/85 p-4 shadow-[0_8px_22px_rgba(0,0,0,0.45)] transition-all duration-200 hover:-translate-y-0.5 hover:border-[#F2E3E0]/45 hover:bg-[#1a0805]"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <div className="font-medium text-[#F2E3E0]">{gw.name}</div>
                        <div className="mt-0.5 flex items-center gap-2 text-xs text-[#F2E3E0]/55">
                          <span className="font-mono uppercase">{gw.provider}</span>
                          <span>/</span>
                          <span>{gw.environment}</span>
                        </div>
                      </div>
                      <span className="inline-flex items-center gap-1 rounded-md border border-[#F2E3E0]/35 px-2 py-0.5 font-mono text-[10px] text-[#F2E3E0]">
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
          </div>
        </div>
      </div>

      {/* 02 — Monitored Orders & Telemetry (3D Box + Separate Rounded Order Cards) */}
      <div className="bb-3d-stage">
        <div className="bb-card bb-3d-box" style={{ transform: "rotateX(0.8deg) rotateY(-1.2deg)" }}>
          <div className="bb-3d-box-sm__top" aria-hidden="true">
            <div className="mx-auto h-full w-16 border-x border-[#F2E3E0]/30 bg-[#F2E3E0]/10" />
          </div>
          <div className="bb-3d-box-sm__side" aria-hidden="true" />

          <div className="relative bg-[#1a0805]/92 backdrop-blur-sm">
            <div
              className="pointer-events-none absolute top-0 left-1/2 h-3 w-16 -translate-x-1/2 border-x border-b border-[#F2E3E0]/35 bg-[#F2E3E0]/10"
              aria-hidden="true"
            />

            <div className="bb-dots border-b border-[var(--hair)] px-6 py-4">
              <div className="flex items-center gap-2 text-[11px] uppercase tracking-[0.14em] text-[#F2E3E0]/70">
                <span className="h-1.5 w-1.5 bg-[#F2E3E0]" />
                <span>02 — Monitored Orders &amp; Telemetry</span>
              </div>
              <p className="mt-1 text-xs text-[#F2E3E0]/60">
                Live order records with IP/device history, 3DS/OTP verification, courier POD, and post-purchase usage logs.
              </p>
            </div>

            {/* Column Headers (Desktop) */}
            <div className="hidden border-b border-[var(--hair)] bg-[#0c0302]/75 px-8 py-3 text-[11px] font-medium uppercase tracking-[0.14em] text-[#F2E3E0]/55 lg:grid lg:grid-cols-[0.95fr_1.35fr_1.15fr_0.95fr_1.15fr_0.85fr_0.8fr] lg:gap-4">
              <div>Order ID</div>
              <div>Cardholder</div>
              <div>IP &amp; Device</div>
              <div>Auth / 3DS</div>
              <div>Fulfillment</div>
              <div className="text-right">Amount</div>
              <div className="text-right">Action</div>
            </div>

            {/* Separate Rounded Order Cards */}
            <div className="space-y-3 p-4">
              {orders.map((o, idx) => (
                <div
                  key={o.order_id}
                  style={{ animationDelay: `${Math.min(idx * 55, 360)}ms` }}
                  className="bb-animate-fade-up bb-spotlight grid grid-cols-1 items-center gap-4 rounded-xl border border-[var(--hair)] bg-[#0c0302]/85 px-4 py-4 text-xs shadow-[0_8px_22px_rgba(0,0,0,0.45)] transition-all duration-200 hover:-translate-y-0.5 hover:border-[#F2E3E0]/45 hover:bg-[#1a0805] lg:grid-cols-[0.95fr_1.35fr_1.15fr_0.95fr_1.15fr_0.85fr_0.8fr]"
                >
                  <div>
                    <div className="font-mono font-medium text-[#F2E3E0]">{o.order_id}</div>
                    <div className="mt-0.5 text-[11px] text-[#F2E3E0]/50">{o.post_purchase_logs.length} usage log(s)</div>
                  </div>

                  <div>
                    <div className="font-medium text-[#F2E3E0]">{o.customer_name}</div>
                    <div className="max-w-[230px] truncate text-[11px] text-[#F2E3E0]/55">{o.product_name}</div>
                  </div>

                  <div className="font-mono text-[11px]">
                    <div className="text-[#F2E3E0]/90">{o.checkout_ip}</div>
                    <div className="truncate text-[#F2E3E0]/50">{o.device_fingerprint}</div>
                  </div>

                  <div>
                    <span
                      className={`inline-block rounded-md border px-2 py-0.5 font-mono text-[10px] ${
                        o.otp_verified
                          ? "border-[#F2E3E0]/40 bg-[#F2E3E0]/10 text-[#F2E3E0]"
                          : "border-[#ff4d3d]/60 bg-[#ff4d3d]/15 text-[#ff4d3d]"
                      }`}
                    >
                      OTP: {o.otp_verified ? "PASS" : "NONE"}
                    </span>
                    <div className="mt-1 font-mono text-[10px] text-[#F2E3E0]/55">{o.three_ds_status}</div>
                  </div>

                  <div>
                    <div className="text-[#F2E3E0]/85">
                      {o.courier_name} / {o.delivery_status}
                    </div>
                    <div className="font-mono text-[10px] text-[#F2E3E0]/50">{o.tracking_number}</div>
                  </div>

                  <div className="font-mono font-medium tabular-nums text-[#F2E3E0] lg:text-right">
                    ₹{o.amount.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                  </div>

                  <div className="lg:text-right">
                    <button
                      onClick={() => onSimulateForOrder(o)}
                      className="inline-flex items-center gap-1 rounded-md border border-[#F2E3E0]/35 px-2.5 py-1 text-[11px] font-medium text-[#F2E3E0] transition-colors hover:bg-[#F2E3E0] hover:text-[#0c0302]"
                    >
                      <Zap className="h-3 w-3" />
                      Simulate
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
