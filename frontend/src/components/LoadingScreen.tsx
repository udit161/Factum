import { BorderParcelTruck } from "./BorderParcelTruck";
import { ParcelCube } from "./ParcelCube";
import { StarfieldBg } from "./StarfieldBg";

interface LoadingScreenProps {
  merchantName?: string;
  dataReady?: boolean;
}

export function LoadingScreen(_props: LoadingScreenProps) {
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

      {/* Centerpiece: Big Floating & Hovering 3D Parcel Box (+20%) */}
      <div className="relative z-20 flex items-center justify-center">
        <div className="relative flex h-72 w-72 items-center justify-center sm:h-80 sm:w-80">
          {/* Warm radial emitter glow behind the floating parcel box */}
          <div
            className="pointer-events-none absolute inset-2 rounded-full bg-[radial-gradient(circle,rgba(214,114,72,0.24)_0%,rgba(168,52,28,0.09)_50%,transparent_75%)] blur-xl"
            aria-hidden="true"
          />
          <ParcelCube scale={2.7} alwaysVisible />
        </div>
      </div>
    </div>
  );
}
