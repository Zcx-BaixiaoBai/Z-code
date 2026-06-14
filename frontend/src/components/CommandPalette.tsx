import React, { useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Sparkles, MessageSquare, BookOpen, Users, Settings as SettingsIcon, Target,
  Sun, Moon, Languages, LogOut, FileUp, Plus, RefreshCcw, Bell, Eye, Activity,
  type LucideIcon,
} from 'lucide-react';

/* v7-快捷-1: command palette (Cmd+K / Ctrl+K).

A flat list of typed commands. Each command has:
- id: unique
- title: shown in the palette
- hint: secondary text
- icon: lucide icon component
- group: for visual grouping in the list
- run: callback receiving { close, navigate, ... }
*/

export type Command = {
  id: string;
  title: string;
  hint?: string;
  icon?: LucideIcon;
  group?: string;
  run: (ctx: { close: () => void; navigate: (p: string) => void }) => void;
};

interface CommandPaletteProps {
  open: boolean;
  onClose: () => void;
  commands: Command[];
}

export const CommandPalette: React.FC<CommandPaletteProps> = ({ open, onClose, commands }) => {
  const [query, setQuery] = useState('');
  const [active, setActive] = useState(0);
  const inputRef = useRef<HTMLInputElement | null>(null);
  const listRef = useRef<HTMLDivElement | null>(null);
  const navigate = useNavigate();
  const close = () => onClose();

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return commands;
    return commands.filter((c) =>
      c.title.toLowerCase().includes(q) || (c.hint || '').toLowerCase().includes(q)
    );
  }, [commands, query]);

  // Reset state when palette opens
  useEffect(() => {
    if (open) {
      setQuery('');
      setActive(0);
      setTimeout(() => inputRef.current?.focus(), 30);
    }
  }, [open]);

  // Keyboard nav
  useEffect(() => {
    if (!open) return;
    const handler = (e: KeyboardEvent) => {
      if (e.key === 'ArrowDown') {
        e.preventDefault();
        setActive((i) => Math.min(i + 1, filtered.length - 1));
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        setActive((i) => Math.max(i - 1, 0));
      } else if (e.key === 'Enter') {
        e.preventDefault();
        const c = filtered[active];
        if (c) c.run({ close, navigate });
      } else if (e.key === 'Escape') {
        e.preventDefault();
        close();
      }
    };
    document.addEventListener('keydown', handler);
    return () => document.removeEventListener('keydown', handler);
  }, [open, filtered, active, close, navigate]);

  // Keep active item in view
  useEffect(() => {
    const el = listRef.current?.querySelector(`[data-cmd-active="true"]`) as HTMLElement | null;
    if (el) el.scrollIntoView({ block: 'nearest' });
  }, [active]);

  if (!open) return null;

  // Group filtered commands by group key, preserving original order
  const groups: Record<string, Command[]> = {};
  filtered.forEach((c) => {
    (groups[c.group || 'Other'] = groups[c.group || 'Other'] || []).push(c);
  });

  let runningIndex = -1;
  return (
    <div
      className="modal-overlay"
      onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}
      role="dialog"
      aria-modal="true"
      aria-label="Command palette"
    >
      <div
        className="modal-content max-w-xl"
        style={{ maxHeight: '70vh', display: 'flex', flexDirection: 'column' }}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center gap-2 border-b px-3 py-2.5" style={{ borderColor: 'var(--border-subtle)' }}>
          <Search size={15} style={{ color: 'var(--text-tertiary)' }} />
          <input
            ref={inputRef}
            type="text"
            placeholder="Type a command or search..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className="flex-1 bg-transparent text-sm outline-none"
            style={{ color: 'var(--text-primary)' }}
            aria-label="Command search"
          />
          <kbd className="rounded border px-1.5 py-0.5 text-[10px]" style={{ borderColor: 'var(--border-subtle)', color: 'var(--text-tertiary)' }}>esc</kbd>
        </div>
        <div ref={listRef} className="overflow-auto py-1" style={{ maxHeight: '50vh' }}>
          {filtered.length === 0 && (
            <div className="px-4 py-6 text-center text-sm" style={{ color: 'var(--text-tertiary)' }}>
              No commands match "{query}".
            </div>
          )}
          {Object.entries(groups).map(([group, items]) => (
            <div key={group} className="py-1">
              <div className="px-4 py-1 text-[10px] uppercase tracking-wider" style={{ color: 'var(--text-tertiary)' }}>
                {group}
              </div>
              {items.map((c) => {
                runningIndex += 1;
                const isActive = runningIndex === active;
                const Icon = c.icon || Sparkles;
                return (
                  <button
                    key={c.id}
                    type="button"
                    data-cmd-active={isActive}
                    onMouseEnter={() => setActive(runningIndex)}
                    onClick={() => c.run({ close, navigate })}
                    className="w-full text-left px-4 py-2 flex items-center gap-3"
                    style={{
                      backgroundColor: isActive ? 'var(--bg-tertiary)' : 'transparent',
                      color: 'var(--text-primary)',
                    }}
                    aria-label={c.title}
                  >
                    <Icon size={14} style={{ color: 'var(--text-tertiary)' }} />
                    <span className="flex-1 text-sm">{c.title}</span>
                    {c.hint && (
                      <span className="text-[11px]" style={{ color: 'var(--text-tertiary)' }}>
                        {c.hint}
                      </span>
                    )}
                  </button>
                );
              })}
            </div>
          ))}
        </div>
        <div className="border-t px-3 py-2 flex items-center justify-between text-[11px]" style={{ borderColor: 'var(--border-subtle)', color: 'var(--text-tertiary)' }}>
          <div className="flex items-center gap-2">
            <kbd className="rounded border px-1.5 py-0.5 text-[10px]" style={{ borderColor: 'var(--border-subtle)' }}>↑</kbd>
            <kbd className="rounded border px-1.5 py-0.5 text-[10px]" style={{ borderColor: 'var(--border-subtle)' }}>↓</kbd>
            <span>navigate</span>
            <kbd className="rounded border px-1.5 py-0.5 text-[10px] ml-2" style={{ borderColor: 'var(--border-subtle)' }}>↵</kbd>
            <span>select</span>
          </div>
          <span>{filtered.length} command{filtered.length === 1 ? '' : 's'}</span>
        </div>
      </div>
    </div>
  );
};

