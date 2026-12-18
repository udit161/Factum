import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { ArrowUpRight, LogOut, RefreshCw, Zap } from "lucide-react";
import { AnalyticsDashboard } from "./components/AnalyticsDashboard";
import { AnimatedNumber } from "./components/AnimatedNumber";
import { BorderParcelTruck } from "./components/BorderParcelTruck";
import { BuyerAccountsTab } from "./components/BuyerAccountsTab";
import { Card3DBox } from "./components/Card3DBox";
import { CustomCursor } from "./components/CustomCursor";
import { DisputeDetailDrawer } from "./components/DisputeDetailDrawer";
import { DisputeQueue } from "./components/DisputeQueue";
import { GatewayOrderMonitor } from "./components/GatewayOrderMonitor";
import { LoadingScreen } from "./components/LoadingScreen";
import { LoginPage } from "./components/LoginPage";
import { ParcelCube } from "./components/ParcelCube";
import { StarfieldBg } from "./components/StarfieldBg";
import { WebhookSimulatorModal } from "./components/WebhookSimulatorModal";
import { api, setAuthToken, setUnauthorizedHandler } from "./services/api";
import type { DisputeCase, GatewayConnector, MerchantSession, OrderRecord } from "./types";

type Tab = "disputes" | "gateways" | "accounts" | "analytics";

const SESSION_STORAGE_KEY = "factum_merchant_session_v2";

