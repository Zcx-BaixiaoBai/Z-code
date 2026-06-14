import React, { useEffect, useState } from 'react';
import { Target, ListChecks, MonitorSmartphone, ChevronRight, Folder, File as FileIcon, RefreshCw, ArrowLeft } from 'lucide-react';
import { workspaceApi } from '../services/api';
import { useToast } from '../components/Toast';
import { ContextRing } from '../components/ContextRing';
import { RightPanel } from '../components/RightPanel';
import { WorkspaceControls } from '../components/WorkspaceControls';

type RightTab = 'none' | 'browser' | 'files' | 'code';

const STATUS_DOT: Record<string, string> = {
  idle: 'var(--text-tertiary)',
  active: 'var(--success)',
  blocked: 'var(--warning)',
};

interface FsEntry { name: string; path: string; is_dir: boolean; size?: number | null; }

function fmtSize(b?: number | null) {
  if (b === null || b === undefined) return '';
  if (b < 1024) return b + ' B';
  if (b < 1024 * 1024) return (b / 1024).toFixed(1) + ' KB';
  if (b < 1024 * 1024 * 1024) return (b / 1024 / 1024).toFixed(1) + ' MB';
  return (b / 1024 / 1024 / 1024).toFixed(2) + ' GB';
}

export const WorkspacePage: React.FC = () => {
  const [status, setStatus] = useState<any>(null);
  const [rightTab, setRightTab] = useState<RightTab>('files');
  const [files, setFiles] = useState<FsEntry[]>([]);
  const [filesPath, setFilesPath] = useState<string>('.');
  const [filesLoading, setFilesLoading] = useState(false);
  const toast = useToast();

  useEffect(() => { load(); }, []);

  useEffect(() => { loadFiles(filesPath); }, [filesPath]);

  const load = async () => {
    try {
      const s = await workspaceApi.getStatus();
      setStatus(s);
    } catch (e: any) {
      toast.error(e?.message || 'Failed to load workspace');
    }
  };

  const loadFiles = async (path: string) => {
    setFilesLoading(true);
    try {
      const r = await workspaceApi.listFiles(path);
      setFiles((r?.files as FsEntry[]) || []);
      setFilesPath(r?.path || path);
    } catch (e: any) {
      toast.error(e?.message || 'Failed to list files');
    } finally {
      setFilesLoading(false);
    }
  };

  const goal = status?.goal;
  const plan = status?.plan;
  const cu = status?.computerUse;
  const context = status?.context;

  return (
    <div className="flex h-full" style={{ backgroundColor: 'var(--bg-primary)' }}>
      <main className="flex flex-1 flex-col overflow-auto animate-soft-in">
        <header className="header-bar">
          <div className="flex items-center gap-3">
            <div className="rounded-xl border p-2" style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-tertiary)' }}>
              <Target size={18} style={{ color: 'var(--text-secondary)' }} />
            </div>
            <div>
              <div className="text-base font-semibold" style={{ color: 'var(--text-primary)' }}>Workspace</div>
              <div className="text-xs" style={{ color: 'var(--text-tertiary)' }}>
                Cockpit for Goal, Plan, and Computer Use (read-only here)
              </div>
            </div>
            <div className="ml-3 flex items-center gap-1.5">
              <span className="inline-block h-2 w-2 rounded-full" style={{ backgroundColor: STATUS_DOT[cu?.status || 'idle'] }} />
              <span className="text-xs font-medium" style={{ color: 'var(--text-secondary)' }}>
                Computer Use: <span style={{ color: 'var(--text-primary)' }}>{cu?.status || 'idle'}</span>
              </span>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <WorkspaceControls rightTab={rightTab} onChangeRightTab={setRightTab} />
            <div className="flex items-center gap-1.5 text-xs" style={{ color: 'var(--text-tertiary)' }}>
              <ContextRing used={context?.used || 0} total={context?.total || 1} />
            </div>
          </div>
        </header>

        <div className="page-gutter space-y-4">
          {/* Goal -- read-only summary */}
          <section className="surface p-5">
            <div className="flex items-center gap-2 text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
              <Target size={16} /> Goal
            </div>
            {goal?.title ? (
              <>
                <div className="mt-2 text-base font-medium" style={{ color: 'var(--text-primary)' }}>
                  {goal.title}
                </div>
                {goal.summary ? (
                  <div className="mt-1 text-sm" style={{ color: 'var(--text-secondary)' }}>{goal.summary}</div>
                ) : null}
              </>
            ) : (
              <div className="mt-2 text-sm" style={{ color: 'var(--text-tertiary)' }}>
                No goal set. Use <b style={{ color: 'var(--text-secondary)' }}>Work</b> with the Goal toggle on, or set one from the Work composer.
              </div>
            )}
          </section>

          {/* Plan -- read-only steps */}
          <section className="surface p-5">
            <div className="flex items-center gap-2 text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
              <ListChecks size={16} /> Plan
              {plan?.currentStep ? (
                <span className="text-xs font-normal" style={{ color: 'var(--text-tertiary)' }}>
                  &middot; current: {plan.currentStep}
                </span>
              ) : null}
            </div>
            {plan?.steps && plan.steps.length > 0 ? (
              <ol className="mt-3 space-y-1.5">
                {plan.steps.map((s: string, i: number) => (
                  <li key={i} className="flex items-start gap-2 text-sm">
                    <span className="mt-0.5 inline-flex h-4 w-4 flex-shrink-0 items-center justify-center rounded-full border text-[10px] font-semibold" style={{ borderColor: 'var(--border-default)', color: 'var(--text-tertiary)' }}>{i + 1}</span>
                    <span style={{ color: 'var(--text-primary)' }}>{s}</span>
                  </li>
                ))}
              </ol>
            ) : (
              <div className="mt-2 text-sm" style={{ color: 'var(--text-tertiary)' }}>
                No plan steps yet. Open <b style={{ color: 'var(--text-secondary)' }}>Work</b> with the Plan toggle on to have the agent auto-generate steps.
              </div>
            )}
          </section>

          {/* Computer Use -- read-only status + tools */}
          <section className="surface p-5">
            <div className="flex items-center gap-2 text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
              <MonitorSmartphone size={16} /> Computer Use
              <span
                className="inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-medium"
                style={{
                  borderColor: cu?.status === 'active' ? 'rgba(34,197,94,0.3)' : 'var(--border-subtle)',
                  color: cu?.status === 'active' ? 'var(--success)' : 'var(--text-tertiary)',
                  backgroundColor: cu?.status === 'active' ? 'rgba(34,197,94,0.1)' : 'transparent',
                }}
              >
                <span className="inline-block h-1.5 w-1.5 rounded-full" style={{ backgroundColor: STATUS_DOT[cu?.status || 'idle'] }} />
                {cu?.status || 'idle'}
              </span>
            </div>
            <div className="mt-3 text-xs font-semibold" style={{ color: 'var(--text-tertiary)' }}>Active tools</div>
            {cu?.activeTools && cu.activeTools.length > 0 ? (
              <div className="mt-2 flex flex-wrap gap-1.5">
                {cu.activeTools.map((tool: string) => (
                  <span key={tool} className="inline-flex items-center gap-1 rounded-lg border px-2 py-1 text-xs" style={{ borderColor: 'var(--border-subtle)', color: 'var(--text-secondary)', backgroundColor: 'var(--bg-tertiary)' }}>
                    {tool}
                  </span>
                ))}
              </div>
            ) : (
              <div className="mt-2 text-sm" style={{ color: 'var(--text-tertiary)' }}>
                No tools active. Use <b style={{ color: 'var(--text-secondary)' }}>Work</b> with the Computer Use toggle on to engage the screen indicator.
              </div>
            )}
          </section>
        </div>
      </main>

      <RightPanel tab={rightTab === 'none' ? null : rightTab} onClose={() => setRightTab('none')} />
    </div>
  );
};

export default WorkspacePage;
