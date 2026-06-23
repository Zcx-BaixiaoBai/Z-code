import React, { useState, useCallback, useEffect, useRef } from 'react';
import {
  Globe, FolderOpen, Code2, TerminalSquare, MessageSquare, X, Plus,
  RefreshCcw, ArrowUpRight, File, Home, GitCompare, Folder, ChevronDown,
  Github, Cloud, MonitorSmartphone,
} from 'lucide-react';
import { workspaceApi, kbApi, terminalApi } from '../services/api';
import { useI18n } from '../i18n';


// Tab kind -> display label, icon, and the RightPanel sub-view to render
// for that tab. We re-implement the sub-views inline (instead of using
// the legacy RightPanel component) so each tab is independent and can
// hold its own state (currentPath, codeFile, browserUrl, etc.).
type TabKind = 'files' | 'code' | 'browser' | 'terminal' | 'sidechat';

interface Tab {
  id: string;          // unique per-tab key
  kind: TabKind;       // what the tab shows
  title: string;       // user-visible title (defaults to kind label)
  createdAt: number;
}

// Module-scope icon map (icons are React components, not strings).
const KIND_ICONS: Record<TabKind, React.ComponentType<any>> = {
  files:     FolderOpen,
  code:      Code2,
  browser:   Globe,
  terminal:  TerminalSquare,
  sidechat:  MessageSquare,
};
// Preview flags for tabs that aren't fully wired end-to-end.
const KIND_PREVIEW: Record<TabKind, boolean> = {
  files: false, code: false, browser: true, terminal: true, sidechat: true,
};
// Label/hint is i18n, so it's resolved inside the component via getKindMeta().
function getKindMeta(t: (k: string) => string): Record<TabKind, { label: string; icon: React.ComponentType<any>; hint: string; preview?: boolean }> {
  return {
    files:     { label: t('ws.tab.files'),    icon: KIND_ICONS.files,    hint: t('ws.tab.addTabHint') },
    code:      { label: t('ws.tab.code'),     icon: KIND_ICONS.code,     hint: t('ws.tab.addTabHint') },
    browser:   { label: t('ws.tab.browser'),  icon: KIND_ICONS.browser,  hint: t('ws.tab.addTabHint'), preview: true  },
    terminal:  { label: t('ws.tab.terminal'), icon: KIND_ICONS.terminal, hint: t('ws.tab.addTabHint'), preview: true  },
    sidechat:  { label: t('ws.tab.sidechat'), icon: KIND_ICONS.sidechat, hint: t('ws.tab.addTabHint'), preview: true  },
  };
}

interface FileEntry { name: string; path: string; is_dir: boolean; size?: number; }

function genId(p: string) {
  return p + '-' + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
}

function fmtSize(b?: number | null) {
  if (b === null || b === undefined) return '';
  if (b < 1024) return b + ' B';
  if (b < 1024 * 1024) return (b / 1024).toFixed(1) + ' KB';
  if (b < 1024 * 1024 * 1024) return (b / 1024 / 1024).toFixed(1) + ' MB';
  return (b / 1024 / 1024 / 1024).toFixed(2) + ' GB';
}


interface WorkspaceTabsProps {
  open: boolean;
  onClose: () => void;
}

const WS_WIDTH_MIN = 280;
const WS_WIDTH_MAX_PCT = 0.7;  // never more than 70% of the viewport
const WS_WIDTH_KEY = "zcode.wsWidth";

function loadStoredWidth(): number {
  if (typeof window === "undefined") return 460;
  try {
    const v = parseInt(localStorage.getItem(WS_WIDTH_KEY) || "", 10);
    if (Number.isFinite(v) && v >= WS_WIDTH_MIN) {
      const cap = Math.floor(window.innerWidth * WS_WIDTH_MAX_PCT);
      return Math.min(v, cap);
    }
  } catch {}
  return 460;
}


