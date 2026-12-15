interface BorderParcelTruckProps {
  edge: "top" | "bottom" | "left" | "right";
}

export function BorderParcelTruck({ edge }: BorderParcelTruckProps) {
  const wrapperClass =
    edge === "top"
      ? "bb-truck-track bb-truck-track--top"
      : edge === "bottom"
      ? "bb-truck-track bb-truck-track--bottom"
      : edge === "left"
      ? "bb-truck-track bb-truck-track--left"
      : "bb-truck-track bb-truck-track--right";

  const orientClass =
    edge === "bottom"
      ? "bb-truck-orient--flip"
      : edge === "right"
      ? "bb-truck-orient--down"
      : edge === "left"
      ? "bb-truck-orient--up"
      : "";

  const gradId = `bb-headlight-${edge}`;
  const tailId = `bb-taillight-${edge}`;

  return (
    <div className={wrapperClass} aria-hidden="true">
      <div className={`bb-truck-orient ${orientClass}`}>
        <svg
          width="86"
          height="26"
          viewBox="0 0 86 26"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
          className="bb-truck-bounce block"
        >
          <defs>
            {/* Warm headlight beam projecting ahead along the border */}
            <linearGradient id={gradId} x1="56" y1="16" x2="86" y2="16" gradientUnits="userSpaceOnUse">
              <stop offset="0%" stopColor="#F2E3E0" stopOpacity="0.65" />
              <stop offset="45%" stopColor="#d49a7e" stopOpacity="0.22" />
              <stop offset="100%" stopColor="#F2E3E0" stopOpacity="0" />
            </linearGradient>
            {/* Subtle red tail-light trail */}
            <linearGradient id={tailId} x1="12" y1="17" x2="0" y2="17" gradientUnits="userSpaceOnUse">
              <stop offset="0%" stopColor="#ff4d3d" stopOpacity="0.55" />
              <stop offset="100%" stopColor="#ff4d3d" stopOpacity="0" />
            </linearGradient>
          </defs>

          {/* Tail-light motion trail */}
          <path d="M12 15.5L0 14V20L12 18.5V15.5Z" fill={`url(#${tailId})`} />

          {/* Headlight cone */}
          <path d="M56 14.5L86 9.5V23.5L56 18.5V14.5Z" fill={`url(#${gradId})`} />

          {/* Road shadow under truck */}
          <ellipse cx="34" cy="24.5" rx="23" ry="1.2" fill="#000000" fillOpacity="0.65" />

          {/* Cargo Box Body */}
          <rect
            x="12"
            y="4"
            width="29"
            height="15.5"
            rx="1"
            fill="#1a0805"
            stroke="#F2E3E0"
            strokeOpacity="0.78"
            strokeWidth="1"
          />
          {/* Cargo box top packing tape / roof highlight */}
          <line x1="13" y1="5.2" x2="40" y2="5.2" stroke="#F2E3E0" strokeOpacity="0.28" strokeWidth="0.8" />
          {/* Corrugated side ribs */}
          <line x1="17.5" y1="6.5" x2="17.5" y2="17.5" stroke="#F2E3E0" strokeOpacity="0.16" strokeWidth="0.8" />
          <line x1="22.5" y1="6.5" x2="22.5" y2="17.5" stroke="#F2E3E0" strokeOpacity="0.16" strokeWidth="0.8" />
          <line x1="35.5" y1="6.5" x2="35.5" y2="17.5" stroke="#F2E3E0" strokeOpacity="0.16" strokeWidth="0.8" />

          {/* Parcel Emblem / Tape Seal on Cargo Side */}
          <rect
            x="25"
            y="7.5"
            width="8.5"
            height="7.5"
            rx="0.6"
            fill="#0c0302"
            stroke="#F2E3E0"
            strokeOpacity="0.5"
            strokeWidth="0.75"
          />
          <line x1="29.25" y1="7.5" x2="29.25" y2="9.5" stroke="#F2E3E0" strokeOpacity="0.65" strokeWidth="1.2" />
          <text
            x="29.25"
            y="13.4"
            textAnchor="middle"
            fill="#F2E3E0"
            fillOpacity="0.88"
            fontSize="5"
            fontFamily="ui-monospace, SFMono-Regular, monospace"
            fontWeight="700"
          >
            F
          </text>

          {/* Tail light */}
          <rect x="11.2" y="15.2" width="1.4" height="3" rx="0.5" fill="#ff4d3d" />

          {/* Cab / Tractor Unit */}
          <path
            d="M42 7.5H50.2C51.1 7.5 51.9 8.0 52.3 8.8L55.2 13.8C55.6 14.5 55.8 15.2 55.8 16.0V19.5H42V7.5Z"
            fill="#240c08"
            stroke="#F2E3E0"
            strokeOpacity="0.82"
            strokeWidth="1"
            strokeLinejoin="round"
          />

          {/* Slanted Windshield */}
          <path
            d="M44.5 9.2H49.7L52.6 13.6H44.5V9.2Z"
            fill="#0c0302"
            stroke="#F2E3E0"
            strokeOpacity="0.48"
            strokeWidth="0.7"
            strokeLinejoin="round"
          />
          {/* Windshield sheen */}
          <line x1="46" y1="9.8" x2="48" y2="13" stroke="#F2E3E0" strokeOpacity="0.25" strokeWidth="0.8" />

          {/* Cab door seam & handle */}
          <line x1="48.5" y1="13.8" x2="48.5" y2="19.2" stroke="#F2E3E0" strokeOpacity="0.22" strokeWidth="0.6" />
          <line x1="45.2" y1="15.3" x2="46.8" y2="15.3" stroke="#F2E3E0" strokeOpacity="0.5" strokeWidth="0.8" />

          {/* Side mirror */}
          <rect x="49.8" y="10.2" width="1.2" height="2.4" rx="0.4" fill="#F2E3E0" fillOpacity="0.6" />

          {/* Front Headlight & Grille */}
          <rect x="55" y="15.4" width="1.5" height="2.4" rx="0.5" fill="#F2E3E0" />
          <line x1="55.8" y1="18.6" x2="57" y2="18.6" stroke="#F2E3E0" strokeOpacity="0.65" strokeWidth="1.2" strokeLinecap="round" />

          {/* Chassis rail connecting cargo & cab */}
          <rect x="12" y="19.5" width="44.2" height="1.8" rx="0.5" fill="#140503" stroke="#F2E3E0" strokeOpacity="0.45" strokeWidth="0.6" />

          {/* Rear Wheel (spinning) */}
          <g className="bb-wheel-spin" style={{ transformOrigin: "20.5px 21.3px" }}>
            <circle cx="20.5" cy="21.3" r="3.4" fill="#0c0302" stroke="#F2E3E0" strokeOpacity="0.85" strokeWidth="1" />
            <circle cx="20.5" cy="21.3" r="1.4" fill="#1a0805" stroke="#F2E3E0" strokeOpacity="0.65" strokeWidth="0.7" />
            <line x1="17.8" y1="21.3" x2="23.2" y2="21.3" stroke="#F2E3E0" strokeOpacity="0.45" strokeWidth="0.6" />
            <line x1="20.5" y1="18.6" x2="20.5" y2="24" stroke="#F2E3E0" strokeOpacity="0.45" strokeWidth="0.6" />
          </g>

          {/* Front Wheel (spinning) */}
          <g className="bb-wheel-spin" style={{ transformOrigin: "49px 21.3px" }}>
            <circle cx="49" cy="21.3" r="3.4" fill="#0c0302" stroke="#F2E3E0" strokeOpacity="0.85" strokeWidth="1" />
            <circle cx="49" cy="21.3" r="1.4" fill="#1a0805" stroke="#F2E3E0" strokeOpacity="0.65" strokeWidth="0.7" />
            <line x1="46.3" y1="21.3" x2="51.7" y2="21.3" stroke="#F2E3E0" strokeOpacity="0.45" strokeWidth="0.6" />
            <line x1="49" y1="18.6" x2="49" y2="24" stroke="#F2E3E0" strokeOpacity="0.45" strokeWidth="0.6" />
          </g>
        </svg>
      </div>
    </div>
  );
}
