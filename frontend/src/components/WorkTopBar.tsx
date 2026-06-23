import React, { useEffect, useRef, useState } from 'react';
import {
  ChevronDown,
  Github,
  Cloud,
  Home as HomeIcon,
  GitCompare,
  ArrowUpRight,
  MonitorSmartphone,
  MoreHorizontal,
  PanelRight,
  PanelRightClose,
  Check,
  Sparkles,
  History,
} from 'lucide-react';
import { useI18n } from '../i18n';
import { useToast } from './Toast';
import { GITHUB_MENU, getProjectOptions, type ProjectKind, type ProjectMeta } from './WorkspaceTabs';

export interface WorkTopBarProps {
  project: ProjectKind;
  setProject: (p: ProjectKind) => void;
  rightOpen: boolean;
  setRightOpen: (b: boolean | ((v: boolean) => boolean)) => void;
  // Optional (only used by the non-empty state). When provided, the
  // new-chat pill + history button render to the left of the 3 buttons.
  showHistory?: boolean;
  historyCount?: number;
  onNewChat?: () => void;
  onToggleHistory?: () => void;
  historyOpen?: boolean;
}

/**
 * v21: the top-right control group for the /work page.
 *   [ optional: New chat + History ]  [ Project ▼ ]  [ ⋮ GitHub ]  [ ⇆ Workspace ]
 *
 * The 3 rightmost buttons are the operator's quick access to:
 *   1) Project selector (Local / GitHub / Cloud)
 *   2) GitHub management menu (kebab)
 *   3) Expand / collapse the workspace side panel
 *
 * Extracted from WorkPage so it can be reused in both the empty state
 * (greeting) and the non-empty state (chat header) without duplication.
 */