export const WorkspaceTabs: React.FC<WorkspaceTabsProps> = ({
  open, onClose }) => {
  const { t } = useI18n();
  const KIND_META = getKindMeta(t);
  const [tabs, setTabs] = useState<Tab[]>(() => [
    { id: genId('t'), kind: 'files', title: 'Files', createdAt: Date.now() },
  ]);
  const [activeId, setActiveId] = useState<string>('');
  const [pickerOpen, setPickerOpen] = useState(false);
  const pickerAnchorRef = useRef<HTMLDivElement | null>(null);
  useEffect(() => {
    if (!activeId && tabs.length) setActiveId(tabs[0].id);
  }, [tabs, activeId]);
  useEffect(() => {
    if (!open) setPickerOpen(false);
  }, [open]);

  // Click-outside to dismiss the picker
  useEffect(() => {
    if (!pickerOpen) return;
    const onDoc = (e: MouseEvent) => {
      const t = e.target as Node;
      if (pickerAnchorRef.current && !pickerAnchorRef.current.contains(t)) {
        setPickerOpen(false);
      }
    };
    document.addEventListener('mousedown', onDoc);
    return () => document.removeEventListener('mousedown', onDoc);
  }, [pickerOpen]);

  const addTab = useCallback((kind: TabKind) => {
    const t: Tab = {
      id: genId('t'),
      kind,
      title: KIND_META[kind].label,
      createdAt: Date.now(),
    };
    setTabs((arr) => [...arr, t]);
    setActiveId(t.id);
    setPickerOpen(false);
  }, []);

  const closeTab = useCallback((id: string) => {
    setTabs((arr) => {
      const next = arr.filter((t) => t.id !== id);
      if (id === activeId) {
        setActiveId(next.length ? next[next.length - 1].id : '');
      }
      // If we closed the last tab, also collapse the panel
      if (next.length === 0) onClose();
      return next;
    });
  }, [activeId, onClose]);

  // v21-resizable: panel width persisted in localStorage. Drag the
  // left-edge handle to resize. Pointer events are wired below.
  const [wsWidth, setWsWidth] = useState<number>(loadStoredWidth);
  const dragStateRef = useRef<{ startX: number; startW: number; cap: number } | null>(null);

  useEffect(() => {
    const onMove = (e: PointerEvent) => {
      const st = dragStateRef.current;
      if (!st) return;
      const dx = e.clientX - st.startX;
      const next = Math.max(WS_WIDTH_MIN, Math.min(st.cap, st.startW + dx));
      setWsWidth(next);
    };
    const onUp = () => {
      if (dragStateRef.current) {
        dragStateRef.current = null;
        try { localStorage.setItem(WS_WIDTH_KEY, String(Math.round(wsWidthRef.current))); } catch {}
      }
    };
    document.addEventListener("pointermove", onMove);
    document.addEventListener("pointerup", onUp);
    return () => {
      document.removeEventListener("pointermove", onMove);
      document.removeEventListener("pointerup", onUp);
    };
  }, []);

  // Keep a ref to the latest width so the pointerup handler can persist it.
  const wsWidthRef = useRef<number>(wsWidth);
  useEffect(() => { wsWidthRef.current = wsWidth; }, [wsWidth]);

  const startResize = (e: React.PointerEvent<HTMLDivElement>) => {
    e.preventDefault();
    const cap = Math.floor(window.innerWidth * WS_WIDTH_MAX_PCT);
    dragStateRef.current = { startX: e.clientX, startW: wsWidth, cap };
  };

    if (!open) return null;

  const active = tabs.find((t) => t.id === activeId);

  return (
    <div
      className="flex flex-col animate-panel-in relative"
      style={{
        width: wsWidth + "px",
        minWidth: WS_WIDTH_MIN + "px",
        maxWidth: Math.floor((typeof window !== "undefined" ? window.innerWidth : 1280) * WS_WIDTH_MAX_PCT) + "px",
        backgroundColor: "var(--bg-secondary)",
        boxShadow: "-4px 0 12px rgba(0,0,0,0.10)",
      }}
    >
      {/* v21-resizable: drag handle on the LEFT edge. 4px wide, expands
          to 6px on hover with a subtle highlight. */}
      {/* v28-resize: always-visible 6px handle on the left edge with a
          1px hairline indicator in the middle. On hover the handle
          widens its visible region so the operator knows it is grabbable.
          A small grip dot in the middle is also drawn so the handle
          reads as a control, not just a seam. */}
      <div
        onPointerDown={startResize}
        title={t('ws.resize')}
        aria-label="Resize workspace"
        className="group absolute top-0 bottom-0 left-0 z-10 cursor-col-resize"
        style={{ width: "6px", marginLeft: "-3px" }}
      >
        {/* Always-on hairline so the user knows the seam is draggable */}
        <div
          className="absolute top-0 bottom-0 left-1/2 -translate-x-1/2"
          style={{ width: "1px", backgroundColor: "var(--border-default)", opacity: 0.6 }}
        />
        {/* Hover: stronger highlight + grip dots in the middle */}
        <div
          className="absolute top-0 bottom-0 left-0 right-0 opacity-0 group-hover:opacity-100 transition-opacity"
          style={{ backgroundColor: "var(--accent)", opacity: 0.18 }}
        />
        <div
          className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 flex flex-col gap-[3px] opacity-0 group-hover:opacity-100 transition-opacity"
        >
          <span style={{ width: "2px", height: "2px", borderRadius: "50%", backgroundColor: "var(--text-tertiary)" }} />
          <span style={{ width: "2px", height: "2px", borderRadius: "50%", backgroundColor: "var(--text-tertiary)" }} />
          <span style={{ width: "2px", height: "2px", borderRadius: "50%", backgroundColor: "var(--text-tertiary)" }} />
        </div>
      </div>
      {/* Tab bar: a row of tab chips, each with an X to close,
         plus a `+` at the end that opens a small picker to add
         a new tab of any kind. */}
      <div
        className="flex items-center gap-1 px-2 py-1.5"
        style={{ boxShadow: '0 1px 0 var(--border-subtle)' }}
      >
        {tabs.map((tab) => {
          const meta = KIND_META[tab.kind];
          const Icon = meta.icon;
          const on = tab.id === activeId;
          return (
            <div
              key={tab.id}
              role="tab"
              aria-selected={on}
              onClick={() => setActiveId(tab.id)}
              className="group flex items-center gap-1.5 rounded-md px-2 py-1 text-xs cursor-pointer"
              style={{
                backgroundColor: on ? 'var(--bg-tertiary)' : 'transparent',
                color: on ? 'var(--text-primary)' : 'var(--text-secondary)',
                boxShadow: on ? '0 2px 8px rgba(0,0,0,0.18)' : 'none',
              }}
              title={meta.hint}
            >
              <Icon size={11} aria-hidden="true" />
              <span className="max-w-[100px] truncate">{tab.title}{KIND_META[tab.kind].preview ? t('ws.previewBadge') : ''}</span>
              <button
                type="button"
                onClick={(e) => { e.stopPropagation(); closeTab(tab.id); }}
                className="ml-0.5 rounded-sm p-0.5 opacity-60 hover:opacity-100"
                style={{ color: 'var(--text-tertiary)' }}
                aria-label={t('ws.closeTab', { title: tab.title })}
                title={t('ws.closeTab', { title: tab.title })}
              >
                <X size={10} />
              </button>
            </div>
          );
        })}

        {/* Add-tab picker. Click the `+` to open a small menu with the
            five tab kinds. We keep the menu inline (no Modal) so the
            operator stays in context. */}
        <div ref={pickerAnchorRef} className="relative">
          <button
            type="button"
            onClick={() => setPickerOpen((v) => !v)}
            className="flex items-center justify-center rounded-md p-1"
            style={{
              color: 'var(--text-tertiary)',
              backgroundColor: 'var(--bg-secondary)',
            }}
            aria-label={t('ws.tab.addTab')}
            title={t('ws.tab.addTab')}
          >
            <Plus size={12} />
          </button>
          {pickerOpen ? (
            <div
              className="absolute left-0 top-[calc(100%+4px)] z-50 w-44 rounded-md border py-1 animate-soft-in"
              style={{
                backgroundColor: 'var(--bg-secondary)',
                borderColor: 'var(--border-default)',
                boxShadow: '0 8px 24px rgba(0, 0, 0, 0.28)',
              }}
              role="menu"
            >
              {(Object.keys(KIND_META) as TabKind[]).map((k) => {
                const meta = KIND_META[k];
                const Icon = meta.icon;
                return (
                  <button
                    key={k}
                    type="button"
                    role="menuitem"
                    onClick={() => addTab(k)}
                    className="flex w-full items-center gap-2 px-3 py-1.5 text-left text-xs"
                    style={{ color: 'var(--text-secondary)' }}
                    onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = 'var(--bg-tertiary)'; e.currentTarget.style.color = 'var(--text-primary)'; }}
                    onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = 'transparent'; e.currentTarget.style.color = 'var(--text-secondary)'; }}
                  >
                    <Icon size={12} aria-hidden="true" />
                    <span>{meta.label}</span>
                    <span className="ml-auto" style={{ color: 'var(--text-tertiary)', fontSize: 10 }}>{meta.hint}</span>
                  </button>
                );
              })}
            </div>
          ) : null}
        </div>

        {/* Right side: close the whole panel. */}
        <div className="ml-auto flex items-center">
          <button
            type="button"
            onClick={onClose}
            className="flex items-center justify-center rounded-md p-1"
            style={{ color: 'var(--text-tertiary)' }}
            aria-label={t('ws.closePanel')}
            title={t('ws.closePanel')}
          >
            <X size={13} />
          </button>
        </div>
      </div>

      {/* Active tab body. Each kind has its own sub-component. */}
      <div className="flex-1 overflow-hidden">
        {active ? <TabBody tab={active} /> : null}
      </div>
    </div>
  );
};


