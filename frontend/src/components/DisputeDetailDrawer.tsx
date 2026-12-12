import { useState } from "react";
import { Download, FileJson, RefreshCw, X } from "lucide-react";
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
    <div className="bb-animate-backdrop fixed inset-0 z-50 flex justify-end bg-[#0c0302]/80 backdrop-blur-xs">
      <div className="bb-animate-drawer flex h-full w-full max-w-4xl flex-col border-l border-[var(--hair)] bg-[#0c0302]">
        {/* Header */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--hair)] bg-[#1a0805] px-6 py-4">
          <div>
            <div className="flex items-center gap-2.5">
              <span className="font-mono text-sm font-medium text-[#F2E3E0]">{dispute.dispute_id}</span>
              <span className="border border-[var(--hair)] bg-[#0c0302] px-2 py-0.5 font-mono text-[11px] text-[#F2E3E0]/80">
                {dispute.reason_code}
              </span>
              <span
                className={`border px-2 py-0.5 font-mono text-[11px] font-medium ${
                  dispute.contradiction_score >= 70
                    ? "border-[#F2E3E0]/50 bg-[#F2E3E0]/12 text-[#F2E3E0]"
                    : dispute.contradiction_score >= 40
                    ? "border-[#F2E3E0]/30 text-[#F2E3E0]/80"
                    : "border-[#ff4d3d]/60 bg-[#ff4d3d]/15 text-[#ff4d3d]"
                }`}
              >
                SCORE: {dispute.contradiction_score}/100
              </span>
            </div>
            <p className="mt-1 text-xs text-[#F2E3E0]/60">
              Order <span className="font-mono text-[#F2E3E0]">{dispute.order_id}</span> —{" "}
              {dispute.customer_name || "Cardholder"} — {dispute.currency} {dispute.claimed_amount.toFixed(2)}
            </p>
          </div>

          <div className="flex items-center gap-2">
            <button onClick={handleRerun} disabled={rerunning} className="bb-btn disabled:opacity-50">
              <RefreshCw className={`h-3.5 w-3.5 ${rerunning ? "animate-spin" : ""}`} />
              <span>Re-run</span>
            </button>
            <a
              href={api.getPacketJsonUrl(dispute.dispute_id)}
              target="_blank"
              rel="noreferrer"
              className="bb-btn"
            >
              <FileJson className="h-3.5 w-3.5" />
              <span>JSON</span>
            </a>
            <a
              href={api.getPacketPdfUrl(dispute.dispute_id)}
              target="_blank"
              rel="noreferrer"
              className="bb-btn bb-btn--solid"
            >
              <Download className="h-3.5 w-3.5" />
              <span>PDF Packet</span>
            </a>
            <button
              onClick={onClose}
              className="ml-1 border border-[var(--hair)] p-2 text-[#F2E3E0]/70 hover:border-[#F2E3E0] hover:text-[#F2E3E0]"
              aria-label="Close drawer"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        {/* Scrollable Content */}
        <div className="flex-1 space-y-6 overflow-y-auto p-6">
          {/* Side-by-side: Buyer Claim vs Collected Evidence */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            {/* Buyer Claim */}
            <div className="bb-card p-5">
              <i className="bb-corner bb-corner--tl" aria-hidden="true" />
              <i className="bb-corner bb-corner--tr" aria-hidden="true" />
              <i className="bb-corner bb-corner--bl" aria-hidden="true" />
              <i className="bb-corner bb-corner--br" aria-hidden="true" />
              <div className="flex items-center gap-2 text-[11px] font-medium uppercase tracking-[0.14em] text-[#ff4d3d]">
                <span className="bb-alert-dot h-1.5 w-1.5 rounded-full bg-[#ff4d3d]" />
                <span>Cardholder Dispute Claim</span>
              </div>
              <p className="mt-3 text-sm leading-relaxed text-[#F2E3E0]/90">{dispute.buyer_claim}</p>
              <div className="mt-4 grid grid-cols-2 gap-2 border-t border-[var(--hair)] pt-3 text-xs">
                <div>
                  <span className="text-[#F2E3E0]/50">Category:</span>{" "}
                  <span className="font-mono text-[#F2E3E0]">{dispute.reason_category}</span>
                </div>
                <div>
                  <span className="text-[#F2E3E0]/50">Claimed:</span>{" "}
                  <span className="font-mono text-[#F2E3E0]">
                    {dispute.currency} {dispute.claimed_amount.toFixed(2)}
                  </span>
                </div>
              </div>
            </div>

            {/* Collected Hard-Fact Evidence */}
            <div className="bb-card bb-dots p-5">
              <i className="bb-corner bb-corner--tl" aria-hidden="true" />
              <i className="bb-corner bb-corner--tr" aria-hidden="true" />
              <i className="bb-corner bb-corner--bl" aria-hidden="true" />
              <i className="bb-corner bb-corner--br" aria-hidden="true" />
              <div className="flex items-center gap-2 text-[11px] font-medium uppercase tracking-[0.14em] text-[#F2E3E0]">
                <span className="bb-live-dot h-1.5 w-1.5 rounded-full bg-[#F2E3E0]" />
                <span>Aggregated Merchant Evidence</span>
              </div>
              <div className="mt-3 space-y-2.5 text-xs text-[#F2E3E0]/80">
                <div>
                  <span className="text-[#F2E3E0]/50">Checkout IP / Geo:</span>{" "}
                  <span className="font-mono text-[#F2E3E0]">
                    {telemetry.checkout_ip} ({telemetry.checkout_location})
                  </span>{" "}
                  —{" "}
                  <span className={telemetry.ip_matches_history ? "text-[#F2E3E0]" : "text-[#ff4d3d]"}>
                    {telemetry.ip_matches_history ? "Matches History" : "Unrecognized IP"}
                  </span>
                  <div className="mt-0.5 font-mono text-[11px] text-[#F2E3E0]/55">
                    Device: {telemetry.device_fingerprint} (
                    {telemetry.device_matches_history ? "Known Device" : "New Device"})
                  </div>
                </div>

                <div>
                  <span className="text-[#F2E3E0]/50">Auth / 3DS / OTP:</span>{" "}
                  <span className="font-mono text-[#F2E3E0]">
                    OTP={String(auth.otp_verified)} | 3DS={auth.three_ds_status} | AVS={auth.avs_result}
                  </span>
                </div>

                <div>
                  <span className="text-[#F2E3E0]/50">Fulfillment:</span>{" "}
                  <span className="font-mono text-[#F2E3E0]">
                    {fulfillment.courier_name || "N/A"} {fulfillment.tracking_number} ({fulfillment.delivery_status})
                  </span>
                  {fulfillment.delivered_at && (
                    <div className="mt-0.5 font-mono text-[11px] text-[#F2E3E0]/55">
                      Delivered: {fulfillment.delivered_at}
                    </div>
                  )}
                </div>

                <div className="text-[11px] text-[#F2E3E0]/60">
                  Post-purchase usage logs: <span className="font-mono text-[#F2E3E0]">{postLogs.length}</span> event(s)
                </div>
              </div>
            </div>
          </div>

          {/* Deterministic Proof Flags */}
          <div className="bb-card p-5">
            <h3 className="text-[11px] font-medium uppercase tracking-[0.14em] text-[#F2E3E0]/60">
              Deterministic Contradiction Rule Checks
            </h3>
            <div className="mt-3 divide-y divide-[var(--hair)] border-t border-[var(--hair)]">
              {dispute.proof_flags.map((flag) => (
                <div key={flag.rule_id} className="flex items-start justify-between gap-4 py-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <span
                        className={`h-1.5 w-1.5 ${
                          flag.contradicts_claim ? "bg-[#F2E3E0]" : "bg-[#ff4d3d]"
                        }`}
                      />
                      <span className="font-mono text-xs font-medium text-[#F2E3E0]">{flag.rule_id}</span>
                      <span className="border border-[var(--hair)] px-1.5 py-0.5 text-[10px] uppercase tracking-wider text-[#F2E3E0]/60">
                        {flag.category}
                      </span>
                    </div>
                    <p className="mt-1 pl-3.5 text-xs text-[#F2E3E0]/75">{flag.summary}</p>
                  </div>
                  <span
                    className={`shrink-0 font-mono text-xs font-medium ${
                      flag.contradicts_claim ? "text-[#F2E3E0]" : "text-[#F2E3E0]/40"
                    }`}
                  >
                    +{flag.weight} pts
                  </span>
                </div>
              ))}
            </div>
          </div>

          {/* LangGraph Agent Trace */}
          <div className="bb-card bb-dots p-5">
            <h3 className="text-[11px] font-medium uppercase tracking-[0.14em] text-[#F2E3E0]/60">
              LangGraph Arbitration Execution Trace
            </h3>
            <div className="mt-3 space-y-2">
              {dispute.agent_trace.map((step, idx) => (
                <div
                  key={`${step.node}-${idx}`}
                  className="flex items-start justify-between gap-3 border border-[var(--hair)] bg-[#0c0302]/90 px-3.5 py-2.5"
                >
                  <div>
                    <div className="flex items-center gap-2.5">
                      <span className="font-mono text-[10px] text-[#F2E3E0]/50">0{idx + 1}</span>
                      <span className="font-mono text-xs font-medium text-[#F2E3E0]">{step.node}</span>
                    </div>
                    <p className="mt-1 pl-6 text-xs text-[#F2E3E0]/65">{step.summary}</p>
                  </div>
                  <span className="shrink-0 font-mono text-[10px] text-[#F2E3E0]/45">
                    {step.completed_at.slice(11, 19)} UTC
                  </span>
                </div>
              ))}
            </div>
          </div>

          {/* Rebuttal Statement */}
          <div className="bb-card p-5">
            <div className="flex items-center justify-between">
              <h3 className="text-[11px] font-medium uppercase tracking-[0.14em] text-[#F2E3E0]/60">
                Bank-Ready Merchant Rebuttal Narrative
              </h3>
              <span className="border border-[var(--hair)] bg-[#1a0805] px-2 py-0.5 font-mono text-[10px] text-[#F2E3E0]/75">
                source: {dispute.rebuttal_source}
              </span>
            </div>
            <pre className="mt-3 whitespace-pre-wrap border border-[var(--hair)] bg-[#0c0302] p-4 font-sans text-xs leading-relaxed text-[#F2E3E0]/85">
              {dispute.rebuttal_narrative}
            </pre>
          </div>
        </div>
      </div>
    </div>
  );
}