export const WorkTopBar: React.FC<WorkTopBarProps> = ({
  project,
  setProject,
  rightOpen,
  setRightOpen,
  showHistory = false,
  historyCount = 0,
  onNewChat,
  onToggleHistory,
  historyOpen = false,
}) => {
  const { t } = useI18n();
  const toast = useToast();
  const [projectOpen, setProjectOpen] = useState(false);
  const [githubMenuOpen, setGithubMenuOpen] = useState(false);
  const projectAnchorRef = useRef<HTMLDivElement | null>(null);
  const githubMenuAnchorRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const onDoc = (e: MouseEvent) => {
      const target = e.target as Node;
      if (projectOpen && projectAnchorRef.current && !projectAnchorRef.current.contains(target)) {
        setProjectOpen(false);
      }
      if (githubMenuOpen && githubMenuAnchorRef.current && !githubMenuAnchorRef.current.contains(target)) {
        setGithubMenuOpen(false);
      }
    };
    document.addEventListener('mousedown', onDoc);
    return () => document.removeEventListener('mousedown', onDoc);
  }, [projectOpen, githubMenuOpen]);

  // When the workspace panel collapses, close any open popovers.
  useEffect(() => {
    if (!rightOpen) {
      setProjectOpen(false);
      setGithubMenuOpen(false);
    }
  }, [rightOpen]);

  const projectOptions: ProjectMeta[] = getProjectOptions(t);
  const currentProject = projectOptions.find((o) => o.id === project) || projectOptions[0];

  const PROJECT_HINT: Record<ProjectKind, string> = {
    local: t('work.menu.local'),
    github: t('work.menu.githubHint'),
    cloud: t('work.menu.cloudHint'),
  };

  return (
    <div className="flex items-center gap-2">
      {showHistory && onNewChat ? (
        <button
          onClick={onNewChat}
          className="pill"
          title={t('work.newChat')}
        >
          <Sparkles size={14} style={{ color: 'var(--accent)' }} />
          <span>{t('work.newChat')}</span>
        </button>
      ) : null}
      {showHistory && onToggleHistory ? (
        <button onClick={onToggleHistory} className="pill" title={t('work.topbar.history')}>
          <History size={14} />
          <span>{t('work.topbar.history')}</span>
          <span
            className="ml-1 inline-flex items-center justify-center min-w-[20px] h-5 px-1.5 rounded-full text-[10px] font-semibold"
            style={{ backgroundColor: 'var(--bg-tertiary)', color: 'var(--text-tertiary)' }}
          >
            {historyCount}
          </span>
        </button>
      ) : null}
      <div className="flex items-center gap-1.5">
        {/* 1) Project selector */}
        <div ref={projectAnchorRef} className="relative">
          <button
            type="button"
            onClick={() => setProjectOpen((v) => !v)}
            className="flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs transition-colors"
            style={{
              backgroundColor: projectOpen ? 'var(--bg-tertiary)' : 'var(--bg-secondary)',
              color: 'var(--text-primary)',
              boxShadow: projectOpen ? '0 2px 8px rgba(0,0,0,0.18)' : 'none',
            }}
            aria-haspopup="menu"
            aria-expanded={projectOpen}
            aria-label={t('work.topbar.projectTitle')}
            title={t('work.topbar.projectTitle')}
          >
            {(() => {
              const Icon = currentProject.icon;
              return <Icon size={12} aria-hidden="true" />;
            })()}
            <span>{currentProject.label}</span>
            <ChevronDown size={11} style={{ color: 'var(--text-tertiary)' }} aria-hidden="true" />
          </button>
          {projectOpen ? (
            <div
              role="menu"
              className="absolute right-0 top-[calc(100%+4px)] z-50 w-56 rounded-md border py-1 animate-soft-in"
              style={{
                backgroundColor: 'var(--bg-secondary)',
                borderColor: 'var(--border-default)',
                boxShadow: '0 8px 24px rgba(0, 0, 0, 0.28)',
              }}
              onClick={(e) => e.stopPropagation()}
            >
              {projectOptions.map((o) => {
                const Icon = o.icon;
                const on = o.id === project;
                return (
                  <button
                    key={o.id}
                    type="button"
                    role="menuitemradio"
                    aria-checked={on}
                    onClick={() => {
                      setProject(o.id);
                      setProjectOpen(false);
                    }}
                    className="flex w-full items-center gap-2 px-3 py-1.5 text-left text-xs"
                    style={{ color: on ? 'var(--accent)' : 'var(--text-secondary)' }}
                    onMouseEnter={(e) => {
                      e.currentTarget.style.backgroundColor = 'var(--bg-tertiary)';
                    }}
                    onMouseLeave={(e) => {
                      e.currentTarget.style.backgroundColor = 'transparent';
                    }}
                  >
                    <Icon size={12} aria-hidden="true" />
                    <span className="font-medium">{o.label}</span>
                    <span className="ml-auto text-[10px]" style={{ color: 'var(--text-tertiary)' }}>
                      {PROJECT_HINT[o.id]}
                    </span>
                    {on ? <Check size={11} aria-hidden="true" /> : null}
                  </button>
                );
              })}
            </div>
          ) : null}
        </div>

        {/* 2) GitHub management menu */}
        <div ref={githubMenuAnchorRef} className="relative">
          <button
            type="button"
            onClick={() => setGithubMenuOpen((v) => !v)}
            className="flex items-center justify-center rounded-md p-1.5 transition-colors"
            style={{
              backgroundColor: githubMenuOpen ? 'var(--bg-tertiary)' : 'var(--bg-secondary)',
              color: 'var(--text-secondary)',
              boxShadow: githubMenuOpen ? '0 2px 8px rgba(0,0,0,0.18)' : 'none',
            }}
            aria-haspopup="menu"
            aria-expanded={githubMenuOpen}
            aria-label={t('work.topbar.githubTitle')}
            title={t('work.topbar.githubTitle')}
          >
            <MoreHorizontal size={14} aria-hidden="true" />
          </button>
          {githubMenuOpen ? (
            <div
              role="menu"
              className="absolute right-0 top-[calc(100%+4px)] z-50 w-60 rounded-md border py-1 animate-soft-in"
              style={{
                backgroundColor: 'var(--bg-secondary)',
                borderColor: 'var(--border-default)',
                boxShadow: '0 8px 24px rgba(0, 0, 0, 0.28)',
              }}
              onClick={(e) => e.stopPropagation()}
            >
              <div
                className="px-3 pt-1.5 pb-1 text-[10px] font-semibold uppercase tracking-wider"
                style={{ color: 'var(--text-tertiary)' }}
              >
                {t('work.topbar.githubSection')}
              </div>
              {GITHUB_MENU.map((m) => {
                const Icon = m.icon;
                // Per-action labels: if a translation is missing, the
                // source GITHUB_MENU entry (English) is used as fallback.
                const label = t(`work.menu.github.${m.id}`) || m.label;
                const hint = t(`work.menu.github.${m.id}Hint`) || m.hint;
                return (
                  <button
                    key={m.id}
                    type="button"
                    role="menuitem"
                    onClick={() => {
                      setGithubMenuOpen(false);
                      toast.info(t('work.topbar.comingSoon', { label }));
                    }}
                    className="flex w-full items-start gap-2 px-3 py-1.5 text-left text-xs"
                    style={{ color: 'var(--text-secondary)' }}
                    onMouseEnter={(e) => {
                      e.currentTarget.style.backgroundColor = 'var(--bg-tertiary)';
                      e.currentTarget.style.color = 'var(--text-primary)';
                    }}
                    onMouseLeave={(e) => {
                      e.currentTarget.style.backgroundColor = 'transparent';
                      e.currentTarget.style.color = 'var(--text-secondary)';
                    }}
                  >
                    <Icon size={12} className="mt-0.5" aria-hidden="true" />
                    <div className="flex-1">
                      <div className="font-medium">{label}</div>
                      <div className="text-[10px]" style={{ color: 'var(--text-tertiary)' }}>
                        {hint}
                      </div>
                    </div>
                  </button>
                );
              })}
            </div>
          ) : null}
        </div>

        {/* 3) Expand / collapse workspace panel */}
        <button
          type="button"
          onClick={() => setRightOpen((v) => !v)}
          className="flex items-center justify-center rounded-md p-1.5 transition-colors"
          style={{
            backgroundColor: rightOpen ? 'var(--bg-tertiary)' : 'var(--bg-secondary)',
            color: rightOpen ? 'var(--accent)' : 'var(--text-secondary)',
            boxShadow: rightOpen ? '0 2px 8px rgba(0,0,0,0.18)' : 'none',
          }}
          aria-label={rightOpen ? t('work.topbar.collapse') : t('work.topbar.expand')}
          aria-expanded={rightOpen}
          title={rightOpen ? t('work.topbar.collapse') : t('work.topbar.expand')}
        >
          {rightOpen ? <PanelRightClose size={14} aria-hidden="true" /> : <PanelRight size={14} aria-hidden="true" />}
        </button>
      </div>
    </div>
  );
};