// One sub-component per tab kind. Each keeps its own state (paths,
// file selections, browser URL) so flipping between tabs and back
// preserves where the operator was.

const TabBody: React.FC<{ tab: Tab }> = ({ tab }) => {
  if (tab.kind === 'files') return <FilesView />;
  if (tab.kind === 'code') return <CodeView />;
  if (tab.kind === 'browser') return <BrowserView />;
  if (tab.kind === 'terminal') return <TerminalView />;
  return <SideChatView />;
};

const FilesView: React.FC = () => {
  const { t } = useI18n();
  // M3: read KB tree + workspace files. The top level shows KBs as
  // directories; clicking a KB shows the documents inside. Workspace
  // files (raw filesystem) remain accessible via the path field.
  const [mode, setMode] = useState<'kb' | 'fs'>('kb');
  const [path, setPath] = useState<string>('.');
  const [files, setFiles] = useState<FileEntry[]>([]);
  const [loading, setLoading] = useState(false);
  useEffect(() => { load(path); }, [path, mode]);
  const load = async (p: string) => {
    setLoading(true);
    try {
      if (mode === 'kb') {
        // Top-level: list KBs. Sub-level: list docs in a KB.
        const r: any = await kbApi.getTree();
        const tree: any[] = r?.tree || [];
        if (p === '.') {
          setFiles(tree.map((n) => ({ name: n.name, path: n.id, is_dir: true, size: undefined })));
        } else {
          const kb = tree.find((n) => n.id === p);
          const docs = (kb?.children || []).map((d: any) => ({
            name: d.name, path: d.id, is_dir: d.type === 'kb', size: undefined,
          }));
          setFiles(docs);
        }
        setPath(p);
      } else {
        const r = await workspaceApi.listFiles(p);
        setFiles((r?.files as FileEntry[]) || []);
        setPath(r?.path || p);
      }
    } catch {} finally { setLoading(false); }
  };
  const goUp = () => {
    const parts = path.split(/[/\\]/);
    parts.pop();
    setPath(parts.length ? parts.join('/') : '.');
  };
  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-1.5 px-3 py-2 text-xs" style={{ boxShadow: '0 1px 0 var(--border-subtle)', color: 'var(--text-secondary)' }}>
        <div className="flex rounded-md overflow-hidden" style={{ backgroundColor: 'var(--bg-tertiary)' }}>
          <button
            type="button"
            className="px-2 py-0.5 text-[10px]"
            style={{
              backgroundColor: mode === 'kb' ? 'var(--bg-tertiary)' : 'transparent',
              color: mode === 'kb' ? 'var(--text-primary)' : 'var(--text-tertiary)',
            }}
            onClick={() => { setMode('kb'); setPath('.'); }}
          >KB</button>
          <button
            type="button"
            className="px-2 py-0.5 text-[10px]"
            style={{
              backgroundColor: mode === 'fs' ? 'var(--bg-tertiary)' : 'transparent',
              color: mode === 'fs' ? 'var(--text-primary)' : 'var(--text-tertiary)',
            }}
            onClick={() => { setMode('fs'); setPath('.'); }}
          >FS</button>
        </div>
        <Home size={11} />
        <button onClick={goUp} className="rounded p-1" style={{ color: 'var(--text-tertiary)' }} title={t('ws.files.up')}>
          <Folder size={11} />
        </button>
        <span className="font-mono text-[11px] flex-1 truncate" style={{ color: 'var(--text-primary)' }}>{path}</span>
        <button onClick={() => load(path)} className="rounded p-1" style={{ color: 'var(--text-tertiary)' }} title={t('ws.files.reload')}>
          <RefreshCcw size={11} />
        </button>
      </div>
      <div className="px-3 pt-2 pb-1 text-[10px] font-semibold uppercase tracking-wider" style={{ color: 'var(--text-tertiary)' }}>
        {t('ws.files.title')}
      </div>
      <div className="flex-1 overflow-auto p-2 text-xs">
        {loading ? <div className="py-4 text-center" style={{ color: 'var(--text-tertiary)' }}>{t('ws.files.loading')}</div> : null}
        {!loading && files.length === 0 ? (
          <div className="py-4 text-center" style={{ color: 'var(--text-tertiary)' }}>{t('ws.files.empty')}</div>
        ) : null}
        {files.map((f) => (
          <button
            key={f.path}
            onClick={() => f.is_dir && setPath(f.path)}
            className="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left"
            style={{ color: 'var(--text-primary)' }}
            onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = 'var(--bg-tertiary)'; }}
            onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = 'transparent'; }}
          >
            {f.is_dir ? <Folder size={12} style={{ color: 'var(--text-tertiary)' }} /> : <File size={12} style={{ color: 'var(--text-tertiary)' }} />}
            <span className="flex-1 truncate">{f.name}</span>
            {f.is_dir ? null : <span style={{ color: 'var(--text-tertiary)' }}>{fmtSize(f.size)}</span>}
          </button>
        ))}
      </div>
    </div>
  );
};

