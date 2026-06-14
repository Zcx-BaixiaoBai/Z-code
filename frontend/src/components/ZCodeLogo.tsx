import React from 'react';

interface ZCodeLogoProps {
  size?: number;
  className?: string;
  showText?: boolean;
}

export const ZCodeLogo: React.FC<ZCodeLogoProps> = ({ size = 24, className = '', showText = false }) => {
  return (
    <div className={`inline-flex items-center gap-2 ${className}`}>
      <svg
        width={size}
        height={size}
        viewBox="0 0 32 32"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        role="img"
        aria-label="Zcode logo"
        focusable="false"
      >
        <title>Z-code</title>
        {/* Rounded square background */}
        <rect x="1" y="1" width="30" height="30" rx="8" ry="8" fill="url(#zcode-gradient)" />
        <rect x="1" y="1" width="30" height="30" rx="8" ry="8" stroke="url(#zcode-stroke)" strokeWidth="1" fill="none" />

        {/* Z letter */}
        <path
          d="M9 10.5h14l-12 11h12"
          stroke="white"
          strokeWidth="2.5"
          strokeLinecap="round"
          strokeLinejoin="round"
          fill="none"
        />

        {/* Code bracket accent */}
        <path
          d="M6 12l-2.5 4L6 20"
          stroke="rgba(255,255,255,0.4)"
          strokeWidth="1.5"
          strokeLinecap="round"
          strokeLinejoin="round"
          fill="none"
        />
        <path
          d="M26 12l2.5 4L26 20"
          stroke="rgba(255,255,255,0.4)"
          strokeWidth="1.5"
          strokeLinecap="round"
          strokeLinejoin="round"
          fill="none"
        />

        <defs>
          <linearGradient id="zcode-gradient" x1="0" y1="0" x2="32" y2="32">
            <stop offset="0%" stopColor="#2563eb" />
            <stop offset="100%" stopColor="#1d4ed8" />
          </linearGradient>
          <linearGradient id="zcode-stroke" x1="0" y1="0" x2="32" y2="32">
            <stop offset="0%" stopColor="rgba(255,255,255,0.15)" />
            <stop offset="100%" stopColor="rgba(255,255,255,0.05)" />
          </linearGradient>
        </defs>
      </svg>
      {showText && (
        <span className="text-sm font-semibold tracking-tight" style={{ color: 'var(--text-primary)' }}>
          Z-code
        </span>
      )}
    </div>
  );
};