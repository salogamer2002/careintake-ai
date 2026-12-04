"use client";
import { motion } from "framer-motion";

/** Staggered entrance for page sections — subtle, 300ms, no layout shift. */
export function Reveal({ children, delay = 0, className }: { children: React.ReactNode; delay?: number; className?: string }) {
  return (
    <motion.div className={className} initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.45, delay, ease: [0.22, 1, 0.36, 1] }}>
      {children}
    </motion.div>
  );
}

/** Decorative voice orb (hero + login). Purely visual; not tied to call data. */
export function HeroOrb({ size = 220 }: { size?: number }) {
  return (
    <div className="relative grid place-items-center" style={{ width: size * 1.45, height: size * 1.45 }}>
      {[0, 1, 2].map((i) => (
        <span key={i} className="absolute rounded-full border border-sky-brand/25 animate-pulse-ring" style={{ inset: size * 0.2, animationDelay: `${i * 0.8}s` }} />
      ))}
      <motion.div className="relative rounded-full" style={{ width: size, height: size, background: "conic-gradient(from 200deg, #1c9ad6, #7a5cf0, #c4b5fd, #38bdf8, #1c9ad6)", boxShadow: "0 40px 90px -30px rgba(122,92,240,.55), inset 0 -24px 60px rgba(11,27,77,.25)" }}
        animate={{ scale: [1, 1.04, 0.98, 1.03, 1] }} transition={{ repeat: Infinity, duration: 5, ease: "easeInOut" }}>
        <motion.div className="absolute inset-0 rounded-full mix-blend-screen" animate={{ rotate: 360 }} transition={{ repeat: Infinity, duration: 14, ease: "linear" }}
          style={{ background: "radial-gradient(circle at 30% 25%, rgba(255,255,255,.85), transparent 40%), radial-gradient(circle at 75% 80%, rgba(56,189,248,.7), transparent 45%)" }} />
        <div className="absolute inset-0 grid place-items-center">
          <div className="flex h-12 items-center gap-1.5">
            {[0.5, 0.9, 1, 0.7, 0.95, 0.6].map((m, i) => (
              <motion.span key={i} className="w-[5px] rounded-full bg-white/90" animate={{ height: [10, 10 + 34 * m, 10] }} transition={{ repeat: Infinity, duration: 1 + i * 0.13, ease: "easeInOut" }} />
            ))}
          </div>
        </div>
      </motion.div>
    </div>
  );
}
