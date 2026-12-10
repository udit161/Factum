import { useState, type ReactNode } from "react";

interface Card3DBoxProps {
  children: ReactNode;
  className?: string;
}

export function Card3DBox({ children, className = "" }: Card3DBoxProps) {
  const [tilt, setTilt] = useState({ rx: 2.5, ry: -4 });

  const handleMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const nx = (e.clientX - rect.left) / rect.width - 0.5;
    const ny = (e.clientY - rect.top) / rect.height - 0.5;
    setTilt({
      rx: Number((-ny * 7).toFixed(2)),
      ry: Number((nx * 9).toFixed(2)),
    });
  };

  return (
    <div className="bb-3d-stage">
      <div
        className={`bb-card bb-3d-box ${className}`}
        style={{ transform: `rotateX(${tilt.rx}deg) rotateY(${tilt.ry}deg)` }}
        onMouseMove={handleMouseMove}
        onMouseLeave={() => setTilt({ rx: 2.5, ry: -4 })}
      >
        <div className="bb-3d-box-sm__top" aria-hidden="true">
          <div className="mx-auto h-full w-10 border-x border-[#F2E3E0]/30 bg-[#F2E3E0]/10" />
        </div>
        <div className="bb-3d-box-sm__side" aria-hidden="true" />
        <div className="relative bg-[#1a0805]/90 p-5">
          <div
            className="pointer-events-none absolute top-0 left-1/2 h-2.5 w-10 -translate-x-1/2 border-x border-b border-[#F2E3E0]/30 bg-[#F2E3E0]/10"
            aria-hidden="true"
          />
          {children}
        </div>
      </div>
    </div>
  );
}
