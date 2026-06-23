import React from 'react';

interface ZCodeLogoProps {
  size?: number;
  className?: string;
  showText?: boolean;
  textClassName?: string;
}

/**
 * Z-code brand mark.
 *
 * - Square (default): geometric Z on a blue-gradient rounded square.
 *   Used in toolbars, sidebars, list items, and as the window icon.
 * - With showText: same Z + 'Zcode' wordmark to the right.
 *
 * The Z is drawn as a single SVG polygon (no awkward < > brackets, no
 * curvy strokes). Top bar and bottom bar are mirror-symmetric. The
 * diagonal is a single parallelogram, not a stroke.
 */
export const ZCodeLogo: React.FC<ZCodeLogoProps> = ({
  size = 24,
  className = '',
  showText = false,
  textClassName = '',
}) => {
  // 32x32 viewBox, Z occupies center 62% (z = 9.84 -> 22.16 inset = 4.92)
  // The Z is one closed polygon with 8 vertices.
  return (
    <div className={'inline-flex items-center gap-2 ' + className}>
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
        <defs>
          <linearGradient id="zcode-bg" x1="0" y1="0" x2="32" y2="32">
            <stop offset="0%" stopColor="#3b82f6" />
            <stop offset="100%" stopColor="#1d4ed8" />
          </linearGradient>
          <linearGradient id="zcode-highlight" x1="0" y1="0" x2="0" y2="16">
            <stop offset="0%" stopColor="white" stopOpacity="0.22" />
            <stop offset="100%" stopColor="white" stopOpacity="0" />
          </linearGradient>
        </defs>

        {/* Rounded square background with vertical blue gradient */}
        <rect x="1" y="1" width="30" height="30" rx="7" ry="7" fill="url(#zcode-bg)" />
        {/* Top half highlight for the glassy effect */}
        <rect x="1" y="1" width="30" height="15" rx="7" ry="7" fill="url(#zcode-highlight)" />
        {/* Subtle border */}
        <rect
          x="1.5"
          y="1.5"
          width="29"
          height="29"
          rx="6.5"
          ry="6.5"
          stroke="white"
          strokeOpacity="0.18"
          strokeWidth="1"
          fill="none"
        />

        {/* Geometric Z: 8-vertex polygon. Top bar == Bottom bar (mirrored). */}
        <polygon
          points="
            9.84,9.84
            22.16,9.84
            22.16,12.4
            12.4,19.6
            22.16,19.6
            22.16,22.16
            9.84,22.16
            9.84,19.6
            19.6,12.4
            9.84,12.4
          "
          fill="white"
        />

        {/* Accent dot at the Z center (modern brand touch) */}
        <circle cx="16" cy="16" r="0.9" fill="white" fillOpacity="0.45" />
      </svg>
      {showText && (
        <span
          className={'text-sm font-semibold tracking-tight ' + textClassName}
          style={{ color: 'var(--text-primary)' }}
        >
          Zcode
        </span>
      )}
    </div>
  );
};
