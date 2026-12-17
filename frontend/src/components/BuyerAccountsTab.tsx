import { useMemo, useState } from "react";
import {
  Activity,
  ArrowUpRight,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  CreditCard,
  Globe,
  Package,
  Search,
  ShieldAlert,
  ShieldCheck,
  UserCheck,
} from "lucide-react";
import type { DisputeCase, OrderRecord } from "../types";
import { Buyer3DGraph, type BuyerGraphAspect } from "./Buyer3DGraph";

interface BuyerAccountsTabProps {
  orders: OrderRecord[];
  disputes: DisputeCase[];
  onInspectDispute: (dispute: DisputeCase) => void;
}

interface BuyerAccountProfile {
  key: string;
  customerId: string;
  name: string;
  email: string;
  orders: OrderRecord[];
  disputes: DisputeCase[];
  totalSpent: number;
  totalDisputed: number;
  currency: string;
  otpPassRate: number;
  deviceMatchRate: number;
  deliveredRate: number;
  disputeRate: number;
  avgContradiction: number;
  knownIps: string[];
  knownDevices: string[];
  lastActivityAt: string;
}

function synthesizeOrderFromDispute(d: DisputeCase): OrderRecord {
  const tel = d.collected_evidence?.telemetry || {};
  const auth = d.collected_evidence?.authentication || {};
  const ful = d.collected_evidence?.fulfillment || {};
  const cust = d.collected_evidence?.customer || {};
  const tx = d.collected_evidence?.transaction || {};
  return {
    order_id: d.order_id,
    gateway_id: d.gateway_provider,
    customer_id: cust.customer_id || `CUST-${d.order_id}`,
    customer_name: d.customer_name || cust.name || "Unknown Buyer",
    customer_email: cust.email || "buyer@example.com",
    amount: tx.amount ?? d.claimed_amount,
    currency: tx.currency || d.currency || "INR",
    product_name: d.product_name || tx.product_name || "Purchased Item",
    product_type: "digital_and_physical",
    checkout_ip: tel.checkout_ip || "N/A",
    checkout_location: tel.checkout_location || "Unknown",
    device_fingerprint: tel.device_fingerprint || "N/A",
    historical_ips: tel.historical_ips || (tel.checkout_ip ? [tel.checkout_ip] : []),
    historical_devices: tel.historical_devices || (tel.device_fingerprint ? [tel.device_fingerprint] : []),
    otp_verified: Boolean(auth.otp_verified),
    three_ds_status: auth.three_ds_status || "not_enrolled",
    avs_result: auth.avs_result || "unavailable",
    cvv_match: Boolean(auth.cvv_match),
    shipping_address: ful.shipping_address || "On file",
    courier_name: ful.courier_name || "Standard",
    tracking_number: ful.tracking_number || "N/A",
    delivery_status: ful.delivery_status || "unknown",
    delivered_at: ful.delivered_at || null,
    delivery_proof: ful.delivery_proof || {},
    post_purchase_logs: d.collected_evidence?.post_purchase_logs || [],
    purchased_at: tx.purchased_at || d.disputed_at,
  };
}

