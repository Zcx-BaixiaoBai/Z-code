import React from 'react';

interface ContextRingProps {
  used?: number;
  total?: number;
  size?: number;
}

export const ContextRing: React.FC<ContextRingProps> = ({ used = 0, total = 100, size = 48 }) => {
  const safeTotal = Math.max(total, 1);
  const pct = Math.min(100, Math.round((used / safeTotal) * 100));
  const r = (size / 2) - 5;
  const circumference = 2 * Math.PI * r;
  const offset = circumference - (pct / 100) * circumference;
  const color = pct < 50 ? '#22c55e' : pct < 80 ? '#eab308' : '#ef4444';
  const center = size / 2;

  return (
    <div
      className="metric-ring animate-pulse-ring"
      style={{ width: size, height: size }}
      title={`Context: ${used}/${safeTotal} (${pct}%)`}
    >
      <svg
        className="h-full w-full -rotate-90"
        viewBox={`0 0 ${size} ${size}`}
      >
        {/* Background track */}
        <circle
          cx={center}
          cy={center}
          r={r}
          fill="none"
          stroke="var(--border-subtle)"
          strokeWidth="4"
        />
        {/* Progress arc */}
        <circle
          cx={center}
          cy={center}
          r={r}
          fill="none"
          stroke={color}
          strokeWidth="4"
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          style={{ transition: 'stroke-dashoffset 0.5s ease-out, stroke 0.3s ease' }}
        />
      </svg>
      <div
        className="absolute inset-0 flex items-center justify-center text-[11px] font-semibold"
        style={{ color: 'var(--text-secondary)' }}
      >
        {pct}%
      </div>
    </div>
  );
};