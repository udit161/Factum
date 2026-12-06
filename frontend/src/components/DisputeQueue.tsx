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
    <div className="bb-card">
      <i className="bb-corner bb-corner--tl" aria-hidden="true" />
      <i className="bb-corner bb-corner--tr" aria-hidden="true" />
      <i className="bb-corner bb-corner--bl" aria-hidden="true" />
      <i className="bb-corner bb-corner--br" aria-hidden="true" />

      {/* Filter Bar */}
      <div className="flex flex-col gap-3 border-b border-[var(--hair)] bg-[#1a0805]/60 p-4 lg:flex-row lg:items-center lg:justify-between">
        <div className="relative flex-1 max-w-md">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#F2E3E0]/45" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter dispute ID, order ID, customer, reason..."
            className="w-full border border-[var(--hair)] bg-[#0c0302] py-2 pl-9 pr-3 text-xs text-[#F2E3E0] placeholder:text-[#F2E3E0]/40 focus:border-[#F2E3E0]/60 focus:outline-none"
          />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="border border-[var(--hair)] bg-[#0c0302] px-3 py-2 text-[11px] uppercase tracking-wider text-[#F2E3E0]/85 focus:border-[#F2E3E0]/60 focus:outline-none"
          >
            <option value="all">Status: All</option>
            <option value="packet_ready">Packet Ready</option>
            <option value="analyzing">Analyzing</option>
            <option value="ingested">Ingested</option>
          </select>

          <select
            value={reasonFilter}
            onChange={(e) => setReasonFilter(e.target.value)}
            className="border border-[var(--hair)] bg-[#0c0302] px-3 py-2 text-[11px] uppercase tracking-wider text-[#F2E3E0]/85 focus:border-[#F2E3E0]/60 focus:outline-none"
          >
            <option value="all">Reason: All</option>
            <option value="unauthorized">10.4 Unauthorized</option>
            <option value="item_not_received">13.1 Item Not Received</option>
            <option value="not_as_described">13.3 Not As Described</option>
          </select>

          <select
            value={riskFilter}
            onChange={(e) => setRiskFilter(e.target.value)}
            className="border border-[var(--hair)] bg-[#0c0302] px-3 py-2 text-[11px] uppercase tracking-wider text-[#F2E3E0]/85 focus:border-[#F2E3E0]/60 focus:outline-none"
          >
            <option value="all">Tier: All</option>
            <option value="HIGH_CONTRADICTION">High Contradiction (70+)</option>
            <option value="MODERATE_CONTRADICTION">Moderate (40-69)</option>
            <option value="LOW_CONTRADICTION">Low (&lt;40)</option>
          </select>
        </div>
      </div>

      {/* Table */}
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-[var(--hair)] bg-[#0c0302] text-[11px] font-medium uppercase tracking-[0.14em] text-[#F2E3E0]/60">
            <tr>
              <th className="px-4 py-3.5">Dispute / Order</th>
              <th className="px-4 py-3.5">Cardholder</th>
              <th className="px-4 py-3.5">Reason Code</th>
              <th className="px-4 py-3.5 text-right">Amount</th>
              <th className="px-4 py-3.5">Contradiction</th>
              <th className="px-4 py-3.5">Recommendation</th>
              <th className="px-4 py-3.5 text-right">Packet</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--hair)]">
            {filtered.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-12 text-center text-xs uppercase tracking-widest text-[#F2E3E0]/50">
                  No disputes match the selected filters.
                </td>
              </tr>
            ) : (
              filtered.map((d) => {
                const isSelected = selectedId === d.dispute_id;
                const triggeredCount = d.proof_flags.filter((f) => f.contradicts_claim).length;
                return (
                  <tr
                    key={d.dispute_id}
                    onClick={() => onSelect(d)}
                    className={`cursor-pointer transition-colors hover:bg-[#F2E3E0]/[0.06] ${
                      isSelected ? "bg-[#F2E3E0]/[0.09]" : ""
                    }`}
                  >
                    <td className="px-4 py-4">
                      <div className="font-mono text-xs font-medium text-[#F2E3E0]">{d.dispute_id}</div>
                      <div className="mt-1 flex items-center gap-1.5 font-mono text-[11px] text-[#F2E3E0]/55">
                        <span>{d.order_id}</span>
                        <span>/</span>
                        <span className="uppercase">{d.gateway_provider}</span>
                      </div>
                    </td>
                    <td className="px-4 py-4">
                      <div className="text-sm font-normal text-[#F2E3E0]">{d.customer_name || "Unknown"}</div>
                      <div className="max-w-[200px] truncate text-xs text-[#F2E3E0]/55">
                        {d.product_name || "Order item"}
                      </div>
                    </td>
                    <td className="px-4 py-4">
                      <span className="inline-block border border-[var(--hair)] bg-[#1a0805] px-2 py-0.5 font-mono text-[11px] text-[#F2E3E0]/90">
                        {d.reason_code}
                      </span>
                      <div className="mt-1 text-[11px] text-[#F2E3E0]/50">{triggeredCount} verified flag(s)</div>
                    </td>
                    <td className="px-4 py-4 text-right font-mono text-xs font-medium tabular-nums text-[#F2E3E0]">
                      {d.currency} {d.claimed_amount.toFixed(2)}
                    </td>
                    <td className="px-4 py-4">
                      <div className="flex items-center gap-2.5">
                        <div className="h-[2px] w-24 bg-[#F2E3E0]/15">
                          <div
                            className={`h-full transition-all ${scoreBarColor(d.contradiction_score)}`}
                            style={{ width: `${d.contradiction_score}%` }}
                          />
                        </div>
                        <span className="font-mono text-xs font-medium tabular-nums text-[#F2E3E0]">
                          {d.contradiction_score}
                        </span>
                      </div>
                      <span
                        className={`mt-2 inline-block border px-1.5 py-0.5 text-[10px] font-medium uppercase tracking-wider ${riskBadge(
                          d.risk_level
                        )}`}
                      >
                        {d.risk_level.replace(/_/g, " ")}
                      </span>
                    </td>
                    <td className="px-4 py-4">
                      <div className="text-xs font-medium text-[#F2E3E0]">
                        {d.recommended_action.replace(/_/g, " ")}
                      </div>
                      <div className="mt-0.5 font-mono text-[10px] text-[#F2E3E0]/50">
                        {d.rebuttal_source}
                      </div>
                    </td>
                    <td className="px-4 py-4 text-right">
                      <span className="inline-flex items-center gap-1 border border-[#F2E3E0]/35 px-2.5 py-1 text-[11px] font-medium text-[#F2E3E0] hover:bg-[#F2E3E0] hover:text-[#0c0302]">
                        Inspect *
                        <ArrowUpRight className="h-3 w-3" />
                      </span>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