// Inline Search icon to avoid extra lucide import in palette
const Search: React.FC<{ size?: number; style?: React.CSSProperties }> = ({ size = 14, style }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" style={style}>
    <circle cx="11" cy="11" r="7" />
    <line x1="21" y1="21" x2="16.65" y2="16.65" />
  </svg>
);

/* Hook: bind Cmd+K / Ctrl+K / "/" globally to open the palette. Returns
[open, setOpen] so a component can wire it into CommandPalette. */
export function useCommandPaletteHotkey(): [boolean, React.Dispatch<React.SetStateAction<boolean>>] {
  const [open, setOpen] = useState(false);
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      const inEditable =
        target &&
        (target.tagName === 'INPUT' ||
          target.tagName === 'TEXTAREA' ||
          target.isContentEditable);
      // Cmd+K / Ctrl+K works even in inputs.
      if ((e.metaKey || e.ctrlKey) && (e.key === 'k' || e.key === 'K')) {
        e.preventDefault();
        setOpen((v) => !v);
        return;
      }
      // "/" alone opens only when not typing.
      if (!inEditable && e.key === '/' && !e.metaKey && !e.ctrlKey) {
        e.preventDefault();
        setOpen((v) => !v);
      }
    };
    document.addEventListener('keydown', handler);
    return () => document.removeEventListener('keydown', handler);
  }, []);
  return [open, setOpen];
}

/* Default commands registry: navigate + theme + signout. Pages can extend
this list with page-specific commands via the useExtraCommands context. */
export function defaultCommands(opts: {
  toggleTheme: () => void;
  cycleLanguage: () => void;
  signOut: () => void;
  refresh: () => void;
}): Command[] {
  return [
    { id: 'nav.work', title: 'Go to Work', hint: 'Open the agent composer', icon: Sparkles, group: 'Main',
      run: ({ navigate }) => navigate('/work') },
    { id: 'nav.qa', title: 'Go to Q&A', hint: 'Ask the knowledge base', icon: MessageSquare, group: 'Main',
      run: ({ navigate }) => navigate('/qa') },
    { id: 'nav.workspace', title: 'Go to Workspace', hint: 'Goal / Plan / Computer Use', icon: Target, group: 'Main',
      run: ({ navigate }) => navigate('/workspace') },
    { id: 'nav.kb', title: 'Go to Knowledge Base', hint: 'Manage documents and folders', icon: BookOpen, group: 'Main',
      run: ({ navigate }) => navigate('/kb') },
    { id: 'nav.users', title: 'Go to Users', hint: 'Identities and accounts', icon: Users, group: 'Main',
      run: ({ navigate }) => navigate('/admin/users') },
    { id: 'nav.settings', title: 'Go to Settings', hint: 'Preferences and admin', icon: SettingsIcon, group: 'Main',
      run: ({ navigate }) => navigate('/settings') },
    { id: 'theme.toggle', title: 'Toggle theme', hint: 'Switch dark / light', icon: Moon, group: 'Theme',
      run: ({ close }) => { opts.toggleTheme(); close(); } },
    { id: 'lang.cycle', title: 'Cycle language', hint: 'English / Chinese', icon: Languages, group: 'Theme',
      run: ({ close }) => { opts.cycleLanguage(); close(); } },
    { id: 'help.shortcuts', title: 'Keyboard shortcuts', hint: 'Cmd+K / / / esc', icon: Bell, group: 'Help',
      run: ({ close }) => { close(); } },
    { id: 'help.status', title: 'Token status', hint: 'See /status: usage, cap, health', icon: Activity, group: 'Help',
      run: ({ close }) => { close(); window.dispatchEvent(new CustomEvent('zcode:open-status')); } },
    { id: 'page.refresh', title: 'Refresh current page', hint: 'Reload server data', icon: RefreshCcw, group: 'Actions',
      run: ({ close }) => { opts.refresh(); close(); } },
    { id: 'session.signout', title: 'Sign out', hint: 'Clear session and return to login', icon: LogOut, group: 'Actions',
      run: ({ close }) => { opts.signOut(); close(); } },
  ];
}
