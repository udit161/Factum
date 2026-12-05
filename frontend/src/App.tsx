import { useCallback, useEffect, useMemo, useState } from "react";
import { Activity, Database, FileCheck2, RefreshCw, Shield, Zap } from "lucide-react";
import { DisputeDetailDrawer } from "./components/DisputeDetailDrawer";
import { DisputeQueue } from "./components/DisputeQueue";
import { GatewayOrderMonitor } from "./components/GatewayOrderMonitor";
import { WebhookSimulatorModal } from "./components/WebhookSimulatorModal";
import { api } from "./services/api";
import type { DisputeCase, GatewayConnector, OrderRecord } from "./types";

type Tab = "disputes" | "gateways";

export default function App() {
  const [tab, setTab] = useState<Tab>("disputes");
  const [disputes, setDisputes] = useState<DisputeCase[]>([]);
  const [gateways, setGateways] = useState<GatewayConnector[]>([]);
  const [orders, setOrders] = useState<OrderRecord[]>([]);
  const [selectedDispute, setSelectedDispute] = useState<DisputeCase | null>(null);
  const [simulatorOpen, setSimulatorOpen] = useState(false);
  const [simulatorOrder, setSimulatorOrder] = useState<OrderRecord | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [d, g, o] = await Promise.all([api.listDisputes(), api.listGateways(), api.listOrders()]);
      setDisputes(d);
      setGateways(g);
      setOrders(o);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard data");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const stats = useMemo(() => {
    const totalAmount = disputes.reduce((acc, d) => acc + d.claimed_amount, 0);
    const highContradiction = disputes.filter((d) => d.contradiction_score >= 70).length;
    const avgScore =
      disputes.length > 0
        ? Math.round(disputes.reduce((acc, d) => acc + d.contradiction_score, 0) / disputes.length)
        : 0;
    const readyPackets = disputes.filter((d) => d.status === "packet_ready").length;
    return { totalAmount, highContradiction, avgScore, readyPackets };
  }, [disputes]);

  const handleSimulated = (created: DisputeCase) => {
    setDisputes((prev) => [created, ...prev]);
    setSelectedDispute(created);
    setTab("disputes");
  };

  const handleDisputeUpdated = (updated: DisputeCase) => {
    setDisputes((prev) => prev.map((d) => (d.dispute_id === updated.dispute_id ? updated : d)));
    setSelectedDispute(updated);
  };

  return (
    <div className="min-h-screen bg-[#0B0D12] text-slate-100">
      {/* Top Navbar */}
      <header className="sticky top-0 z-30 border-b border-slate-800/90 bg-[#0B0D12]/90 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-6 py-3.5">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-emerald-500/30 bg-emerald-500/15">
              <Shield className="h-5 w-5 text-emerald-400" />
            </div>
            <div>
              <h1 className="text-base font-bold tracking-tight text-slate-100">
                Arbitrate AI <span className="font-normal text-slate-500">| Merchant Command Center</span>
              </h1>
              <p className="text-[11px] text-slate-400">
                Friendly-Fraud Contradiction Engine &amp; Automated Representment
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <nav className="flex rounded-lg border border-slate-800 bg-[#11141B] p-0.5 text-xs">
              <button
                onClick={() => setTab("disputes")}
                className={`rounded-md px-3 py-1.5 font-medium transition-colors ${
                  tab === "disputes" ? "bg-slate-800 text-slate-100" : "text-slate-400 hover:text-slate-200"
                }`}
              >
                Dispute Queue ({disputes.length})
              </button>
              <button
                onClick={() => setTab("gateways")}
                className={`rounded-md px-3 py-1.5 font-medium transition-colors ${
                  tab === "gateways" ? "bg-slate-800 text-slate-100" : "text-slate-400 hover:text-slate-200"
                }`}
              >
                Gateways &amp; Orders ({orders.length})
              </button>
            </nav>

            <button
              onClick={() => {
                setSimulatorOrder(null);
                setSimulatorOpen(true);
              }}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500 px-3.5 py-2 text-xs font-semibold text-slate-950 hover:bg-emerald-400"
            >
              <Zap className="h-3.5 w-3.5" />
              Simulate Chargeback
            </button>

            <button
              onClick={loadAll}
              className="rounded-lg border border-slate-800 bg-[#11141B] p-2 text-slate-400 hover:text-slate-100"
              title="Refresh data"
            >
              <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
            </button>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="mx-auto max-w-7xl space-y-6 px-6 py-6">
        {error && (
          <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-xs text-rose-300">
            {error} — Make sure the FastAPI backend is running on <code className="font-mono">localhost:8000</code>.
          </div>
        )}

        {/* KPI Strip */}
        <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-xl border border-slate-800/90 bg-[#11141B] p-4">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>Disputed Volume</span>
              <Activity className="h-4 w-4 text-slate-500" />
            </div>
            <div className="mt-2 font-mono text-2xl font-bold tabular-nums text-slate-100">
              ${stats.totalAmount.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </div>
            <div className="mt-1 text-[11px] text-slate-500">{disputes.length} active chargeback case(s)</div>
          </div>

          <div className="rounded-xl border border-slate-800/90 bg-[#11141B] p-4">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>Friendly-Fraud Contradictions</span>
              <Shield className="h-4 w-4 text-emerald-400" />
            </div>
            <div className="mt-2 font-mono text-2xl font-bold tabular-nums text-emerald-400">
              {stats.highContradiction}
            </div>
            <div className="mt-1 text-[11px] text-slate-500">Score &ge; 70 (Ready to contest)</div>
          </div>

          <div className="rounded-xl border border-slate-800/90 bg-[#11141B] p-4">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>Avg Contradiction Score</span>
              <Database className="h-4 w-4 text-sky-400" />
            </div>
            <div className="mt-2 font-mono text-2xl font-bold tabular-nums text-slate-100">
              {stats.avgScore} <span className="text-sm font-normal text-slate-500">/ 100</span>
            </div>
            <div className="mt-1 text-[11px] text-slate-500">Deterministic rule engine</div>
          </div>

          <div className="rounded-xl border border-slate-800/90 bg-[#11141B] p-4">
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>Representment Packets</span>
              <FileCheck2 className="h-4 w-4 text-amber-400" />
            </div>
            <div className="mt-2 font-mono text-2xl font-bold tabular-nums text-slate-100">{stats.readyPackets}</div>
            <div className="mt-1 text-[11px] text-slate-500">Bank-ready PDF &amp; JSON exports</div>
          </div>
        </section>

        {tab === "disputes" ? (
          <DisputeQueue
            disputes={disputes}
            selectedId={selectedDispute?.dispute_id || null}
            onSelect={(d) => setSelectedDispute(d)}
          />
        ) : (
          <GatewayOrderMonitor
            gateways={gateways}
            orders={orders}
            onGatewayConnected={(gw) => setGateways((prev) => [gw, ...prev])}
            onSimulateForOrder={(order) => {
              setSimulatorOrder(order);
              setSimulatorOpen(true);
            }}
          />
        )}
      </main>

      <DisputeDetailDrawer
        dispute={selectedDispute}
        onClose={() => setSelectedDispute(null)}
        onUpdated={handleDisputeUpdated}
      />

      <WebhookSimulatorModal
        open={simulatorOpen}
        orders={orders}
        initialOrder={simulatorOrder}
        onClose={() => setSimulatorOpen(false)}
        onSimulated={handleSimulated}
      />
    </div>
  );
}