function loadStoredSession(): MerchantSession | null {
  try {
    // Clear legacy v1 auto-persisted session so merchants see the login page first
    window.localStorage.removeItem("factum_merchant_session");
    window.sessionStorage.removeItem("factum_merchant_session");

    const raw = window.localStorage.getItem(SESSION_STORAGE_KEY) || window.sessionStorage.getItem(SESSION_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as MerchantSession;
    if (
      parsed &&
      typeof parsed.email === "string" &&
      parsed.email.length > 0 &&
      typeof parsed.merchantId === "string" &&
      parsed.merchantId.length > 0 &&
      typeof parsed.merchantName === "string" &&
      parsed.merchantName.length > 0 &&
      typeof parsed.accessToken === "string" &&
      parsed.accessToken.length > 0
    ) {
      setAuthToken(parsed.accessToken);
      return parsed;
    }
    return null;
  } catch {
    return null;
  }
}

export default function App() {
  const [session, setSession] = useState<MerchantSession | null>(() => loadStoredSession());
  const [viewState, setViewState] = useState<"login" | "scrolling_to_dashboard" | "dashboard" | "scrolling_to_login">(
    () => (loadStoredSession() ? "dashboard" : "login")
  );
  const [trackIndex, setTrackIndex] = useState<0 | 1 | 2>(() => (loadStoredSession() ? 2 : 0));
  const [tab, setTab] = useState<Tab>("disputes");
  const [exitingTab, setExitingTab] = useState<{
    tab: Tab;
    direction: "forward" | "backward";
  } | null>(null);
  const [tabDirection, setTabDirection] = useState<"forward" | "backward" | null>(null);
  const tabTimerRef = useRef<number | null>(null);
  const horizontalRef = useRef<HTMLDivElement>(null);
  const leftPaneRef = useRef<HTMLDivElement>(null);

  const scrollToDashboard = useCallback(() => {
    horizontalRef.current?.scrollTo({ left: 0, behavior: "smooth" });
  }, []);

  const openInspect = useCallback((dispute: DisputeCase) => {
    setSelectedDispute(dispute);
    window.setTimeout(() => {
      const el = horizontalRef.current;
      if (!el) return;
      const targetLeft = Math.max(el.clientWidth, el.scrollWidth - el.clientWidth);
      if (targetLeft > 0) {
        el.scrollTo({ left: targetLeft, behavior: "smooth" });
        window.setTimeout(() => {
          if (horizontalRef.current && Math.abs(horizontalRef.current.scrollLeft - targetLeft) > 24) {
            horizontalRef.current.scrollLeft = targetLeft;
          }
        }, 550);
      }
    }, 80);
  }, []);

  const closeInspect = useCallback(() => {
    horizontalRef.current?.scrollTo({ left: 0, behavior: "smooth" });
    window.setTimeout(() => {
      setSelectedDispute(null);
    }, 420);
  }, []);
  const [disputes, setDisputes] = useState<DisputeCase[]>([]);
  const [gateways, setGateways] = useState<GatewayConnector[]>([]);
  const [orders, setOrders] = useState<OrderRecord[]>([]);
  const [selectedDispute, setSelectedDispute] = useState<DisputeCase | null>(null);
  const [simulatorOpen, setSimulatorOpen] = useState(false);
  const [simulatorOrder, setSimulatorOrder] = useState<OrderRecord | null>(null);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const loadPromiseRef = useRef<Promise<void> | null>(null);
  const transitionTimersRef = useRef<number[]>([]);
  const authStartTimeRef = useRef<number>(0);

  const clearTransitionTimers = useCallback(() => {
    transitionTimersRef.current.forEach((id) => window.clearTimeout(id));
    transitionTimersRef.current = [];
  }, []);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError("");
    const work = (async () => {
    if (session?.accessToken === "demo-ui-preview-token") {
      setDisputes([
        {
          dispute_id: "DSP-2026-1001",
          order_id: "ORD-90412",
          gateway_provider: "stripe",
          reason_code: "10.4_UNAUTHORIZED",
          reason_category: "unauthorized",
          buyer_claim: "Cardholder claims transaction was unauthorized and never used the product.",
          claimed_amount: 489.0,
          currency: "INR",
          status: "packet_ready",
          contradiction_score: 92,
          risk_level: "HIGH_CONTRADICTION",
          recommended_action: "SUBMIT_REPRESENTMENT",
          proof_flags: [
            {
              rule_id: "AUTH_3DS_OTP_VERIFIED",
              category: "authentication",
              severity: "critical",
              contradicts_claim: true,
              weight: 30,
              summary: "3DS2 and OTP verified on trusted checkout session.",
              evidence_refs: ["auth.three_ds_status", "auth.otp_verified"],
            },
          ],
          collected_evidence: {
            telemetry: {
              checkout_ip: "73.162.x.x",
              checkout_location: "Austin, TX, US",
              device_fingerprint: "fp_macbook_pro_99a1c",
              ip_matches_history: true,
              device_matches_history: true,
            },
            authentication: { otp_verified: true, three_ds_status: "3ds2_verified", avs_result: "full_match", cvv_match: true },
            fulfillment: { courier_name: "UPS Express", tracking_number: "1Z999AA10123456784", delivery_status: "delivered" },
            post_purchase_logs: [],
          },
          rebuttal_narrative: "Demo UI preview: Strong contradiction verified via 3DS2, OTP, and historical device match.",
          rebuttal_source: "deterministic_grounded",
          agent_trace: [],
          packet_manifest: {},
          uploaded_evidence: [],
          disputed_at: new Date().toISOString(),
          updated_at: new Date().toISOString(),
          customer_name: "Marcus Vance",
          product_name: "ProStudio Audio Interface + Cloud DAW License",
        },
      ]);
      setGateways([]);
      setOrders([
        {
          order_id: "ORD-90412",
          gateway_id: "stripe",
          customer_id: "CUST-1001",
          customer_name: "Marcus Vance",
          customer_email: "marcus.vance@studio-mail.io",
          amount: 489,
          currency: "INR",
          product_name: "ProStudio Audio Interface + Cloud DAW License",
          product_type: "digital_and_physical",
          checkout_ip: "73.162.44.19",
          checkout_location: "Bengaluru, IN",
          device_fingerprint: "fp_macbook_pro_99a1c",
          historical_ips: ["73.162.44.19"],
          historical_devices: ["fp_macbook_pro_99a1c"],
          otp_verified: true,
          three_ds_status: "3ds2_verified",
          avs_result: "full_match",
          cvv_match: true,
          shipping_address: "42 Indiranagar 100ft Rd, Bengaluru",
          courier_name: "UPS Express",
          tracking_number: "1Z999AA10123456784",
          delivery_status: "delivered",
          delivered_at: new Date(Date.now() - 86400 * 1000 * 3).toISOString(),
          delivery_proof: { signed_by: "M. Vance" },
          post_purchase_logs: [],
          purchased_at: new Date(Date.now() - 86400 * 1000 * 5).toISOString(),
        },
        {
          order_id: "ORD-90488",
          gateway_id: "razorpay",
          customer_id: "CUST-1002",
          customer_name: "Elena Rostova",
          customer_email: "elena.rostova@workmail.in",
          amount: 1249.5,
          currency: "INR",
          product_name: "AeroBook 14 Ultralight Workstation",
          product_type: "physical",
          checkout_ip: "104.28.191.12",
          checkout_location: "Mumbai, IN",
          device_fingerprint: "fp_win11_edge_77d4",
          historical_ips: ["104.28.191.12"],
          historical_devices: ["fp_win11_edge_77d4"],
          otp_verified: true,
          three_ds_status: "challenge_pass",
          avs_result: "full_match",
          cvv_match: true,
          shipping_address: "18 Bandra West, Mumbai",
          courier_name: "FedEx Priority",
          tracking_number: "774920184920",
          delivery_status: "delivered",
          delivered_at: new Date(Date.now() - 86400 * 1000 * 2).toISOString(),
          delivery_proof: { signed_by: "E. Rostova" },
          post_purchase_logs: [
            {
              timestamp: new Date(Date.now() - 86400 * 1000).toISOString(),
              event_type: "portal_login",
              detail: "Warranty registration completed from 104.28.191.12",
            },
          ],
          purchased_at: new Date(Date.now() - 86400 * 1000 * 4).toISOString(),
        },
        {
          order_id: "ORD-90531",
          gateway_id: "mock",
          customer_id: "CUST-1003",
          customer_name: "Devon Mercer",
          customer_email: "devon.mercer@proton.me",
          amount: 329,
          currency: "INR",
          product_name: "Noise-Canceling Studio Headphones",
          product_type: "physical",
          checkout_ip: "185.220.101.45",
          checkout_location: "Delhi, IN",
          device_fingerprint: "fp_unknown_linux_01x",
          historical_ips: [],
          historical_devices: [],
          otp_verified: false,
          three_ds_status: "not_enrolled",
          avs_result: "unavailable",
          cvv_match: true,
          shipping_address: "9 Connaught Place, New Delhi",
          courier_name: "DHL",
          tracking_number: "DHL-551029384",
          delivery_status: "in_transit",
          delivered_at: null,
          delivery_proof: {},
          post_purchase_logs: [],
          purchased_at: new Date(Date.now() - 86400 * 1000 * 1).toISOString(),
        },
      ]);
      setLoading(false);
      return;
    }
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
    })();

    loadPromiseRef.current = work;
    return work;
  }, [session?.accessToken]);

  const handleAuthStart = useCallback(() => {
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduced) return;

    clearTransitionTimers();
    authStartTimeRef.current = performance.now();
    setViewState("scrolling_to_dashboard");
    setTrackIndex(1);
  }, [clearTransitionTimers]);

  const handleAuthError = useCallback(() => {
    clearTransitionTimers();
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduced) {
      setTrackIndex(0);
      setViewState("login");
      return;
    }

    setTrackIndex(0);
    setViewState("scrolling_to_login");
    transitionTimersRef.current.push(
      window.setTimeout(() => {
        setViewState("login");
      }, 950)
    );
  }, [clearTransitionTimers]);

  const handleLogin = (newSession: MerchantSession, remember: boolean) => {
    try {
      const serialized = JSON.stringify(newSession);
      if (remember) {
        window.localStorage.setItem(SESSION_STORAGE_KEY, serialized);
        window.sessionStorage.removeItem(SESSION_STORAGE_KEY);
      } else {
        window.sessionStorage.setItem(SESSION_STORAGE_KEY, serialized);
        window.localStorage.removeItem(SESSION_STORAGE_KEY);
      }
    } catch {
      // ignore storage errors
    }
    setAuthToken(newSession.accessToken);
    setSession(newSession);

    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduced) {
      setTrackIndex(2);
      setViewState("dashboard");
      return;
    }

    clearTransitionTimers();
    if (viewState !== "scrolling_to_dashboard") {
      authStartTimeRef.current = performance.now();
      setViewState("scrolling_to_dashboard");
      setTrackIndex(1);
    }

    const elapsed = authStartTimeRef.current ? performance.now() - authStartTimeRef.current : 0;
    const remainingMs = Math.max(250, 1550 - elapsed);

    // Stage 2: Wait for remaining parcel-box showcase AND data load (capped at 3200ms)
    const minHold = new Promise<void>((r) => {
      transitionTimersRef.current.push(window.setTimeout(r, remainingMs));
    });
    const maxCap = new Promise<void>((r) => {
      transitionTimersRef.current.push(window.setTimeout(r, 3200));
    });
    const dataReady = new Promise<void>((r) => {
      window.setTimeout(() => {
        Promise.race([loadPromiseRef.current ?? Promise.resolve(), maxCap]).then(() => r());
      }, 40);
    });

    Promise.all([minHold, dataReady]).then(() => {
      setTrackIndex(2);
      transitionTimersRef.current.push(
        window.setTimeout(() => {
          window.scrollTo({ top: 0 });
          setViewState("dashboard");
        }, 950)
      );
    });
  };

  const handleLogout = () => {
    clearTransitionTimers();
    try {
      window.localStorage.removeItem(SESSION_STORAGE_KEY);
      window.sessionStorage.removeItem(SESSION_STORAGE_KEY);
    } catch {
      // ignore storage errors
    }
    setAuthToken(null);
    setSelectedDispute(null);
    setSimulatorOpen(false);
    setMobileMenuOpen(false);

    const clearAll = () => {
      setDisputes([]);
      setGateways([]);
      setOrders([]);
      setError("");
      setTab("disputes");
      setSimulatorOrder(null);
      setSession(null);
    };

    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduced) {
      clearAll();
      setTrackIndex(0);
      setViewState("login");
      return;
    }

    window.scrollTo({ top: 0 });
    setTrackIndex(2);
    setViewState("scrolling_to_login");
    window.requestAnimationFrame(() => {
      window.requestAnimationFrame(() => {
        setTrackIndex(0);
      });
    });
    transitionTimersRef.current.push(
      window.setTimeout(() => {
        clearAll();
        setViewState("login");
      }, 1150)
    );
  };

  useEffect(() => clearTransitionTimers, [clearTransitionTimers]);

  useEffect(() => {
    return () => {
      if (tabTimerRef.current !== null) window.clearTimeout(tabTimerRef.current);
    };
  }, []);

  const handleSelectTab = useCallback(
    (next: Tab) => {
      if (next === tab) return;

      const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      if (reduced) {
        setExitingTab(null);
        setTabDirection(null);
        setTab(next);
        return;
      }

      if (tabTimerRef.current !== null) {
        window.clearTimeout(tabTimerRef.current);
      }

      const order: Tab[] = ["disputes", "gateways", "accounts", "analytics"];
      const direction: "forward" | "backward" =
        order.indexOf(next) > order.indexOf(tab) ? "forward" : "backward";

      setExitingTab({ tab, direction });
      setTabDirection(direction);
      setTab(next);

      if (leftPaneRef.current && leftPaneRef.current.scrollTop > 220) {
        leftPaneRef.current.scrollTo({ top: 0, behavior: "smooth" });
      } else if (window.scrollY > 220) {
        window.scrollTo({ top: 0, behavior: "smooth" });
      }

      tabTimerRef.current = window.setTimeout(() => {
        setExitingTab(null);
        tabTimerRef.current = null;
      }, 650);
    },
    [tab]
  );

  const activeNavTab = tab;

  useEffect(() => {
    setUnauthorizedHandler(() => {
      try {
        window.localStorage.removeItem(SESSION_STORAGE_KEY);
        window.sessionStorage.removeItem(SESSION_STORAGE_KEY);
      } catch {
        // ignore storage errors
      }
      setAuthToken(null);
      setSession(null);
      setViewState("login");
    });
    return () => setUnauthorizedHandler(null);
  }, []);

  useEffect(() => {
    if (session && viewState !== "login" && viewState !== "scrolling_to_login") {
      setAuthToken(session.accessToken);
      loadAll();
    }
    // Only re-fetch when the authenticated session changes, not on intermediate transition states
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [session?.accessToken, loadAll]);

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
    handleSelectTab("disputes");
    openInspect(created);
  };

  const handleDisputeUpdated = (updated: DisputeCase) => {
    setDisputes((prev) => prev.map((d) => (d.dispute_id === updated.dispute_id ? updated : d)));
    setSelectedDispute(updated);
  };

  const dashboardContent = (
    <div className="relative min-h-screen bg-[#0c0302] text-[#F2E3E0]">
      {/* Full-height Vertical Hairline Rails */}
      <div className="pointer-events-none fixed inset-0 z-10 hidden justify-center lg:flex" aria-hidden="true">
        <div className="relative h-full w-full max-w-[1320px] border-x border-[var(--hair)]">
          <BorderParcelTruck edge="left" />
          <BorderParcelTruck edge="right" />
        </div>
      </div>

      {/* Fixed BusyBox-Style Header */}
      <header className="sticky top-0 z-30 border-b border-[var(--hair)] bg-[#0c0302]/85 backdrop-blur-md">
        <div className="mx-auto flex h-[74px] max-w-[1320px] items-center justify-between gap-4 px-5 lg:px-10">
          <div className="flex items-center gap-3.5">
            <img
              src="/favicon.svg"
              alt="Factum parcel emblem"
              width={46}
              height={46}
              className="h-[46px] w-[46px] shrink-0"
            />
            <span className="parisienne-regular text-4xl leading-none text-[#F2E3E0]">
              Factum<sup className="ml-0.5 font-sans text-xs opacity-70">®</sup>
            </span>
          </div>

          <nav className="hidden items-center gap-2.5 text-xs lg:flex" aria-label="Primary Navigation">
            <button
              onClick={() => handleSelectTab("disputes")}
              aria-current={activeNavTab === "disputes" ? "page" : undefined}
              className={`rounded-full border px-4 py-1.5 font-medium transition-all duration-300 ${
                activeNavTab === "disputes"
                  ? "border-[#F2E3E0] bg-[#F2E3E0] text-[#0c0302] shadow-[0_4px_16px_rgba(242,227,224,0.22)]"
                  : "border-[var(--hair)] bg-[#140503]/85 text-[#F2E3E0]/75 hover:border-[#F2E3E0]/50 hover:bg-[#1a0805] hover:text-[#F2E3E0]"
              }`}
            >
              Disputes ({disputes.length})
            </button>
            <button
              onClick={() => handleSelectTab("gateways")}
              aria-current={activeNavTab === "gateways" ? "page" : undefined}
              className={`rounded-full border px-4 py-1.5 font-medium transition-all duration-300 ${
                activeNavTab === "gateways"
                  ? "border-[#F2E3E0] bg-[#F2E3E0] text-[#0c0302] shadow-[0_4px_16px_rgba(242,227,224,0.22)]"
                  : "border-[var(--hair)] bg-[#140503]/85 text-[#F2E3E0]/75 hover:border-[#F2E3E0]/50 hover:bg-[#1a0805] hover:text-[#F2E3E0]"
              }`}
            >
              Gateways &amp; Orders ({orders.length})
            </button>
            <button
              onClick={() => handleSelectTab("accounts")}
              aria-current={activeNavTab === "accounts" ? "page" : undefined}
              className={`rounded-full border px-4 py-1.5 font-medium transition-all duration-300 ${
                activeNavTab === "accounts"
                  ? "border-[#F2E3E0] bg-[#F2E3E0] text-[#0c0302] shadow-[0_4px_16px_rgba(242,227,224,0.22)]"
                  : "border-[var(--hair)] bg-[#140503]/85 text-[#F2E3E0]/75 hover:border-[#F2E3E0]/50 hover:bg-[#1a0805] hover:text-[#F2E3E0]"
              }`}
            >
              Buyer Accounts
            </button>
            <button
              onClick={() => handleSelectTab("analytics")}
              aria-current={activeNavTab === "analytics" ? "page" : undefined}
              className={`rounded-full border px-4 py-1.5 font-medium transition-all duration-300 ${
                activeNavTab === "analytics"
                  ? "border-[#F2E3E0] bg-[#F2E3E0] text-[#0c0302] shadow-[0_4px_16px_rgba(242,227,224,0.22)]"
                  : "border-[var(--hair)] bg-[#140503]/85 text-[#F2E3E0]/75 hover:border-[#F2E3E0]/50 hover:bg-[#1a0805] hover:text-[#F2E3E0]"
              }`}
            >
              Analytics &amp; ROI
            </button>
          </nav>

          <div className="hidden items-center gap-2.5 lg:flex">
            <button
              type="button"
              onClick={() => handleSelectTab("gateways")}
              title="Active Merchant Workspace — Click to view Gateways & Orders"
              className="mr-1 flex items-center gap-2.5 rounded-full border border-[var(--hair)] bg-[#1a0805]/85 px-3.5 py-1.5 text-left transition-colors hover:border-[#F2E3E0]/50 hover:bg-[#1a0805]"
            >
              <span className="bb-live-dot h-2 w-2 shrink-0 rounded-full bg-[#F2E3E0]" aria-hidden="true" />
              <div>
                <div className="text-[11px] font-medium leading-tight text-[#F2E3E0]">
                  {session?.merchantName || "Factum Merchant"}
                </div>
                <div className="font-mono text-[10px] leading-tight text-[#F2E3E0]/55">
                  {session?.merchantId || "WORKSPACE LIVE"}
                </div>
              </div>
            </button>
            <button
              onClick={() => {
                setSimulatorOrder(null);
                setSimulatorOpen(true);
              }}
              className="bb-btn bb-btn--solid"
            >
              <Zap className="h-3.5 w-3.5" />
              <span>Simulate Dispute</span>
              <ArrowUpRight className="h-3.5 w-3.5" />
            </button>
            <button
              onClick={loadAll}
              className="border border-[var(--hair)] p-2.5 text-[#F2E3E0]/70 hover:border-[#F2E3E0] hover:text-[#F2E3E0]"
              title="Refresh data"
              aria-label="Refresh data"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            </button>
            <button
              onClick={handleLogout}
              className="border border-[var(--hair)] p-2.5 text-[#F2E3E0]/70 hover:border-[#ff4d3d]/70 hover:text-[#ff4d3d]"
              title="Sign out"
              aria-label="Sign out"
            >
              <LogOut className="h-3.5 w-3.5" />
            </button>
          </div>

          {/* Mobile Burger */}
          <button
            className="flex h-6 w-[33px] flex-col justify-center gap-[7px] lg:hidden"
            aria-label="Toggle navigation menu"
            aria-expanded={mobileMenuOpen}
            onClick={() => setMobileMenuOpen((v) => !v)}
          >
            <span className={`block h-px w-[33px] bg-[#F2E3E0] transition-transform ${mobileMenuOpen ? "translate-y-1 rotate-12" : ""}`} />
            <span className={`block h-px w-[33px] bg-[#F2E3E0] transition-transform ${mobileMenuOpen ? "-translate-y-1 -rotate-12" : ""}`} />
          </button>
        </div>
      </header>

      {/* Mobile Fullscreen Navigation */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-40 flex flex-col justify-between bg-[#0c0302] px-6 pb-10 pt-24 lg:hidden">
          <div>
            <div className="flex items-center gap-2.5 text-xs uppercase tracking-[0.14em] text-[#F2E3E0]/65">
              <span className="h-1.5 w-1.5 bg-[#F2E3E0]" />
              <span className="h-px w-2.5 bg-[#F2E3E0]/40" />
              <span>Navigation</span>
            </div>
            <div className="mt-6 flex flex-col gap-5 text-3xl font-normal tracking-[-0.03em]">
              <button
                onClick={() => {
                  handleSelectTab("disputes");
                  setMobileMenuOpen(false);
                }}
                className={`text-left ${activeNavTab === "disputes" ? "text-[#F2E3E0]" : "text-[#F2E3E0]/70"}`}
              >
                Disputes
              </button>
              <button
                onClick={() => {
                  handleSelectTab("gateways");
                  setMobileMenuOpen(false);
                }}
                className={`text-left ${activeNavTab === "gateways" ? "text-[#F2E3E0]" : "text-[#F2E3E0]/70"}`}
              >
                Gateways &amp; Orders
              </button>
              <button
                onClick={() => {
                  handleSelectTab("accounts");
                  setMobileMenuOpen(false);
                }}
                className={`text-left ${activeNavTab === "accounts" ? "text-[#F2E3E0]" : "text-[#F2E3E0]/70"}`}
              >
                Buyer Accounts
              </button>
              <button
                onClick={() => {
                  handleSelectTab("analytics");
                  setMobileMenuOpen(false);
                }}
                className={`text-left ${activeNavTab === "analytics" ? "text-[#F2E3E0]" : "text-[#F2E3E0]/70"}`}
              >
                Analytics &amp; ROI
              </button>
            </div>
          </div>
          <div className="space-y-4">
            <div className="border border-[var(--hair)] bg-[#1a0805] px-4 py-3">
              <div className="text-xs font-medium text-[#F2E3E0]">{session?.merchantName}</div>
              <div className="mt-0.5 font-mono text-[11px] text-[#F2E3E0]/55">
                {session?.email} · {session?.merchantId}
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <button
                onClick={() => {
                  setMobileMenuOpen(false);
                  setSimulatorOrder(null);
                  setSimulatorOpen(true);
                }}
                className="bb-btn bb-btn--solid w-fit"
              >
                <span>Simulate Dispute</span>
                <ArrowUpRight className="h-3.5 w-3.5" />
              </button>
              <button onClick={handleLogout} className="bb-btn w-fit">
                <LogOut className="h-3.5 w-3.5" />
                <span>Sign Out</span>
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Blueprint Hero Strip */}
      <section className="bb-smooth-bg relative overflow-x-clip border-b border-[var(--hair)] py-14">
        <StarfieldBg />
        <div className="pointer-events-none absolute inset-x-0 top-6 h-px bg-[var(--hair)]" aria-hidden="true">
          <BorderParcelTruck edge="top" />
        </div>
        <div className="relative z-10 mx-auto flex max-w-[1320px] flex-wrap items-center justify-between gap-8 px-5 lg:px-10">
          <div className="max-w-2xl">
            <div className="flex items-center gap-2.5 text-[11px] font-medium uppercase tracking-[0.14em] text-[#F2E3E0]/70">
              <span className="h-1.5 w-1.5 bg-[#F2E3E0]" />
              <span className="h-px w-2.5 bg-[#F2E3E0]/40" />
              <span>Less Fraud, More Recovery</span>
            </div>
            <h1 className="roboto-slab-hero mt-3 text-3xl leading-[1.1] tracking-[-0.02em] text-[#F2E3E0] sm:text-5xl">
              <span className="block">
                <span className="bb-kinetic-word-wrap">
                  <span className="bb-kinetic-word" style={{ animationDelay: "0.05s" }}>Chargeback</span>
                </span>{" "}
                <span className="bb-kinetic-word-wrap">
                  <span className="bb-kinetic-word" style={{ animationDelay: "0.16s" }}>Arbitration</span>
                </span>
              </span>
              <span className="mt-1 block">
                <span className="bb-kinetic-word-wrap">
                  <span className="bb-kinetic-word" style={{ animationDelay: "0.28s" }}>for</span>
                </span>{" "}
                <span className="bb-kinetic-word-wrap">
                  <span className="bb-kinetic-word bb-kinetic-shimmer" style={{ animationDelay: "0.40s" }}>
                    modern merchants
                  </span>
                </span>
              </span>
            </h1>
            <p className="mt-3 max-w-xl text-sm text-[#F2E3E0]/70">
              Deterministic contradiction scoring, LangGraph + Gemini evidence synthesis, and bank-ready PDF representment packets.
            </p>
          </div>

          {/* Rotating 3D Parcel Box (Large hero centerpiece) */}
          <ParcelCube scale={1.85} />
        </div>
      </section>

      {/* Main Content */}
      <main className="relative z-20 mx-auto max-w-[1320px] space-y-8 px-5 py-8 lg:px-10">
        {error && (
          <div className="border border-[#ff4d3d]/60 bg-[#ff4d3d]/10 px-4 py-3 text-xs text-[#ff4d3d]">
            {error} — Make sure the FastAPI backend is running on <code className="font-mono">localhost:8000</code>.
          </div>
        )}

        {/* 3D Evidence-Box KPI Strip */}
        <section className="grid grid-cols-1 gap-6 pt-3 pr-3 sm:grid-cols-2 lg:grid-cols-4">
          <Card3DBox delayMs={0}>
            <div className="text-[11px] uppercase tracking-[0.14em] text-[#F2E3E0]/60">01 / Disputed Volume</div>
            <div className="mt-2 font-mono text-2xl font-light tabular-nums text-[#F2E3E0]">
              ₹
              <AnimatedNumber
                value={stats.totalAmount}
                formatter={(v) =>
                  v.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })
                }
              />
            </div>
            <div className="mt-1 text-[11px] text-[#F2E3E0]/50">{disputes.length} active chargeback case(s)</div>
          </Card3DBox>

          <Card3DBox delayMs={80}>
            <div className="text-[11px] uppercase tracking-[0.14em] text-[#F2E3E0]/60">02 / Contradictions</div>
            <div className="mt-2 font-mono text-2xl font-light tabular-nums text-[#F2E3E0]">
              <AnimatedNumber value={stats.highContradiction} />
            </div>
            <div className="mt-1 text-[11px] text-[#F2E3E0]/50">Score &ge; 70 (Ready to contest)</div>
          </Card3DBox>

          <Card3DBox delayMs={160}>
            <div className="text-[11px] uppercase tracking-[0.14em] text-[#F2E3E0]/60">03 / Avg Score</div>
            <div className="mt-2 font-mono text-2xl font-light tabular-nums text-[#F2E3E0]">
              <AnimatedNumber value={stats.avgScore} />{" "}
              <span className="text-sm text-[#F2E3E0]/45">/ 100</span>
            </div>
            <div className="mt-1 text-[11px] text-[#F2E3E0]/50">Deterministic rule engine</div>
          </Card3DBox>

          <Card3DBox delayMs={240}>
            <div className="text-[11px] uppercase tracking-[0.14em] text-[#F2E3E0]/60">04 / Ready Packets</div>
            <div className="mt-2 font-mono text-2xl font-light tabular-nums text-[#F2E3E0]">
              <AnimatedNumber value={stats.readyPackets} />
            </div>
            <div className="mt-1 text-[11px] text-[#F2E3E0]/50">Bank-ready PDF &amp; JSON exports</div>
          </Card3DBox>
        </section>

        <div className="relative min-h-[420px]">
          {exitingTab && (
            <div
              key={`exit-${exitingTab.tab}`}
              className={`pointer-events-none absolute inset-x-0 top-0 z-10 ${
                exitingTab.direction === "forward" ? "bb-tab-exit-forward" : "bb-tab-exit-backward"
              }`}
              aria-hidden="true"
            >
              {exitingTab.tab === "disputes" ? (
                <DisputeQueue
                  disputes={disputes}
                  selectedId={selectedDispute?.dispute_id || null}
                  onSelect={() => {}}
                />
              ) : exitingTab.tab === "gateways" ? (
                <GatewayOrderMonitor
                  gateways={gateways}
                  orders={orders}
                  onGatewayConnected={() => {}}
                  onSimulateForOrder={() => {}}
                />
              ) : exitingTab.tab === "accounts" ? (
                <BuyerAccountsTab
                  orders={orders}
                  disputes={disputes}
                  onInspectDispute={() => {}}
                />
              ) : (
                <AnalyticsDashboard />
              )}
            </div>
          )}

          <div
            key={`active-${tab}`}
            className={
              tabDirection
                ? tabDirection === "forward"
                  ? "bb-tab-enter-forward"
                  : "bb-tab-enter-backward"
                : undefined
            }
          >
            {tab === "disputes" ? (
              <DisputeQueue
                disputes={disputes}
                selectedId={selectedDispute?.dispute_id || null}
                onSelect={openInspect}
              />
            ) : tab === "gateways" ? (
              <GatewayOrderMonitor
                gateways={gateways}
                orders={orders}
                onGatewayConnected={(gw) => setGateways((prev) => [gw, ...prev])}
                onSimulateForOrder={(order) => {
                  setSimulatorOrder(order);
                  setSimulatorOpen(true);
                }}
              />
            ) : tab === "accounts" ? (
              <BuyerAccountsTab
                orders={orders}
                disputes={disputes}
                onInspectDispute={openInspect}
              />
            ) : (
              <AnalyticsDashboard />
            )}
          </div>
        </div>
      </main>

      {/* Footer */}
      <footer className="relative z-20 mt-12 overflow-x-clip border-t border-[var(--hair)] py-8">
        <BorderParcelTruck edge="bottom" />
        <div className="mx-auto flex max-w-[1320px] flex-wrap items-center justify-between gap-4 px-5 text-xs text-[#F2E3E0]/55 lg:px-10">
          <span>Factum® — Friendly-Fraud &amp; Chargeback Arbitrator</span>
        </div>
      </footer>

      <WebhookSimulatorModal
        open={simulatorOpen}
        orders={orders}
        initialOrder={simulatorOrder}
        onClose={() => setSimulatorOpen(false)}
        onSimulated={handleSimulated}
      />
    </div>
  );

  if (viewState === "dashboard") {
    return (
      <>
        <CustomCursor />
        <div
          ref={horizontalRef}
          className={`flex h-[100dvh] w-full overscroll-x-contain bg-[#0c0302] ${
            selectedDispute
              ? "overflow-x-auto overflow-y-hidden"
              : "overflow-hidden"
          }`}
        >
          {/* Left Page: Main Merchant Command Center */}
          <div
            ref={leftPaneRef}
            className="relative h-[100dvh] w-full shrink-0 overflow-y-auto overflow-x-hidden"
          >
            {dashboardContent}
          </div>

          {/* Right Page: Horizontally Scrollable Dispute Inspect View */}
          {selectedDispute && (
            <div className="h-[100dvh] w-full shrink-0 overflow-y-auto overflow-x-hidden">
              <DisputeDetailDrawer
                mode="page"
                dispute={selectedDispute}
                onBack={scrollToDashboard}
                onClose={closeInspect}
                onUpdated={handleDisputeUpdated}
              />
            </div>
          )}
        </div>
      </>
    );
  }

  return (
    <>
      <CustomCursor />
      <div className="h-screen w-full overflow-hidden bg-[#0c0302]">
        <div
          className="bb-scroll-track w-full"
          style={{
            transform: `translate3d(0, -${trackIndex * 100}vh, 0)`,
            transition: "transform 950ms cubic-bezier(0.22, 1, 0.36, 1)",
          }}
        >
          <div className="bb-scroll-pane">
            <LoginPage
              onLogin={handleLogin}
              onAuthStart={handleAuthStart}
              onAuthError={handleAuthError}
            />
          </div>
          <div className="bb-scroll-pane">
            <LoadingScreen merchantName={session?.merchantName} dataReady={!loading} />
          </div>
          <div className="bb-scroll-pane">
            {dashboardContent}
          </div>
        </div>
      </div>
    </>
  );
}
