import { useEffect, useState } from "react";
import { BarChart3, Clock, DollarSign, ShieldCheck, TrendingUp } from "lucide-react";
import { api } from "../services/api";
import type { AnalyticsSummary } from "../types";

export function AnalyticsDashboard() {
  const [summary, setSummary] = useState<AnalyticsSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    setLoading(true);
    api
      .getAnalyticsSummary()
      .then((data) => {
        if (active) setSummary(data);
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load analytics");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  if (loading) {
    return (
      <div className="bb-card p-8 text-center font-mono text-xs text-[#F2E3E0]/60">
        Loading chargeback ROI analytics...
      </div>
    );
  }

  if (error || !summary) {
    return (
      <div className="border border-[#ff4d3d]/50 bg-[#ff4d3d]/10 p-5 text-xs text-[#ff4d3d]">
        {error || "Analytics unavailable"}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="bb-card p-5">
          <div className="flex items-center justify-between text-[11px] uppercase tracking-[0.14em] text-[#F2E3E0]/60">
            <span>Recovered Revenue</span>
            <DollarSign className="h-4 w-4 text-emerald-400" />
          </div>
          <div className="mt-2 font-mono text-2xl font-light text-emerald-300">
            ₹{summary.total_recovered_revenue.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
          </div>
          <div className="mt-1 text-[11px] text-[#F2E3E0]/50">
            Out of ₹{summary.total_claimed_amount.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} claimed
          </div>
        </div>

        <div className="bb-card p-5">
          <div className="flex items-center justify-between text-[11px] uppercase tracking-[0.14em] text-[#F2E3E0]/60">
            <span>Overall Win Rate</span>
            <TrendingUp className="h-4 w-4 text-[#F2E3E0]/80" />
          </div>
          <div className="mt-2 font-mono text-2xl font-light text-[#F2E3E0]">
            {summary.overall_win_rate.toFixed(1)}%
          </div>
          <div className="mt-1 text-[11px] text-[#F2E3E0]/50">
            {summary.outcomes.won} WON · {summary.outcomes.lost} LOST · {summary.outcomes.expired} EXPIRED
          </div>
        </div>

        <div className="bb-card p-5">
          <div className="flex items-center justify-between text-[11px] uppercase tracking-[0.14em] text-[#F2E3E0]/60">
            <span>Avg Turnaround</span>
            <Clock className="h-4 w-4 text-[#F2E3E0]/80" />
          </div>
          <div className="mt-2 font-mono text-2xl font-light text-[#F2E3E0]">
            {summary.avg_arbitration_turnaround_seconds.toFixed(2)}s
          </div>
          <div className="mt-1 text-[11px] text-[#F2E3E0]/50">
            Ingestion to representment packet
          </div>
        </div>

        <div className="bb-card p-5">
          <div className="flex items-center justify-between text-[11px] uppercase tracking-[0.14em] text-[#F2E3E0]/60">
            <span>Pipeline Status</span>
            <ShieldCheck className="h-4 w-4 text-[#F2E3E0]/80" />
          </div>
          <div className="mt-2 font-mono text-2xl font-light text-[#F2E3E0]">
            {summary.outcomes.submitted} Submitted
          </div>
          <div className="mt-1 text-[11px] text-[#F2E3E0]/50">
            {summary.outcomes.open} open / awaiting action
          </div>
        </div>
      </div>

      {/* Win Rate by Reason Code */}
      <div className="bb-card overflow-hidden">
        <div className="bb-dots flex items-center justify-between border-b border-[var(--hair)] px-5 py-3.5">
          <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-[0.14em] text-[#F2E3E0]">
            <BarChart3 className="h-4 w-4 text-[#F2E3E0]/75" />
            <span>Win Rate by Reason Code</span>
          </div>
          <span className="font-mono text-[11px] text-[#F2E3E0]/50">
            {summary.win_rate_by_reason_code.length} reason codes
          </span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[var(--hair)] bg-[#1a0805] font-mono text-[10px] uppercase tracking-[0.12em] text-[#F2E3E0]/60">
              <tr>
                <th className="px-5 py-3">Reason Code</th>
                <th className="px-5 py-3">Cases</th>
                <th className="px-5 py-3">Won</th>
                <th className="px-5 py-3">Lost</th>
                <th className="px-5 py-3">Win Rate</th>
                <th className="px-5 py-3 text-right">Recovered</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--hair)]">
              {summary.win_rate_by_reason_code.map((row) => (
                <tr key={row.reason_code} className="hover:bg-[#1a0805]/60">
                  <td className="px-5 py-3 font-mono text-[#F2E3E0]">{row.reason_code}</td>
                  <td className="px-5 py-3 font-mono text-[#F2E3E0]/80">{row.total}</td>
                  <td className="px-5 py-3 font-mono text-emerald-300">{row.won}</td>
                  <td className="px-5 py-3 font-mono text-[#ff4d3d]">{row.lost}</td>
                  <td className="px-5 py-3 font-mono text-[#F2E3E0]">{row.win_rate.toFixed(1)}%</td>
                  <td className="px-5 py-3 text-right font-mono text-emerald-300">
                    ₹{row.recovered_amount.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                  </td>
                </tr>
              ))}
              {summary.win_rate_by_reason_code.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-5 py-6 text-center text-[#F2E3E0]/50">
                    No disputes recorded yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Rule Calibration */}
      <div className="bb-card overflow-hidden">
        <div className="bb-dots flex items-center justify-between border-b border-[var(--hair)] px-5 py-3.5">
          <span className="text-xs font-medium uppercase tracking-[0.14em] text-[#F2E3E0]">
            Contradiction Rule Weight Calibration
          </span>
          <span className="font-mono text-[11px] text-[#F2E3E0]/50">
            Closed-loop WON vs LOST telemetry
          </span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[var(--hair)] bg-[#1a0805] font-mono text-[10px] uppercase tracking-[0.12em] text-[#F2E3E0]/60">
              <tr>
                <th className="px-5 py-3">Rule ID</th>
                <th className="px-5 py-3">Fired</th>
                <th className="px-5 py-3">Won</th>
                <th className="px-5 py-3">Lost</th>
                <th className="px-5 py-3">Rule Win Rate</th>
                <th className="px-5 py-3 text-right">Suggested Delta</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--hair)]">
              {summary.rule_calibration.map((rule) => (
                <tr key={rule.rule_id} className="hover:bg-[#1a0805]/60">
                  <td className="px-5 py-3 font-mono text-[#F2E3E0]">{rule.rule_id}</td>
                  <td className="px-5 py-3 font-mono text-[#F2E3E0]/80">{rule.total_fired}</td>
                  <td className="px-5 py-3 font-mono text-emerald-300">{rule.won_count}</td>
                  <td className="px-5 py-3 font-mono text-[#ff4d3d]">{rule.lost_count}</td>
                  <td className="px-5 py-3 font-mono text-[#F2E3E0]">{rule.win_rate.toFixed(1)}%</td>
                  <td className="px-5 py-3 text-right font-mono">
                    {rule.suggested_weight_delta > 0
                      ? `+${rule.suggested_weight_delta}`
                      : rule.suggested_weight_delta}
                  </td>
                </tr>
              ))}
              {summary.rule_calibration.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-5 py-6 text-center text-[#F2E3E0]/50">
                    Mark disputes as WON or LOST in the Dispute Detail Drawer to calibrate rule weights.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