const CodeView: React.FC = () => {
  const { t } = useI18n();
  const [path, setPath] = useState<string>('.');
  const [files, setFiles] = useState<FileEntry[]>([]);
  const [open, setOpen] = useState<string | null>(null);
  const [content, setContent] = useState<string>('');
  const [loading, setLoading] = useState(false);
  useEffect(() => { load(path); }, [path]);
  const load = async (p: string) => {
    setLoading(true);
    try {
      const r = await workspaceApi.listFiles(p);
      setFiles((r?.files as FileEntry[]) || []);
    } catch {} finally { setLoading(false); }
  };
  const openFile = async (p: string) => {
    setOpen(p);
    setContent('');
    try {
      const r: any = await workspaceApi.getFile(p);
      if (r?.kind === 'text') {
        setContent(r.truncated ? `${r.content}\n\n${t('ws.code.previewTruncated', { size: r.size })}` : r.content);
      } else if (r?.kind === 'binary') {
        setContent(t('ws.code.binary', { size: r.size, encoding: r.encoding }));
      } else {
        setContent(t('ws.code.emptyContent'));
      }
    } catch (e: any) { setContent(t('ws.code.failed', { err: e?.message || p })); }
  };
  return (
    <div className="flex h-full">
      <div className="w-48 overflow-auto flex flex-col" style={{ boxShadow: '1px 0 0 var(--border-subtle)' }}>
        <div className="px-3 pt-2 pb-1 text-[10px] font-semibold uppercase tracking-wider" style={{ color: 'var(--text-tertiary)' }}>
          {t('ws.code.title')}
        </div>
        <div className="flex-1 overflow-auto p-1 text-xs">
          {files.map((f) => {
            const isOpen = open === f.path;
            return (
              <button
                key={f.path}
                onClick={() => f.is_dir ? setPath(f.path) : openFile(f.path)}
                className="flex w-full items-center gap-1.5 rounded-md px-2 py-1 text-left"
                style={{
                  color: isOpen ? 'var(--accent)' : 'var(--text-primary)',
                  backgroundColor: isOpen ? 'var(--accent-muted)' : 'transparent',
                  fontWeight: isOpen ? 600 : 400,
                }}
                onMouseEnter={(e) => { if (!isOpen) e.currentTarget.style.backgroundColor = 'var(--bg-tertiary)'; }}
                onMouseLeave={(e) => { if (!isOpen) e.currentTarget.style.backgroundColor = 'transparent'; }}
                title={f.is_dir ? `Open ${f.name}` : `Open ${f.path}`}
              >
                {f.is_dir ? <Folder size={11} /> : <File size={11} />}
                <span className="flex-1 truncate">{f.name}</span>
              </button>
            );
          })}
        </div>
      </div>
      <div className="flex-1 overflow-auto" style={{ backgroundColor: 'var(--bg-primary)', color: 'var(--text-primary)' }}>
        {open ? (
          <CodeContent content={content} loading={loading} />
        ) : (
          <div className="flex h-full flex-col items-center justify-center p-6 text-center" style={{ color: 'var(--text-tertiary)' }}>
            <Code2 size={28} className="mb-2" />
            <div className="text-sm font-medium" style={{ color: 'var(--text-secondary)' }}>{t('ws.code.empty')}</div>
            <div className="mt-1 max-w-[300px] text-xs">{t('ws.code.emptyHint')}</div>
          </div>
        )}
      </div>
    </div>
  );
};

