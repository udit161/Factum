const STARS = [
  { x: 6, y: 12, size: 2, dur: 3.2, delay: 0.1, warm: true },
  { x: 14, y: 26, size: 1.5, dur: 4.1, delay: 1.2, warm: false },
  { x: 22, y: 8, size: 2.5, dur: 3.6, delay: 0.6, warm: true },
  { x: 28, y: 42, size: 1.5, dur: 4.8, delay: 2.1, warm: true },
  { x: 35, y: 18, size: 2, dur: 3.4, delay: 1.7, warm: false },
  { x: 41, y: 64, size: 1.5, dur: 5.0, delay: 0.4, warm: true },
  { x: 48, y: 11, size: 2, dur: 3.9, delay: 2.6, warm: true },
  { x: 52, y: 34, size: 2.5, dur: 4.3, delay: 0.9, warm: false },
  { x: 57, y: 78, size: 1.5, dur: 3.7, delay: 1.5, warm: true },
  { x: 63, y: 15, size: 2, dur: 4.6, delay: 2.9, warm: true },
  { x: 68, y: 48, size: 1.5, dur: 3.5, delay: 0.3, warm: false },
  { x: 74, y: 22, size: 2.5, dur: 4.2, delay: 1.9, warm: true },
  { x: 81, y: 10, size: 2, dur: 3.8, delay: 0.8, warm: true },
  { x: 86, y: 38, size: 1.5, dur: 4.9, delay: 2.4, warm: false },
  { x: 92, y: 16, size: 2, dur: 3.3, delay: 1.1, warm: true },
  { x: 95, y: 62, size: 2.5, dur: 4.5, delay: 2.7, warm: true },
  { x: 10, y: 72, size: 2, dur: 4.0, delay: 1.4, warm: true },
  { x: 18, y: 86, size: 1.5, dur: 3.6, delay: 0.5, warm: false },
  { x: 31, y: 81, size: 2, dur: 4.7, delay: 2.2, warm: true },
  { x: 44, y: 89, size: 2.5, dur: 3.9, delay: 1.0, warm: true },
  { x: 66, y: 86, size: 1.5, dur: 4.4, delay: 0.7, warm: false },
  { x: 79, y: 79, size: 2, dur: 3.5, delay: 2.0, warm: true },
  { x: 89, y: 88, size: 2, dur: 4.1, delay: 1.3, warm: true },
  { x: 8, y: 46, size: 1.5, dur: 4.6, delay: 2.8, warm: true },
  { x: 46, y: 52, size: 2, dur: 3.4, delay: 0.2, warm: false },
  { x: 54, y: 60, size: 1.5, dur: 4.2, delay: 1.8, warm: true },
  { x: 93, y: 44, size: 1.5, dur: 3.7, delay: 0.6, warm: true },
  { x: 25, y: 58, size: 2, dur: 4.8, delay: 2.5, warm: true },
];

export function StarfieldBg() {
  return (
    <div className="pointer-events-none absolute inset-0 overflow-hidden" aria-hidden="true">
      {STARS.map((s, idx) => (
        <span
          key={idx}
          className="bb-twinkle-star"
          style={{
            left: `${s.x}%`,
            top: `${s.y}%`,
            width: `${s.size}px`,
            height: `${s.size}px`,
            backgroundColor: s.warm ? "#c98664" : "#F2E3E0",
            boxShadow: s.warm
              ? "0 0 8px rgba(201, 134, 100, 0.75)"
              : "0 0 7px rgba(242, 227, 224, 0.55)",
            animationDuration: `${s.dur}s`,
            animationDelay: `${s.delay}s`,
          }}
        />
      ))}
    </div>
  );
}
