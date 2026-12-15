import { useState } from "react";
import { ArrowUpRight, Eye, EyeOff, Lock, Mail, ShieldCheck, Terminal } from "lucide-react";
import { BorderParcelTruck } from "./BorderParcelTruck";
import { ParcelCube } from "./ParcelCube";
import { StarfieldBg } from "./StarfieldBg";
import { api } from "../services/api";
import type { AuthTokenResponse, MerchantSession } from "../types";

interface LoginPageProps {
  onLogin: (session: MerchantSession, remember: boolean) => void;
  onAuthStart?: () => void;
  onAuthError?: () => void;
}

function deriveMerchantFromEmail(email: string): { merchantName: string; merchantId: string } {
  const normalized = email.trim().toLowerCase();
  const domainPart = normalized.split("@")[1] || "merchant.io";
  const baseName = domainPart.split(".")[0] || "merchant";
  const formatted = baseName
    .replace(/[-_]+/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
  const rawHash = Array.from(normalized).reduce((acc, ch) => (acc * 31 + ch.charCodeAt(0)) >>> 0, 1000);
  const hash = 1000 + (rawHash % 9000);
  return {
    merchantName: `${formatted} Commerce`,
    merchantId: `MRC-${hash}-US`,
  };
}

export function LoginPage({ onLogin, onAuthStart, onAuthError }: LoginPageProps) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [merchantName, setMerchantName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [remember, setRemember] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [recoveryOpen, setRecoveryOpen] = useState(false);
  const [tilt, setTilt] = useState({ rx: 3, ry: -5 });
  const [spot, setSpot] = useState({ x: "50%", y: "50%" });

  const handleCardMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - rect.left) / rect.width) * 100;
    const py = ((e.clientY - rect.top) / rect.height) * 100;
    const nx = (e.clientX - rect.left) / rect.width - 0.5;
    const ny = (e.clientY - rect.top) / rect.height - 0.5;
    setSpot({ x: `${px.toFixed(1)}%`, y: `${py.toFixed(1)}%` });
    setTilt({
      rx: Number((-ny * 6).toFixed(2)),
      ry: Number((nx * 8).toFixed(2)),
    });
  };

  const resetCardTilt = () => setTilt({ rx: 3, ry: -5 });

  const toSession = (
    res: AuthTokenResponse,
    gatewayProvider?: "stripe" | "razorpay" | "direct"
  ): MerchantSession => ({
    email: res.user.email,
    merchantName: res.user.merchant_name,
    merchantId: res.user.merchant_id,
    role: res.user.role,
    accessToken: res.access_token,
    refreshToken: res.refresh_token,
    gatewayProvider,
    authenticatedAt: new Date().toISOString(),
  });

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");

    const trimmedEmail = email.trim();
    if (!trimmedEmail || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmedEmail)) {
      setError("Enter a valid merchant work email address.");
      return;
    }
    if (password.length < 6) {
      setError("Password must be at least 6 characters.");
      return;
    }

    setSubmitting(true);
    onAuthStart?.();
    try {
      const derived = deriveMerchantFromEmail(trimmedEmail);
      const res =
        mode === "register"
          ? await api.register({
              email: trimmedEmail,
              password,
              merchant_name: merchantName.trim() || derived.merchantName,
            })
          : await api.login(trimmedEmail, password);
      onLogin(toSession(res, "direct"), remember);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
      setSubmitting(false);
      onAuthError?.();
    }
  };

  const handleDemoLogin = async () => {
    setError("");
    setSubmitting(true);
    onAuthStart?.();
    try {
      const res = await api.login("ops@factum-merchant.io", "factum-demo-2026");
      onLogin(toSession(res, "direct"), remember);
    } catch {
      // Allow entering the Demo Merchant Workspace for UI enhancement even when the backend is offline
      onLogin(
        {
          email: "ops@factum-merchant.io",
          merchantName: "Factum Demo Store",
          merchantId: "merch_default",
          role: "Lead Risk Officer (UI Demo)",
          accessToken: "demo-ui-preview-token",
          gatewayProvider: "direct",
          authenticatedAt: new Date().toISOString(),
        },
        remember
      );
    }
  };

  const handleGatewayLogin = async (provider: "stripe" | "razorpay") => {
    setError("");
    setSubmitting(true);
    onAuthStart?.();
    try {
      const emailForProvider =
        provider === "stripe" ? "billing@stripe-merchant.io" : "ops@razorpay-merchant.in";
      const res = await api.login(emailForProvider, "factum-demo-2026");
      onLogin(toSession(res, provider), remember);
    } catch {
      onLogin(
        provider === "stripe"
          ? {
              email: "billing@stripe-merchant.io",
              merchantName: "Stripe US Merchant",
              merchantId: "acct_1Factum9823",
              role: "Stripe Connected",
              accessToken: "demo-ui-preview-token",
              gatewayProvider: "stripe",
              authenticatedAt: new Date().toISOString(),
            }
          : {
              email: "ops@razorpay-merchant.in",
              merchantName: "Razorpay Merchant IN",
              merchantId: "merch_RzpFactum01",
              role: "Razorpay Connected",
              accessToken: "demo-ui-preview-token",
              gatewayProvider: "razorpay",
              authenticatedAt: new Date().toISOString(),
            },
        remember
      );
    }
  };

  return (
    <div className="relative flex min-h-screen flex-col bg-[#0c0302] text-[#F2E3E0]">
      {/* Full-height Vertical Hairline Rails */}
      <div className="pointer-events-none fixed inset-0 z-10 hidden justify-center lg:flex" aria-hidden="true">
        <div className="relative h-full w-full max-w-[1320px] border-x border-[var(--hair)]">
          <BorderParcelTruck edge="left" />
          <BorderParcelTruck edge="right" />
        </div>
      </div>

      {/* Main Split Blueprint Surface */}
      <main className="bb-smooth-bg relative flex flex-1 items-center overflow-x-hidden py-10 lg:py-14">
        <StarfieldBg />
        <div className="pointer-events-none absolute inset-x-0 top-12 hidden h-px bg-[var(--hair)] lg:block" aria-hidden="true">
          <BorderParcelTruck edge="top" />
        </div>

        <div className="relative z-20 mx-auto grid w-full max-w-[1320px] grid-cols-1 items-center gap-10 px-5 lg:grid-cols-12 lg:gap-12 lg:px-10">
          {/* Left Column: Blueprint Brand & Capabilities */}
          <section className="space-y-6 lg:col-span-7">
            <div>
              <div className="parisienne-regular mb-5 text-[5.5rem] leading-none text-[#F2E3E0] sm:text-[7.5rem] lg:text-[9.5rem]">
                {[
                  { ch: "F", dur: "4.3s", delay: "0.4s" },
                  { ch: "a", dur: "5.9s", delay: "2.1s" },
                  { ch: "c", dur: "3.7s", delay: "1.1s" },
                  { ch: "t", dur: "6.7s", delay: "3.4s" },
                  { ch: "u", dur: "4.9s", delay: "0.9s" },
                  { ch: "m", dur: "5.3s", delay: "2.7s" },
                ].map((item) => (
                  <span
                    key={item.ch}
                    className="bb-letter-flicker"
                    style={{ animationDuration: item.dur, animationDelay: item.delay }}
                  >
                    {item.ch}
                  </span>
                ))}
                <sup className="ml-1 font-sans text-xl align-top opacity-65">®</sup>
              </div>

              <h1 className="mt-2 text-3xl font-light leading-[1.06] tracking-[-0.03em] text-[#F2E3E0] sm:text-5xl">
                Evidence-First
                <br />
                Chargeback Defense
              </h1>

              <p className="mt-4 max-w-xl text-sm leading-relaxed text-[#F2E3E0]/70">
                Authenticate into your Factum® workspace to inspect live dispute queues, run deterministic
                contradiction scoring, and export bank-ready representment packets.
              </p>
            </div>

            {/* Cube + Blueprint Spec Cards */}
            <div className="flex flex-col gap-6 pt-4 sm:flex-row sm:items-center lg:pt-8">
              <div className="shrink-0">
                <ParcelCube />
              </div>

              <div className="grid flex-1 gap-2 sm:max-w-[73%] sm:grid-cols-3">
                <div className="bb-card bb-spotlight bb-animate-fade-up px-2.5 py-2 transition-transform duration-200 hover:-translate-y-0.5" style={{ animationDelay: "60ms" }}>
                  <i className="bb-corner bb-corner--tl" aria-hidden="true" />
                  <i className="bb-corner bb-corner--tr" aria-hidden="true" />
                  <i className="bb-corner bb-corner--bl" aria-hidden="true" />
                  <i className="bb-corner bb-corner--br" aria-hidden="true" />
                  <div className="text-[9px] uppercase tracking-[0.12em] text-[#F2E3E0]/55">01 / Scoring</div>
                  <div className="mt-1 font-mono text-[11px] text-[#F2E3E0]">0–100 Rule Engine</div>
                </div>

                <div className="bb-card bb-spotlight bb-animate-fade-up px-2.5 py-2 transition-transform duration-200 hover:-translate-y-0.5" style={{ animationDelay: "140ms" }}>
                  <i className="bb-corner bb-corner--tl" aria-hidden="true" />
                  <i className="bb-corner bb-corner--tr" aria-hidden="true" />
                  <i className="bb-corner bb-corner--bl" aria-hidden="true" />
                  <i className="bb-corner bb-corner--br" aria-hidden="true" />
                  <div className="text-[9px] uppercase tracking-[0.12em] text-[#F2E3E0]/55">02 / Gateways</div>
                  <div className="mt-1 font-mono text-[11px] text-[#F2E3E0]">Stripe · Adyen · RZP</div>
                </div>

                <div className="bb-card bb-spotlight bb-animate-fade-up px-2.5 py-2 transition-transform duration-200 hover:-translate-y-0.5" style={{ animationDelay: "220ms" }}>
                  <i className="bb-corner bb-corner--tl" aria-hidden="true" />
                  <i className="bb-corner bb-corner--tr" aria-hidden="true" />
                  <i className="bb-corner bb-corner--bl" aria-hidden="true" />
                  <i className="bb-corner bb-corner--br" aria-hidden="true" />
                  <div className="text-[9px] uppercase tracking-[0.12em] text-[#F2E3E0]/55">03 / Packets</div>
                  <div className="mt-1 font-mono text-[11px] text-[#F2E3E0]">PDF &amp; JSON Export</div>
                </div>
              </div>
            </div>
          </section>

          {/* Right Column: 3D Corner-Bracket Evidence Box Login Card */}
          <section className="bb-3d-stage bb-animate-fade-up lg:col-span-5 lg:pr-6" style={{ animationDelay: "120ms" }}>
            <div
              className="bb-card bb-3d-box bb-spotlight"
              style={
                {
                  transform: `rotateX(${tilt.rx}deg) rotateY(${tilt.ry}deg)`,
                  "--mx": spot.x,
                  "--my": spot.y,
                } as React.CSSProperties
              }
              onMouseMove={handleCardMouseMove}
              onMouseLeave={resetCardTilt}
            >
              {/* 3D Extruded Top Lid & Right Wall */}
              <div className="bb-3d-box__top" aria-hidden="true">
                <div className="mx-auto h-full w-16 border-x border-[#F2E3E0]/35 bg-[#F2E3E0]/14" />
              </div>
              <div className="bb-3d-box__side" aria-hidden="true">
                <span className="bb-3d-box__side-label">FACTUM // EVIDENCE VAULT</span>
              </div>

              <div className="relative bg-[#1a0805]/92 backdrop-blur-sm">
              {/* Top Packing Tape Flap */}
              <div
                className="pointer-events-none absolute top-0 left-1/2 h-4 w-16 -translate-x-1/2 border-x border-b border-[#F2E3E0]/40 bg-[#F2E3E0]/12"
                aria-hidden="true"
              />
              {/* Dotted Blueprint Card Header */}
              <div className="bb-dots flex items-center justify-between border-b border-[var(--hair)] px-6 py-4">
                <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-[0.14em] text-[#F2E3E0]">
                  <ShieldCheck className="h-4 w-4 text-[#F2E3E0]/80" />
                  <span>Evidence Vault // {mode === "login" ? "Sign In" : "Register"}</span>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    setMode((m) => (m === "login" ? "register" : "login"));
                    setError("");
                  }}
                  className="text-[11px] uppercase tracking-[0.1em] text-[#F2E3E0]/70 underline-offset-4 hover:text-[#F2E3E0] hover:underline"
                >
                  {mode === "login" ? "Create account" : "Back to sign in"}
                </button>
              </div>

              <form onSubmit={handleSubmit} noValidate className="space-y-4 p-6">
                {mode === "register" && (
                  <div>
                    <label
                      htmlFor="merchant-name"
                      className="block text-[11px] uppercase tracking-[0.12em] text-[#F2E3E0]/65"
                    >
                      Merchant Store Name
                    </label>
                    <input
                      id="merchant-name"
                      type="text"
                      value={merchantName}
                      onChange={(e) => setMerchantName(e.target.value)}
                      placeholder="Acme Commerce Inc."
                      className="bb-3d-input mt-1.5 w-full border border-[var(--hair)] bg-[#0c0302] px-3 py-2.5 text-sm text-[#F2E3E0] placeholder:text-[#F2E3E0]/35 focus:border-[#F2E3E0]/60 focus:outline-none"
                    />
                  </div>
                )}
                <div>
                  <label
                    htmlFor="merchant-email"
                    className="block text-[11px] uppercase tracking-[0.12em] text-[#F2E3E0]/65"
                  >
                    Merchant Work Email
                  </label>
                  <div className="relative mt-1.5">
                    <Mail className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#F2E3E0]/45" />
                    <input
                      id="merchant-email"
                      type="email"
                      autoComplete="email"
                      value={email}
                      onChange={(e) => {
                        setEmail(e.target.value);
                        if (error) setError("");
                      }}
                      placeholder="ops@yourstore.com"
                      className="bb-3d-input w-full border border-[var(--hair)] bg-[#0c0302] py-2.5 pl-9 pr-3 text-sm text-[#F2E3E0] placeholder:text-[#F2E3E0]/35 focus:border-[#F2E3E0]/60 focus:outline-none"
                      required
                    />
                  </div>
                </div>

                <div>
                  <label
                    htmlFor="merchant-password"
                    className="block text-[11px] uppercase tracking-[0.12em] text-[#F2E3E0]/65"
                  >
                    Password
                  </label>
                  <div className="relative mt-1.5">
                    <Lock className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[#F2E3E0]/45" />
                    <input
                      id="merchant-password"
                      type={showPassword ? "text" : "password"}
                      autoComplete="current-password"
                      value={password}
                      onChange={(e) => {
                        setPassword(e.target.value);
                        if (error) setError("");
                      }}
                      placeholder="••••••••••••"
                      className="bb-3d-input w-full border border-[var(--hair)] bg-[#0c0302] py-2.5 pl-9 pr-10 text-sm text-[#F2E3E0] placeholder:text-[#F2E3E0]/35 focus:border-[#F2E3E0]/60 focus:outline-none"
                      required
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword((v) => !v)}
                      className="absolute right-2.5 top-1/2 -translate-y-1/2 p-1 text-[#F2E3E0]/50 hover:text-[#F2E3E0]"
                      aria-label={showPassword ? "Hide password" : "Show password"}
                    >
                      {showPassword ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
                    </button>
                  </div>
                </div>

                <div className="flex items-center justify-between pt-0.5 text-xs">
                  <label className="flex cursor-pointer items-center gap-2 text-[#F2E3E0]/70 hover:text-[#F2E3E0]">
                    <input
                      type="checkbox"
                      checked={remember}
                      onChange={(e) => setRemember(e.target.checked)}
                      className="h-3.5 w-3.5 accent-[#F2E3E0]"
                    />
                    <span>Remember this terminal</span>
                  </label>

                  <button
                    type="button"
                    aria-expanded={recoveryOpen}
                    onClick={() => setRecoveryOpen((v) => !v)}
                    className="text-[#F2E3E0]/65 underline decoration-[#F2E3E0]/30 underline-offset-4 hover:text-[#F2E3E0]"
                  >
                    Forgot password?
                  </button>
                </div>

                {recoveryOpen && (
                  <div className="border border-[var(--hair)] bg-[#0c0302]/80 px-3.5 py-2.5 text-[11px] leading-relaxed text-[#F2E3E0]/75">
                    Contact your workspace administrator to rotate your merchant credentials, or launch the{" "}
                    <span className="font-mono text-[#F2E3E0]">Demo Merchant Workspace</span> below.
                  </div>
                )}

                {error && (
                  <div
                    role="alert"
                    className="border border-[#ff4d3d]/60 bg-[#ff4d3d]/10 px-3.5 py-2.5 text-xs text-[#ff4d3d]"
                  >
                    {error}
                  </div>
                )}

                <button
                  type="submit"
                  disabled={submitting}
                  className="bb-btn bb-btn--solid bb-3d-btn-raise w-full justify-center disabled:pointer-events-none disabled:opacity-60"
                >
                  <span>{submitting ? "Authenticating..." : "Sign In to Factum"}</span>
                  <ArrowUpRight className="h-3.5 w-3.5" />
                </button>

                <div className="relative flex items-center py-1">
                  <div className="flex-grow border-t border-[var(--hair)]" />
                  <span className="mx-3 font-mono text-[10px] uppercase tracking-[0.14em] text-[#F2E3E0]/45">
                    GATEWAY SSO / DEMO
                  </span>
                  <div className="flex-grow border-t border-[var(--hair)]" />
                </div>

                <div className="grid grid-cols-2 gap-2.5">
                  <button
                    type="button"
                    disabled={submitting}
                    onClick={() => handleGatewayLogin("stripe")}
                    className="bb-btn w-full justify-center disabled:pointer-events-none disabled:opacity-60"
                  >
                    <span className="font-mono text-xs">Stripe</span>
                    <ArrowUpRight className="h-3 w-3" />
                  </button>
                  <button
                    type="button"
                    disabled={submitting}
                    onClick={() => handleGatewayLogin("razorpay")}
                    className="bb-btn w-full justify-center disabled:pointer-events-none disabled:opacity-60"
                  >
                    <span className="font-mono text-xs">Razorpay</span>
                    <ArrowUpRight className="h-3 w-3" />
                  </button>
                </div>

                <button
                  type="button"
                  disabled={submitting}
                  onClick={handleDemoLogin}
                  className="bb-btn w-full justify-center disabled:pointer-events-none disabled:opacity-60"
                >
                  <Terminal className="h-3.5 w-3.5" />
                  <span>Enter Demo Merchant Workspace</span>
                </button>
              </form>
              </div>
            </div>
          </section>
        </div>
      </main>

      {/* Footer */}
      <footer className="relative z-20 overflow-x-clip border-t border-[var(--hair)] py-6">
        <BorderParcelTruck edge="bottom" />
        <div className="mx-auto flex max-w-[1320px] flex-wrap items-center justify-between gap-4 px-5 text-xs text-[#F2E3E0]/55 lg:px-10">
          <span>Factum® — Friendly-Fraud &amp; Chargeback Arbitrator</span>
        </div>
      </footer>
    </div>
  );
}
