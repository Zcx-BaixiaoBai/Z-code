import React, { useEffect, useMemo, useRef, useState, useCallback } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  ArrowUpRight,
  Target,
  ListChecks,
  MonitorSmartphone,
  Cpu,
  ShieldCheck,
  Send,
  Square,
  ChevronDown,
  Sparkles,
  History,
  X,
  BookOpen,
  Pencil,
  Check,
  RotateCcw,
  Brain,
  Lock,
  Plus,
  ChevronUp,
  Settings2,
  Puzzle,
  Plug,
  Wrench,
  Globe,
  PanelRight,
  PanelRightClose,
  MoreHorizontal,
  Github,
  Cloud,
  Home as HomeIcon,
  GitCompare,
} from 'lucide-react';
import {
  WorkspaceTabs,
  PROJECT_OPTIONS,
  GITHUB_MENU,
  type ProjectKind,
} from '../components/WorkspaceTabs';
import { WorkTopBar } from '../components/WorkTopBar';
import { useI18n } from '../i18n';
import apiClient, { workspaceApi, workApi, settingsApi, streamSSE, workSessionsApi, type StreamEvent } from '../services/api';
const getToken = () => apiClient.getToken();
import { useToast } from '../components/Toast';
import { ConfirmModal } from '../components/Modal';
import { InlineApprovalBar, InlineApprovalRequest } from '../components/InlineApprovalBar';
import { ZCodeLogo } from '../components/ZCodeLogo';

interface WorkHistoryItem { id: string; question: string; answer: string; created_at?: string; }

interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  pending?: boolean;
  failed?: boolean;
  planId?: string;
}

interface PlanCard {
  id: string;
  steps: Array<{ id: string; text: string; done: boolean }>;
  editing?: boolean;
  // L1: true when the operator has added/removed/edited a step.
  // We surface a (edited, not yet sent) badge in the UI; the next
  // dispatch still uses the model-generated plan_steps because the
  // editor's edited_plan field is not yet sent from this view.
  locallyEdited?: boolean;
}

interface QueueItem {
  id: string;
  text: string;
  toggles: { goal: boolean; plan: boolean; computer: boolean };
  model: string;
  permissions: string[];
}

// Fallback lists 鈥?used only when the admin settings endpoint has not been
// configured yet. As soon as the operator / admin settings come back from the
// API these are replaced by what the admin set in the Settings page.
const DEFAULT_MODELS = [
  { id: 'gpt-5.5', label: 'GPT-5.5', hint: 'Frontier' },
  { id: 'gpt-5.4', label: 'GPT-5.4', hint: 'Balanced' },
  { id: 'gpt-5.4-mini', label: 'GPT-5.4 mini', hint: 'Fast' },
];

const DEFAULT_PERMISSIONS = [
  { id: 'read', label: 'Read', hint: 'Read files & KB' },
  { id: 'edit', label: 'Edit', hint: 'Modify files' },
  { id: 'run', label: 'Run', hint: 'Execute commands' },
  { id: 'web', label: 'Web', hint: 'Browse & fetch' },
];

const DEFAULT_SUGGESTIONS = [
  { t: 'Onboard me to the codebase', s: 'Plan + Read', needs: ['plan', 'read'] },
  { t: 'Run the test suite and fix what breaks', s: 'Computer Use + Run + Edit', needs: ['computer', 'run', 'edit'] },
  { t: 'Open a PR with the new feature flag', s: 'Computer Use + Edit + Web', needs: ['computer', 'edit', 'web'] },
  { t: 'Search the web and summarize the result', s: 'Web only', needs: ['web'] },
];

function genId(prefix: string) {
  return prefix + '-' + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
}