const BrowserView: React.FC = () => {
  const { t } = useI18n();
  const [url, setUrl] = useState<string>('https://example.com');
  const [draft, setDraft] = useState<string>(url);
  // v28-aspect: preset ratios for the embedded browser. 'free' = fill the
  // panel; any 'WxH' value = maintain that aspect ratio, centered.
  const RATIO_PRESETS: Array<{ id: string; label: string; w?: number; h?: number }> = [
    { id: 'free',   label: 'Free (fill panel)' },
    { id: '1960x1080', label: '1960 x 1080', w: 1960, h: 1080 },
    { id: '1920x1080', label: '1920 x 1080', w: 1920, h: 1080 },
    { id: '2560x1440', label: '2560 x 1440', w: 2560, h: 1440 },
    { id: '1280x720',  label: '1280 x 720',  w: 1280, h: 720  },
    { id: 'custom', label: 'Custom...' },
  ];
  const [ratioId, setRatioId] = useState<string>('free');
  const [customW, setCustomW] = useState<number>(1920);
  const [customH, setCustomH] = useState<number>(1080);
  const ratio = RATIO_PRESETS.find((r) => r.id === ratioId) || RATIO_PRESETS[0];
  const targetW = ratio.w ?? (ratioId === 'custom' ? customW : 0);
  const targetH = ratio.h ?? (ratioId === 'custom' ? customH : 0);
  // The container that wraps the iframe. When a ratio is active, we
  // compute the largest box that fits in the available space and
  // maintains W:H. When 'free', the iframe fills the container.
  const wrapRef = React.useRef<HTMLDivElement | null>(null);
  const [box, setBox] = useState<{ w: number; h: number }>({ w: 0, h: 0 });
  useEffect(() => {
    if (ratioId === 'free' || !wrapRef.current) return;
    const el = wrapRef.current;
    const calc = () => {
      const aw = el.clientWidth;
      const ah = el.clientHeight;
      if (aw === 0 || ah === 0 || targetW === 0 || targetH === 0) return;
      const ar = targetW / targetH;
      // Fit the aspect ratio inside the available rect
      let w = aw, h = aw / ar;
      if (h > ah) { h = ah; w = ah * ar; }
      setBox({ w: Math.floor(w), h: Math.floor(h) });
    };
    calc();
    const ro = new ResizeObserver(calc);
    ro.observe(el);
    return () => ro.disconnect();
  }, [ratioId, targetW, targetH]);
  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-1.5 px-2 py-1.5" style={{ boxShadow: '0 1px 0 var(--border-subtle)' }}>
        <Globe size={11} style={{ color: 'var(--text-tertiary)' }} />
        <input
          className="input-field flex-1 text-[11px] py-1"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'Enter') setUrl(draft); }}
          placeholder={t('ws.terminal.urlPh')}
        />
        <select
          value={ratioId}
          onChange={(e) => setRatioId(e.target.value)}
          className="rounded border px-1 py-0.5 text-[10px]"
          style={{
            borderColor: 'var(--border-subtle)',
            backgroundColor: 'var(--bg-tertiary)',
            color: 'var(--text-secondary)',
          }}
          title="Aspect ratio"
          aria-label="Browser aspect ratio"
        >
          {RATIO_PRESETS.map((r) => (
            <option key={r.id} value={r.id}>{r.label}</option>
          ))}
        </select>
        {ratioId === 'custom' ? (
          <span className="flex items-center gap-1 text-[10px]" style={{ color: 'var(--text-tertiary)' }}>
            <input
              type="number"
              className="input-field w-12 text-[10px] py-0.5"
              value={customW}
              onChange={(e) => setCustomW(parseInt(e.target.value) || 1)}
              min={1}
              aria-label="Custom width"
            />
            <span>x</span>
            <input
              type="number"
              className="input-field w-12 text-[10px] py-0.5"
              value={customH}
              onChange={(e) => setCustomH(parseInt(e.target.value) || 1)}
              min={1}
              aria-label="Custom height"
            />
          </span>
        ) : null}
        <button
          type="button"
          className="rounded p-1"
          style={{ color: 'var(--text-tertiary)' }}
          onClick={() => setUrl(draft)}
          title={t('ws.terminal.open')}
          aria-label={t('ws.terminal.open')}
        >
          <ArrowUpRight size={11} />
        </button>
      </div>
      {ratioId === 'free' ? (
        <iframe title="browser" src={url} className="flex-1 border-0 w-full" style={{ backgroundColor: 'var(--bg-primary)', minHeight: 0, minWidth: 0 }} />
      ) : (
        <div ref={wrapRef} className="flex-1 flex items-center justify-center overflow-auto" style={{ minHeight: 0, minWidth: 0, backgroundColor: 'var(--bg-secondary)' }}>
          {box.w > 0 && box.h > 0 ? (
            <iframe
              title="browser"
              src={url}
              className="border"
              style={{
                width: box.w + 'px',
                height: box.h + 'px',
                backgroundColor: 'var(--bg-primary)',
                borderColor: 'var(--border-default)',
                boxShadow: '0 4px 20px rgba(0, 0, 0, 0.25)',
              }}
            />
          ) : null}
          {box.w === 0 || box.h === 0 ? (
            <div className="text-[11px]" style={{ color: 'var(--text-tertiary)' }}>
              {targetW} x {targetH}
            </div>
          ) : null}
        </div>
      )}
    </div>
  );
};


