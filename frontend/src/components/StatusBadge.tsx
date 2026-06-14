import React, { useEffect, useState } from 'react';
import apiClient from '../services/api';
import { Activity, Cpu, Zap } from 'lucide-react';

interface MeResponse {
  id: string;
  username: string;
  display_name?: string;
  token_limit: number;
  token_used: number;
}

/**
 * v8-B11: compact badge in the Layout header that surfaces the
 * operator's token usage. Polls /auth/me every 30s and shows
 *   - used / limit (or "unlimited" if limit == 0)
 *   - a thin progress bar
 *   - color shifts to warning/danger at 75% / 95% utilization
 *
 * Clicking the badge opens a popover with the same numbers in a
 * larger, more legible layout (and acts as the in-app equivalent
 * of Codex CLI's `/status` command).
 */
export const StatusBadge: React.FC = () => {
  const [me, setMe] = useState<MeResponse | null>(null);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    let alive = true;
    const load = async () => {
      try {
        // /me is on the auth router; call it directly via the client
        const data = await (await fetch('/api/v1/auth/me', {
          headers: apiClient.getToken() ? { Authorization: `Bearer ${apiClient.getToken()}` } : {},
          credentials: 'include',
        })).json();
        if (alive) setMe(data);
      } catch {
        // swallow; the badge is best-effort
      }
    };
    load();
    const t = setInterval(load, 30_000);
    // v8-B11: listen for /status palette command
    const onOpen = () => setOpen(true);
    window.addEventListener('zcode:open-status', onOpen);
    return () => { alive = false; clearInterval(t); window.removeEventListener('zcode:open-status', onOpen); };
  }, []);

  if (!me) return null;
  const used = Number(me.token_used || 0);
  const limit = Number(me.token_limit || 0);
  const unlimited = !limit;
  const pct = unlimited ? 0 : Math.min(100, Math.round((used / limit) * 100));
  const color = unlimited ? 'var(--success, #10b981)' : pct >= 95 ? 'var(--danger, #ef4444)' : pct >= 75 ? 'var(--warning, #f59e0b)' : 'var(--accent)';

  return (
    <div className="relative" data-menu="status">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-label="Token status"
        title="Token usage (click for details)"
        className="pill"
        style={{ gap: 6 }}
      >
        <Activity size={13} />
        <span style={{ fontVariantNumeric: 'tabular-nums' }}>
          {unlimited ? '∞' : `${pct}%`}
        </span>
      </button>
      {open && (
        <div
          className="absolute right-0 mt-2 w-64 surface p-3 z-50 animate-soft-in"
          role="dialog"
          aria-label="Token status popover"
        >
          <div className="flex items-center justify-between mb-2">
            <div className="text-sm font-semibold flex items-center gap-1.5">
              <Cpu size={14} /> Token usage
            </div>
            <button
              className="text-[11px]"
              style={{ color: 'var(--text-tertiary)' }}
              onClick={() => setOpen(false)}
              aria-label="Close status"
            >
              esc
            </button>
          </div>
          <div className="text-[12px] mb-2" style={{ color: 'var(--text-tertiary)' }}>
            {me.display_name || me.username}
          </div>
          <div className="flex items-baseline gap-2 mb-1">
            <span className="text-xl font-semibold" style={{ color }}>
              {used.toLocaleString()}
            </span>
            <span style={{ color: 'var(--text-tertiary)' }}>
              / {unlimited ? 'unlimited' : limit.toLocaleString()}
            </span>
          </div>
          {!unlimited && (
            <div className="h-1.5 rounded-full overflow-hidden" style={{ backgroundColor: 'var(--bg-tertiary)' }}>
              <div style={{ width: `${pct}%`, height: '100%', backgroundColor: color, transition: 'width 300ms' }} />
            </div>
          )}
          <div className="mt-3 text-[11px]" style={{ color: 'var(--text-tertiary)' }}>
            {unlimited
              ? 'No token cap configured for this user.'
              : pct >= 95 ? '⚠ Approaching the token limit. Ask an admin to raise the cap.'
              : pct >= 75 ? 'Heads up: you are past 75% of your token cap.'
              : 'Quota healthy.'}
          </div>
          <div className="mt-3 flex items-center gap-1 text-[11px]" style={{ color: 'var(--text-tertiary)' }}>
            <Zap size={11} /> Polled every 30s from /auth/me
          </div>
        </div>
      )}
    </div>
  );
};

