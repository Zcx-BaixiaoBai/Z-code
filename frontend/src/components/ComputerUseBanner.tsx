import React, { useEffect, useState } from 'react';
import { MonitorSmartphone, Loader2, X } from 'lucide-react';
import { workspaceApi } from '../services/api';
import { ZCodeLogo } from './ZCodeLogo';

interface ComputerUseBannerProps {
  refreshInterval?: number;
  onInterrupt?: () => void;
}

export const ComputerUseBanner: React.FC<ComputerUseBannerProps> = ({ refreshInterval = 5000, onInterrupt }) => {
  const [status, setStatus] = useState<string>('idle');
  const [tools, setTools] = useState<string[]>([]);
  const [visible, setVisible] = useState(false);
  const [dismissed, setDismissed] = useState(false);

  useEffect(() => {
    let mounted = true;
    let timer: ReturnType<typeof setInterval>;

    const poll = async () => {
      try {
        const data = await workspaceApi.getStatus();
        if (!mounted) return;
        const cu = data?.computerUse;
        if (cu) {
          setStatus(cu.status || 'idle');
          setTools(cu.activeTools || []);
        }
      } catch {
        // ignore polling errors
      }
    };

    poll();
    timer = setInterval(poll, refreshInterval);
    return () => { mounted = false; clearInterval(timer); };
  }, [refreshInterval]);

  useEffect(() => {
    if (status === 'active' || status === 'blocked') setDismissed(false);
  }, [status]);

  if (status === 'idle' || dismissed) return null;

  const isBlocked = status === 'blocked';
  const accent = isBlocked ? '#f59e0b' : '#3b82f6';
  const gradient = isBlocked
    ? 'linear-gradient(90deg, #b45309 0%, #f59e0b 45%, #b45309 100%)'
    : 'linear-gradient(90deg, #2563eb 0%, #3b82f6 45%, #2563eb 100%)';
  const shadow = isBlocked
    ? '0 2px 18px rgba(245, 158, 11, 0.45)'
    : '0 2px 18px rgba(37, 99, 235, 0.45)';
  const headline = isBlocked
    ? 'Z-code is blocked on Computer Use'
    : 'Z-code is using Computer Use';
  const statusText = isBlocked ? 'Blocked' : 'Active';

  return (
    <div
      className="computer-use-banner animate-slide-down"
      role="status"
      aria-live="polite"
      style={{
        position: 'fixed',
        top: 0,
        left: 0,
        right: 0,
        zIndex: 40,  /* v5-??-4 fix: was 110, lower than modal-overlay z=50 so CU banner never covers modals */
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        gap: 10,
        padding: '6px 16px',
        color: 'white',
        fontSize: 13,
        fontWeight: 600,
        letterSpacing: '0.01em',
        background: gradient,
        boxShadow: shadow,
        borderBottom: '1px solid rgba(255,255,255,0.12)',
        pointerEvents: 'none',
      }}
    >
      <ZCodeLogo size={16} />
      <Loader2 size={14} className="animate-spin" />
      <MonitorSmartphone size={14} />
      <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
        {headline}
        <span
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            padding: '1px 8px',
            borderRadius: 999,
            background: 'rgba(255,255,255,0.18)',
            fontSize: 11,
            fontWeight: 600,
            letterSpacing: '0.02em',
            textTransform: 'uppercase',
          }}
        >
          {statusText}
        </span>
      </span>
      {tools.length > 0 && (
        <span style={{ opacity: 0.85, fontSize: 12, fontWeight: 500 }}>
          &middot; {tools.join(' \u00b7 ')}
        </span>
      )}
      {onInterrupt && !isBlocked && (
        <button
          onClick={() => { setDismissed(true); onInterrupt(); }}
          title="Hide indicator"
          aria-label="Hide indicator"
          style={{
            marginLeft: 8,
            display: 'inline-flex',
            pointerEvents: 'auto',
            alignItems: 'center',
            gap: 4,
            padding: '2px 8px',
            borderRadius: 8,
            background: 'rgba(255,255,255,0.16)',
            color: 'white',
            fontSize: 11,
            fontWeight: 600,
            border: '1px solid rgba(255,255,255,0.22)',
            cursor: 'pointer',
            transition: 'background 0.15s ease',
          }}
          onMouseEnter={(e) => { e.currentTarget.style.background = 'rgba(255,255,255,0.28)'; }}
          onMouseLeave={(e) => { e.currentTarget.style.background = 'rgba(255,255,255,0.16)'; }}
        >
          <X size={12} /> Hide
        </button>
      )}
    </div>
  );
};