// v21-code: line-numbered file content viewer. Plain monospace with
// hover-to-reveal line numbers on the gutter; no syntax highlighting yet
// (the next milestone will hook Prism or Shiki).
const CodeContent: React.FC<{ content: string; loading: boolean }> = ({ content, loading }) => {
  const { t } = useI18n();
  if (loading) return <div className="p-4 text-center" style={{ color: 'var(--text-tertiary)' }}>{t('ws.files.loading')}</div>;
  if (!content) return <div className="p-4 text-center" style={{ color: 'var(--text-tertiary)' }}>{t('ws.code.emptyContent')}</div>;
  const lines = content.split('\n');
  return (
    <table className="w-full border-collapse text-[12px]" style={{ fontFamily: 'ui-monospace, SFMono-Regular, Menlo, monospace' }}>
      <tbody>
        {lines.map((line, i) => (
          <tr key={i} className="hover:bg-white/[0.02]">
            <td className="select-none pr-3 pl-3 text-right align-top" style={{ width: '1%', color: 'var(--text-tertiary)', userSelect: 'none', minWidth: '3em' }}>
              {i + 1}
            </td>
            <td className="pr-3 whitespace-pre-wrap break-all">{line || '\u00a0'}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
};

const TerminalView: React.FC = () => {
  const { t } = useI18n();
  // H1: real terminal via /api/v1/workspace/terminal. We poll the buffer
  // every 200ms; for an SSE stream version, see streamSSE in api.ts.
  const [command, setCommand] = useState('');
  const [pid, setPid] = useState<string | null>(null);
  const [lines, setLines] = useState<Array<{ ts: number; stream: string; text: string }>>([]);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const linesEndRef = useRef<HTMLDivElement | null>(null);
  const submit = async () => {
    if (!command.trim() || running) return;
    setError(null);
    setRunning(true);
    try {
      const r: any = await terminalApi.run(command);
      setPid(r.pid);
      // Poll the buffer until done.
      const tick = async () => {
        try {
          const buf: any = await terminalApi.buffer(r.pid);
          setLines((buf?.lines as any[]) || []);
          const proc = (buf?.lines && (buf.lines as any[]).length > 0) ? (buf.lines as any[])[(buf.lines as any[]).length - 1] : null;
          const done = proc && (proc.stream === 'done' || (proc.text && proc.text.includes('[timeout')));
          if (!done) {
            setTimeout(tick, 200);
          } else {
            setRunning(false);
          }
        } catch (e: any) {
          setError(e?.message || 'poll failed');
          setRunning(false);
        }
      };
      setTimeout(tick, 200);
    } catch (e: any) {
      setError(e?.message || 'run failed');
      setRunning(false);
    }
  };
  useEffect(() => {
    if (linesEndRef.current) linesEndRef.current.scrollTop = linesEndRef.current.scrollHeight;
  }, [lines]);
  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-1.5 px-2 py-1.5" style={{ boxShadow: '0 1px 0 var(--border-subtle)' }}>
        <TerminalSquare size={11} style={{ color: 'var(--text-tertiary)' }} />
        <input
          className="input-field flex-1 text-[11px] py-1 font-mono"
          value={command}
          onChange={(e) => setCommand(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'Enter') submit(); }}
          placeholder={t('ws.terminal.placeholder')}
          disabled={running}
        />
        <button
          type="button"
          className="btn-primary text-[10px] py-1"
          onClick={submit}
          disabled={running || !command.trim()}
        >{running ? 'Running…' : 'Run'}</button>
      </div>
      <div ref={linesEndRef} className="flex-1 overflow-auto p-2 font-mono text-[11px] leading-relaxed" style={{ backgroundColor: 'var(--bg-primary)', color: 'var(--text-primary)' }}>
        {error ? <div style={{ color: 'var(--error)' }}>! {error}</div> : null}
        {lines.length === 0 && !error ? (
          <div className="py-4 text-center" style={{ color: 'var(--text-tertiary)' }}>{t('ws.terminal.empty')}</div>
        ) : null}
        {lines.map((l, i) => (
          <div key={i} style={{ color: l.stream === 'err' ? 'var(--warning)' : 'var(--text-primary)' }}>{l.text}</div>
        ))}
      </div>
    </div>
  );
};

const SideChatView: React.FC = () => {
  const { t } = useI18n();
  // H2: real side chat. Each click on "New side chat" opens a new
  // browser window/tab at /work with a unique ?goal=sidechat-N label.
  // The WorkPage reads the goal param and uses it as the dispatch's
  // goal_title, so threads stay distinguishable in work_history.
  const [n, setN] = useState(0);
  const open = () => {
    const label = `sidechat-${Date.now().toString(36)}`;
    const url = `/work?goal=${encodeURIComponent(label)}`;
    window.open(url, '_blank', 'noopener,noreferrer');
    setN((x) => x + 1);
  };
  return (
    <div className="flex h-full flex-col items-center justify-center p-6 text-center text-xs gap-3" style={{ color: 'var(--text-tertiary)' }}>
      <MessageSquare size={24} className="mb-2" />
      <div className="font-medium" style={{ color: 'var(--text-secondary)' }}>{t('ws.sidechat.title')}</div>
      <div className="max-w-[300px]">{t('ws.sidechat.desc')}</div>
      <button type="button" className="btn-primary text-xs" onClick={open}>{t('ws.sidechat.new')}</button>
      {n > 0 ? <div style={{ color: 'var(--text-tertiary)' }}>{t('ws.sidechat.opened', { n })}</div> : null}
    </div>
  );
};


// v19-followup: header helpers reused by WorkPage's top bar.
export type ProjectKind = 'local' | 'github' | 'cloud';

export interface ProjectMeta { id: ProjectKind; label: string; icon: React.ComponentType<any>; hint: string; }

export const PROJECT_OPTIONS_RAW: Array<Omit<ProjectMeta, 'label' | 'hint'> & { labelKey: string; hintKey: string }> = [
  { id: 'local',  labelKey: 'work.menu.local',     icon: Home,     hintKey: 'work.menu.local' },
  { id: 'github', labelKey: 'work.menu.github',    icon: Github,   hintKey: 'work.menu.githubHint' },
  { id: 'cloud',  labelKey: 'work.menu.cloud',     icon: Cloud,    hintKey: 'work.menu.cloudHint' },
];
// Backward-compatible: a function that returns the resolved list given a t().
export function getProjectOptions(t: (k: string) => string): ProjectMeta[] {
  return PROJECT_OPTIONS_RAW.map((o) => ({ id: o.id, label: t(o.labelKey), icon: o.icon, hint: t(o.hintKey) }));
}
// Re-exported as a getter-friendly alias for places that already destructure PROJECT_OPTIONS.
export const PROJECT_OPTIONS: ProjectMeta[] = PROJECT_OPTIONS_RAW as any;

export interface GithubMenuItem { id: string; label: string; icon: React.ComponentType<any>; hint: string; }

export const GITHUB_MENU: GithubMenuItem[] = [
  { id: 'clone',   label: 'Clone repository',   icon: GitCompare,   hint: 'git@github.com:owner/repo.git' },
  { id: 'pull',    label: 'Pull',               icon: ArrowUpRight, hint: 'Fetch + rebase onto main' },
  { id: 'push',    label: 'Push',               icon: ArrowUpRight, hint: 'Push the active branch' },
  { id: 'branch',  label: 'Branch…',            icon: GitCompare,   hint: 'Create / switch / delete branch' },
  { id: 'pr',      label: 'Open pull request',  icon: ArrowUpRight, hint: 'Open a PR for the current branch' },
  { id: 'auth',    label: 'GitHub sign-in',     icon: Github,       hint: 'Authenticate with GitHub' },
  { id: 'install', label: 'Install GitHub CLI', icon: MonitorSmartphone, hint: 'Download gh on the server' },
];

// Re-exported for completeness; the legacy RightPanel is kept around
// (WorkspacePage on /workspace still uses it) so we do NOT change the
// export of that file.
export { RightPanel } from './RightPanel';
