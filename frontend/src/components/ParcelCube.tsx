import { useState } from "react";

interface ParcelCubeProps {
  scale?: number;
  alwaysVisible?: boolean;
}

export function ParcelCube({ scale = 1, alwaysVisible = false }: ParcelCubeProps) {
  const [boosted, setBoosted] = useState(false);

  const handleTrigger = () => {
    setBoosted(true);
    window.setTimeout(() => setBoosted(false), 1200);
  };

  return (
    <div
      className={`${alwaysVisible ? "block" : "hidden sm:block"} cursor-pointer select-none`}
      style={scale !== 1 ? { transform: `scale(${scale})`, marginRight: alwaysVisible ? undefined : "44px" } : undefined}
      onClick={handleTrigger}
      title="Factum 3D Evidence Cube"
      aria-hidden="true"
    >
      <div className="bb-cube-wrap">
      <div
        className="bb-cube"
        style={boosted ? { animationDuration: "2.4s" } : undefined}
      >
        {/* 3D Hologram "?" suspended inside the parcel box */}
        <div className="bb-holo-core">
          <div className="bb-holo-plane bb-holo-plane--a">?</div>
          <div className="bb-holo-plane bb-holo-plane--b">?</div>
          <div className="bb-holo-plane bb-holo-plane--c">?</div>
        </div>

        {/* Front Face: top tape flap + shipping label + barcode */}
        <div className="bb-cube__face bb-cube__face--front relative overflow-hidden">
          <div className="absolute top-0 left-1/2 h-4 w-6 -translate-x-1/2 border-x border-b border-[#F2E3E0]/45 bg-[#F2E3E0]/12" />
          <div className="mt-3 w-[62px] border border-[#F2E3E0]/40 bg-[#0c0302]/45 p-1.5">
            <div className="flex items-center justify-between border-b border-[#F2E3E0]/30 pb-0.5 font-mono text-[7px] tracking-wider text-[#F2E3E0]">
              <span>POD</span>
              <span>#01</span>
            </div>
            <svg width="48" height="12" viewBox="0 0 38 10" fill="none" className="mt-1">
              <rect x="0" y="1" width="2" height="8" fill="#F2E3E0" fillOpacity="0.8" />
              <rect x="4" y="1" width="1" height="8" fill="#F2E3E0" fillOpacity="0.6" />
              <rect x="7" y="1" width="3" height="8" fill="#F2E3E0" fillOpacity="0.8" />
              <rect x="12" y="1" width="1" height="8" fill="#F2E3E0" fillOpacity="0.6" />
              <rect x="15" y="1" width="2" height="8" fill="#F2E3E0" fillOpacity="0.8" />
              <rect x="19" y="1" width="1" height="8" fill="#F2E3E0" fillOpacity="0.6" />
              <rect x="22" y="1" width="3" height="8" fill="#F2E3E0" fillOpacity="0.8" />
              <rect x="27" y="1" width="2" height="8" fill="#F2E3E0" fillOpacity="0.6" />
              <rect x="31" y="1" width="1" height="8" fill="#F2E3E0" fillOpacity="0.8" />
              <rect x="34" y="1" width="3" height="8" fill="#F2E3E0" fillOpacity="0.8" />
            </svg>
          </div>
        </div>

        {/* Back Face: tape flap + this-way-up arrows */}
        <div className="bb-cube__face bb-cube__face--back relative overflow-hidden">
          <div className="absolute top-0 left-1/2 h-4 w-6 -translate-x-1/2 border-x border-b border-[#F2E3E0]/45 bg-[#F2E3E0]/12" />
          <svg width="28" height="22" viewBox="0 0 24 20" fill="none" className="mt-3">
            <path d="M7 14V5M7 5L4 8M7 5L10 8" stroke="#F2E3E0" strokeOpacity="0.7" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round" />
            <path d="M17 14V5M17 5L14 8M17 5L20 8" stroke="#F2E3E0" strokeOpacity="0.7" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round" />
            <line x1="3" y1="17" x2="21" y2="17" stroke="#F2E3E0" strokeOpacity="0.5" strokeWidth="1.1" />
          </svg>
        </div>

        {/* Right Face: side seam + fragile/care mark */}
        <div className="bb-cube__face bb-cube__face--right relative overflow-hidden">
          <div className="absolute bottom-2.5 left-2.5 right-2.5 flex items-center justify-between border border-[#F2E3E0]/35 px-1.5 py-0.5 font-mono text-[7px] tracking-widest text-[#F2E3E0]/80">
            <span>PARCEL</span>
            <span>↑↑</span>
          </div>
        </div>

        {/* Left Face: handling seal */}
        <div className="bb-cube__face bb-cube__face--left relative overflow-hidden">
          <div className="flex h-7 w-7 items-center justify-center border border-[#F2E3E0]/35 font-mono text-[8px] text-[#F2E3E0]/75">
            F®
          </div>
        </div>

        {/* Top Face: center flap seam + full packing tape strip */}
        <div className="bb-cube__face bb-cube__face--top relative overflow-hidden">
          <div className="absolute inset-y-0 left-1/2 w-6 -translate-x-1/2 border-x border-[#F2E3E0]/45 bg-[#F2E3E0]/14" />
          <div className="absolute inset-y-0 left-1/2 w-px -translate-x-1/2 bg-[#F2E3E0]/35" />
        </div>

        {/* Bottom Face: bottom flap seam + hologram emitter base */}
        <div className="bb-cube__face bb-cube__face--bottom relative overflow-hidden">
          <div className="absolute inset-y-0 left-1/2 w-6 -translate-x-1/2 border-x border-[#F2E3E0]/35 bg-[#F2E3E0]/10" />
          <div className="h-8 w-8 rounded-full bg-[radial-gradient(circle,rgba(242,227,224,0.35),transparent_70%)]" />
        </div>
      </div>
      </div>
    </div>
  );
}
