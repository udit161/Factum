export function GyroScope3D({ size = 56 }: { size?: number }) {
  return (
    <div
      className="relative flex shrink-0 items-center justify-center"
      style={{ width: size, height: size, perspective: "400px" }}
      aria-hidden="true"
    >
      <div
        className="bb-shape-gyro relative h-full w-full"
        style={{ transformStyle: "preserve-3d" }}
      >
        <div
          className="absolute inset-1 rounded-full border border-[#F2E3E0]/55 shadow-[0_0_12px_rgba(242,227,224,0.18)]"
          style={{ transform: "rotateX(65deg) rotateY(15deg)" }}
        />
        <div
          className="absolute inset-1 rounded-full border border-[#d49a7e]/55"
          style={{ transform: "rotateX(-55deg) rotateY(45deg)" }}
        />
        <div
          className="absolute inset-2 rounded-full border border-dashed border-[#F2E3E0]/45"
          style={{ transform: "rotateY(72deg)" }}
        />
        <div className="bb-live-dot absolute left-1/2 top-1/2 h-2.5 w-2.5 -translate-x-1/2 -translate-y-1/2 rounded-full bg-[#F2E3E0] shadow-[0_0_14px_rgba(242,227,224,0.85)]" />
      </div>
    </div>
  );
}

export function Octahedron3D({ size = 56, alert = false }: { size?: number; alert?: boolean }) {
  const stroke = alert ? "#ff4d3d" : "#F2E3E0";
  const fill = alert ? "rgba(255,77,61,0.12)" : "rgba(242,227,224,0.08)";
  return (
    <div
      className="relative flex shrink-0 items-center justify-center"
      style={{ width: size, height: size, perspective: "500px" }}
      aria-hidden="true"
    >
      <div
        className="bb-shape-octa relative h-full w-full"
        style={{ transformStyle: "preserve-3d" }}
      >
        {/* Crossed 3D diamond planes */}
        {[0, 60, 120].map((deg) => (
          <svg
            key={deg}
            viewBox="0 0 60 60"
            className="absolute inset-0 h-full w-full"
            style={{ transform: `rotateY(${deg}deg)` }}
          >
            <polygon
              points="30,4 54,30 30,56 6,30"
              fill={fill}
              stroke={stroke}
              strokeOpacity="0.68"
              strokeWidth="1.1"
            />
            <line x1="6" y1="30" x2="54" y2="30" stroke={stroke} strokeOpacity="0.35" strokeWidth="0.8" />
          </svg>
        ))}
      </div>
    </div>
  );
}

export function HexPrism3D({ size = 54 }: { size?: number }) {
  return (
    <div
      className="relative flex shrink-0 items-center justify-center"
      style={{ width: size, height: size, perspective: "500px" }}
      aria-hidden="true"
    >
      <div
        className="bb-shape-hex relative h-full w-full"
        style={{ transformStyle: "preserve-3d" }}
      >
        {/* Front & back hexagons */}
        <svg
          viewBox="0 0 60 60"
          className="absolute inset-0 h-full w-full"
          style={{ transform: "translateZ(9px)" }}
        >
          <polygon
            points="30,4 52,17 52,43 30,56 8,43 8,17"
            fill="rgba(26,8,5,0.68)"
            stroke="#F2E3E0"
            strokeOpacity="0.72"
            strokeWidth="1.2"
          />
          <polygon
            points="30,14 43,22 43,38 30,46 17,38 17,22"
            fill="none"
            stroke="#d49a7e"
            strokeOpacity="0.55"
            strokeWidth="1"
          />
        </svg>
        <svg
          viewBox="0 0 60 60"
          className="absolute inset-0 h-full w-full"
          style={{ transform: "translateZ(-9px)" }}
        >
          <polygon
            points="30,4 52,17 52,43 30,56 8,43 8,17"
            fill="rgba(26,8,5,0.5)"
            stroke="#F2E3E0"
            strokeOpacity="0.4"
            strokeWidth="1"
          />
        </svg>
      </div>
    </div>
  );
}
