import { BorderParcelTruck } from "./BorderParcelTruck";
import { ParcelCube } from "./ParcelCube";
import { StarfieldBg } from "./StarfieldBg";

interface LoadingScreenProps {
  merchantName?: string;
  dataReady?: boolean;
}

export function LoadingScreen({ dataReady = false }: LoadingScreenProps) {
  return (
    <div className="bb-smooth-bg relative flex h-screen w-full flex-col items-center justify-center overflow-hidden bg-[#0c0302] px-6 text-[#F2E3E0]">
      <StarfieldBg />

      {/* Vertical Hairline Rails */}
      <div className="pointer-events-none absolute inset-0 hidden justify-center lg:flex" aria-hidden="true">
        <div className="relative h-full w-full max-w-[1320px] border-x border-[var(--hair)]">
          <BorderParcelTruck edge="left" />
          <BorderParcelTruck edge="right" />
        </div>
      </div>

      {/* Top & Bottom Hairline Rails */}
      <div className="pointer-events-none absolute inset-x-0 top-12 h-px bg-[var(--hair)]" aria-hidden="true">
        <BorderParcelTruck edge="top" />
      </div>
      <div className="pointer-events-none absolute inset-x-0 bottom-12 h-px bg-[var(--hair)]" aria-hidden="true">
        <BorderParcelTruck edge="bottom" />
      </div>

      {/* Centerpiece: Big Floating & Hovering 3D Parcel Box (+20%) with Large Circular Indicator Ring */}
      <div className="relative z-20 flex items-center justify-center">
        <div className="relative flex aspect-square w-[min(92vw,440px)] items-center justify-center sm:w-[520px]">
          {/* Warm radial emitter glow behind the floating parcel box */}
          <div
            className="pointer-events-none absolute inset-16 rounded-full bg-[radial-gradient(circle,rgba(214,114,72,0.24)_0%,rgba(168,52,28,0.09)_50%,transparent_75%)] blur-xl"
            aria-hidden="true"
          />

          {/* Circular Loading / Indication Rings */}
          <svg
            viewBox="0 0 360 360"
            className="pointer-events-none absolute inset-0 h-full w-full"
            aria-hidden="true"
          >
            <defs>
              <linearGradient id="bb-ring-grad" x1="0%" y1="0%" x2="100%" y2="100%">
                <stop offset="0%" stopColor="#F2E3E0" stopOpacity="0.95" />
                <stop offset="55%" stopColor="#d49a7e" stopOpacity="0.55" />
                <stop offset="100%" stopColor="#F2E3E0" stopOpacity="0" />
              </linearGradient>
            </defs>

            {/* Outer static hairline track */}
            <circle
              cx="180"
              cy="180"
              r="172"
              fill="none"
              stroke="#F2E3E0"
              strokeOpacity="0.14"
              strokeWidth="1"
            />

            {/* Counter-rotating dashed blueprint ring */}
            <circle
              cx="180"
              cy="180"
              r="162"
              fill="none"
              stroke="#d49a7e"
              strokeOpacity="0.28"
              strokeWidth="1"
              strokeDasharray="4 10"
              className="bb-ring-orbit-rev"
              style={{ transformOrigin: "180px 180px" }}
            />

            {/* Primary rotating indicator arc */}
            <g className="bb-ring-orbit" style={{ transformOrigin: "180px 180px" }}>
              <circle
                cx="180"
                cy="180"
                r="172"
                fill="none"
                stroke="url(#bb-ring-grad)"
                strokeWidth="2.2"
                strokeLinecap="round"
                strokeDasharray={dataReady ? "540 560" : "250 840"}
                style={{ transition: "stroke-dasharray 0.6s cubic-bezier(0.22, 1, 0.36, 1)" }}
              />
              {/* Leading orbital beacon dot */}
              <circle cx="180" cy="8" r="3" fill="#F2E3E0" />
            </g>
          </svg>

          <ParcelCube scale={2.7} alwaysVisible />
        </div>
      </div>
    </div>
  );
}
