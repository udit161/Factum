import { useState } from "react";
import { ArrowLeft, CheckCircle2, Download, FileJson, RefreshCw, Send, ShieldCheck, Upload, X } from "lucide-react";
import { api } from "../services/api";
import type { DisputeCase } from "../types";
import { AnimatedNumber } from "./AnimatedNumber";
import { Card3DBox } from "./Card3DBox";
import { ParcelCube } from "./ParcelCube";
import { GyroScope3D, HexPrism3D, Octahedron3D } from "./Shapes3D";
import { StarfieldBg } from "./StarfieldBg";

interface DisputeDetailDrawerProps {
  dispute: DisputeCase | null;
  onClose: () => void;
  onBack?: () => void;
  onUpdated: (updated: DisputeCase) => void;
  mode?: "drawer" | "page";
}

export function DisputeDetailDrawer({
  dispute,
  onClose,
  onBack,
  onUpdated,
  mode = "drawer",
}: DisputeDetailDrawerProps) {
  const [rerunning, setRerunning] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [recordingOutcome, setRecordingOutcome] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [evidenceType, setEvidenceType] = useState("pod_pdf");
  const [evidenceDesc, setEvidenceDesc] = useState("");
  const [outcomeNotes, setOutcomeNotes] = useState("");
  const [actionError, setActionError] = useState("");

  if (!dispute) return null;

  const telemetry = dispute.collected_evidence?.telemetry || {};
  const auth = dispute.collected_evidence?.authentication || {};
  const fulfillment = dispute.collected_evidence?.fulfillment || {};
  const postLogs = dispute.collected_evidence?.post_purchase_logs || [];
  const uploadedEvidence = dispute.uploaded_evidence || [];

  const handleRerun = async () => {
    setRerunning(true);
    setActionError("");
    try {
      const updated = await api.rerunArbitration(dispute.dispute_id);
      onUpdated(updated);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Failed to re-run arbitration");
    } finally {
      setRerunning(false);
    }
  };

  const handleUploadEvidence = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setActionError("");
    try {
      const updated = await api.uploadEvidence(dispute.dispute_id, file, evidenceType, evidenceDesc);
      setEvidenceDesc("");
      onUpdated(updated);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Evidence upload failed");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  };

  const handleSubmitRepresentment = async () => {
    setSubmitting(true);
    setActionError("");
    try {
      const updated = await api.submitRepresentment(dispute.dispute_id, outcomeNotes);
      onUpdated(updated);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Failed to submit representment");
    } finally {
      setSubmitting(false);
    }
  };

  const handleRecordOutcome = async (outcome: "WON" | "LOST" | "EXPIRED") => {
    setRecordingOutcome(true);
    setActionError("");
    try {
      const updated = await api.recordOutcome(dispute.dispute_id, outcome, outcomeNotes);
      onUpdated(updated);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Failed to record outcome");
    } finally {
      setRecordingOutcome(false);
    }
  };

  const panelContent = (
    <div
      className={
        mode === "page"
          ? "bb-smooth-bg relative flex min-h-screen w-full flex-col border-l border-[var(--hair)] bg-[#0c0302]"
          : "bb-animate-drawer flex h-full w-full max-w-4xl flex-col border-l border-[var(--hair)] bg-[#0c0302]"
      }
    >
      {mode === "page" && <StarfieldBg />}
      {/* Header */}
      <div className="sticky top-0 z-20 border-b border-[var(--hair)] bg-[#1a0805]/95 backdrop-blur-md">
        <div
          className={`flex flex-wrap items-center justify-between gap-3 px-6 py-4 ${
            mode === "page" ? "mx-auto max-w-[1320px] lg:px-10" : ""
          }`}
        >
          <div className="flex items-center gap-4">
            {mode === "page" && onBack && (
              <button
                type="button"
                onClick={onBack}
                className="bb-btn"
                title="Scroll left back to Dashboard"
              >
                <ArrowLeft className="h-3.5 w-3.5" />
                <span>Dashboard</span>
              </button>
            )}
            <div>
              <div className="flex flex-wrap items-center gap-2.5">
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
                {dispute.customer_name || "Cardholder"} — ₹
                {Number(dispute.claimed_amount || 0).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button onClick={handleRerun} disabled={rerunning} className="bb-btn disabled:opacity-50">
              <RefreshCw className={`h-3.5 w-3.5 ${rerunning ? "animate-spin" : ""}`} />
              <span>Re-run</span>
            </button>
            <button
              type="button"
              onClick={() => api.downloadPacket(dispute.dispute_id, "json")}
              className="bb-btn"
            >
              <FileJson className="h-3.5 w-3.5" />
              <span>JSON</span>
            </button>
            <button
              type="button"
              onClick={() => api.downloadPacket(dispute.dispute_id, "pdf")}
              className="bb-btn bb-btn--solid"
            >
              <Download className="h-3.5 w-3.5" />
              <span>PDF Packet</span>
            </button>
            <button
              onClick={onClose}
              className="ml-1 border border-[var(--hair)] p-2 text-[#F2E3E0]/70 hover:border-[#F2E3E0] hover:text-[#F2E3E0]"
              aria-label="Close inspect view"
              title="Close inspect view"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>
      </div>

      {/* Scrollable Content */}
      <div
        className={`relative z-10 flex-1 space-y-6 p-6 ${
          mode === "page" ? "mx-auto w-full max-w-[1320px] lg:px-10" : "overflow-y-auto"
        }`}
      >
        {/* 3D Arbitration Verdict & Parcel Evidence Strip (Page Mode) */}
        {mode === "page" && (
          <div className="grid grid-cols-1 gap-6 pt-2 pr-3 lg:grid-cols-12">
            <div className="lg:col-span-6">
              <Card3DBox delayMs={0}>
                <div className="flex items-center justify-between gap-6 py-2">
                  <div className="relative flex h-32 w-32 shrink-0 items-center justify-center">
                    <svg viewBox="0 0 100 100" className="h-full w-full -rotate-90" aria-hidden="true">
                      <circle
                        cx="50"
                        cy="50"
                        r="42"
                        fill="none"
                        stroke="#F2E3E0"
                        strokeOpacity="0.14"
                        strokeWidth="4.5"
                      />
                      <circle
                        cx="50"
                        cy="50"
                        r="42"
                        fill="none"
                        stroke={dispute.contradiction_score >= 70 ? "#F2E3E0" : "#ff4d3d"}
                        strokeWidth="5"
                        strokeLinecap="round"
                        strokeDasharray={`${Math.round((dispute.contradiction_score / 100) * 264)} 264`}
                        style={{ transition: "stroke-dasharray 0.9s cubic-bezier(0.22, 1, 0.36, 1)" }}
                      />
                    </svg>
                    <div className="absolute inset-0 flex flex-col items-center justify-center font-mono">
                      <span className="text-3xl font-medium tabular-nums text-[#F2E3E0]">
                        <AnimatedNumber value={dispute.contradiction_score} />
                      </span>
                      <span className="text-[10px] uppercase tracking-wider text-[#F2E3E0]/55">Score</span>
                    </div>
                  </div>
                  <div className="min-w-0 flex-1 space-y-1.5">
                    <div className="text-[11px] uppercase tracking-[0.14em] text-[#F2E3E0]/55">
                      Arbitration Verdict
                    </div>
                    <div className="font-mono text-lg font-medium text-[#F2E3E0]">
                      {(dispute.recommended_action || "REVIEW").replace(/_/g, " ")}
                    </div>
                    <div className="font-mono text-xs text-[#F2E3E0]/65">
                      {(dispute.proof_flags || []).filter((f) => f.contradicts_claim).length} / {(dispute.proof_flags || []).length} flags contradict claim
                    </div>
                    <div className="pt-1 font-mono text-[11px] uppercase tracking-wider text-[#F2E3E0]/50">
                      Risk Tier: <span className="text-[#F2E3E0]/85">{(dispute.risk_level || "LOW").replace(/_/g, " ")}</span>
                    </div>
                  </div>
                </div>
              </Card3DBox>
            </div>

            <div className="lg:col-span-6">
              <Card3DBox delayMs={90}>
                <div className="flex flex-wrap items-center justify-between gap-4 py-2">
                  <div className="space-y-1.5">
                    <div className="flex items-center gap-2 text-[10px] uppercase tracking-[0.14em] text-[#F2E3E0]/60">
                      <ShieldCheck className="h-3.5 w-3.5 text-[#F2E3E0]/80" />
                      <span>Sealed Evidence Parcel // {dispute.dispute_id}</span>
                    </div>
                    <div className="text-lg font-light text-[#F2E3E0]">
                      {dispute.customer_name || "Cardholder"} — ₹
                      {Number(dispute.claimed_amount || 0).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                    </div>
                    <div className="font-mono text-[11px] text-[#F2E3E0]/55">
                      Status: <span className="uppercase text-[#F2E3E0]">{dispute.status || "ingested"}</span> · Gateway:{" "}
                      <span className="uppercase text-[#F2E3E0]">{dispute.gateway_provider || "mock"}</span>
                    </div>
                  </div>
                  <div className="pr-3">
                    <ParcelCube scale={0.9} />
                  </div>
                </div>
              </Card3DBox>
            </div>
          </div>
        )}

        {/* Side-by-side: 3D Buyer Claim vs 3D Collected Evidence */}
        <div className="grid grid-cols-1 gap-6 pr-3 lg:grid-cols-2">
          {/* Buyer Claim */}
          <Card3DBox delayMs={120}>
            <div className="flex items-start justify-between gap-3">
              <div>
                <div className="flex items-center gap-2 text-[11px] font-medium uppercase tracking-[0.14em] text-[#ff4d3d]">
                  <span className="bb-alert-dot h-1.5 w-1.5 rounded-full bg-[#ff4d3d]" />
                  <span>Cardholder Dispute Claim</span>
                </div>
                <p className="mt-3 text-sm leading-relaxed text-[#F2E3E0]/90">{dispute.buyer_claim}</p>
              </div>
              <Octahedron3D size={50} alert />
            </div>
            <div className="mt-4 grid grid-cols-2 gap-2 border-t border-[var(--hair)] pt-3 text-xs">
              <div>
                <span className="text-[#F2E3E0]/50">Category:</span>{" "}
                <span className="font-mono text-[#F2E3E0]">{dispute.reason_category}</span>
              </div>
              <div>
                <span className="text-[#F2E3E0]/50">Claimed:</span>{" "}
                <span className="font-mono text-[#F2E3E0]">
                  ₹{Number(dispute.claimed_amount || 0).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                </span>
              </div>
            </div>
          </Card3DBox>

          {/* Collected Hard-Fact Evidence */}
          <Card3DBox delayMs={180} className="bb-dots">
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
          </Card3DBox>
        </div>

          {/* Deterministic Proof Flags */}
          <div className="bb-card bb-spotlight bb-animate-fade-up p-5" style={{ animationDelay: "220ms" }}>
            <i className="bb-corner bb-corner--tl" aria-hidden="true" />
            <i className="bb-corner bb-corner--tr" aria-hidden="true" />
            <i className="bb-corner bb-corner--bl" aria-hidden="true" />
            <i className="bb-corner bb-corner--br" aria-hidden="true" />
            <h3 className="text-[11px] font-medium uppercase tracking-[0.14em] text-[#F2E3E0]/60">
              Deterministic Contradiction Rule Checks
            </h3>
            <div className="mt-3 divide-y divide-[var(--hair)] border-t border-[var(--hair)]">
              {(dispute.proof_flags || []).map((flag, idx) => (
                <div
                  key={flag.rule_id}
                  style={{ animationDelay: `${260 + idx * 60}ms` }}
                  className="bb-animate-fade-up flex items-start justify-between gap-4 py-3"
                >
                  <div className="flex-1">
                    <div className="flex items-center gap-2">
                      <span
                        className={`h-1.5 w-1.5 rounded-full ${
                          flag.contradicts_claim ? "bb-live-dot bg-[#F2E3E0]" : "bg-[#ff4d3d]"
                        }`}
                      />
                      <span className="font-mono text-xs font-medium text-[#F2E3E0]">{flag.rule_id}</span>
                      <span className="border border-[var(--hair)] px-1.5 py-0.5 text-[10px] uppercase tracking-wider text-[#F2E3E0]/60">
                        {flag.category}
                      </span>
                    </div>
                    <p className="mt-1 pl-3.5 text-xs text-[#F2E3E0]/75">{flag.summary}</p>
                    <div className="mt-2 ml-3.5 h-[2px] w-40 overflow-hidden rounded-full bg-[#F2E3E0]/12">
                      <div
                        className={`bb-bar-animate h-full rounded-full ${
                          flag.contradicts_claim ? "bg-[#F2E3E0]" : "bg-[#ff4d3d]"
                        }`}
                        style={{ width: `${Math.min(100, flag.weight * 2.2)}%` }}
                      />
                    </div>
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

          {/* 1. Chamfered Octagon Panel: LangGraph Agent Trace + 5-Node Pipeline */}
          <div
            className="bb-shape-chamfer bb-dots bb-spotlight bb-animate-fade-up border border-[#F2E3E0]/25 bg-[#160604]/90 p-6"
            style={{ animationDelay: "240ms" }}
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-3">
                <GyroScope3D size={44} />
                <div>
                  <h3 className="text-[11px] font-medium uppercase tracking-[0.14em] text-[#F2E3E0]/75">
                    LangGraph Arbitration Execution Trace
                  </h3>
                  <p className="mt-0.5 text-[11px] text-[#F2E3E0]/45">
                    Multi-node deterministic &amp; LLM state machine
                  </p>
                </div>
              </div>
              <span className="inline-flex items-center gap-1.5 rounded-full border border-[var(--hair)] bg-[#0c0302]/80 px-3 py-1 font-mono text-[10px] uppercase tracking-wider text-[#F2E3E0]/70">
                <span className="bb-live-dot h-1.5 w-1.5 rounded-full bg-[#F2E3E0]" />
                <span>5-Stage Pipeline</span>
              </span>
            </div>

            {/* Chamfered 5-node pipeline strip */}
            <div className="mt-4 grid grid-cols-2 gap-2.5 sm:grid-cols-5">
              {[
                { id: "ingest_dispute", label: "01 Ingest" },
                { id: "collect_evidence", label: "02 Collect" },
                { id: "evaluate_contradictions", label: "03 Evaluate" },
                { id: "draft_rebuttal", label: "04 Rebuttal" },
                { id: "compile_packet", label: "05 Compile" },
              ].map((stage, idx) => {
                const matched = (dispute.agent_trace || []).find((s) => s.node === stage.id);
                const done = Boolean(matched) || dispute.status === "packet_ready";
                return (
                  <div
                    key={stage.id}
                    style={{ animationDelay: `${280 + idx * 70}ms` }}
                    className={`bb-shape-node bb-animate-fade-up relative border px-3.5 py-2.5 font-mono text-[10px] transition-colors ${
                      done
                        ? "border-[#F2E3E0]/45 bg-[#0c0302]/90 text-[#F2E3E0]"
                        : "border-[var(--hair)] bg-[#0c0302]/60 text-[#F2E3E0]/50"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-1">
                      <span>{stage.label}</span>
                      <span
                        className={`h-1.5 w-1.5 rounded-full ${
                          done ? "bb-live-dot bg-[#F2E3E0]" : "bg-[#F2E3E0]/25"
                        }`}
                      />
                    </div>
                    <div className="mt-1.5 h-[2px] w-full overflow-hidden rounded-full bg-[#F2E3E0]/12">
                      <div
                        className="bb-bar-animate h-full rounded-full bg-[#F2E3E0]"
                        style={{ width: done ? "100%" : "25%", animationDelay: `${300 + idx * 90}ms` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>

            {(dispute.agent_trace || []).length > 0 && (
              <div className="mt-3 space-y-2">
                {(dispute.agent_trace || []).map((step, idx) => (
                  <div
                    key={`${step.node}-${idx}`}
                    style={{ animationDelay: `${340 + idx * 60}ms` }}
                    className="bb-shape-node bb-animate-fade-up flex items-start justify-between gap-3 border border-[var(--hair)] bg-[#0c0302]/90 px-3.5 py-2.5"
                  >
                    <div>
                      <div className="flex items-center gap-2.5">
                        <span className="font-mono text-[10px] text-[#F2E3E0]/50">0{idx + 1}</span>
                        <span className="font-mono text-xs font-medium text-[#F2E3E0]">{step.node}</span>
                      </div>
                      <p className="mt-1 pl-6 text-xs text-[#F2E3E0]/65">{step.summary}</p>
                    </div>
                    <span className="shrink-0 font-mono text-[10px] text-[#F2E3E0]/45">
                      {(step.completed_at || "").slice(11, 19) || "00:00:00"} UTC
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* 2. Folded-Corner Legal Dossier Shape: Bank-Ready Rebuttal */}
          <div
            className="bb-shape-dossier bb-spotlight bb-animate-fade-up border border-[var(--hair)] border-l-2 border-l-[#F2E3E0]/55 bg-[#140503]/92 p-6"
            style={{ animationDelay: "300ms" }}
          >
            <div className="flex flex-wrap items-center justify-between gap-3 pr-6">
              <div className="flex items-center gap-3">
                <HexPrism3D size={42} />
                <div className="flex items-center gap-2">
                  <span className="bb-live-dot h-1.5 w-1.5 rounded-full bg-[#F2E3E0]" />
                  <h3 className="text-[11px] font-medium uppercase tracking-[0.14em] text-[#F2E3E0]/75">
                    Bank-Ready Merchant Rebuttal Narrative
                  </h3>
                </div>
              </div>
              <span className="rounded-full border border-[var(--hair)] bg-[#0c0302] px-3 py-0.5 font-mono text-[10px] text-[#F2E3E0]/75">
                source: {dispute.rebuttal_source}
              </span>
            </div>
            <pre className="mt-3 whitespace-pre-wrap rounded-lg border border-[var(--hair)] bg-[#0c0302]/90 p-4 font-sans text-xs leading-relaxed text-[#F2E3E0]/85">
              {dispute.rebuttal_narrative}
            </pre>
          </div>

          {actionError && (
            <div className="rounded-xl border border-[#ff4d3d]/60 bg-[#ff4d3d]/10 px-4 py-2 text-xs text-[#ff4d3d]">
              {actionError}
            </div>
          )}

          {/* 3. Rounded Dashed Vault Drop-Bay: Merchant Evidence Artifacts */}
          <div
            className="bb-spotlight bb-animate-fade-up rounded-2xl border border-dashed border-[#F2E3E0]/30 bg-[#140503]/85 p-6"
            style={{ animationDelay: "360ms" }}
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-[11px] font-medium uppercase tracking-[0.14em] text-[#F2E3E0]/75">
                Merchant Evidence Artifacts ({uploadedEvidence.length})
              </h3>
              <div className="flex flex-wrap items-center gap-2">
                <select
                  aria-label="Evidence type"
                  value={evidenceType}
                  onChange={(e) => setEvidenceType(e.target.value)}
                  className="rounded-lg border border-[var(--hair)] bg-[#0c0302] px-2.5 py-1.5 text-xs text-[#F2E3E0]"
                >
                  <option value="pod_pdf">Carrier POD PDF</option>
                  <option value="chat_transcript">Support Chat Transcript</option>
                  <option value="screenshot">Screenshot / App Log</option>
                  <option value="other">Other Supporting Doc</option>
                </select>
                <input
                  type="text"
                  value={evidenceDesc}
                  onChange={(e) => setEvidenceDesc(e.target.value)}
                  placeholder="Optional artifact note"
                  className="bb-3d-input rounded-lg border border-[var(--hair)] bg-[#0c0302] px-2.5 py-1.5 text-xs text-[#F2E3E0] placeholder:text-[#F2E3E0]/35"
                />
                <label className="bb-btn cursor-pointer rounded-lg">
                  <Upload className="h-3.5 w-3.5" />
                  <span>{uploading ? "Uploading..." : "Upload Evidence"}</span>
                  <input
                    type="file"
                    className="hidden"
                    onChange={handleUploadEvidence}
                    disabled={uploading}
                  />
                </label>
              </div>
            </div>
            {uploadedEvidence.length > 0 ? (
              <div className="mt-3 space-y-2">
                {uploadedEvidence.map((art) => (
                  <div
                    key={art.artifact_id}
                    className="flex items-center justify-between rounded-xl border border-[var(--hair)] bg-[#0c0302] px-3 py-2 text-xs"
                  >
                    <div>
                      <span className="font-mono text-[#F2E3E0]">{art.filename}</span>
                      <span className="ml-2 rounded border border-[var(--hair)] px-1.5 py-0.5 font-mono text-[10px] text-[#F2E3E0]/70">
                        {art.evidence_type}
                      </span>
                      {art.description && <p className="mt-0.5 text-[11px] text-[#F2E3E0]/60">{art.description}</p>}
                    </div>
                    <span className="font-mono text-[10px] text-[#F2E3E0]/50">
                      {(art.size_bytes / 1024).toFixed(1)} KB
                    </span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="mt-2 text-xs text-[#F2E3E0]/50">
                Attach carrier Proof of Delivery PDFs, support transcripts, or screenshots to embed into the PDF packet.
              </p>
            )}
          </div>

          {/* 4. Asymmetrical Stepped Command Console: Submission & Outcome */}
          <div
            className="bb-spotlight bb-animate-fade-up rounded-tl-2xl rounded-br-2xl border border-[var(--hair)] border-t-2 border-t-[#F2E3E0]/45 bg-[#1a0805]/90 p-6"
            style={{ animationDelay: "420ms" }}
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-[11px] font-medium uppercase tracking-[0.14em] text-[#F2E3E0]/75">
                Representment Submission &amp; Bank Outcome
              </h3>
              <span className="rounded-full border border-[var(--hair)] bg-[#0c0302] px-3 py-0.5 font-mono text-[10px] text-[#F2E3E0]/85">
                STATUS: {(dispute.outcome_status || dispute.status || "ingested").toUpperCase()}
              </span>
            </div>
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <input
                type="text"
                value={outcomeNotes}
                onChange={(e) => setOutcomeNotes(e.target.value)}
                placeholder="Submission reference or bank decision notes..."
                className="bb-3d-input min-w-[240px] flex-1 rounded-lg border border-[var(--hair)] bg-[#0c0302] px-3 py-2 text-xs text-[#F2E3E0] placeholder:text-[#F2E3E0]/35"
              />
              <button
                type="button"
                onClick={handleSubmitRepresentment}
                disabled={submitting}
                className="bb-btn bb-btn--solid rounded-lg disabled:opacity-50"
              >
                <Send className="h-3.5 w-3.5" />
                <span>{submitting ? "Submitting..." : "Submit Representment"}</span>
              </button>
              <button
                type="button"
                onClick={() => handleRecordOutcome("WON")}
                disabled={recordingOutcome}
                className="bb-btn rounded-lg border-emerald-400/50 text-emerald-300 hover:border-emerald-300 disabled:opacity-50"
              >
                <CheckCircle2 className="h-3.5 w-3.5" />
                <span>Mark WON</span>
              </button>
              <button
                type="button"
                onClick={() => handleRecordOutcome("LOST")}
                disabled={recordingOutcome}
                className="bb-btn rounded-lg border-[#ff4d3d]/50 text-[#ff4d3d] hover:border-[#ff4d3d] disabled:opacity-50"
              >
                <span>Mark LOST</span>
              </button>
              <button
                type="button"
                onClick={() => handleRecordOutcome("EXPIRED")}
                disabled={recordingOutcome}
                className="bb-btn rounded-lg disabled:opacity-50"
              >
                <span>Mark EXPIRED</span>
              </button>
            </div>
          </div>
        </div>
      </div>
  );

  if (mode === "page") {
    return panelContent;
  }

  return (
    <div className="bb-animate-backdrop fixed inset-0 z-50 flex justify-end bg-[#0c0302]/80 backdrop-blur-xs">
      {panelContent}
    </div>
  );
}
