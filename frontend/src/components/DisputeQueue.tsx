import { useMemo, useState } from "react";
import { AlertTriangle, CheckCircle2, FileText, Search, ShieldAlert, Sparkles } from "lucide-react";
import type { DisputeCase } from "../types";

interface DisputeQueueProps {
  disputes: DisputeCase[];
  selectedId: string | null;
  onSelect: (dispute: DisputeCase) => void;
}

function riskBadge(risk: string) {
  switch (risk) {
    case "HIGH_CONTRADICTION":
      return "bg-emerald-500/15 text-emerald-400 border-emerald-500/30";
    case "MODERATE_CONTRADICTION":
      return "bg-amber-500/15 text-amber-400 border-amber-500/30";
    default:
      return "bg-rose-500/15 text-rose-400 border-rose-500/30";
  }
}

function scoreColor(score: number) {
  if (score >= 70) return "bg-emerald-500";
  if (score >= 40) return "bg-amber-500";
  return "bg-rose-500";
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
    <div className="rounded-xl border border-slate-800/90 bg-[#11141B] shadow-xl">
      {/* Filter Bar */}
      <div className="flex flex-col gap-3 border-b border-slate-800/80 p-4 lg:flex-row lg:items-center lg:justify-between">
        <div className="relative flex-1 max-w-md">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search dispute ID, order ID, customer, reason..."
            className="w-full rounded-lg border border-slate-800 bg-[#0B0D12] py-2 pl-9 pr-3 text-sm text-slate-100 placeholder:text-slate-500 focus:border-emerald-500/60 focus:outline-none"
          />
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-lg border border-slate-800 bg-[#0B0D12] px-3 py-2 text-xs font-medium text-slate-200 focus:border-emerald-500/60 focus:outline-none"
          >
            <option value="all">All Statuses</option>
            <option value="packet_ready">Packet Ready</option>
            <option value="analyzing">Analyzing</option>
            <option value="ingested">Ingested</option>
          </select>

          <select
            value={reasonFilter}
            onChange={(e) => setReasonFilter(e.target.value)}
            className="rounded-lg border border-slate-800 bg-[#0B0D12] px-3 py-2 text-xs font-medium text-slate-200 focus:border-emerald-500/60 focus:outline-none"
          >
            <option value="all">All Reason Codes</option>
            <option value="unauthorized">10.4 Unauthorized</option>
            <option value="item_not_received">13.1 Item Not Received</option>
            <option value="not_as_described">13.3 Not As Described</option>
          </select>

          <select
            value={riskFilter}
            onChange={(e) => setRiskFilter(e.target.value)}
            className="rounded-lg border border-slate-800 bg-[#0B0D12] px-3 py-2 text-xs font-medium text-slate-200 focus:border-emerald-500/60 focus:outline-none"
          >
            <option value="all">All Risk Tiers</option>
            <option value="HIGH_CONTRADICTION">High Contradiction (70+)</option>
            <option value="MODERATE_CONTRADICTION">Moderate (40-69)</option>
            <option value="LOW_CONTRADICTION">Low (&lt;40)</option>
          </select>
        </div>
      </div>

      {/* Table */}
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-800/80 bg-[#0E1117] text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            <tr>
              <th className="px-4 py-3">Dispute / Order</th>
              <th className="px-4 py-3">Customer</th>
              <th className="px-4 py-3">Reason Code</th>
              <th className="px-4 py-3 text-right">Amount</th>
              <th className="px-4 py-3">Contradiction Score</th>
              <th className="px-4 py-3">Recommendation</th>
              <th className="px-4 py-3 text-right">Packet</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/60">
            {filtered.length === 0 ? (
              <tr>
                <td colSpan={7} className="px-4 py-12 text-center text-sm text-slate-500">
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
                    className={`cursor-pointer transition-colors hover:bg-slate-800/35 ${
                      isSelected ? "bg-emerald-500/10" : ""
                    }`}
                  >
                    <td className="px-4 py-3.5">
                      <div className="font-mono text-xs font-semibold text-slate-100">{d.dispute_id}</div>
                      <div className="mt-0.5 flex items-center gap-1.5 text-xs text-slate-400">
                        <span className="font-mono">{d.order_id}</span>
                        <span>•</span>
                        <span className="uppercase">{d.gateway_provider}</span>
                      </div>
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="font-medium text-slate-200">{d.customer_name || "Unknown"}</div>
                      <div className="max-w-[200px] truncate text-xs text-slate-500">
                        {d.product_name || "Order item"}
                      </div>
                    </td>
                    <td className="px-4 py-3.5">
                      <span className="inline-flex items-center gap-1.5 rounded-md border border-slate-700/80 bg-slate-800/60 px-2 py-0.5 font-mono text-xs text-slate-200">
                        {d.reason_code}
                      </span>
                      <div className="mt-1 text-[11px] text-slate-500">{triggeredCount} proof flag(s)</div>
                    </td>
                    <td className="px-4 py-3.5 text-right font-mono font-semibold tabular-nums text-slate-100">
                      {d.currency} {d.claimed_amount.toFixed(2)}
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="flex items-center gap-2.5">
                        <div className="h-2 w-24 overflow-hidden rounded-full bg-slate-800">
                          <div
                            className={`h-full rounded-full transition-all ${scoreColor(d.contradiction_score)}`}
                            style={{ width: `${d.contradiction_score}%` }}
                          />
                        </div>
                        <span className="font-mono text-xs font-bold tabular-nums text-slate-100">
                          {d.contradiction_score}
                        </span>
                      </div>
                      <span
                        className={`mt-1.5 inline-block rounded border px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${riskBadge(
                          d.risk_level
                        )}`}
                      >
                        {d.risk_level.replace(/_/g, " ")}
                      </span>
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-200">
                        {d.contradiction_score >= 70 ? (
                          <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
                        ) : d.contradiction_score >= 40 ? (
                          <AlertTriangle className="h-3.5 w-3.5 text-amber-400" />
                        ) : (
                          <ShieldAlert className="h-3.5 w-3.5 text-rose-400" />
                        )}
                        <span>{d.recommended_action.replace(/_/g, " ")}</span>
                      </div>
                      <div className="mt-0.5 flex items-center gap-1 text-[11px] text-slate-500">
                        <Sparkles className="h-3 w-3 text-sky-400" />
                        <span>{d.rebuttal_source}</span>
                      </div>
                    </td>
                    <td className="px-4 py-3.5 text-right">
                      <span className="inline-flex items-center gap-1 rounded-md border border-slate-700 bg-slate-800/80 px-2.5 py-1 text-xs font-medium text-slate-200 hover:border-emerald-500/50">
                        <FileText className="h-3.5 w-3.5 text-emerald-400" />
                        Inspect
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
