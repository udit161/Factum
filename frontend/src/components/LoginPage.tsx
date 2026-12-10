import { useEffect, useState } from "react";
import { ArrowUpRight, Eye, EyeOff, Lock, Mail, Package, ShieldCheck, Terminal } from "lucide-react";
import { ParcelCube } from "./ParcelCube";
import type { MerchantSession } from "../types";

interface LoginPageProps {
  onLogin: (session: MerchantSession, remember: boolean) => void;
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

export function LoginPage({ onLogin }: LoginPageProps) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [remember, setRemember] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [recoveryOpen, setRecoveryOpen] = useState(false);
  const [isParcelMode, setIsParcelMode] = useState(false);
  const [isInteracting, setIsInteracting] = useState(false);

  // Periodically transform into the Parcel Delivery Package view (0.2s transition)
  // and pause immediately whenever the merchant hovers or types in the form.
  useEffect(() => {
    if (isInteracting || email.length > 0 || password.length > 0 || submitting) {
      setIsParcelMode(false);
      return;
    }
    const timer = window.setInterval(() => {
      setIsParcelMode((prev) => !prev);
    }, 2400);
    return () => window.clearInterval(timer);
  }, [isInteracting, email, password, submitting]);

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
    // Brief deterministic transition so button state is perceptible
    await new Promise((r) => setTimeout(r, 220));