export function BuyerAccountsTab({ orders, disputes, onInspectDispute }: BuyerAccountsTabProps) {
  const [search, setSearch] = useState("");
  const [filterMode, setFilterMode] = useState<"all" | "disputed" | "clean">("all");
  const [selectedKey, setSelectedKey] = useState<string>("");
  const [expandedOrderId, setExpandedOrderId] = useState<string | null>(null);

  const buyers = useMemo<BuyerAccountProfile[]>(() => {
    const orderById = new Map<string, OrderRecord>();
    orders.forEach((o) => orderById.set(o.order_id, o));

    const allOrders: OrderRecord[] = [...orders];
    disputes.forEach((d) => {
      if (!orderById.has(d.order_id)) {
        const synthetic = synthesizeOrderFromDispute(d);
        orderById.set(d.order_id, synthetic);
        allOrders.push(synthetic);
      }
    });

    const map = new Map<string, { orders: OrderRecord[]; disputes: DisputeCase[] }>();

    allOrders.forEach((o) => {
      const key = (o.customer_email || o.customer_id || o.customer_name || o.order_id).toLowerCase();
      if (!map.has(key)) map.set(key, { orders: [], disputes: [] });
      map.get(key)!.orders.push(o);
    });

    disputes.forEach((d) => {
      const linked = orderById.get(d.order_id);
      const key = (
        linked?.customer_email ||
        linked?.customer_id ||
        d.customer_name ||
        d.order_id
      ).toLowerCase();
      if (!map.has(key)) map.set(key, { orders: [], disputes: [] });
      map.get(key)!.disputes.push(d);
    });

    const profiles: BuyerAccountProfile[] = [];
    map.forEach((bucket, key) => {
      const sortedOrders = [...bucket.orders].sort(
        (a, b) => new Date(b.purchased_at).getTime() - new Date(a.purchased_at).getTime()
      );
      const sortedDisputes = [...bucket.disputes].sort(
        (a, b) => new Date(b.disputed_at).getTime() - new Date(a.disputed_at).getTime()
      );
      const primary = sortedOrders[0];
      const totalSpent = sortedOrders.reduce((s, o) => s + o.amount, 0);
      const totalDisputed = sortedDisputes.reduce((s, d) => s + d.claimed_amount, 0);

      // Composite Auth Trust: OTP (40) + 3DS (30) + AVS (15) + CVV (15)
      const authSum = sortedOrders.reduce((sum, o) => {
        const otpPts = o.otp_verified ? 40 : 0;
        const threeDsPts =
          o.three_ds_status === "3ds2_verified" || o.three_ds_status === "challenge_pass"
            ? 30
            : o.three_ds_status === "frictionless"
            ? 22
            : 0;
        const avsPts = o.avs_result === "full_match" ? 15 : o.avs_result === "partial" ? 8 : 0;
        const cvvPts = o.cvv_match ? 15 : 0;
        return sum + otpPts + threeDsPts + avsPts + cvvPts;
      }, 0);
      const otpPassRate = sortedOrders.length ? authSum / sortedOrders.length : 0;

      // Practical IP & Device Consistency (repeat orders boost confidence; single-order capped at 78%)
      const devSum = sortedOrders.reduce((sum, o) => {
        const linkedDispute = sortedDisputes.find((d) => d.order_id === o.order_id);
        const tel = linkedDispute?.collected_evidence?.telemetry;
        const devMatch = Boolean(
          tel?.device_matches_history || o.historical_devices?.includes(o.device_fingerprint)
        );
        const ipMatch = Boolean(tel?.ip_matches_history || o.historical_ips?.includes(o.checkout_ip));
        let pts = (devMatch ? 45 : 10) + (ipMatch ? 40 : 5);
        if (sortedOrders.length > 1) pts += 15;
        return sum + Math.min(sortedOrders.length > 1 ? 100 : 78, pts);
      }, 0);
      const deviceMatchRate = sortedOrders.length ? devSum / sortedOrders.length : 0;

      // Fulfillment & Post-Purchase Usage Proof: Delivered (55) + Proof/Signature (20) + Usage Logs (25)
      const fulSum = sortedOrders.reduce((sum, o) => {
        const delPts = o.delivery_status === "delivered" ? 55 : o.delivery_status === "in_transit" ? 20 : 0;
        const podPts = Object.keys(o.delivery_proof || {}).length > 0 ? 20 : 0;
        const usagePts = o.post_purchase_logs.length > 0 ? Math.min(25, 15 + o.post_purchase_logs.length * 5) : 0;
        return sum + delPts + podPts + usagePts;
      }, 0);
      const deliveredRate = sortedOrders.length ? fulSum / sortedOrders.length : 0;

      const avgContradiction = sortedDisputes.length
        ? sortedDisputes.reduce((s, d) => s + d.contradiction_score, 0) / sortedDisputes.length
        : 0;

      // Practical Dispute Risk: blends dispute ratio with lack of contradiction defense
      const rawDisputeRatio = sortedOrders.length
        ? Math.min(1, sortedDisputes.length / sortedOrders.length)
        : sortedDisputes.length > 0
        ? 1
        : 0;
      const disputeRate =
        sortedDisputes.length === 0
          ? 0
          : Math.round(rawDisputeRatio * 55 + ((100 - avgContradiction) / 100) * 45);

      const ips = new Set<string>();
      const devs = new Set<string>();
      sortedOrders.forEach((o) => {
        if (o.checkout_ip && o.checkout_ip !== "N/A") ips.add(o.checkout_ip);
        o.historical_ips?.forEach((ip) => ips.add(ip));
        if (o.device_fingerprint && o.device_fingerprint !== "N/A") devs.add(o.device_fingerprint);
        o.historical_devices?.forEach((dev) => devs.add(dev));
      });

      const lastOrderTs = sortedOrders[0]?.purchased_at || "";
      const lastDisputeTs = sortedDisputes[0]?.disputed_at || "";
      const lastActivityAt =
        new Date(lastDisputeTs).getTime() > new Date(lastOrderTs).getTime() ? lastDisputeTs : lastOrderTs;

      profiles.push({
        key,
        customerId: primary?.customer_id || sortedDisputes[0]?.order_id || "CUST-000",
        name: primary?.customer_name || sortedDisputes[0]?.customer_name || "Unknown Buyer",
        email: primary?.customer_email || "unknown@buyer.io",
        orders: sortedOrders,
        disputes: sortedDisputes,
        totalSpent,
        totalDisputed,
        currency: primary?.currency || sortedDisputes[0]?.currency || "INR",
        otpPassRate,
        deviceMatchRate,
        deliveredRate,
        disputeRate,
        avgContradiction,
        knownIps: Array.from(ips),
        knownDevices: Array.from(devs),
        lastActivityAt,
      });
    });

    return profiles.sort((a, b) => b.totalSpent - a.totalSpent);
  }, [orders, disputes]);

  const filteredBuyers = useMemo(() => {
    return buyers.filter((b) => {
      if (filterMode === "disputed" && b.disputes.length === 0) return false;
      if (filterMode === "clean" && b.disputes.length > 0) return false;
      if (search.trim()) {
        const q = search.toLowerCase();
        const hay = `${b.name} ${b.email} ${b.customerId} ${b.orders.map((o) => o.order_id).join(" ")}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [buyers, filterMode, search]);

  const activeBuyer =
    filteredBuyers.find((b) => b.key === selectedKey) || filteredBuyers[0] || buyers[0] || null;

  const maxSpend = useMemo(() => Math.max(2500, ...buyers.map((b) => b.totalSpent * 1.25)), [buyers]);

  const graphAspects = useMemo<BuyerGraphAspect[]>(() => {
    if (!activeBuyer) return [];
    const spendScore = Math.max(8, Math.min(100, Math.round((activeBuyer.totalSpent / maxSpend) * 100)));
    return [
      {
        id: "spend",
        label: "Lifetime Spend Volume",
        shortLabel: "Spend",
        value: spendScore,
        rawDisplay: `₹${activeBuyer.totalSpent.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`,
        detail: `${activeBuyer.orders.length} total order(s) relative to top merchant buyer account.`,
      },
      {
        id: "auth",
        label: "Auth & 3DS / OTP Trust",
        shortLabel: "Auth",
        value: activeBuyer.otpPassRate,
        rawDisplay: `${Math.round(activeBuyer.otpPassRate)}% OTP Pass`,
        detail: `Verified OTP / 3DS authentication across ${activeBuyer.orders.length} payment(s).`,
      },
      {
        id: "device",
        label: "IP & Device Consistency",
        shortLabel: "Device",
        value: activeBuyer.deviceMatchRate,
        rawDisplay: `${activeBuyer.knownDevices.length} Device(s)`,
        detail: `${activeBuyer.knownIps.length} known IP(s) and ${activeBuyer.knownDevices.length} fingerprint(s) on file.`,
      },
      {
        id: "fulfillment",
        label: "Fulfillment & Usage Proof",
        shortLabel: "Delivery",
        value: activeBuyer.deliveredRate,
        rawDisplay: `${Math.round(activeBuyer.deliveredRate)}% Verified`,
        detail: `Confirmed courier delivery or active post-purchase usage logs.`,
      },
      {
        id: "risk",
        label: "Chargeback & Dispute Ratio",
        shortLabel: "Dispute Risk",
        value: activeBuyer.disputeRate,
        rawDisplay: `${activeBuyer.disputes.length} Dispute(s)`,
        detail:
          activeBuyer.disputes.length > 0
            ? `Avg contradiction score ${Math.round(activeBuyer.avgContradiction)}/100 across ${activeBuyer.disputes.length} dispute(s).`
            : "Zero chargebacks filed — clean payment standing.",
        isAlert: activeBuyer.disputeRate > 0,
      },
    ];
  }, [activeBuyer, maxSpend]);

  return (
    <div className="space-y-6 pt-3 pr-3">
      {/* Top 3D Box: Buyer Directory & Search */}
      <div className="bb-3d-stage">
        <div className="bb-card bb-3d-box" style={{ transform: "rotateX(0.6deg) rotateY(-0.9deg)" }}>
          <div className="bb-3d-box-sm__top" aria-hidden="true">
            <div className="mx-auto h-full w-16 border-x border-[#F2E3E0]/30 bg-[#F2E3E0]/10" />
          </div>
          <div className="bb-3d-box-sm__side" aria-hidden="true" />

          <div className="relative bg-[#1a0805]/92 backdrop-blur-sm">
            <div
              className="pointer-events-none absolute top-0 left-1/2 h-3 w-16 -translate-x-1/2 border-x border-b border-[#F2E3E0]/35 bg-[#F2E3E0]/10"
              aria-hidden="true"
            />

            <div className="bb-dots flex flex-col gap-3 border-b border-[var(--hair)] px-6 py-4 lg:flex-row lg:items-center lg:justify-between">
              <div>
                <div className="flex items-center gap-2 text-[11px] uppercase tracking-[0.14em] text-[#F2E3E0]/75">
                  <span className="h-1.5 w-1.5 bg-[#F2E3E0]" />
                  <span>Buyer Accounts &amp; Payment History</span>
                </div>
                <p className="mt-1 text-xs text-[#F2E3E0]/60">
                  Track every buyer&apos;s order history, payment auth, device telemetry, and 3D behavioral risk profile.
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <div className="relative">
                  <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#F2E3E0]/45" />
                  <input
                    type="text"
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    placeholder="Search buyer, email, order ID..."
                    className="bb-3d-input rounded-lg border border-[var(--hair)] bg-[#0c0302] py-2 pl-9 pr-3 text-xs text-[#F2E3E0] placeholder:text-[#F2E3E0]/40 focus:border-[#F2E3E0]/60 focus:outline-none"
                  />
                </div>
                <select
                  value={filterMode}
                  onChange={(e) => setFilterMode(e.target.value as typeof filterMode)}
                  className="rounded-lg border border-[var(--hair)] bg-[#0c0302] px-3 py-2 text-[11px] uppercase tracking-wider text-[#F2E3E0]/85 focus:border-[#F2E3E0]/60 focus:outline-none"
                >
                  <option value="all">Accounts: All ({buyers.length})</option>
                  <option value="disputed">With Disputes</option>
                  <option value="clean">Clean History</option>
                </select>
              </div>
            </div>

            {/* Buyer Selector Pills / Cards */}
            <div className="grid grid-cols-1 gap-3 p-4 md:grid-cols-2 lg:grid-cols-3">
              {filteredBuyers.length === 0 ? (
                <div className="col-span-full rounded-xl border border-[var(--hair)] bg-[#0c0302]/70 py-10 text-center text-xs uppercase tracking-widest text-[#F2E3E0]/50">
                  No buyer accounts match your filter.
                </div>
              ) : (
                filteredBuyers.map((b, idx) => {
                  const isSelected = activeBuyer?.key === b.key;
                  return (
                    <button
                      key={b.key}
                      type="button"
                      onClick={() => {
                        setSelectedKey(b.key);
                        setExpandedOrderId(null);
                      }}
                      style={{ animationDelay: `${Math.min(idx * 50, 300)}ms` }}
                      className={`bb-animate-fade-up bb-spotlight rounded-xl border p-4 text-left transition-all duration-200 hover:-translate-y-0.5 ${
                        isSelected
                          ? "border-[#F2E3E0]/75 bg-[#F2E3E0]/[0.09] shadow-[0_10px_28px_rgba(0,0,0,0.55)]"
                          : "border-[var(--hair)] bg-[#0c0302]/85 hover:border-[#F2E3E0]/40 hover:bg-[#1a0805]"
                      }`}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <div className="flex items-center gap-2 text-sm font-medium text-[#F2E3E0]">
                            <UserCheck className="h-3.5 w-3.5 text-[#F2E3E0]/70" />
                            <span>{b.name}</span>
                          </div>
                          <div className="mt-0.5 font-mono text-[11px] text-[#F2E3E0]/55">{b.email}</div>
                        </div>
                        <span
                          className={`rounded-md border px-2 py-0.5 font-mono text-[10px] uppercase ${
                            b.disputes.length > 0
                              ? "border-[#ff4d3d]/60 bg-[#ff4d3d]/15 text-[#ff4d3d]"
                              : "border-[#F2E3E0]/35 bg-[#F2E3E0]/10 text-[#F2E3E0]"
                          }`}
                        >
                          {b.disputes.length > 0 ? `${b.disputes.length} Dispute` : "Clean"}
                        </span>
                      </div>

                      <div className="mt-3 grid grid-cols-3 gap-2 border-t border-[var(--hair)] pt-2.5 font-mono text-[11px]">
                        <div>
                          <div className="text-[9px] uppercase text-[#F2E3E0]/45">Orders</div>
                          <div className="text-[#F2E3E0]">{b.orders.length}</div>
                        </div>
                        <div>
                          <div className="text-[9px] uppercase text-[#F2E3E0]/45">Total Paid</div>
                          <div className="text-[#F2E3E0]">
                            ₹{b.totalSpent.toLocaleString("en-IN", { maximumFractionDigits: 0 })}
                          </div>
                        </div>
                        <div className="text-right">
                          <div className="text-[9px] uppercase text-[#F2E3E0]/45">OTP Pass</div>
                          <div className="text-[#F2E3E0]">{Math.round(b.otpPassRate)}%</div>
                        </div>
                      </div>
                    </button>
                  );
                })
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Selected Buyer Complete Account Dossier + 3D Graph */}
      {activeBuyer && (
        <div className="space-y-6">
          {/* Buyer Summary Strip + 3D Graph */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            {/* Left 5 cols: Complete Account Telemetry */}
            <div className="bb-card space-y-4 bg-[#120403]/90 p-5 lg:col-span-5">
              <i className="bb-corner bb-corner--tl" aria-hidden="true" />
              <i className="bb-corner bb-corner--tr" aria-hidden="true" />
              <i className="bb-corner bb-corner--bl" aria-hidden="true" />
              <i className="bb-corner bb-corner--br" aria-hidden="true" />

              <div className="flex items-start justify-between gap-3 border-b border-[var(--hair)] pb-3">
                <div>
                  <div className="text-[11px] uppercase tracking-[0.14em] text-[#F2E3E0]/55">
                    Account Dossier
                  </div>
                  <h2 className="mt-1 text-xl font-light text-[#F2E3E0]">{activeBuyer.name}</h2>
                  <div className="font-mono text-xs text-[#F2E3E0]/60">
                    {activeBuyer.customerId} · {activeBuyer.email}
                  </div>
                </div>
                {activeBuyer.disputes.length > 0 ? (
                  <ShieldAlert className="h-5 w-5 text-[#ff4d3d]" />
                ) : (
                  <ShieldCheck className="h-5 w-5 text-[#F2E3E0]" />
                )}
              </div>

              <div className="grid grid-cols-2 gap-3 font-mono text-xs">
                <div className="border border-[var(--hair)] bg-[#0c0302]/80 p-3">
                  <div className="text-[10px] uppercase text-[#F2E3E0]/50">Total Paid</div>
                  <div className="mt-1 text-base text-[#F2E3E0]">
                    ₹{activeBuyer.totalSpent.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                  </div>
                </div>
                <div className="border border-[var(--hair)] bg-[#0c0302]/80 p-3">
                  <div className="text-[10px] uppercase text-[#F2E3E0]/50">Disputed Volume</div>
                  <div
                    className={`mt-1 text-base ${
                      activeBuyer.totalDisputed > 0 ? "text-[#ff4d3d]" : "text-[#F2E3E0]"
                    }`}
                  >
                    ₹{activeBuyer.totalDisputed.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                  </div>
                </div>
              </div>

              <div className="space-y-2.5 text-xs">
                <div>
                  <div className="mb-1 flex items-center gap-1.5 text-[10px] uppercase tracking-wider text-[#F2E3E0]/55">
                    <Globe className="h-3 w-3" />
                    <span>Known Checkout IPs ({activeBuyer.knownIps.length})</span>
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {activeBuyer.knownIps.length === 0 ? (
                      <span className="font-mono text-[11px] text-[#F2E3E0]/40">None recorded</span>
                    ) : (
                      activeBuyer.knownIps.map((ip) => (
                        <span
                          key={ip}
                          className="border border-[var(--hair)] bg-[#0c0302] px-2 py-0.5 font-mono text-[11px] text-[#F2E3E0]/85"
                        >
                          {ip}
                        </span>
                      ))
                    )}
                  </div>
                </div>

                <div>
                  <div className="mb-1 flex items-center gap-1.5 text-[10px] uppercase tracking-wider text-[#F2E3E0]/55">
                    <CreditCard className="h-3 w-3" />
                    <span>Known Device Fingerprints ({activeBuyer.knownDevices.length})</span>
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {activeBuyer.knownDevices.length === 0 ? (
                      <span className="font-mono text-[11px] text-[#F2E3E0]/40">None recorded</span>
                    ) : (
                      activeBuyer.knownDevices.map((dev) => (
                        <span
                          key={dev}
                          className="border border-[var(--hair)] bg-[#0c0302] px-2 py-0.5 font-mono text-[11px] text-[#F2E3E0]/85"
                        >
                          {dev}
                        </span>
                      ))
                    )}
                  </div>
                </div>
              </div>
            </div>

            {/* Right 7 cols: Interactive 3D Buyer Analysis Graph */}
            <div className="lg:col-span-7">
              <Buyer3DGraph buyerName={activeBuyer.name} aspects={graphAspects} />
            </div>
          </div>

          {/* Complete Order & Payment History */}
          <div className="bb-card bg-[#120403]/90 p-5">
            <i className="bb-corner bb-corner--tl" aria-hidden="true" />
            <i className="bb-corner bb-corner--tr" aria-hidden="true" />
            <i className="bb-corner bb-corner--bl" aria-hidden="true" />
            <i className="bb-corner bb-corner--br" aria-hidden="true" />

            <div className="mb-4 flex items-center justify-between border-b border-[var(--hair)] pb-3">
              <div className="flex items-center gap-2 text-[11px] uppercase tracking-[0.14em] text-[#F2E3E0]/75">
                <Package className="h-3.5 w-3.5" />
                <span>Complete Order &amp; Payment History ({activeBuyer.orders.length})</span>
              </div>
              <span className="font-mono text-[11px] text-[#F2E3E0]/50">
                Click any order to expand telemetry &amp; post-purchase logs
              </span>
            </div>

            <div className="space-y-3">
              {activeBuyer.orders.map((o) => {
                const isExpanded = expandedOrderId === o.order_id;
                const linkedDispute = activeBuyer.disputes.find((d) => d.order_id === o.order_id);
                return (
                  <div
                    key={o.order_id}
                    className="rounded-xl border border-[var(--hair)] bg-[#0c0302]/85 transition-colors hover:border-[#F2E3E0]/40"
                  >
                    <button
                      type="button"
                      onClick={() => setExpandedOrderId(isExpanded ? null : o.order_id)}
                      className="flex w-full flex-wrap items-center justify-between gap-4 px-4 py-3.5 text-left text-xs"
                    >
                      <div className="min-w-[160px]">
                        <div className="flex items-center gap-2">
                          <span className="font-mono font-medium text-[#F2E3E0]">{o.order_id}</span>
                          {linkedDispute && (
                            <span className="rounded border border-[#ff4d3d]/60 bg-[#ff4d3d]/15 px-1.5 py-0.5 font-mono text-[10px] text-[#ff4d3d]">
                              DISPUTED
                            </span>
                          )}
                        </div>
                        <div className="mt-0.5 text-[11px] text-[#F2E3E0]/55">{o.product_name}</div>
                      </div>

                      <div className="font-mono text-[11px] text-[#F2E3E0]/70">
                        <div>{new Date(o.purchased_at).toLocaleString()}</div>
                        <div className="text-[#F2E3E0]/45">{o.checkout_location}</div>
                      </div>

                      <div className="flex flex-wrap items-center gap-1.5 font-mono text-[10px]">
                        <span
                          className={`rounded border px-2 py-0.5 ${
                            o.otp_verified
                              ? "border-[#F2E3E0]/40 bg-[#F2E3E0]/10 text-[#F2E3E0]"
                              : "border-[#ff4d3d]/60 bg-[#ff4d3d]/15 text-[#ff4d3d]"
                          }`}
                        >
                          OTP: {o.otp_verified ? "PASS" : "NONE"}
                        </span>
                        <span className="rounded border border-[var(--hair)] px-2 py-0.5 text-[#F2E3E0]/80">
                          {o.three_ds_status}
                        </span>
                        <span className="rounded border border-[var(--hair)] px-2 py-0.5 text-[#F2E3E0]/80">
                          {o.courier_name} / {o.delivery_status}
                        </span>
                      </div>

                      <div className="flex items-center gap-3 font-mono">
                        <span className="text-sm font-medium tabular-nums text-[#F2E3E0]">
                          ₹{o.amount.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                        </span>
                        {isExpanded ? (
                          <ChevronUp className="h-4 w-4 text-[#F2E3E0]/60" />
                        ) : (
                          <ChevronDown className="h-4 w-4 text-[#F2E3E0]/60" />
                        )}
                      </div>
                    </button>

                    {isExpanded && (
                      <div className="space-y-3 border-t border-[var(--hair)] bg-[#140503]/90 px-4 py-4 text-xs">
                        <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
                          <div className="border border-[var(--hair)] bg-[#0c0302]/70 p-3">
                            <div className="text-[10px] uppercase text-[#F2E3E0]/50">Network &amp; Device</div>
                            <div className="mt-1 font-mono text-[11px] text-[#F2E3E0]">IP: {o.checkout_ip}</div>
                            <div className="font-mono text-[11px] text-[#F2E3E0]/65">
                              Device: {o.device_fingerprint}
                            </div>
                          </div>
                          <div className="border border-[var(--hair)] bg-[#0c0302]/70 p-3">
                            <div className="text-[10px] uppercase text-[#F2E3E0]/50">Payment Verification</div>
                            <div className="mt-1 font-mono text-[11px] text-[#F2E3E0]">
                              AVS: {o.avs_result} · CVV: {o.cvv_match ? "Match" : "No Match"}
                            </div>
                            <div className="font-mono text-[11px] text-[#F2E3E0]/65">Gateway: {o.gateway_id}</div>
                          </div>
                          <div className="border border-[var(--hair)] bg-[#0c0302]/70 p-3">
                            <div className="text-[10px] uppercase text-[#F2E3E0]/50">Fulfillment &amp; POD</div>
                            <div className="mt-1 font-mono text-[11px] text-[#F2E3E0]">
                              Tracking: {o.tracking_number}
                            </div>
                            <div className="font-mono text-[11px] text-[#F2E3E0]/65">
                              {o.delivered_at ? `Delivered ${new Date(o.delivered_at).toLocaleString()}` : o.shipping_address}
                            </div>
                          </div>
                        </div>

                        {o.post_purchase_logs.length > 0 && (
                          <div className="border border-[var(--hair)] bg-[#0c0302]/70 p-3">
                            <div className="mb-2 flex items-center gap-1.5 text-[10px] uppercase tracking-wider text-[#F2E3E0]/55">
                              <Activity className="h-3 w-3" />
                              <span>Post-Purchase Activity Logs ({o.post_purchase_logs.length})</span>
                            </div>
                            <div className="space-y-1.5 font-mono text-[11px]">
                              {o.post_purchase_logs.map((log, i) => (
                                <div key={i} className="flex flex-wrap items-center justify-between gap-2 text-[#F2E3E0]/80">
                                  <span>
                                    <CheckCircle2 className="mr-1.5 inline h-3 w-3 text-[#F2E3E0]/65" />
                                    {log.event_type}: {log.detail}
                                  </span>
                                  <span className="text-[#F2E3E0]/45">
                                    {new Date(log.timestamp).toLocaleString()}
                                  </span>
                                </div>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>

          {/* Linked Disputes for This Buyer */}
          {activeBuyer.disputes.length > 0 && (
            <div className="bb-card bg-[#120403]/90 p-5">
              <i className="bb-corner bb-corner--tl" aria-hidden="true" />
              <i className="bb-corner bb-corner--tr" aria-hidden="true" />
              <i className="bb-corner bb-corner--bl" aria-hidden="true" />
              <i className="bb-corner bb-corner--br" aria-hidden="true" />

              <div className="mb-3 flex items-center gap-2 text-[11px] uppercase tracking-[0.14em] text-[#ff4d3d]">
                <ShieldAlert className="h-3.5 w-3.5" />
                <span>Chargebacks &amp; Disputes Filed by {activeBuyer.name} ({activeBuyer.disputes.length})</span>
              </div>

              <div className="space-y-2.5">
                {activeBuyer.disputes.map((d) => (
                  <div
                    key={d.dispute_id}
                    className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-[var(--hair)] bg-[#0c0302]/85 px-4 py-3 text-xs"
                  >
                    <div>
                      <div className="font-mono font-medium text-[#F2E3E0]">
                        {d.dispute_id} · <span className="text-[#F2E3E0]/65">{d.reason_code}</span>
                      </div>
                      <div className="mt-0.5 text-[11px] text-[#F2E3E0]/55">{d.buyer_claim}</div>
                    </div>
                    <div className="flex items-center gap-4">
                      <div className="text-right font-mono">
                        <div className="text-[#F2E3E0]">Score: {d.contradiction_score}/100</div>
                        <div className="text-[10px] text-[#F2E3E0]/50">{d.recommended_action}</div>
                      </div>
                      <button
                        type="button"
                        onClick={() => onInspectDispute(d)}
                        className="bb-btn"
                      >
                        <span>Inspect</span>
                        <ArrowUpRight className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
