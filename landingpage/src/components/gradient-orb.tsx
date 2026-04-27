"use client";

/**
 * GradientOrb — Animated glowing orb behind hero text.
 * Uses requestAnimationFrame with raw DOM div elements (no Framer Motion).
 */

import { useEffect, useRef } from "react";

export function GradientOrb() {
  const orbRef = useRef<HTMLDivElement>(null);
  const secondaryRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const orb = orbRef.current;
    const secondary = secondaryRef.current;
    if (!orb || !secondary) return;

    let frame = 0;
    let x = 0;
    let y = 0;
    let vx = 0.4;
    let vy = 0.3;

    const animate = () => {
      frame++;

      x += vx;
      y += vy;
      if (x > 60 || x < -60) vx *= -0.98;
      if (y > 40 || y < -40) vy *= -0.98;

      const pulse = Math.sin(frame * 0.008) * 0.15 + 0.85;
      const scalePulse = Math.sin(frame * 0.006) * 0.08 + 1;

      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      (orb as any).style.transform = `translate(${x}px, ${y}px) scale(${scalePulse})`;
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      (orb as any).style.opacity = String(pulse);

      const sx = Math.sin(frame * 0.004) * 12;
      const sy = Math.cos(frame * 0.003) * 8;
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      (secondary as any).style.transform = `translate(${sx}px, ${sy}px)`;

      requestAnimationFrame(animate);
    };

    const id = requestAnimationFrame(animate);
    return () => cancelAnimationFrame(id);
  }, []);

  return (
    <div
      ref={orbRef}
      className="pointer-events-none absolute inset-0 flex items-center justify-center"
      style={{ zIndex: 0 }}
    >
      <div
        style={{
          width: 480,
          height: 480,
          background:
            "radial-gradient(circle at center, rgba(74,222,128,0.18) 0%, rgba(16,185,129,0.08) 40%, transparent 70%)",
          filter: "blur(40px)",
          borderRadius: "9999px",
          transform: "scale(1.2)",
        }}
      />
      <div
        ref={secondaryRef}
        className="pointer-events-none absolute rounded-full"
        style={{
          width: 240,
          height: 240,
          top: "20%",
          right: "15%",
          background:
            "radial-gradient(circle at center, rgba(52,211,153,0.12) 0%, transparent 70%)",
          filter: "blur(30px)",
        }}
      />
    </div>
  );
}