    const { merchantName, merchantId } = deriveMerchantFromEmail(trimmedEmail);
    onLogin(
      {
        email: trimmedEmail,
        merchantName,
        merchantId,
        role: "Merchant Arbitrator",
        authenticatedAt: new Date().toISOString(),
      },
      remember
    );
  };

  const handleDemoLogin = async () => {
    setError("");
    setSubmitting(true);
    await new Promise((r) => setTimeout(r, 180));
    onLogin(
      {
        email: "ops@factum-merchant.io",
        merchantName: "Factum Demo Store",
        merchantId: "MRC-8841-US",
        role: "Lead Risk Officer",
        gatewayProvider: "direct",
        authenticatedAt: new Date().toISOString(),
      },
      remember
    );
  };

  const handleGatewayLogin = async (provider: "stripe" | "razorpay") => {
    setError("");
    setSubmitting(true);
    await new Promise((r) => setTimeout(r, 200));
    if (provider === "stripe") {
      onLogin(
        {
          email: "billing@stripe-merchant.io",
          merchantName: "Stripe US Merchant",
          merchantId: "acct_1Factum9823",
          role: "Stripe Connected",
          gatewayProvider: "stripe",
          authenticatedAt: new Date().toISOString(),
        },
        remember
      );
    } else {
      onLogin(
        {
          email: "ops@razorpay-merchant.in",
          merchantName: "Razorpay Merchant IN",
          merchantId: "merch_RzpFactum01",
          role: "Razorpay Connected",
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
        <div className="relative h-full w-full max-w-[1320px] overflow-hidden border-x border-[var(--hair)]">
          <span className="bb-star-v" />
          <span className="bb-star-v-rev" />
        </div>
      </div>

      {/* Main Split Blueprint Surface */}
      <main className="bb-smooth-bg relative flex flex-1 items-center overflow-x-hidden py-10 lg:py-14">
        <div className="pointer-events-none absolute inset-x-0 top-12 hidden h-px overflow-hidden bg-[var(--hair)] lg:block" aria-hidden="true">
          <span className="bb-star-h" />
        </div>

        <div className="relative z-20 mx-auto grid w-full max-w-[1320px] grid-cols-1 items-center gap-10 px-5 lg:grid-cols-12 lg:gap-12 lg:px-10">
          {/* Left Column: Blueprint Brand & Capabilities */}
          <section className="space-y-8 lg:col-span-7">
            <div>
              <div className="parisienne-regular mb-6 text-7xl leading-none text-[#F2E3E0] sm:text-8xl lg:text-[7.25rem]">
                Factum<sup className="ml-1 font-sans text-lg align-top opacity-65">®</sup>
              </div>

              <h1 className="mt-4 text-3xl font-light leading-[1.06] tracking-[-0.03em] text-[#F2E3E0] sm:text-5xl">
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
            <div className="flex flex-col gap-6 sm:flex-row sm:items-center">
              <div className="shrink-0">
                <ParcelCube />
              </div>

              <div className="grid flex-1 grid-cols-1 gap-3 sm:grid-cols-3">
                <div className="bb-card p-3.5">
                  <i className="bb-corner bb-corner--tl" aria-hidden="true" />
                  <i className="bb-corner bb-corner--tr" aria-hidden="true" />
                  <i className="bb-corner bb-corner--bl" aria-hidden="true" />
                  <i className="bb-corner bb-corner--br" aria-hidden="true" />
                  <div className="text-[10px] uppercase tracking-[0.14em] text-[#F2E3E0]/55">01 / Scoring</div>
                  <div className="mt-1.5 font-mono text-xs text-[#F2E3E0]">0–100 Rule Engine</div>
                </div>

                <div className="bb-card p-3.5">
                  <i className="bb-corner bb-corner--tl" aria-hidden="true" />
                  <i className="bb-corner bb-corner--tr" aria-hidden="true" />
                  <i className="bb-corner bb-corner--bl" aria-hidden="true" />
                  <i className="bb-corner bb-corner--br" aria-hidden="true" />
                  <div className="text-[10px] uppercase tracking-[0.14em] text-[#F2E3E0]/55">02 / Gateways</div>
                  <div className="mt-1.5 font-mono text-xs text-[#F2E3E0]">Stripe · Adyen · RZP</div>
                </div>

                <div className="bb-card p-3.5">
                  <i className="bb-corner bb-corner--tl" aria-hidden="true" />
                  <i className="bb-corner bb-corner--tr" aria-hidden="true" />
                  <i className="bb-corner bb-corner--bl" aria-hidden="true" />
                  <i className="bb-corner bb-corner--br" aria-hidden="true" />
                  <div className="text-[10px] uppercase tracking-[0.14em] text-[#F2E3E0]/55">03 / Packets</div>
                  <div className="mt-1.5 font-mono text-xs text-[#F2E3E0]">PDF &amp; JSON Export</div>
                </div>
              </div>
            </div>
          </section>

          {/* Right Column: Corner-Bracket Merchant Login / Parcel Package Card */}
          <section className="lg:col-span-5">
            <div
              className={`bb-card transition-all duration-200 ease-out ${
                isParcelMode ? "scale-[0.985] shadow-[0_0_40px_rgba(242,227,224,0.08)]" : "scale-100"
              }`}
              onMouseEnter={() => setIsInteracting(true)}
              onMouseLeave={() => setIsInteracting(false)}
              onFocusCapture={() => setIsInteracting(true)}
              onBlurCapture={() => setIsInteracting(false)}
            >
              <i className="bb-corner bb-corner--tl" aria-hidden="true" />
              <i className="bb-corner bb-corner--tr" aria-hidden="true" />
              <i className="bb-corner bb-corner--bl" aria-hidden="true" />
              <i className="bb-corner bb-corner--br" aria-hidden="true" />

              <div className="relative bg-[#1a0805]/85 backdrop-blur-sm">
              {/* Dotted Blueprint Card Header */}
              <div className="bb-dots flex items-center justify-between border-b border-[var(--hair)] px-6 py-4">
                <div className="flex items-center gap-2 text-xs font-medium uppercase tracking-[0.14em] text-[#F2E3E0]">
                  {isParcelMode ? (
                    <Package className="h-4 w-4 text-[#F2E3E0]/90" />
                  ) : (
                    <ShieldCheck className="h-4 w-4 text-[#F2E3E0]/80" />
                  )}
                  <span>{isParcelMode ? "Parcel Delivery Package" : "Merchant Sign In"}</span>
                </div>
                <button
                  type="button"
                  onClick={() => setIsParcelMode((v) => !v)}
                  className="border border-[var(--hair)] bg-[#0c0302]/70 px-2 py-0.5 font-mono text-[10px] text-[#F2E3E0]/70 hover:border-[#F2E3E0]/50 hover:text-[#F2E3E0]"
                >
                  {isParcelMode ? "SIGN IN *" : "PARCEL *"}
                </button>
              </div>

              {isParcelMode ? (
                <div className="relative space-y-4 p-6 transition-all duration-200">
                  {/* Center Packing Tape Flap */}
                  <div
                    className="pointer-events-none absolute top-0 left-1/2 h-7 w-16 -translate-x-1/2 border-x border-b border-[#F2E3E0]/40 bg-[#F2E3E0]/10"
                    aria-hidden="true"
                  />

                  {/* Shipping Label */}
                  <div className="mt-3 border border-[#F2E3E0]/45 bg-[#0c0302]/90 p-4">
                    <div className="flex items-center justify-between border-b border-[var(--hair)] pb-2">
                      <span className="font-mono text-[11px] font-semibold tracking-wider text-[#F2E3E0]">
                        FACTUM PARCEL // POD #90412
                      </span>
                      <span className="border border-[#F2E3E0]/40 px-1.5 py-0.5 font-mono text-[10px] text-[#F2E3E0]">
                        DELIVERED
                      </span>
                    </div>

                    <div className="mt-3 grid grid-cols-2 gap-3 font-mono text-[11px]">
                      <div>
                        <div className="text-[10px] text-[#F2E3E0]/45">COURIER</div>
                        <div className="text-[#F2E3E0]">UPS EXPRESS</div>
                      </div>
                      <div>
                        <div className="text-[10px] text-[#F2E3E0]/45">TRACKING ID</div>
                        <div className="text-[#F2E3E0]">1Z999AA10123456</div>
                      </div>
                      <div>
                        <div className="text-[10px] text-[#F2E3E0]/45">SIGNED BY</div>
                        <div className="text-[#F2E3E0]">M. VANCE (GPS OK)</div>
                      </div>
                      <div>
                        <div className="text-[10px] text-[#F2E3E0]/45">AUTH / 3DS2</div>
                        <div className="text-[#F2E3E0]">OTP VERIFIED</div>
                      </div>
                    </div>

                    {/* Barcode */}
                    <div className="mt-4 flex items-center justify-between border-t border-[var(--hair)] pt-3">
                      <svg width="180" height="24" viewBox="0 0 180 24" fill="none" aria-hidden="true">
                        <rect x="0" y="2" width="3" height="20" fill="#F2E3E0" fillOpacity="0.85" />
                        <rect x="6" y="2" width="1" height="20" fill="#F2E3E0" fillOpacity="0.6" />
                        <rect x="10" y="2" width="5" height="20" fill="#F2E3E0" fillOpacity="0.85" />
                        <rect x="18" y="2" width="2" height="20" fill="#F2E3E0" fillOpacity="0.6" />
                        <rect x="23" y="2" width="4" height="20" fill="#F2E3E0" fillOpacity="0.85" />
                        <rect x="30" y="2" width="1" height="20" fill="#F2E3E0" fillOpacity="0.6" />
                        <rect x="34" y="2" width="6" height="20" fill="#F2E3E0" fillOpacity="0.85" />
                        <rect x="44" y="2" width="2" height="20" fill="#F2E3E0" fillOpacity="0.6" />
                        <rect x="49" y="2" width="4" height="20" fill="#F2E3E0" fillOpacity="0.85" />
                        <rect x="57" y="2" width="1" height="20" fill="#F2E3E0" fillOpacity="0.6" />
                        <rect x="62" y="2" width="5" height="20" fill="#F2E3E0" fillOpacity="0.85" />
                        <rect x="70" y="2" width="3" height="20" fill="#F2E3E0" fillOpacity="0.7" />
                        <rect x="76" y="2" width="2" height="20" fill="#F2E3E0" fillOpacity="0.85" />
                        <rect x="82" y="2" width="5" height="20" fill="#F2E3E0" fillOpacity="0.85" />
                        <rect x="91" y="2" width="1" height="20" fill="#F2E3E0" fillOpacity="0.6" />
                        <rect x="96" y="2" width="4" height="20" fill="#F2E3E0" fillOpacity="0.85" />
                        <rect x="104" y="2" width="2" height="20" fill="#F2E3E0" fillOpacity="0.6" />
                        <rect x="110" y="2" width="6" height="20" fill="#F2E3E0" fillOpacity="0.85" />
                        <rect x="120" y="2" width="2" height="20" fill="#F2E3E0" fillOpacity="0.6" />
                        <rect x="126" y="2" width="4" height="20" fill="#F2E3E0" fillOpacity="0.85" />
                        <rect x="134" y="2" width="1" height="20" fill="#F2E3E0" fillOpacity="0.6" />
                        <rect x="139" y="2" width="5" height="20" fill="#F2E3E0" fillOpacity="0.85" />
                        <rect x="148" y="2" width="3" height="20" fill="#F2E3E0" fillOpacity="0.7" />
                        <rect x="155" y="2" width="2" height="20" fill="#F2E3E0" fillOpacity="0.85" />
                        <rect x="161" y="2" width="4" height="20" fill="#F2E3E0" fillOpacity="0.85" />
                        <rect x="169" y="2" width="1" height="20" fill="#F2E3E0" fillOpacity="0.6" />
                        <rect x="174" y="2" width="4" height="20" fill="#F2E3E0" fillOpacity="0.85" />
                      </svg>
                      <span className="font-mono text-[10px] text-[#F2E3E0]/70">↑↑ THIS WAY UP</span>
                    </div>
                  </div>

                  <div className="flex items-center justify-between border border-[var(--hair)] bg-[#0c0302]/60 px-3.5 py-2.5 font-mono text-[11px] text-[#F2E3E0]/75">
                    <span>CONTRADICTION SCORE: 100/100</span>
                    <span>FRIENDLY FRAUD</span>
                  </div>

                  <button
                    type="button"
                    onClick={() => setIsParcelMode(false)}
                    className="bb-btn bb-btn--solid w-full justify-center"
                  >
                    <span>Return to Merchant Sign In</span>
                    <span>*</span>
                    <ArrowUpRight className="h-3.5 w-3.5" />
                  </button>
                </div>
              ) : (
              <form onSubmit={handleSubmit} noValidate className="space-y-4 p-6 transition-all duration-200">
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
                      className="w-full border border-[var(--hair)] bg-[#0c0302] py-2.5 pl-9 pr-3 text-sm text-[#F2E3E0] placeholder:text-[#F2E3E0]/35 focus:border-[#F2E3E0]/60 focus:outline-none"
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
                      className="w-full border border-[var(--hair)] bg-[#0c0302] py-2.5 pl-9 pr-10 text-sm text-[#F2E3E0] placeholder:text-[#F2E3E0]/35 focus:border-[#F2E3E0]/60 focus:outline-none"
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
                  className="bb-btn bb-btn--solid w-full justify-center disabled:pointer-events-none disabled:opacity-60"
                >
                  <span>{submitting ? "Authenticating..." : "Sign In to Arbitrator"}</span>
                  <span>*</span>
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
                    <span>*</span>
                    <ArrowUpRight className="h-3 w-3" />
                  </button>
                  <button
                    type="button"
                    disabled={submitting}
                    onClick={() => handleGatewayLogin("razorpay")}
                    className="bb-btn w-full justify-center disabled:pointer-events-none disabled:opacity-60"
                  >
                    <span className="font-mono text-xs">Razorpay</span>
                    <span>*</span>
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
              )}
              </div>
            </div>
          </section>
        </div>
      </main>

      {/* Footer */}
      <footer className="relative z-20 overflow-hidden border-t border-[var(--hair)] py-6">
        <span className="bb-star-h-rev" aria-hidden="true" />
        <div className="mx-auto flex max-w-[1320px] flex-wrap items-center justify-between gap-4 px-5 text-xs text-[#F2E3E0]/55 lg:px-10">
          <span>Factum® — Friendly-Fraud &amp; Chargeback Arbitrator</span>
        </div>
      </footer>
    </div>
  );
}