function planFromGoal(question: string): string[] {
  const base = [
    `Understand the request: "${question.length > 60 ? question.slice(0, 57) + '\u2026' : question}"`,
    'Gather relevant context (files, KB, web if permitted)',
    'Plan the execution and present a draft for review',
  ];
  if (/\b(run|test|build|deploy)\b/i.test(question)) base.push('Execute commands and capture output');
  if (/\b(fix|edit|change|update|refactor)\b/i.test(question)) base.push('Apply edits and run targeted validation');
  base.push('Summarize results and surface any follow-ups');
  return base.slice(0, 5);
}
export const WorkPage: React.FC = () => {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [abortRef, setAbortRef] = useState<AbortController | null>(null);
  const [history, setHistory] = useState<WorkHistoryItem[]>([]);
  const [historyOpen, setHistoryOpen] = useState(false);
  // v19-topbar: top-right has 3 buttons -- project selector, GitHub
  // menu, and expand/collapse for the workspace side panel. The panel
  // itself is the new <WorkspaceTabs> (tabbed, `+` to add a tab).
  // v21: the 3 buttons now live in <WorkTopBar />, which owns the
  // popover open/close state. WorkPage only tracks `project` and
  // `rightOpen`.
  const [project, setProject] = useState<ProjectKind>('local');
  const [rightOpen, setRightOpen] = useState(false);
  const [goalOn, setGoalOn] = useState(true);
  const [planOn, setPlanOn] = useState(true);
  const [computerOn, setComputerOn] = useState(false);
  const [model, setModel] = useState<string>('gpt-5.4');

  const [perms, setPerms] = useState<string[]>(['read']);

  // v5-??-1: reasoning effort (low/med/high/xhigh) + sandbox mode
  const [reasoningEffort, setReasoningEffort] = useState<'low'|'medium'|'high'|'xhigh'>('medium');

  const [sandbox, setSandbox] = useState<'worktree'|'read-only'>('worktree');

  const [queue, setQueue] = useState<QueueItem[]>([]);
  const [pendingApproval, setPendingApproval] = useState<InlineApprovalRequest | null>(null);
  const [planCards, setPlanCards] = useState<Record<string, PlanCard>>({});
  const [computerStatus, setComputerStatus] = useState<string>('idle');
  const [goalTitle, setGoalTitle] = useState<string>('');
  // v13: sessions - when opened from a left-sidebar session link, we surface
  // its goal_title both as a header banner and as the next dispatch's
  // goal_title. URL form: /work?goal=<session label>
  const [searchParams, setSearchParams] = useSearchParams();
  const sessionGoal = (searchParams.get('goal') || '').trim();
  const inSession = sessionGoal.length > 0;
  const exitSession = () => {
    const next = new URLSearchParams(searchParams);
    next.delete('goal');
    setSearchParams(next, { replace: true });
    setGoalTitle('');
  };
  useEffect(() => {
    if (inSession) setGoalTitle(sessionGoal);
  }, [inSession, sessionGoal]);
  const [settings, setSettings] = useState<any>(null);
  // Composer popover state: + opens the tools menu, permissions chip opens perms
  const [toolsOpen, setToolsOpen] = useState(false);
  const [permsOpen, setPermsOpen] = useState(false);
  const [modelsOpen, setModelsOpen] = useState(false);
  // Click-outside to dismiss any open popover
  const toolsAnchorRef = useRef<HTMLDivElement | null>(null);
  const permsAnchorRef = useRef<HTMLDivElement | null>(null);
  const modelsAnchorRef = useRef<HTMLDivElement | null>(null);
  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      const t = e.target as Node;
      if (toolsOpen && toolsAnchorRef.current && !toolsAnchorRef.current.contains(t)) setToolsOpen(false);
      if (permsOpen && permsAnchorRef.current && !permsAnchorRef.current.contains(t)) setPermsOpen(false);
      if (modelsOpen && modelsAnchorRef.current && !modelsAnchorRef.current.contains(t)) setModelsOpen(false);
    };
    document.addEventListener('mousedown', onDocClick);
    return () => document.removeEventListener('mousedown', onDocClick);
  }, [toolsOpen, permsOpen, modelsOpen]);
  useEffect(() => {
    if (!toolsOpen && !permsOpen && !modelsOpen) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') { setToolsOpen(false); setPermsOpen(false); setModelsOpen(false); } };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [toolsOpen, permsOpen, modelsOpen]);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const chatRef = useRef<HTMLDivElement>(null);

  // Load admin-managed models / permissions / skills once on mount. If the
  // endpoint is not configured yet we keep the DEFAULT_* lists so the page is
  // never empty.
  useEffect(() => {
    (async () => {
      try {
        const ss = await settingsApi.getSettings();
        setSettings(ss);
      } catch {
        setSettings(null);
      }
    })();
  }, []);

  // v8-B12: restore the visible thread from /api/v1/work/history on mount.
  // The backend records (question, answer, plan_steps, tools) for every
  // dispatch so a page reload no longer wipes the conversation.
  useEffect(() => {
    (async () => {
      try {
        const rows = await workApi.history();
        const restored: Message[] = [];
        for (const r of (rows as any[])) {
          if (r.role === 'user') {
            restored.push({ id: String(r.id), role: 'user', content: r.question || '' });
          } else {
            restored.push({ id: String(r.id), role: 'assistant', content: r.answer || '', planId: undefined });
          }
        }
        if (restored.length > 0) setMessages(restored);
      } catch {
        // silent; WorkPage is usable even with empty history
      }
    })();
  }, []);

  // Build dynamic MODELS / PERMISSIONS / SUGGESTIONS from admin settings.
  // Falls back to DEFAULT_* when admin has not configured a section.
  const MODELS: Array<{ id: string; label: string; hint: string }> = useMemo(() => {
    const cfg = settings?.admin?.models;
    if (Array.isArray(cfg) && cfg.length > 0) {
      return cfg
        .filter((m: any) => m && (m.id || m.name))
        .map((m: any) => ({
          id: String(m.id ?? m.name),
          label: String(m.label ?? m.name ?? m.id),
          hint: String(m.hint ?? m.description ?? ''),
        }));
    }
    return DEFAULT_MODELS;
  }, [settings]);

  const REASONING_OPTIONS: Array<{ id: 'low'|'medium'|'high'|'xhigh'; label: string; hint: string }> = [
    { id: 'low',    label: 'Reasoning: low',    hint: 'Fastest, cheapest. Good for simple edits.' },
    { id: 'medium', label: 'Reasoning: medium', hint: 'Balanced default. Codex CLI default.' },
    { id: 'high',   label: 'Reasoning: high',   hint: 'More careful planning. 2-3x cost.' },
    { id: 'xhigh',  label: 'Reasoning: xhigh',  hint: 'Deepest thinking. 5-10x cost.' },
  ];
  const SANDBOX_OPTIONS: Array<{ id: 'worktree'|'read-only'; label: string; hint: string }> = [
    { id: 'worktree',  label: 'Sandbox: worktree',  hint: 'Git worktree, isolated branch, can write files.' },
    { id: 'read-only', label: 'Sandbox: read-only', hint: 'Inspect + plan only. No file writes.' },
  ];
  const PERMISSIONS: Array<{ id: string; label: string; hint: string }> = useMemo(() => {
    const cfg = settings?.admin?.security?.permissions;
    if (Array.isArray(cfg) && cfg.length > 0) {
      return cfg
        .filter((p: any) => p && (p.id || p.name))
        .map((p: any) => ({
          id: String(p.id ?? p.name),
          label: String(p.label ?? p.name ?? p.id),
          hint: String(p.hint ?? p.description ?? ''),
        }));
    }
    return DEFAULT_PERMISSIONS;
  }, [settings]);

  const SUGGESTIONS: Array<{ t: string; s: string; needs: string[] }> = useMemo(() => {
    const cfg = settings?.admin?.skills;
    if (Array.isArray(cfg) && cfg.length > 0) {
      const out = cfg
        .filter((sk: any) => sk && (sk.suggestion || sk.label || sk.name))
        .map((sk: any) => ({
          t: String(sk.suggestion ?? sk.label ?? sk.name),
          s: String(sk.summary ?? sk.description ?? ''),
          needs: Array.isArray(sk.needs) ? sk.needs.map((x: any) => String(x)) : [],
        }));
      if (out.length > 0) return out;
    }
    return DEFAULT_SUGGESTIONS;
  }, [settings]);

  // Keep the selected model valid even if admin changes the list underneath.
  useEffect(() => {
    if (!MODELS.find((m) => m.id === model)) setModel(MODELS[0]?.id || 'gpt-5.4');
  }, [MODELS, model]);
  const toast = useToast();
  const { t } = useI18n();

  useEffect(() => {
    (async () => {
      try {
        const ws = await workspaceApi.getStatus();
        setComputerStatus(ws?.computerUse?.status || 'idle');
        setGoalTitle(ws?.goal?.title || '');
      } catch {}
    })();
  }, []);

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = Math.min(el.scrollHeight, 240) + 'px';
  }, [input]);

  useEffect(() => {
    const el = chatRef.current;
    if (!el) return;
    el.scrollTop = el.scrollHeight;
  }, [messages, pendingApproval, planCards]);

  useEffect(() => {
    const handler = (e: MouseEvent) => {
      const t = e.target as HTMLElement;

    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, []);

  // v10-UX-1: Escape closes any open composer dropdown so keyboard-only
  // operators can dismiss menus without reaching for the mouse.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return;
    };
    document.addEventListener('keydown', onKey, true);
    return () => document.removeEventListener('keydown', onKey, true);
  }, []);

  const currentModel = MODELS.find((m) => m.id === model) || MODELS[0] || { id: 'gpt-5.4', label: 'GPT-5.4', hint: 'Balanced' };
  const togglePerm = (id: string) => setPerms((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id]));

  const buildSnapshot = useCallback(
    () => ({ toggles: { goal: goalOn, plan: planOn, computer: computerOn }, model, permissions: perms }),
    [goalOn, planOn, computerOn, model, perms]
  );

  const stop = useCallback(() => {
    abortRef?.abort();
    setLoading(false);
    setAbortRef(null);
  }, [abortRef]);

  const removeQueued = (id: string) => setQueue((q) => q.filter((x) => x.id !== id));

  const liftNextFromQueue = useCallback(() => {
    setQueue((q) => {
      if (q.length === 0) return q;
      const [head, ...rest] = q;
      setInput(head.text);
      setGoalOn(head.toggles.goal);
      setPlanOn(head.toggles.plan);
      setComputerOn(head.toggles.computer);
      setModel(head.model);
      setPerms(head.permissions);
      setTimeout(() => textareaRef.current?.focus(), 0);
      return rest;
    });
  }, []);

  const ask = useCallback(
    async (textArg?: string) => {
      const text = (textArg ?? input).trim();
      if (!text || loading) return;
      setInput('');
      const snap = buildSnapshot();
      const userMsg: Message = { id: genId('u'), role: 'user', content: text };
      const aiMsg: Message = { id: genId('a'), role: 'assistant', content: '', pending: true };
      setMessages((m) => [...m, userMsg, aiMsg]);
      setLoading(true);
      const ctrl = new AbortController();
      setAbortRef(ctrl);
      if (snap.toggles.plan) {
        const planId = genId('pl');
        const steps = planFromGoal(text);
        setPlanCards((p) => ({
          ...p,
          [planId]: { id: planId, steps: steps.map((s, i) => ({ id: planId + '-s' + i, text: s, done: i === 0 })) },
        }));
        setTimeout(() => {
          setMessages((m) => m.map((x) => (x.id === aiMsg.id ? { ...x, planId } : x)));
        }, 50);
      }
      try {
        await new Promise<void>((resolve, reject) => {
          const t = setTimeout(() => resolve(), 1200 + Math.random() * 800);
          ctrl.signal.addEventListener('abort', () => { clearTimeout(t); reject(new Error('aborted')); });
        });
        if (ctrl.signal.aborted) return;
        // Real backend call (Codex-style: question goes to QA service, toggles
        // shape how the answer is framed). We fall back to a templated answer
        // only when the network truly fails so the user still gets feedback.
        let answer = '';
        let planSteps: string[] = [];
        let activeTools: string[] = [];
        try {
          // v8-B10: dispatchStream replaces dispatch. We accumulate tokens
          // into nswer and pick up plan_steps/tools from the meta event.
          let assembled = '';
          const handle = streamSSE('/api/v1/work/dispatch/stream', {
            question: text,
            goal: snap.toggles.goal,
            plan: snap.toggles.plan,
            computer_use: snap.toggles.computer,
            model: snap.model,
            permissions: snap.permissions,
            goal_title: goalTitle,
          }, {
            onEvent: (ev: StreamEvent) => {
              if (ev.type === 'token' && ev.content) {
                assembled += ev.content;
                answer = assembled;
                setMessages((m) => m.map((x) => x.id === aiMsg.id ? { ...x, pending: false, content: assembled } : x));
              } else if (ev.type === 'meta') {
                if (Array.isArray(ev.plan_steps)) planSteps = ev.plan_steps as string[];
                if (Array.isArray(ev.tools)) activeTools = ev.tools as string[];
              } else if (ev.type === 'done') {
                answer = ev.answer || assembled;
              } else if (ev.type === 'error') {
                throw new Error(ev.message || 'Request failed');
              }
            },
          }, getToken());
          ctrl.signal.addEventListener('abort', () => handle.abort(), { once: true });
          await handle.done;
        } catch (e: any) {
          answer = `I could not reach the agent backend (${e?.message || e}). Please check that the server is running.`;
          toast.error('Agent backend unreachable');
        }
        if (planSteps.length > 0 || activeTools.length > 0) {
          const hints: string[] = [];
          if (planSteps.length > 0) hints.push(`Plan: ${planSteps.length} step(s) drafted.`);
          if (activeTools.length > 0) hints.push(`Tools: ${activeTools.join(', ')}.`);
          answer = answer + '\n\n_' + hints.join(' ') + '_';
        }
        setMessages((m) => m.map((x) => (x.id === aiMsg.id ? { ...x, pending: false, content: answer } : x)));
        if (snap.toggles.computer && computerStatus !== 'active') {
          try {
            const ws = await workspaceApi.updateComputerUse({ status: 'active', active_tools: ['terminal', 'browser'] });
            setComputerStatus(ws?.computerUse?.status || 'active');
          } catch {}
        }
      } catch (e: any) {
        if (ctrl.signal.aborted) return;
        // Already-handled errors land here. The inner try already
        // surfaced toast.error so we just log here.
        if (typeof console !== 'undefined') console.warn('ask() error', e);
      } finally {
        if (abortRef === ctrl) { setLoading(false); setAbortRef(null); }
      }
    },
    [input, loading, buildSnapshot, abortRef, computerStatus, toast, goalTitle]
  );

  const enqueue = () => {
    const t = input.trim();
    if (!t) return;
    const snap = buildSnapshot();
    setQueue((q) => [...q, { id: genId('q'), text: t, ...snap }]);
    setInput('');
  };

  const onKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      if (loading) enqueue();
      else ask();
    }
  };

  const sendOrStop = () => {
    if (loading) { if (input.trim()) enqueue(); else stop(); return; }
    if (input.trim()) ask();
    else if (queue.length > 0) liftNextFromQueue();
  };

  const requestApproval = (tool: string, description: string, detail?: string) => setPendingApproval({ id: genId('ap'), tool, description, detail });
  const approvePending = () => { if (!pendingApproval) return; toast.success(`Approved: ${pendingApproval.tool}`); setPendingApproval(null); };
  const denyPending = () => { if (!pendingApproval) return; toast.info(`Denied: ${pendingApproval.tool}`); setPendingApproval(null); };

  const updatePlan = (id: string, mut: (p: PlanCard) => PlanCard) => setPlanCards((p) => ({ ...p, [id]: mut(p[id]) }));
  const togglePlanStep = (id: string, stepId: string) => updatePlan(id, (p) => ({ ...p, steps: p.steps.map((s) => (s.id === stepId ? { ...s, done: !s.done } : s)) }));
  const editPlanStep = (id: string, stepId: string, text: string) => updatePlan(id, (p) => ({ ...p, steps: p.steps.map((s) => (s.id === stepId ? { ...s, text } : s)) }));
  const addPlanStep = (id: string) => updatePlan(id, (p) => ({ ...p, locallyEdited: true, steps: [...p.steps, { id: genId('s'), text: 'New step', done: false }] }));
  const removePlanStep = (id: string, stepId: string) => updatePlan(id, (p) => ({ ...p, locallyEdited: true, steps: p.steps.filter((s) => s.id !== stepId) }));

  const applySuggestion = (sug: typeof SUGGESTIONS[number]) => {
    setInput(sug.t);
    if (sug.needs.includes('plan')) setPlanOn(true);
    if (sug.needs.includes('computer')) setComputerOn(true);
    sug.needs.forEach((n) => {
      if (['read', 'edit', 'run', 'web'].includes(n) && !perms.includes(n)) setPerms((p) => [...p, n]);
    });
    setTimeout(() => textareaRef.current?.focus(), 0);
  };

  // Fire a suggestion immediately (no need to press Enter)
  const sendSuggestion = (sug: typeof SUGGESTIONS[number]) => {
    setInput(sug.t);
    if (sug.needs.includes('plan')) setPlanOn(true);
    if (sug.needs.includes('computer')) setComputerOn(true);
    sug.needs.forEach((n) => {
      if (['read', 'edit', 'run', 'web'].includes(n) && !perms.includes(n)) setPerms((p) => [...p, n]);
    });
    // ask() reads `input` from closure; defer to next tick to flush state setters
    setTimeout(() => ask(sug.t), 0);
  };

  // Reflect the Computer Use toggle on the backend so the banner state matches.
  // This is the user-facing mapping: toggling the pill engages / disengages the
  // screen indicator. The actual MCP work would be triggered by the agent later.
  const onComputerToggle = async () => {
    const next = !computerOn;
    setComputerOn(next);
    if (loading) return; // wait for the in-flight turn to settle
    try {
      // H3: real sandbox preflight. We probe each enabled permission
      // so the banner shows actual capability state, not optimistic
      // toggles. The /capabilities/probe endpoint runs allowlisted
      // python/httpx commands and reports per-capability ok/err.
      const targetStatus = next ? 'active' : 'idle';
      const tools = next && perms.includes('run') ? ['terminal', 'browser'] : [];
      const ws = await workspaceApi.updateComputerUse({ status: targetStatus, active_tools: tools });
      setComputerStatus(ws?.computerUse?.status || targetStatus);
      if (next) {
        try {
          const probe: any = await workspaceApi.probeCapabilities(perms);
          const probed = probe?.results || {};
          const failed = Object.entries(probed).filter(([k, v]: any) => !v.ok).map(([k]) => k);
          if (failed.length > 0) {
            toast.warning(`Computer-Use limited: ${failed.join(', ')} probe failed`);
          } else {
            toast.success(`Computer-Use active (${Object.keys(probed).length} capabilities verified)`);
          }
        } catch (e: any) {
          // probe failure is informational, not fatal
        }
      }
    } catch (e: any) {
      toast.warning(e?.message || 'Could not update Computer Use');
    }
  };

  const hasText = input.trim().length > 0;
  const sendMode: 'send' | 'stop' | 'queue' = loading ? (hasText ? 'queue' : 'stop') : 'send';
  const sendDisabled = !loading && !hasText && queue.length === 0;
  const isEmpty = messages.length === 0 && !pendingApproval;

  // Inline brief composer: textarea + a single footer that combines + tools,
  // permissions, inline model pills, and the send button. Everything pops
  // out upward so the composer stays a single visual unit (no top toolbar).
  const renderComposer = (compact: boolean) => {
    const skills = (settings?.admin?.skills || []) as Array<{ id?: string; name?: string; label?: string; enabled?: boolean }>;
    const plugins = (settings?.admin?.plugins || []) as Array<{ id?: string; name?: string; label?: string; enabled?: boolean }>;
    const mcpServers = (settings?.admin?.mcp || settings?.admin?.mcpServers || []) as Array<{ id?: string; name?: string; label?: string; enabled?: boolean }>;
    const popoverToggle = (on: boolean, setter: (v: boolean) => void) => (e: React.MouseEvent) => {
      e.stopPropagation();
      setter(!on);
    };
    const activePermCount = perms.length;
    return (
      <div className="composer-shell">
        <textarea
          aria-label={t('work.inputPh')}
          ref={textareaRef}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={onKeyDown}
          placeholder={
            loading
              ? t('work.inputPhActive')
              : compact
                ? t('work.inputPh')
                : t('work.inputPhFull', { reasoning: reasoningEffort, sandbox })
          }
          className="composer-input"
          rows={compact ? 1 : 2}
        />
        <div className="composer-footer">
          <div className="composer-footer-left">
            <div ref={toolsAnchorRef} className="relative">
              <button
                type="button"
                onClick={popoverToggle(toolsOpen, setToolsOpen)}
                className={'composer-icon-btn' + (toolsOpen ? ' composer-icon-btn-on' : '')}
                aria-label={t('work.addMenu')}
                aria-expanded={toolsOpen}
                aria-haspopup="dialog"
                title={t('work.addMenu')}
              >
                <Plus size={14} />
              </button>
              {toolsOpen && (
                <div
                  className="composer-popover composer-popover-up"
                  role="dialog"
                  aria-label={t('work.addMenu')}
                  onClick={(e) => e.stopPropagation()}
                >
                  <div className="composer-popover-section">
                    <div className="composer-popover-title">{t('work.addMenu')}</div>
                    <div className="composer-popover-row">
                      <button
                        type="button"
                        onClick={() => setGoalOn((v) => !v)}
                        className={'composer-popover-toggle' + (goalOn ? ' is-on' : '')}
                        aria-pressed={goalOn}
                      >
                        <Target size={13} />
                        <span className="flex-1 text-left">{t('work.menu.goal')}</span>
                        {goalOn ? <span className="composer-popover-dot" /> : null}
                      </button>
                      <div className="composer-popover-hint">{t('work.menu.goalHint')}</div>
                    </div>
                    <div className="composer-popover-row">
                      <button
                        type="button"
                        onClick={() => setPlanOn((v) => !v)}
                        className={'composer-popover-toggle' + (planOn ? ' is-on' : '')}
                        aria-pressed={planOn}
                      >
                        <ListChecks size={13} />
                        <span className="flex-1 text-left">{t('work.menu.plan')}</span>
                        {planOn ? <span className="composer-popover-dot" /> : null}
                      </button>
                      <div className="composer-popover-hint">{t('work.menu.planHint')}</div>
                    </div>
                    <div className="composer-popover-row">
                      <button
                        type="button"
                        onClick={onComputerToggle}
                        className={'composer-popover-toggle' + (computerOn ? ' is-on' : '') + (computerOn && computerStatus !== 'active' ? ' is-warn' : '')}
                        aria-pressed={computerOn}
                      >
                        <MonitorSmartphone size={13} />
                        <span className="flex-1 text-left">{t('work.menu.computer')}</span>
                        {computerOn ? <span className="composer-popover-dot" /> : null}
                      </button>
                      <div className="composer-popover-hint">{t('work.menu.computerHint')}</div>
                    </div>
                  </div>
                  <div className="composer-popover-section">
                    <div className="composer-popover-title">{t('work.menu.skills')}</div>
                    {skills.length === 0 ? (
                      <div className="composer-popover-empty">{t('work.menu.skills.empty')}</div>
                    ) : (
                      <div className="composer-popover-chips">
                        {skills.map((s, i) => (
                          <span key={(s.id || s.name || 's') + '-' + i} className="composer-popover-chip">
                            <Wrench size={11} /> {s.label || s.name}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                  <div className="composer-popover-section">
                    <div className="composer-popover-title">{t('work.menu.plugins')}</div>
                    {plugins.length === 0 ? (
                      <div className="composer-popover-empty">{t('work.menu.plugins.empty')}</div>
                    ) : (
                      <div className="composer-popover-chips">
                        {plugins.map((p, i) => (
                          <span key={(p.id || p.name || 'p') + '-' + i} className="composer-popover-chip">
                            <Puzzle size={11} /> {p.label || p.name}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                  <div className="composer-popover-section">
                    <div className="composer-popover-title">{t('work.menu.mcp')}</div>
                    {mcpServers.length === 0 ? (
                      <div className="composer-popover-empty">{t('work.menu.mcp.empty')}</div>
                    ) : (
                      <div className="composer-popover-chips">
                        {mcpServers.map((m, i) => (
                          <span key={(m.id || m.name || 'm') + '-' + i} className="composer-popover-chip">
                            <Plug size={11} /> {m.label || m.name}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                  <div className="composer-popover-section">
                    <div className="composer-popover-title">{t('work.menu.sandbox')}</div>
                    <div className="composer-popover-pills">
                      {SANDBOX_OPTIONS.map((s) => {
                        const on = sandbox === s.id;
                        return (
                          <button
                            key={s.id}
                            type="button"
                            className={'composer-popover-pill' + (on ? ' is-on' : '')}
                            onClick={() => setSandbox(s.id)}
                            aria-pressed={on}
                            title={s.hint}
                          >
                            {s.id === 'worktree' ? <Globe size={11} /> : <Lock size={11} />}
                            {s.id}
                            {on ? <span className="composer-popover-dot" /> : null}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                </div>
              )}
            </div>
            <div ref={permsAnchorRef} className="relative">
              <button
                type="button"
                onClick={popoverToggle(permsOpen, setPermsOpen)}
                className={'composer-icon-btn' + (permsOpen || activePermCount > 0 ? ' composer-icon-btn-on' : '')}
                aria-label={t('work.menu.perm')}
                aria-expanded={permsOpen}
                aria-haspopup="dialog"
                title={t('work.perm.lockedHint')}
              >
                <Settings2 size={14} />
                {activePermCount > 0 ? (
                  <span className="composer-icon-badge" aria-hidden="true">{activePermCount}</span>
                ) : null}
              </button>
              {permsOpen && (
                <div
                  className="composer-popover composer-popover-up composer-popover-perms"
                  role="dialog"
                  aria-label={t('work.menu.perm')}
                  onClick={(e) => e.stopPropagation()}
                >
                  <div className="composer-popover-section">
                    <div className="composer-popover-title">{t('work.menu.perm')}</div>
                    <div className="composer-popover-perms-list">
                      {PERMISSIONS.map((p) => {
                        const on = perms.includes(p.id);
                        return (
                          <button
                            key={p.id}
                            type="button"
                            onClick={() => togglePerm(p.id)}
                            className={'composer-popover-perm-row' + (on ? ' is-on' : '')}
                            aria-pressed={on}
                            title={p.hint}
                          >
                            <span className={'composer-popover-check' + (on ? ' is-checked' : '')} aria-hidden="true">
                              {on ? <Check size={10} /> : null}
                            </span>
                            <span className="flex-1 text-left text-sm">{p.label}</span>
                            <span className="composer-popover-perm-hint">{p.hint}</span>
                          </button>
                        );
                      })}
                    </div>
                  </div>
                </div>
              )}
            </div>
            <div className="composer-footer-status">
              {loading ? (
                <>
                  <span className="inline-block h-1.5 w-1.5 rounded-full animate-pulse" style={{ backgroundColor: 'var(--accent)' }} />
                  {t('work.working', { model: currentModel.label })}
                  {queue.length > 0 ? <span> · {t('work.queued', { n: queue.length })}</span> : null}
                </>
              ) : (
                <>
                  <span>{t('work.enter')} · {t('work.shiftEnter')}</span>
                  {queue.length > 0 ? <span> · {t('work.queued', { n: queue.length })}</span> : null}
                  {computerOn && computerStatus === 'active' ? (
                    <span className="composer-status-chip"><MonitorSmartphone size={10} /> {t('work.computerEngaged')}</span>
                  ) : null}
                </>
              )}
            </div>
          </div>
          <div className="composer-footer-right">
            {!loading && !input.trim() && queue.length > 0 ? (
              <button
                type="button"
                onClick={liftNextFromQueue}
                className="composer-mini-btn"
                title={t('work.queueNext')}
              >
                <ListChecks size={11} /> {t('work.queueNext')}
              </button>
            ) : null}
            <div ref={modelsAnchorRef} className="relative">
              <button
                type="button"
                onClick={(e) => { e.stopPropagation(); setModelsOpen((v) => !v); }}
                className={'composer-model-trigger' + (modelsOpen ? ' is-open' : '')}
                aria-label={currentModel.label}
                aria-haspopup="listbox"
                aria-expanded={modelsOpen}
                title={(currentModel.hint || currentModel.label) + ' \u00b7 ' + t('work.menu.reasoning') + ': ' + reasoningEffort}
              >
                <Cpu size={12} style={{ color: 'var(--text-tertiary)' }} aria-hidden="true" />
                <span className="composer-model-trigger-label">{currentModel.label}</span>
                <ChevronDown size={11} style={{ color: 'var(--text-tertiary)' }} aria-hidden="true" />
              </button>
              {modelsOpen ? (
                <div
                  className="composer-popover composer-popover-up composer-popover-models"
                  onClick={(e) => e.stopPropagation()}
                >
                  {/* Section 1: model list. role=listbox stays on the
                     inner list so screen readers announce it correctly. */}
                  <div
                    className="composer-popover-section"
                    role="listbox"
                    aria-label={t('work.menu.model')}
                  >
                    <div className="composer-popover-title">{t('work.menu.model')}</div>
                    {MODELS.map((m) => {
                      const on = model === m.id;
                      return (
                        <button
                          key={m.id}
                          type="button"
                          role="option"
                          aria-selected={on}
                          onClick={() => { setModel(m.id); }}
                          className={'composer-model-row' + (on ? ' is-on' : '')}
                          title={m.hint || m.label}
                        >
                          <span className="composer-model-row-label">{m.label}</span>
                          {m.hint ? <span className="composer-model-row-hint">{m.hint}</span> : null}
                          {on ? <Check size={12} className="composer-model-row-check" aria-hidden="true" /> : null}
                        </button>
                      );
                    })}
                  </div>

                  {/* Section 2: reasoning intensity, 2nd-level in this
                     popover. We render it as a row of pills so the
                     operator can flip a single click. Selecting a
                     value keeps the popover open so the next click can
                     be a model pick (or close via outside click). */}
                  <div className="composer-popover-section">
                    <div className="composer-popover-title">{t('work.menu.reasoning')}</div>
                    <div role="listbox" aria-label={t('work.menu.reasoning')}>
                      {REASONING_OPTIONS.map((r) => {
                        const on = reasoningEffort === r.id;
                        return (
                          <button
                            key={r.id}
                            type="button"
                            role="option"
                            aria-selected={on}
                            onClick={() => setReasoningEffort(r.id)}
                            className={'composer-model-row' + (on ? ' is-on' : '')}
                            title={r.hint}
                          >
                            <span className="composer-model-row-label">{r.label}</span>
                            {r.hint ? <span className="composer-model-row-hint">{r.hint}</span> : null}
                            {on ? <Check size={12} className="composer-model-row-check" aria-hidden="true" /> : null}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                </div>
              ) : null}
            </div>
            <button
              type="button"
              onClick={sendOrStop}
              disabled={sendDisabled}
              className={'composer-send-btn ' + (sendMode === 'stop' ? 'composer-send-btn-stop' : sendMode === 'queue' ? 'composer-send-btn-queue' : '')}
              aria-label={sendMode === 'stop' ? t('common.stop') : sendMode === 'queue' ? t('common.queue') : t('common.send')}
              title={sendMode === 'stop' ? t('common.stop') : sendMode === 'queue' ? t('common.queue') : t('common.send')}
            >
              {sendMode === 'stop' ? <Square size={11} fill="currentColor" /> : <Send size={15} />}
            </button>
          </div>
        </div>
      </div>
    );
  };
  const renderPlanCard = (planId: string) => {
    const plan = planCards[planId];
    if (!plan) return null;
    return (
      <div className="surface mt-2 p-3 animate-soft-in" style={{ borderColor: 'rgba(37,99,235,0.25)', backgroundColor: 'rgba(37,99,235,0.04)' }}>
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 text-xs font-semibold" style={{ color: 'var(--accent)' }}>
            <ListChecks size={13} /> {t('work.plan.title')}
            <span className="text-[10px] font-normal" style={{ color: 'var(--text-tertiary)' }}>&middot; {plan.steps.filter((s) => s.done).length}/{plan.steps.length} done</span>
            {plan.locallyEdited ? (
              <span className="text-[10px] font-semibold" style={{ color: '#f59e0b' }} title="Edits stay local; the next dispatch uses the model's original plan">
                (edited, not yet sent)
              </span>
            ) : null}
          </div>
          <div className="flex items-center gap-1">
            {plan.editing ? (
              <button className="btn-ghost px-2 py-1 text-[11px]" onClick={() => updatePlan(planId, (p) => ({ ...p, editing: false }))}>
                <Check size={11} /> {t('work.plan.done')}
              </button>
            ) : (
              <button className="btn-ghost px-2 py-1 text-[11px]" onClick={() => updatePlan(planId, (p) => ({ ...p, editing: true }))}>
                <Pencil size={11} /> {t('work.plan.edit')}
              </button>
            )}
          </div>
        </div>
        <ol className="mt-2 space-y-1.5">
          {plan.steps.map((step, i) => (
            <li key={step.id} className="flex items-start gap-2 text-sm">
              <button
                onClick={() => togglePlanStep(planId, step.id)}
                className="mt-0.5 inline-flex h-4 w-4 flex-shrink-0 items-center justify-center rounded border transition-colors"
                style={{ borderColor: step.done ? 'var(--success)' : 'var(--border-default)', backgroundColor: step.done ? 'var(--success)' : 'transparent', color: 'white' }}
              >
                {step.done ? <Check size={10} /> : null}
              </button>
              <span className="text-[11px] font-semibold mt-0.5" style={{ color: 'var(--text-tertiary)' }}>{i + 1}.</span>
              {plan.editing ? (
                <div className="flex flex-1 items-center gap-1">
                  <input value={step.text} onChange={(e) => editPlanStep(planId, step.id, e.target.value)} className="input-field text-sm flex-1 py-1" />
                  <button className="btn-ghost px-1 py-1" onClick={() => removePlanStep(planId, step.id)}>
                    <X size={12} />
                  </button>
                </div>
              ) : (
                <span className="flex-1" style={{ color: step.done ? 'var(--text-tertiary)' : 'var(--text-primary)', textDecoration: step.done ? 'line-through' : 'none' }}>
                  {step.text}
                </span>
              )}
            </li>
          ))}
        </ol>
        {plan.editing && (
          <button className="btn-ghost mt-2 px-2 py-1 text-[11px]" onClick={() => addPlanStep(planId)}>
            <ListChecks size={11} /> {t('work.plan.addStep')}
          </button>
        )}
      </div>
    );
  };

  return (
    <div className="flex h-full" style={{ backgroundColor: 'var(--bg-primary)' }}>
      <main className="flex flex-1 flex-col overflow-hidden">
        {isEmpty ? (
          <div className="flex flex-1 flex-col overflow-hidden">
            <header className="header-bar">
              <div className="flex flex-1 items-center justify-end px-4">
                <WorkTopBar
                  project={project}
                  setProject={setProject}
                  rightOpen={rightOpen}
                  setRightOpen={setRightOpen}
                />
              </div>
            </header>
            <div className="flex flex-1 flex-col overflow-auto">
              <div className="flex flex-1 items-center justify-center px-6 py-8">
                <div className="w-full max-w-2xl">
                  <div className="mb-6 flex flex-col items-center text-center animate-soft-in">
                    <ZCodeLogo size={40} showText={false} />
                    <h1 className="mt-4 text-2xl font-semibold" style={{ color: 'var(--text-primary)' }}>{t('work.greeting')}</h1>
                    <p className="mt-1.5 max-w-md text-sm" style={{ color: 'var(--text-tertiary)' }}>
                      {t('work.intro')}
                    </p>
                  </div>
                {renderComposer(false)}
                <div className="mt-6 grid grid-cols-1 gap-2 sm:grid-cols-2 animate-soft-in">
                  {SUGGESTIONS.map((s) => (
                    <div key={s.t} className="surface-hover p-3 flex items-start gap-2">
                      <button
                        onClick={() => applySuggestion(s)}
                        className="flex-1 text-left"
                        title={t('work.suggestion.ariaPrefill')}
                      >
                        <div className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>{s.t}</div>
                        <div className="mt-0.5 text-[11px]" style={{ color: 'var(--text-tertiary)' }}>{s.s}</div>
                      </button>
                      <button
                        onClick={() => sendSuggestion(s)}
                        className="btn-ghost p-1.5"
                        title={t('work.suggestion.ariaSend')}
                        aria-label="Send suggestion"
                      >
                        <ArrowUpRight size={14} />
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
        ) : (
          <>
            <header className="header-bar">
              <div className="flex items-center gap-2">
                <button
                  onClick={() => { setMessages([]); setPlanCards({}); setQueue([]); setInput(''); if (inSession) exitSession(); workApi.clearHistory().catch(() => {}); }}
                  className="pill"
                  title={t('work.newChat')}
                >
                  <Sparkles size={14} style={{ color: 'var(--accent)' }} />
                  <span>{t('work.newChat')}</span>
                </button>
              </div>
              <div className="flex items-center gap-2">
                <button onClick={() => setHistoryOpen((v) => !v)} className="pill" title="History">
                  <History size={14} />
                  <span>{t('work.history')}</span>
                  <span className="ml-1 inline-flex items-center justify-center min-w-[20px] h-5 px-1.5 rounded-full text-[10px] font-semibold" style={{ backgroundColor: 'var(--bg-tertiary)', color: 'var(--text-tertiary)' }}>{history.length}</span>
                </button>
                <WorkTopBar
                  project={project}
                  setProject={setProject}
                  rightOpen={rightOpen}
                  setRightOpen={setRightOpen}
                />
              </div>
            </header>
            {queue.length > 0 && (
              <div className="px-6 pt-3 pb-1 animate-soft-in" style={{ borderBottom: '1px dashed var(--border-subtle)' }}>
                <div className="mx-auto max-w-3xl">
                  <div className="mb-1.5 flex items-center gap-2 text-[11px] font-semibold uppercase tracking-wider" style={{ color: 'var(--text-tertiary)' }}>
                    <ListChecks size={11} /> Queued ({queue.length})
                  </div>
                  <div className="composer-queue-strip">
                    {queue.map((q, i) => (
                      <div key={q.id} className="queue-card">
                        <span className="queue-card-index">{i + 1}</span>
                        <span className="queue-card-text" title={q.text}>{q.text}</span>
                        <span className="queue-card-meta">
                          {q.toggles.goal ? <Target size={11} /> : null}
                          {q.toggles.plan ? <ListChecks size={11} /> : null}
                          {q.toggles.computer ? <MonitorSmartphone size={11} /> : null}
                        </span>
                        <button className="queue-card-remove" onClick={() => removeQueued(q.id)} title="Remove from queue" aria-label="Remove from queue">
                          <X size={13} />
                        </button>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}
            
            {inSession && (
              <div className="mx-6 mt-3 animate-soft-in" data-testid="session-banner">
                <div className="flex items-center gap-2 rounded-xl border px-3 py-2 text-xs" style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-tertiary)' }}>
                  <History size={13} style={{ color: 'var(--accent)' }} aria-hidden="true" />
                  <span style={{ color: 'var(--text-tertiary)' }}>{t('work.sessionBanner')}:</span>
                  <span className="truncate font-semibold" style={{ color: 'var(--text-primary)' }}>{sessionGoal}</span>
                  <div className="ml-auto flex items-center gap-1">
                    <button className="pill text-[11px]" onClick={exitSession} aria-label={t('work.sessionClose')} title="Close session and start fresh">
                      <X size={12} /> {t('work.sessionClose')}
                    </button>
                  </div>
                </div>
              </div>
            )}
            <div ref={chatRef} className="flex-1 overflow-auto px-6 py-5" style={{ backgroundColor: 'var(--bg-primary)' }}>
              <div className="mx-auto max-w-3xl">
                {/* v5-??-3 fix: removed InlineApprovalBar (duplicated the ConfirmModal below). Modal is more accessible (role=dialog, focus-trap, ESC, scroll-lock). */}
                {messages.map((msg) => (
                  <div key={msg.id} className={`chat-message ${msg.role === 'user' ? 'chat-message-user' : ''}`}>
                    <div className={`chat-avatar ${msg.role === 'user' ? 'chat-avatar-user' : 'chat-avatar-assistant'}`}>
                      {msg.role === 'user' ? 'U' : <Sparkles size={14} />}
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className={`chat-bubble ${msg.role === 'user' ? 'chat-bubble-user' : 'chat-bubble-assistant'}`}>
                        {msg.pending ? (
                          <div className="chat-bubble-thinking">
                            <span className="typing-dot" />
                            <span className="typing-dot" />
                            <span className="typing-dot" />
                          </div>
                        ) : msg.failed ? (
                          <span style={{ color: 'var(--error)' }}>{msg.content}</span>
                        ) : (
                          msg.content
                        )}
                      </div>
                      {msg.planId && renderPlanCard(msg.planId)}
                    </div>
                  </div>
                ))}
              </div>
            </div>
            <div className="border-t px-4 py-3" style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-primary)' }}>
              <div className="mx-auto max-w-3xl">{renderComposer(true)}</div>
            </div>
          </>
        )}
      </main>
      {historyOpen && (
        <aside className="w-80 border-l overflow-auto animate-panel-in" style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-secondary)' }}>
          <div className="flex items-center justify-between px-4 py-3 border-b" style={{ borderColor: 'var(--border-subtle)' }}>
            <div className="flex items-center gap-2 text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
              <History size={14} /> {t('work.history')}
            </div>
            <button className="modal-close" onClick={() => setHistoryOpen(false)} aria-label={t('common.close')}>
              <X size={14} />
            </button>
          </div>
          <div className="p-3">
            <div className="py-8 text-center text-sm" style={{ color: 'var(--text-tertiary)' }}>{t('work.noHistory')}</div>
          </div>
        </aside>
      )}
      {rightOpen ? (
        <WorkspaceTabs open onClose={() => setRightOpen(false)} />
      ) : null}
      <ConfirmModal
        open={!!pendingApproval}
        onClose={denyPending}
        onConfirm={approvePending}
        title={pendingApproval ? t('work.approval.title', { tool: pendingApproval.tool }) : ''}
        description={pendingApproval ? pendingApproval.description : ''}
        confirmText={t('work.approval.approve')}
        cancelText={t('work.approval.deny')}
      />
    </div>
  );
};

export default WorkPage;




