import { useState } from "react";
import {
  CheckCircle2,
  Cpu,
  Download,
  FileJson,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Truck,
  Wifi,
  X,
  XCircle,
} from "lucide-react";
import { api } from "../services/api";
import type { DisputeCase } from "../types";

interface DisputeDetailDrawerProps {
  dispute: DisputeCase | null;
  onClose: () => void;
  onUpdated: (updated: DisputeCase) => void;
}

export function DisputeDetailDrawer({ dispute, onClose, onUpdated }: DisputeDetailDrawerProps) {
  const [rerunning, setRerunning] = useState(false);

  if (!dispute) return null;

  const telemetry = dispute.collected_evidence?.telemetry || {};
  const auth = dispute.collected_evidence?.authentication || {};
  const fulfillment = dispute.collected_evidence?.fulfillment || {};
  const postLogs = dispute.collected_evidence?.post_purchase_logs || [];

  const handleRerun = async () => {
    setRerunning(true);
    try {
      const updated = await api.rerunArbitration(dispute.dispute_id);
      onUpdated(updated);
    } finally {
      setRerunning(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/70 backdrop-blur-xs">
      <div className="flex h-full w-full max-w-4xl flex-col border-l border-slate-800 bg-[#0D1016] shadow-2xl">
        {/* Header */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 bg-[#11141B] px-6 py-4">
          <div>
            <div className="flex items-center gap-2.5">
              <span className="font-mono text-base font-bold text-slate-100">{dispute.dispute_id}</span>
              <span className="rounded border border-slate-700 bg-slate-800 px-2 py-0.5 font-mono text-xs text-slate-300">
                {dispute.reason_code}
              </span>
              <span
                className={`rounded border px-2 py-0.5 text-xs font-semibold ${
                  dispute.contradiction_score >= 70
                    ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-400"
                    : dispute.contradiction_score >= 40
                    ? "border-amber-500/40 bg-amber-500/15 text-amber-400"
                    : "border-rose-500/40 bg-rose-500/15 text-rose-400"
                }`}
              >
                Score: {dispute.contradiction_score}/100
              </span>
            </div>
            <p className="mt-1 text-xs text-slate-400">
              Order <span className="font-mono text-slate-200">{dispute.order_id}</span> •{" "}
              {dispute.customer_name || "Customer"} • {dispute.currency} {dispute.claimed_amount.toFixed(2)}
            </p>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={handleRerun}
              disabled={rerunning}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800/80 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-700 disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${rerunning ? "animate-spin" : ""}`} />
              Re-run Pipeline
            </button>
            <a
              href={api.getPacketJsonUrl(dispute.dispute_id)}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800/80 px-3 py-1.5 text-xs font-medium text-slate-200 hover:border-sky-500/50"
            >
              <FileJson className="h-3.5 w-3.5 text-sky-400" />
              JSON Manifest
            </a>
            <a
              href={api.getPacketPdfUrl(dispute.dispute_id)}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-emerald-400"
            >
              <Download className="h-3.5 w-3.5" />
              PDF Packet
            </a>
            <button
              onClick={onClose}
              className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-slate-100"
              aria-label="Close drawer"
            >
              <X className="h-5 w-5" />
            </button>
          </div>
        </div>

        {/* Scrollable Content */}
        <div className="flex-1 space-y-6 overflow-y-auto p-6">
          {/* Side-by-side: Buyer Claim vs Collected Evidence */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            {/* Buyer Claim */}
            <div className="rounded-xl border border-rose-500/25 bg-rose-950/10 p-4">
              <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-rose-400">
                <ShieldAlert className="h-4 w-4" />
                Cardholder Dispute Claim
              </div>
              <p className="mt-2.5 text-sm leading-relaxed text-slate-200">{dispute.buyer_claim}</p>
              <div className="mt-4 grid grid-cols-2 gap-2 border-t border-rose-500/20 pt-3 text-xs">
                <div>
                  <span className="text-slate-500">Category:</span>{" "}
                  <span className="font-mono text-slate-200">{dispute.reason_category}</span>
                </div>
                <div>
                  <span className="text-slate-500">Claimed:</span>{" "}
                  <span className="font-mono text-slate-200">
                    {dispute.currency} {dispute.claimed_amount.toFixed(2)}
                  </span>
                </div>
              </div>
            </div>

            {/* Collected Hard-Fact Evidence */}
            <div className="rounded-xl border border-emerald-500/25 bg-emerald-950/10 p-4">
              <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-emerald-400">
                <ShieldCheck className="h-4 w-4" />
                Aggregated Merchant Evidence
              </div>
              <div className="mt-2.5 space-y-2 text-xs text-slate-300">
                <div className="flex items-start gap-2">
                  <Wifi className="mt-0.5 h-3.5 w-3.5 shrink-0 text-sky-400" />
                  <div>
                    <span className="text-slate-400">Checkout IP / Device:</span>{" "}
                    <span className="font-mono text-slate-100">
                      {telemetry.checkout_ip} ({telemetry.checkout_location})
                    </span>{" "}
                    •{" "}
                    <span className={telemetry.ip_matches_history ? "text-emerald-400" : "text-rose-400"}>
                      {telemetry.ip_matches_history ? "Matches History" : "Unrecognized IP"}
                    </span>
                    <div className="font-mono text-[11px] text-slate-400">
                      Device: {telemetry.device_fingerprint} (
                      {telemetry.device_matches_history ? "Known Device" : "New Device"})
                    </div>
                  </div>
                </div>

                <div className="flex items-start gap-2">
                  <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
                  <div>
                    <span className="text-slate-400">Auth / 3DS / OTP:</span>{" "}
                    <span className="font-mono text-slate-100">
                      OTP={String(auth.otp_verified)} | 3DS={auth.three_ds_status} | AVS={auth.avs_result}
                    </span>
                  </div>
                </div>

                <div className="flex items-start gap-2">
                  <Truck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-400" />
                  <div>
                    <span className="text-slate-400">Fulfillment:</span>{" "}
                    <span className="font-mono text-slate-100">
                      {fulfillment.courier_name || "N/A"} {fulfillment.tracking_number} ({fulfillment.delivery_status})
                    </span>
                    {fulfillment.delivered_at && (
                      <div className="text-[11px] text-slate-400">Delivered: {fulfillment.delivered_at}</div>
                    )}
                  </div>
                </div>

                <div className="text-[11px] text-slate-400">
                  Post-purchase usage logs: <span className="font-semibold text-slate-200">{postLogs.length}</span>{" "}
                  recorded event(s)
                </div>
              </div>
            </div>
          </div>

          {/* Deterministic Proof Flags */}
          <div className="rounded-xl border border-slate-800 bg-[#11141B] p-4">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Deterministic Contradiction Rule Checks
            </h3>
            <div className="mt-3 space-y-2.5">
              {dispute.proof_flags.map((flag) => (
                <div
                  key={flag.rule_id}
                  className="flex items-start justify-between gap-3 rounded-lg border border-slate-800/80 bg-[#0B0D12] p-3"
                >
                  <div className="flex items-start gap-2.5">
                    {flag.contradicts_claim ? (
                      <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
                    ) : (
                      <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-slate-500" />
                    )}
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-xs font-semibold text-slate-200">{flag.rule_id}</span>
                        <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] text-slate-400">
                          {flag.category}
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-slate-300">{flag.summary}</p>
                    </div>
                  </div>
                  <span
                    className={`shrink-0 font-mono text-xs font-bold ${
                      flag.contradicts_claim ? "text-emerald-400" : "text-slate-500"
                    }`}
                  >
                    +{flag.weight} pts
                  </span>
                </div>
              ))}
            </div>
          </div>

          {/* LangGraph Agent Trace */}
          <div className="rounded-xl border border-slate-800 bg-[#11141B] p-4">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
              <Cpu className="h-4 w-4 text-sky-400" />
              LangGraph Arbitration Execution Trace
            </div>
            <div className="mt-3 space-y-2">
              {dispute.agent_trace.map((step, idx) => (
                <div
                  key={`${step.node}-${idx}`}
                  className="flex items-start justify-between gap-3 rounded-lg border border-slate-800/70 bg-[#0B0D12] px-3 py-2.5"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="flex h-5 w-5 items-center justify-center rounded-full bg-emerald-500/20 font-mono text-[10px] font-bold text-emerald-400">
                        {idx + 1}
                      </span>
                      <span className="font-mono text-xs font-semibold text-slate-100">{step.node}</span>
                    </div>
                    <p className="mt-1 pl-7 text-xs text-slate-400">{step.summary}</p>
                  </div>
                  <span className="shrink-0 font-mono text-[10px] text-slate-500">
                    {step.completed_at.slice(11, 19)} UTC
                  </span>
                </div>
              ))}
            </div>
          </div>

          {/* Rebuttal Statement */}
          <div className="rounded-xl border border-slate-800 bg-[#11141B] p-4">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Bank-Ready Merchant Rebuttal Narrative
              </h3>
              <span className="rounded border border-sky-500/30 bg-sky-500/10 px-2 py-0.5 font-mono text-[10px] text-sky-300">
                source: {dispute.rebuttal_source}
              </span>
            </div>
            <pre className="mt-3 whitespace-pre-wrap rounded-lg border border-slate-800 bg-[#0B0D12] p-4 font-sans text-xs leading-relaxed text-slate-200">
              {dispute.rebuttal_narrative}
            </pre>
          </div>
        </div>
      </div>
    </div>
  );
}
