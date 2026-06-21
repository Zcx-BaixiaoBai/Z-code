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

  const [currentPath, setCurrentPath] = useState('.');

  const [files, setFiles] = useState<FileEntry[]>([]);

  const [loading, setLoading] = useState(false);

  const [codePath, setCodePath] = useState<string>('.');

  const [codeFiles, setCodeFiles] = useState<FileEntry[]>([]);

  const [codeFile, setCodeFile] = useState<string | null>(null);

  const [codeContent, setCodeContent] = useState<string>('');

  const [codeLoading, setCodeLoading] = useState(false);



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

      className="w-[420px] min-w-[320px] max-w-[520px] border-l flex flex-col animate-panel-in"

      style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-secondary)' }}

    >

      {/* Panel header */}

      <div className="flex items-center justify-between border-b px-4 py-3" style={{ borderColor: 'var(--border-subtle)' }}>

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

        {/* Browser tab */}

        {tab === 'browser' && (

          <div className="space-y-3">

            <div className="flex items-center gap-2">

              <input

                value={browserUrl}

                onChange={(e) => setBrowserUrl(e.target.value)}

                placeholder="Enter URL"

                className="input-field text-xs flex-1"

                onKeyDown={(e) => { if (e.key === 'Enter') setBrowserUrl(browserUrl); }}

              />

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

            <div

              className="rounded-xl border overflow-hidden"

              style={{ borderColor: 'var(--border-subtle)', height: 'calc(100vh - 200px)' }}

            >

              <iframe

                src={browserUrl}

                className="w-full h-full border-0"

                sandbox="allow-scripts allow-same-origin allow-forms"

                title="Embedded browser"

              />

            </div>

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

                <div className="flex items-center justify-between px-3 py-2 border-b" style={{ borderColor: 'var(--border-subtle)' }}>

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
drwxr-xr-x  3 zcode zcode  96 Jun 15 10:30 .
drwxr-xr-x  8 zcode zcode 256 Jun 15 10:30 ..
-rw-r--r--  1 zcode zcode  18 Jun 15 10:30 README.md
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
