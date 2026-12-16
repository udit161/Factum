import { useEffect, useState } from "react";
import { Maximize2, Minimize2, RotateCcw, Sparkles } from "lucide-react";

export interface BuyerGraphAspect {
  id: string;
  label: string;
  shortLabel: string;
  value: number; // 0 - 100
  rawDisplay: string;
  detail: string;
  isAlert?: boolean;
}

interface Buyer3DGraphProps {
  buyerName: string;
  aspects: BuyerGraphAspect[];
}

export function Buyer3DGraph({ buyerName, aspects }: Buyer3DGraphProps) {
  const [rotX, setRotX] = useState(24);
  const [rotY, setRotY] = useState(-28);
  const [autoOrbit, setAutoOrbit] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [dragStart, setDragStart] = useState<{ x: number; y: number; rx: number; ry: number } | null>(null);
  const [hoveredId, setHoveredId] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string>(aspects[0]?.id || "");
  const [expanded, setExpanded] = useState(false);

  useEffect(() => {
    if (!expanded) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setExpanded(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [expanded]);

  useEffect(() => {
    if (!aspects.some((a) => a.id === selectedId) && aspects[0]) {
      setSelectedId(aspects[0].id);
    }
  }, [aspects, selectedId]);

  useEffect(() => {
    if (!autoOrbit) return;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduced) return;

    let rafId = 0;
    let last = performance.now();
    const tick = (now: number) => {
      const dt = (now - last) / 1000;
      last = now;
      setRotY((prev) => ((prev + dt * 18 + 180) % 360) - 180);
      rafId = window.requestAnimationFrame(tick);
    };
    rafId = window.requestAnimationFrame(tick);
    return () => window.cancelAnimationFrame(rafId);
  }, [autoOrbit]);

  const handlePointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    setAutoOrbit(false);
    setDragging(true);
    setDragStart({ x: e.clientX, y: e.clientY, rx: rotX, ry: rotY });
    e.currentTarget.setPointerCapture(e.pointerId);
  };

  const handlePointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!dragging || !dragStart) return;
    const dx = e.clientX - dragStart.x;
    const dy = e.clientY - dragStart.y;
    setRotY(Math.max(-75, Math.min(75, dragStart.ry + dx * 0.35)));
    setRotX(Math.max(8, Math.min(58, dragStart.rx - dy * 0.3)));
  };

  const handlePointerUp = () => {
    setDragging(false);
    setDragStart(null);
  };

  const activeAspect =
    aspects.find((a) => a.id === (hoveredId || selectedId)) || aspects[0];

  const barWidth = expanded ? 62 : 42;
  const maxBarHeight = expanded ? 250 : 155;

  const graphCard = (
    <div
      className={`bb-card bg-[#120403]/95 p-5 ${
        expanded
          ? "bb-animate-modal flex h-full w-full flex-col shadow-[0_24px_80px_rgba(0,0,0,0.85)]"
          : ""
      }`}
    >
      <i className="bb-corner bb-corner--tl" aria-hidden="true" />
      <i className="bb-corner bb-corner--tr" aria-hidden="true" />
      <i className="bb-corner bb-corner--bl" aria-hidden="true" />
      <i className="bb-corner bb-corner--br" aria-hidden="true" />

      {/* Header & Camera Controls */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--hair)] pb-3">
        <div>
          <div className="flex items-center gap-2 text-[11px] uppercase tracking-[0.14em] text-[#F2E3E0]/70">
            <span className="bb-live-dot h-1.5 w-1.5 rounded-full bg-[#F2E3E0]" />
            <span>3D Buyer Aspect Graph — {buyerName}</span>
          </div>
          <p className="mt-0.5 text-[11px] text-[#F2E3E0]/50">
            Drag stage to orbit in 3D or click any pillar to inspect payment &amp; risk telemetry.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={() => {
              setAutoOrbit(false);
              setRotX(24);
              setRotY(-28);
            }}
            className="border border-[var(--hair)] bg-[#0c0302] px-2.5 py-1 font-mono text-[10px] uppercase tracking-wider text-[#F2E3E0]/75 hover:border-[#F2E3E0]/60 hover:text-[#F2E3E0]"
          >
            Isometric
          </button>
          <button
            type="button"
            onClick={() => {
              setAutoOrbit(false);
              setRotX(10);
              setRotY(0);
            }}
            className="border border-[var(--hair)] bg-[#0c0302] px-2.5 py-1 font-mono text-[10px] uppercase tracking-wider text-[#F2E3E0]/75 hover:border-[#F2E3E0]/60 hover:text-[#F2E3E0]"
          >
            Front
          </button>
          <button
            type="button"
            onClick={() => {
              setAutoOrbit(false);
              setRotX(50);
              setRotY(-12);
            }}
            className="border border-[var(--hair)] bg-[#0c0302] px-2.5 py-1 font-mono text-[10px] uppercase tracking-wider text-[#F2E3E0]/75 hover:border-[#F2E3E0]/60 hover:text-[#F2E3E0]"
          >
            Top
          </button>
          <button
            type="button"
            onClick={() => setAutoOrbit((v) => !v)}
            className={`inline-flex items-center gap-1 border px-2.5 py-1 font-mono text-[10px] uppercase tracking-wider transition-colors ${
              autoOrbit
                ? "border-[#F2E3E0] bg-[#F2E3E0] text-[#0c0302]"
                : "border-[var(--hair)] bg-[#0c0302] text-[#F2E3E0]/75 hover:border-[#F2E3E0]/60"
            }`}
          >
            <Sparkles className="h-3 w-3" />
            <span>{autoOrbit ? "Orbiting" : "Orbit"}</span>
          </button>
          <button
            type="button"
            onClick={() => {
              setAutoOrbit(false);
              setRotX(24);
              setRotY(-28);
            }}
            title="Reset camera"
            aria-label="Reset 3D camera"
            className="border border-[var(--hair)] bg-[#0c0302] p-1.5 text-[#F2E3E0]/65 hover:border-[#F2E3E0]/60 hover:text-[#F2E3E0]"
          >
            <RotateCcw className="h-3 w-3" />
          </button>
          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            title={expanded ? "Exit full screen (Esc)" : "Expand graph"}
            aria-label={expanded ? "Collapse 3D graph" : "Expand 3D graph"}
            className={`inline-flex items-center gap-1 border px-2.5 py-1 font-mono text-[10px] uppercase tracking-wider transition-colors ${
              expanded
                ? "border-[#F2E3E0] bg-[#F2E3E0] text-[#0c0302]"
                : "border-[var(--hair)] bg-[#0c0302] text-[#F2E3E0]/80 hover:border-[#F2E3E0]/60 hover:text-[#F2E3E0]"
            }`}
          >
            {expanded ? <Minimize2 className="h-3 w-3" /> : <Maximize2 className="h-3 w-3" />}
            <span>{expanded ? "Collapse" : "Expand"}</span>
          </button>
        </div>
      </div>

      {/* 3D Perspective Stage */}
      <div
        className={`relative mt-4 flex w-full select-none items-center justify-center overflow-hidden rounded-lg border border-[var(--hair)] bg-[#0c0302]/90 ${
          expanded ? "min-h-[420px] flex-1" : "h-[300px]"
        } ${dragging ? "cursor-grabbing" : "cursor-grab"}`}
        style={{ perspective: expanded ? "1350px" : "1050px" }}
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        onPointerCancel={handlePointerUp}
      >
        {/* Subtle ambient floor glow */}
        <div
          className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_65%_45%_at_50%_72%,rgba(168,52,28,0.22),transparent_70%)]"
          aria-hidden="true"
        />

        {/* 3D Scene Root */}
        <div
          className={`relative flex items-end justify-center ${
            expanded ? "gap-8 sm:gap-14" : "gap-5 sm:gap-8"
          }`}
          style={{
            transformStyle: "preserve-3d",
            transform: `translateY(${expanded ? 42 : 24}px) rotateX(${rotX}deg) rotateY(${rotY}deg)`,
            transition: dragging || autoOrbit ? "none" : "transform 450ms cubic-bezier(0.22, 1, 0.36, 1)",
          }}
        >
          {/* Isometric 3D Floor Grid aligned right at the base of the pillars */}
          <div
            className="bb-dots pointer-events-none absolute left-1/2 -translate-x-1/2 border border-[#F2E3E0]/20 bg-[#1a0805]/65"
            style={{
              bottom: expanded ? "-90px" : "-60px",
              width: expanded ? "660px" : "440px",
              height: expanded ? "280px" : "200px",
              transform: "rotateX(90deg) translateZ(-22px)",
              transformOrigin: "center center",
            }}
            aria-hidden="true"
          />

          {/* 3D Extruded Pillar Bars */}
          {aspects.map((aspect) => {
            const clamped = Math.max(8, Math.min(100, aspect.value));
            const heightPx = Math.round((clamped / 100) * maxBarHeight);
            const isSelected = activeAspect?.id === aspect.id;
            const halfW = barWidth / 2;

            const frontBg = aspect.isAlert
              ? "linear-gradient(180deg, rgba(255,77,61,0.92) 0%, rgba(135,28,20,0.96) 100%)"
              : isSelected
              ? "linear-gradient(180deg, rgba(242,227,224,0.96) 0%, rgba(182,118,95,0.92) 100%)"
              : "linear-gradient(180deg, rgba(212,154,126,0.78) 0%, rgba(74,25,16,0.95) 100%)";

            const sideBg = aspect.isAlert
              ? "linear-gradient(180deg, rgba(180,40,30,0.95) 0%, rgba(60,10,8,0.98) 100%)"
              : isSelected
              ? "linear-gradient(180deg, rgba(196,158,146,0.95) 0%, rgba(88,36,24,0.98) 100%)"
              : "linear-gradient(180deg, rgba(128,68,50,0.88) 0%, rgba(32,10,6,0.98) 100%)";

            const topBg = aspect.isAlert
              ? "#ff6e60"
              : isSelected
              ? "#F2E3E0"
              : "#d49a7e";

            const borderCol = aspect.isAlert
              ? "rgba(255, 77, 61, 0.85)"
              : isSelected
              ? "rgba(242, 227, 224, 0.95)"
              : "rgba(242, 227, 224, 0.42)";

            return (
              <div
                key={aspect.id}
                role="button"
                tabIndex={0}
                onClick={(e) => {
                  e.stopPropagation();
                  setSelectedId(aspect.id);
                }}
                onMouseEnter={() => setHoveredId(aspect.id)}
                onMouseLeave={() => setHoveredId(null)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    setSelectedId(aspect.id);
                  }
                }}
                className="group relative flex cursor-pointer flex-col items-center focus:outline-none"
                style={{ transformStyle: "preserve-3d" }}
              >
                {/* Floating value tag above pillar */}
                <div
                  className="mb-2 font-mono text-[11px] font-medium tabular-nums transition-transform duration-300"
                  style={{
                    color: aspect.isAlert ? "#ff6e60" : "#F2E3E0",
                    transform: `translateZ(${halfW}px) translateY(${isSelected ? -4 : 0}px)`,
                  }}
                >
                  {Math.round(aspect.value)}%
                </div>

                {/* 3D Pillar Box */}
                <div
                  className="relative transition-all duration-500"
                  style={{
                    width: `${barWidth}px`,
                    height: `${heightPx}px`,
                    transformStyle: "preserve-3d",
                  }}
                >
                  {/* Front face */}
                  <div
                    style={{
                      position: "absolute",
                      inset: 0,
                      background: frontBg,
                      border: `1px solid ${borderCol}`,
                      transform: `translateZ(${halfW}px)`,
                      boxShadow: isSelected ? "0 0 24px rgba(242,227,224,0.22)" : undefined,
                    }}
                  />
                  {/* Back face */}
                  <div
                    style={{
                      position: "absolute",
                      inset: 0,
                      background: sideBg,
                      border: `1px solid ${borderCol}`,
                      transform: `rotateY(180deg) translateZ(${halfW}px)`,
                    }}
                  />
                  {/* Right face */}
                  <div
                    style={{
                      position: "absolute",
                      inset: 0,
                      background: sideBg,
                      border: `1px solid ${borderCol}`,
                      transform: `rotateY(90deg) translateZ(${halfW}px)`,
                    }}
                  />
                  {/* Left face */}
                  <div
                    style={{
                      position: "absolute",
                      inset: 0,
                      background: sideBg,
                      border: `1px solid ${borderCol}`,
                      transform: `rotateY(-90deg) translateZ(${halfW}px)`,
                    }}
                  />
                  {/* Top cap */}
                  <div
                    style={{
                      position: "absolute",
                      width: `${barWidth}px`,
                      height: `${barWidth}px`,
                      top: 0,
                      left: 0,
                      background: topBg,
                      border: `1px solid ${borderCol}`,
                      transform: `rotateX(90deg) translateZ(${halfW}px)`,
                    }}
                  />
                </div>

                {/* Floor Label */}
                <div
                  className={`mt-2.5 whitespace-nowrap font-mono text-[10px] uppercase tracking-wider transition-colors ${
                    isSelected ? "text-[#F2E3E0]" : "text-[#F2E3E0]/55"
                  }`}
                  style={{ transform: `translateZ(${halfW + 10}px)` }}
                >
                  {aspect.shortLabel}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Selected Pillar Aspect Inspector */}
      {activeAspect && (
        <div className="mt-3 flex flex-wrap items-center justify-between gap-3 border border-[var(--hair)] bg-[#0c0302]/80 px-4 py-3 text-xs">
          <div>
            <div className="flex items-center gap-2">
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  activeAspect.isAlert ? "bg-[#ff4d3d]" : "bg-[#F2E3E0]"
                }`}
              />
              <span className="font-mono uppercase tracking-wider text-[#F2E3E0]">
                {activeAspect.label}
              </span>
            </div>
            <p className="mt-1 text-[11px] text-[#F2E3E0]/65">{activeAspect.detail}</p>
          </div>
          <div className="text-right font-mono">
            <div className="text-base font-medium tabular-nums text-[#F2E3E0]">
              {activeAspect.rawDisplay}
            </div>
            <div className="text-[10px] uppercase tracking-wider text-[#F2E3E0]/45">
              Index: {Math.round(activeAspect.value)} / 100
            </div>
          </div>
        </div>
      )}
    </div>
  );

  if (expanded) {
    return (
      <div
        className="bb-animate-backdrop fixed inset-0 z-50 flex items-center justify-center bg-[#0c0302]/85 p-3 backdrop-blur-md sm:p-5"
        onClick={(e) => {
          if (e.target === e.currentTarget) setExpanded(false);
        }}
      >
        <div className="h-[92vh] w-[96vw] max-w-[1600px]">{graphCard}</div>
      </div>
    );
  }

  return graphCard;
}
