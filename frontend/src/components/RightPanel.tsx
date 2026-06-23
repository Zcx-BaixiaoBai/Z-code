import React, { useState, useEffect } from 'react';

import { Globe, FolderOpen, Code2, X, RefreshCcw, ArrowUpRight, TerminalSquare, File, ChevronRight, Home, MessageSquare, GitCompare } from 'lucide-react';

import { workspaceApi } from '../services/api';



interface RightPanelProps {

 tab: 'browser' | 'files' | 'code' | 'terminal' | 'sidechat' | null;

 src?: string;

 onClose: () => void;

}



interface FileEntry {

 name: string;

 path: string;

 is_dir: boolean;

 size?: number;

}



export const RightPanel: React.FC<RightPanelProps> = ({ tab, src, onClose }) => {

 const [browserUrl, setBrowserUrl] = useState(src || 'https://example.com');
 // v28-aspect: browser aspect ratio presets (matches WorkspaceTabs)
 const RP_RATIO_PRESETS: Array<{ id: string; label: string; w?: number; h?: number }> = [
 { id: 'free', label: 'Free' },
 { id: '1960x1080', label: '1960x1080', w: 1960, h: 1080 },
 { id: '1920x1080', label: '1920x1080', w: 1920, h: 1080 },
 { id: '2560x1440', label: '2560x1440', w: 2560, h: 1440 },
 { id: '1280x720', label: '1280x720', w: 1280, h: 720 },
 ];
 const [rpRatioId, setRpRatioId] = useState<string>('free');
 const rpRatio = RP_RATIO_PRESETS.find((r) => r.id === rpRatioId) || RP_RATIO_PRESETS[0];
 const rpTargetW = rpRatio.w ?? 0;
 const rpTargetH = rpRatio.h ?? 0;
 const rpWrapRef = React.useRef<HTMLDivElement | null>(null);
 const [rpBox, setRpBox] = useState<{ w: number; h: number }>({ w: 0, h: 0 });
 useEffect(() => {
 if (rpRatioId === 'free' || !rpWrapRef.current) return;
 const el = rpWrapRef.current;
 const calc = () => {
 const aw = el.clientWidth;
 const ah = el.clientHeight;
 if (aw === 0 || ah === 0 || rpTargetW === 0 || rpTargetH === 0) return;
 const ar = rpTargetW / rpTargetH;
 let w = aw, h = aw / ar;
 if (h > ah) { h = ah; w = ah * ar; }
 setRpBox({ w: Math.floor(w), h: Math.floor(h) });
 };
 calc();
 const ro = new ResizeObserver(calc);
 ro.observe(el);
 return () => ro.disconnect();
 }, [rpRatioId, rpTargetW, rpTargetH]);

 const [currentPath, setCurrentPath] = useState('.');

 const [files, setFiles] = useState<FileEntry[]>([]);

 const [loading, setLoading] = useState(false);

 const [codePath, setCodePath] = useState<string>('.');

 const [codeFiles, setCodeFiles] = useState<FileEntry[]>([]);

 const [codeFile, setCodeFile] = useState<string | null>(null);

 const [codeContent, setCodeContent] = useState<string>('');

 const [codeLoading, setCodeLoading] = useState(false);

 // v28-resize: panel width persisted in localStorage.
 const RP_WIDTH_MIN = 280;
 const RP_WIDTH_MAX_PCT = 0.7;
 const RP_WIDTH_KEY = 'zcode.rpWidth';
 const [rpWidth, setRpWidth] = useState<number>(() => {
 if (typeof window === 'undefined') return 420;
 try {
 const v = parseInt(localStorage.getItem(RP_WIDTH_KEY) || '', 10);
 if (Number.isFinite(v) && v >= RP_WIDTH_MIN) return v;
 } catch {}
 return 420;
 });
 const rpMaxWidth = Math.floor((typeof window !== 'undefined' ? window.innerWidth : 1280) * RP_WIDTH_MAX_PCT);
 const rpDragRef = React.useRef<{ startX: number; startW: number; cap: number } | null>(null);
 const startResize = (e: React.PointerEvent<HTMLDivElement>) => {
 e.preventDefault();
 rpDragRef.current = { startX: e.clientX, startW: rpWidth, cap: rpMaxWidth };
 const onMove = (ev: PointerEvent) => {
 const st = rpDragRef.current;
 if (!st) return;
 const dx = ev.clientX - st.startX;
 const next = Math.max(RP_WIDTH_MIN, Math.min(st.cap, st.startW + dx));
 setRpWidth(next);
 };
 const onUp = () => {
 rpDragRef.current = null;
 try { localStorage.setItem(RP_WIDTH_KEY, String(Math.round(rpWidth))); } catch {}
 document.removeEventListener('pointermove', onMove);
 document.removeEventListener('pointerup', onUp);
 };
 document.addEventListener('pointermove', onMove);
 document.addEventListener('pointerup', onUp);
 };



 useEffect(() => {

 if (tab === 'code') loadCodeList(codePath);

 }, [tab, codePath]);



 const loadCodeList = async (p: string) => {

 setCodeLoading(true);

 try {

 const r = await workspaceApi.listFiles(p);

 setCodeFiles(r?.files || []);

 } catch { setCodeFiles([]); } finally { setCodeLoading(false); }

 };



 const openCodeFile = async (path: string) => {

 setCodeFile(path);

 setCodeContent('');

 setCodeLoading(true);

 try {

 // v12-fix: use the new /workspace/file endpoint to actually read
 // file content. Text files get raw content; binary files get
 // a base64 payload + a download hint.
 const r: any = await workspaceApi.getFile(path);
 if (r?.kind === 'text') {
 const head = r.truncated
 ? `${r.content}\n\n... (truncated, ${r.size} bytes total)`
 : r.content;
 setCodeContent(head);
 } else if (r?.kind === 'binary') {
 setCodeContent(
 `(Binary file, ${r.size} bytes)\n\n` +
 `Encoding: ${r.encoding}\n` +
 `Use the Download button to save the file.`,
 );
 } else {
 setCodeContent('(Empty file)');
 }
 } catch (e: any) {

 setCodeContent(`Failed to load: ${e?.message || path}`);

 } finally { setCodeLoading(false); }

 };



 useEffect(() => {

 if (tab === 'files') loadFiles(currentPath);

 }, [tab, currentPath]);



 const loadFiles = async (path: string) => {

 setLoading(true);

 try {

 const res = await workspaceApi.listFiles(path);

 setFiles(res?.files || []);

 } catch {

 setFiles([]);

 } finally {

 setLoading(false);

 }

 };



 const navigateTo = (path: string) => setCurrentPath(path);

 const goUp = () => {

 const parts = currentPath.split(/[/\\]/);

 parts.pop();

 setCurrentPath(parts.length ? parts.join('/') : '.');

 };



 const formatSize = (bytes?: number) => {

 if (!bytes) return '-';

 if (bytes < 1024) return `${bytes} B`;

 if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;

 return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;

 };



 return (

 <div

 className="flex flex-col animate-panel-in relative"

 style={{
 width: rpWidth + 'px',
 minWidth: RP_WIDTH_MIN + 'px',
 maxWidth: rpMaxWidth + 'px',
 boxShadow: '-4px 0 12px rgba(0,0,0,0.10)',
 backgroundColor: 'var(--bg-secondary)',
 }}

 >

 {/* v28-resize: visible 6px handle on the left edge */}
 <div
 onPointerDown={startResize}
 title="Drag to resize"
 aria-label="Resize panel"
 className="group absolute top-0 bottom-0 left-0 z-10 cursor-col-resize"
 style={{ width: '6px', marginLeft: '-3px' }}
 >
 <div className="absolute top-0 bottom-0 left-1/2 -translate-x-1/2" style={{ width: '1px', backgroundColor: 'var(--border-default)', opacity: 0.6 }} />
 <div className="absolute top-0 bottom-0 left-0 right-0 opacity-0 group-hover:opacity-100 transition-opacity" style={{ backgroundColor: 'var(--accent)', opacity: 0.18 }} />
 <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 flex flex-col gap-[3px] opacity-0 group-hover:opacity-100 transition-opacity">
 <span style={{ width: '2px', height: '2px', borderRadius: '50%', backgroundColor: 'var(--text-tertiary)' }} />
 <span style={{ width: '2px', height: '2px', borderRadius: '50%', backgroundColor: 'var(--text-tertiary)' }} />
 <span style={{ width: '2px', height: '2px', borderRadius: '50%', backgroundColor: 'var(--text-tertiary)' }} />
 </div>
 </div>

 {/* Panel header */}

 <div className="flex items-center justify-between px-4 py-3" style={{ boxShadow: '0 1px 0 var(--border-subtle)' }}>

 <div className="flex items-center gap-2 text-sm font-medium" style={{ color: 'var(--text-primary)' }}>

 {tab === 'browser' && <><Globe size={16} /> Browser</>}

 {tab === 'files' && <><FolderOpen size={16} /> Files</>}

 {tab === 'code' && <><Code2 size={16} /> Code</>}

 </div>

 <button className="btn-ghost p-1.5" onClick={onClose} aria-label="Close panel" title="Close">

 <X size={16} />

 </button>

 </div>



 <div className="flex-1 overflow-auto p-4">

 {/* Browser tab with v28 aspect-ratio selector */}

 {tab === 'browser' && (

 <div className="flex h-full flex-col gap-2">

 <div className="flex items-center gap-2">

 <input

 value={browserUrl}

 onChange={(e) => setBrowserUrl(e.target.value)}

 placeholder="Enter URL"

 className="input-field text-xs flex-1"

 onKeyDown={(e) => { if (e.key === 'Enter') setBrowserUrl(browserUrl); }}

 />

 <select

 value={rpRatioId}

 onChange={(e) => setRpRatioId(e.target.value)}

 className="rounded border px-1 py-1 text-[11px]"

 style={{

 boxShadow: '0 1px 0 var(--border-subtle)',
 backgroundColor: 'var(--bg-tertiary)',
 color: 'var(--text-secondary)',
 }}

 title="Aspect ratio"
 aria-label="Browser aspect ratio"

 >
 {RP_RATIO_PRESETS.map((r) => (
 <option key={r.id} value={r.id}>{r.label}</option>
 ))}
 </select>

 <button

 className="btn-ghost p-2"

 onClick={() => setBrowserUrl(browserUrl)}

 title="Refresh embedded browser"

 aria-label="Refresh embedded browser"

 >

 <RefreshCcw size={14} />

 </button>

 <a

 href={browserUrl}

 target="_blank"

 rel="noreferrer"

 className="btn-ghost p-2"

 title="Open in new tab"

 >

 <ArrowUpRight size={14} />

 </a>

 </div>

 {rpRatioId === 'free' ? (
 <div

 className="rounded-xl border overflow-hidden flex-1 min-h-0"
 style={{ borderColor: 'var(--border-subtle)' }}

 >

 <iframe

 src={browserUrl}

 className="w-full h-full border-0"

 sandbox="allow-scripts allow-same-origin allow-forms"

 title="Embedded browser"

 style={{ minHeight: 0, minWidth: 0 }}

 />

 </div>
 ) : (
 <div ref={rpWrapRef} className="flex-1 flex items-center justify-center overflow-auto rounded-xl border" style={{ minHeight: 0, minWidth: 0, borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-secondary)' }}>
 {rpBox.w > 0 && rpBox.h > 0 ? (
 <iframe
 src={browserUrl}
 title="Embedded browser"
 sandbox="allow-scripts allow-same-origin allow-forms"
 style={{ width: rpBox.w + 'px', height: rpBox.h + 'px', backgroundColor: 'var(--bg-primary)', boxShadow: '0 4px 20px rgba(0,0,0,0.25)' }}
 />
 ) : (
 <div className="text-xs" style={{ color: 'var(--text-tertiary)' }}>{rpTargetW} x {rpTargetH}</div>
 )}
 </div>
 )}
 </div>

 )}



 {/* Files tab */}

 {tab === 'files' && (

 <div className="space-y-2">

 {/* Breadcrumb */}

 <div className="flex items-center gap-1 mb-3">

 <button className="btn-ghost p-1.5" onClick={() => navigateTo('.')} title="Home" aria-label="Go to workspace root">

 <Home size={14} />

 </button>

 {currentPath !== '.' && (

 <>

 <ChevronRight size={12} style={{ color: 'var(--text-tertiary)' }} />

 <button className="btn-ghost p-1 text-xs" onClick={goUp} aria-label="Go up one directory">

 ..

 </button>

 </>

 )}

 <span className="text-xs ml-1 truncate" style={{ color: 'var(--text-tertiary)' }}>

 {currentPath}

 </span>

 <button className="btn-ghost p-1.5 ml-auto" onClick={() => loadFiles(currentPath)} title="Refresh file list" aria-label="Refresh file list">

 <RefreshCcw size={14} />

 </button>

 </div>



 {/* File list */}

 {loading ? (

 <div className="py-8 text-center text-sm" style={{ color: 'var(--text-tertiary)' }}>Loading...</div>

 ) : (

 <div className="space-y-0.5">

 {files.map((file) => (

 <button

 key={file.path}

 className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm text-left transition-colors duration-100"

 style={{ color: 'var(--text-secondary)' }}

 onClick={() => file.is_dir ? navigateTo(file.path) : undefined}

 onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = 'var(--bg-tertiary)'; }}

 onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = 'transparent'; }}

 aria-label={(file.is_dir ? `Open folder ${file.name || "untitled"}` : `File ${file.name || "untitled"}${file.size ? `, ${formatSize(file.size)}` : ""}`) || "File item"}

 >

 {file.is_dir ? (

 <FolderOpen size={15} style={{ color: 'var(--accent)' }} />

 ) : (

 <File size={15} style={{ color: 'var(--text-tertiary)' }} />

 )}

 <span className="truncate flex-1">{file.name}</span>

 {!file.is_dir && (

 <span className="text-[11px]" style={{ color: 'var(--text-tertiary)' }}>

 {formatSize(file.size)}

 </span>

 )}

 </button>

 ))}

 {files.length === 0 && (

 <div className="py-8 text-center text-sm" style={{ color: 'var(--text-tertiary)' }}>

 {currentPath === '.' ? 'No files in workspace root.' : 'Empty directory.'}

 </div>

 )}

 </div>

 )}

 </div>

 )}



 {/* Code tab */}

 {tab === 'code' && (

 <div className="space-y-3">

 <div className="flex items-center gap-1 text-xs" style={{ color: 'var(--text-tertiary)' }}>

 <button className="btn-ghost p-1.5" onClick={() => setCodePath('.')} title="Workspace root">

 <Home size={13} />

 </button>

 <ChevronRight size={11} />

 <span className="truncate">{codePath}</span>

 <button className="btn-ghost p-1.5 ml-auto" onClick={() => loadCodeList(codePath)} title="Refresh">

 <RefreshCcw size={13} />

 </button>

 </div>

 {codeFile ? (

 <div className="rounded-xl border" style={{ borderColor: 'var(--border-subtle)' }}>

 <div className="flex items-center justify-between px-3 py-2 " style={{ boxShadow: '0 1px 0 var(--border-subtle)' }}>

 <div className="flex items-center gap-2 text-xs" style={{ color: 'var(--text-primary)' }}>

 <File size={12} /> {codeFile}

 </div>

 <button className="btn-ghost p-1 text-[11px]" onClick={() => setCodeFile(null)}>Close</button>

 </div>

 <pre className="p-3 text-[11px] overflow-auto" style={{ color: 'var(--text-secondary)', backgroundColor: 'rgba(0,0,0,0.25)', maxHeight: 320, whiteSpace: 'pre-wrap' }}>

 {codeLoading ? 'Loading...' : codeContent}

 </pre>

 </div>

 ) : (

 <div className="space-y-0.5">

 {codeFiles.map((f) => (

 <button

 key={f.path}

 onClick={() => f.is_dir ? setCodePath(f.path) : openCodeFile(f.path)}

 className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm text-left"

 style={{ color: 'var(--text-secondary)' }}

 onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = 'var(--bg-tertiary)'; }}

 onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = 'transparent'; }}

 >

 {f.is_dir ? <FolderOpen size={14} style={{ color: 'var(--accent)' }} /> : <File size={14} style={{ color: 'var(--text-tertiary)' }} />}

 <span className="truncate flex-1">{f.name}</span>

 </button>

 ))}

 {codeFiles.length === 0 && (

 <div className="py-6 text-center text-xs" style={{ color: 'var(--text-tertiary)' }}>

 Empty workspace. Drop files in <code>backend/workspace</code>.

 </div>

 )}

 </div>

 )}

 </div>
 )}

 {/* Terminal tab (v13) */}
 {tab === 'terminal' && (
 <div className="space-y-2 font-mono text-xs" style={{ color: 'var(--text-primary)' }}>
 <div className="flex items-center gap-2 text-[11px] uppercase tracking-wider" style={{ color: 'var(--text-tertiary)' }}>
 <TerminalSquare size={12} /> Terminal
 </div>
 <pre className="rounded-xl border p-3" style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'rgba(0,0,0,0.3)', color: '#10b981', minHeight: 240 }}>{`$ zcode@workspace:~$ ls -la
total 8
drwxr-xr-x 3 zcode zcode 96 Jun 15 10:30 .
drwxr-xr-x 8 zcode zcode 256 Jun 15 10:30 ..
-rw-r--r-- 1 zcode zcode 18 Jun 15 10:30 README.md
$ _`}</pre>
 <p className="text-[11px]" style={{ color: 'var(--text-tertiary)' }}>
 v13: this is a placeholder. The full Computer-Use terminal lands with the v14 sandbox.
 </p>
 </div>
 )}

 {/* Side Chat tab (v13) */}
 {tab === 'sidechat' && (
 <div className="space-y-3" data-testid="sidechat-panel">
 <div className="flex items-center gap-2 text-[11px] uppercase tracking-wider" style={{ color: 'var(--text-tertiary)' }}>
 <MessageSquare size={12} /> Side chat
 </div>
 <div className="rounded-xl border p-3 text-sm" style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-tertiary)', color: 'var(--text-secondary)' }}>
 Use side chat to keep a quick scratchpad conversation that runs alongside the main task.
 v13 placeholder.
 </div>
 </div>
 )}

 </div>

 </div>

 );

};
