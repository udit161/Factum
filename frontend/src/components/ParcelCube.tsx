export function ParcelCube() {
  return (
    <div className="bb-cube-wrap hidden sm:block" aria-hidden="true">
      <div className="bb-cube">
        {/* Front Face: top tape flap + shipping label + barcode */}
        <div className="bb-cube__face bb-cube__face--front relative overflow-hidden">
          {/* Top tape overlap */}
          <div className="absolute top-0 left-1/2 h-3.5 w-5 -translate-x-1/2 border-x border-b border-[#F2E3E0]/45 bg-[#F2E3E0]/12" />
          {/* Shipping label */}
          <div className="mt-2 w-[48px] border border-[#F2E3E0]/45 bg-[#0c0302]/80 p-1">
            <div className="flex items-center justify-between border-b border-[#F2E3E0]/30 pb-0.5 font-mono text-[6px] tracking-wider text-[#F2E3E0]">
              <span>POD</span>
              <span>#01</span>
            </div>
            {/* Barcode bars */}
            <svg width="38" height="10" viewBox="0 0 38 10" fill="none" className="mt-1">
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
          <div className="absolute top-0 left-1/2 h-3.5 w-5 -translate-x-1/2 border-x border-b border-[#F2E3E0]/45 bg-[#F2E3E0]/12" />
          <svg width="24" height="20" viewBox="0 0 24 20" fill="none" className="mt-2">
            <path d="M7 14V5M7 5L4 8M7 5L10 8" stroke="#F2E3E0" strokeOpacity="0.7" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round" />
            <path d="M17 14V5M17 5L14 8M17 5L20 8" stroke="#F2E3E0" strokeOpacity="0.7" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round" />
            <line x1="3" y1="17" x2="21" y2="17" stroke="#F2E3E0" strokeOpacity="0.5" strokeWidth="1.1" />
          </svg>
        </div>

        {/* Right Face: side seam + fragile/care mark */}
        <div className="bb-cube__face bb-cube__face--right relative overflow-hidden">
          <div className="absolute bottom-2 left-2 right-2 flex items-center justify-between border border-[#F2E3E0]/35 px-1.5 py-0.5 font-mono text-[6px] tracking-widest text-[#F2E3E0]/80">
            <span>PARCEL</span>
            <span>↑↑</span>
          </div>
        </div>

        {/* Left Face: handling seal */}
        <div className="bb-cube__face bb-cube__face--left relative overflow-hidden">
          <div className="h-6 w-6 border border-[#F2E3E0]/35 flex items-center justify-center font-mono text-[7px] text-[#F2E3E0]/75">
            F®
          </div>
        </div>

        {/* Top Face: center flap seam + full packing tape strip */}
        <div className="bb-cube__face bb-cube__face--top relative overflow-hidden">
          <div className="absolute inset-y-0 left-1/2 w-5 -translate-x-1/2 border-x border-[#F2E3E0]/45 bg-[#F2E3E0]/14" />
          <div className="absolute inset-y-0 left-1/2 w-px -translate-x-1/2 bg-[#F2E3E0]/35" />
        </div>

        {/* Bottom Face: bottom flap seam */}
        <div className="bb-cube__face bb-cube__face--bottom relative overflow-hidden">
          <div className="absolute inset-y-0 left-1/2 w-5 -translate-x-1/2 border-x border-[#F2E3E0]/35 bg-[#F2E3E0]/10" />
        </div>
      </div>
    </div>
  );
}
