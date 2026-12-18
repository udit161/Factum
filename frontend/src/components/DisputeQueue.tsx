import { useMemo, useState } from "react";
import { ArrowUpRight, Search } from "lucide-react";
import type { DisputeCase } from "../types";

interface DisputeQueueProps {
  disputes: DisputeCase[];
  selectedId: string | null;
  onSelect: (dispute: DisputeCase) => void;
}

function riskBadge(risk: string) {
  switch (risk) {
    case "HIGH_CONTRADICTION":
      return "border-[#F2E3E0]/45 bg-[#F2E3E0]/12 text-[#F2E3E0]";
    case "MODERATE_CONTRADICTION":
      return "border-[#F2E3E0]/25 bg-[#1a0805] text-[#F2E3E0]/80";
    default:
      return "border-[#ff4d3d]/60 bg-[#ff4d3d]/15 text-[#ff4d3d]";
  }
}

function scoreBarColor(score: number) {
  if (score >= 70) return "bg-[#F2E3E0]";
  if (score >= 40) return "bg-[#F2E3E0]/60";
  return "bg-[#ff4d3d]";
}

export function DisputeQueue({ disputes, selectedId, onSelect }: DisputeQueueProps) {
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [reasonFilter, setReasonFilter] = useState("all");
  const [riskFilter, setRiskFilter] = useState("all");

  const filtered = useMemo(() => {
    return disputes.filter((d) => {
      if (statusFilter !== "all" && d.status !== statusFilter) return false;
      if (reasonFilter !== "all" && d.reason_category !== reasonFilter) return false;
      if (riskFilter !== "all" && d.risk_level !== riskFilter) return false;
      if (search.trim()) {
        const q = search.toLowerCase();
        const hay = `${d.dispute_id} ${d.order_id} ${d.customer_name || ""} ${d.reason_code}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [disputes, search, statusFilter, reasonFilter, riskFilter]);

  return (
    <div className="bb-3d-stage pt-3 pr-3">
      <div
        className="bb-card bb-3d-box"
        style={{ transform: "rotateX(0.8deg) rotateY(-1.2deg)" }}
      >
        {/* 3D Extruded Top Lid & Right Wall */}
        <div className="bb-3d-box-sm__top" aria-hidden="true">
          <div className="mx-auto h-full w-16 border-x border-[#F2E3E0]/30 bg-[#F2E3E0]/10" />
        </div>
        <div className="bb-3d-box-sm__side" aria-hidden="true" />

        <div className="relative bg-[#1a0805]/92 backdrop-blur-sm">
          {/* Top Packing Tape Flap */}
          <div
            className="pointer-events-none absolute top-0 left-1/2 h-3 w-16 -translate-x-1/2 border-x border-b border-[#F2E3E0]/35 bg-[#F2E3E0]/10"
            aria-hidden="true"
          />

          {/* Filter Bar */}
          <div className="bb-dots flex flex-col gap-3 border-b border-[var(--hair)] p-4 lg:flex-row lg:items-center lg:justify-between">
            <div className="relative max-w-md flex-1">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#F2E3E0]/45" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Filter dispute ID, order ID, customer, reason..."
                className="bb-3d-input w-full rounded-lg border border-[var(--hair)] bg-[#0c0302] py-2 pl-9 pr-3 text-xs text-[#F2E3E0] placeholder:text-[#F2E3E0]/40 focus:border-[#F2E3E0]/60 focus:outline-none"
              />
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="rounded-lg border border-[var(--hair)] bg-[#0c0302] px-3 py-2 text-[11px] uppercase tracking-wider text-[#F2E3E0]/85 focus:border-[#F2E3E0]/60 focus:outline-none"
              >
                <option value="all">Status: All</option>
                <option value="packet_ready">Packet Ready</option>
                <option value="analyzing">Analyzing</option>
                <option value="ingested">Ingested</option>
              </select>

              <select
                value={reasonFilter}
                onChange={(e) => setReasonFilter(e.target.value)}
                className="rounded-lg border border-[var(--hair)] bg-[#0c0302] px-3 py-2 text-[11px] uppercase tracking-wider text-[#F2E3E0]/85 focus:border-[#F2E3E0]/60 focus:outline-none"
              >
                <option value="all">Reason: All</option>
                <option value="unauthorized">10.4 Unauthorized</option>
                <option value="item_not_received">13.1 Item Not Received</option>
                <option value="not_as_described">13.3 Not As Described</option>
              </select>

              <select
                value={riskFilter}
                onChange={(e) => setRiskFilter(e.target.value)}
                className="rounded-lg border border-[var(--hair)] bg-[#0c0302] px-3 py-2 text-[11px] uppercase tracking-wider text-[#F2E3E0]/85 focus:border-[#F2E3E0]/60 focus:outline-none"
              >
                <option value="all">Tier: All</option>
                <option value="HIGH_CONTRADICTION">High Contradiction (70+)</option>
                <option value="MODERATE_CONTRADICTION">Moderate (40-69)</option>
                <option value="LOW_CONTRADICTION">Low (&lt;40)</option>
              </select>
            </div>
          </div>

          {/* Column Headers (Desktop) */}
          <div className="hidden border-b border-[var(--hair)] bg-[#0c0302]/75 px-8 py-3 text-[11px] font-medium uppercase tracking-[0.14em] text-[#F2E3E0]/55 lg:grid lg:grid-cols-[1.15fr_1.25fr_1.1fr_0.85fr_1.1fr_1.15fr_0.7fr] lg:gap-4">
            <div>Dispute / Order</div>
            <div>Cardholder</div>
            <div>Reason Code</div>
            <div className="text-right">Amount</div>
            <div>Contradiction</div>
            <div>Recommendation</div>
            <div className="text-right">Packet</div>
          </div>

          {/* Separate Rounded Order Detail Cards */}
          <div className="space-y-3 p-4">
            {filtered.length === 0 ? (
              <div className="rounded-xl border border-[var(--hair)] bg-[#0c0302]/70 px-4 py-12 text-center text-xs uppercase tracking-widest text-[#F2E3E0]/50">
                No disputes match the selected filters.
              </div>
            ) : (
              filtered.map((d, idx) => {
                const isSelected = selectedId === d.dispute_id;
                const triggeredCount = d.proof_flags.filter((f) => f.contradicts_claim).length;
                return (
                  <div
                    key={d.dispute_id}
                    role="button"
                    tabIndex={0}
                    onClick={() => onSelect(d)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" || e.key === " ") {
                        e.preventDefault();
                        onSelect(d);
                      }
                    }}
                    style={{ animationDelay: `${Math.min(idx * 55, 360)}ms` }}
                    className={`bb-animate-fade-up bb-spotlight grid cursor-pointer grid-cols-1 items-center gap-4 rounded-xl border px-4 py-4 shadow-[0_8px_22px_rgba(0,0,0,0.45)] transition-all duration-200 hover:-translate-y-0.5 hover:border-[#F2E3E0]/45 hover:bg-[#1a0805] lg:grid-cols-[1.15fr_1.25fr_1.1fr_0.85fr_1.1fr_1.15fr_0.7fr] ${
                      isSelected
                        ? "border-[#F2E3E0]/65 bg-[#F2E3E0]/[0.08]"
                        : "border-[var(--hair)] bg-[#0c0302]/85"
                    }`}
                  >
                    {/* Dispute / Order */}
                    <div>
                      <div className="font-mono text-xs font-medium text-[#F2E3E0]">{d.dispute_id}</div>
                      <div className="mt-1 flex items-center gap-1.5 font-mono text-[11px] text-[#F2E3E0]/55">
                        <span>{d.order_id}</span>
                        <span>/</span>
                        <span className="uppercase">{d.gateway_provider}</span>
                      </div>
                    </div>

                    {/* Cardholder */}
                    <div>
                      <div className="text-sm font-normal text-[#F2E3E0]">{d.customer_name || "Unknown"}</div>
                      <div className="max-w-[220px] truncate text-xs text-[#F2E3E0]/55">
                        {d.product_name || "Order item"}
                      </div>
                    </div>

                    {/* Reason Code */}
                    <div>
                      <span className="inline-block rounded-md border border-[var(--hair)] bg-[#1a0805] px-2 py-0.5 font-mono text-[11px] text-[#F2E3E0]/90">
                        {d.reason_code}
                      </span>
                      <div className="mt-1 text-[11px] text-[#F2E3E0]/50">{triggeredCount} verified flag(s)</div>
                    </div>

                    {/* Amount */}
                    <div className="font-mono text-xs font-medium tabular-nums text-[#F2E3E0] lg:text-right">
                      ₹{d.claimed_amount.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                    </div>

                    {/* Contradiction */}
                    <div>
                      <div className="flex items-center gap-2.5">
                        <div className="h-[2px] w-24 overflow-hidden rounded-full bg-[#F2E3E0]/15">
                          <div
                            className={`bb-bar-animate h-full rounded-full transition-all ${scoreBarColor(d.contradiction_score)}`}
                            style={{ width: `${d.contradiction_score}%` }}
                          />
                        </div>
                        <span className="font-mono text-xs font-medium tabular-nums text-[#F2E3E0]">
                          {d.contradiction_score}
                        </span>
                      </div>
                      <span
                        className={`mt-2 inline-block rounded-md border px-1.5 py-0.5 text-[10px] font-medium uppercase tracking-wider ${riskBadge(
                          d.risk_level
                        )}`}
                      >
                        {d.risk_level.replace(/_/g, " ")}
                      </span>
                    </div>

                    {/* Recommendation */}
                    <div>
                      <div className="text-xs font-medium text-[#F2E3E0]">
                        {d.recommended_action.replace(/_/g, " ")}
                      </div>
                      <div className="mt-0.5 font-mono text-[10px] text-[#F2E3E0]/50">
                        {d.rebuttal_source}
                      </div>
                    </div>

                    {/* Packet */}
                    <div className="lg:text-right">
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          onSelect(d);
                        }}
                        className="inline-flex items-center gap-1 rounded-md border border-[#F2E3E0]/35 px-2.5 py-1 text-[11px] font-medium text-[#F2E3E0] transition-colors hover:bg-[#F2E3E0] hover:text-[#0c0302]"
                      >
                        <span>Inspect</span>
                        <ArrowUpRight className="h-3 w-3" />
                      </button>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
