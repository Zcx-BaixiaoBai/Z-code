import React, { useEffect, useMemo, useRef, useState, useCallback } from 'react';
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
  Lock
} from 'lucide-react';
import apiClient, { workspaceApi, workApi, settingsApi, streamSSE, type StreamEvent } from '../services/api';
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
}

interface QueueItem {
  id: string;
  text: string;
  toggles: { goal: boolean; plan: boolean; computer: boolean };
  model: string;
  permissions: string[];
}

// Fallback lists — used only when the admin settings endpoint has not been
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
  const [goalOn, setGoalOn] = useState(true);
  const [planOn, setPlanOn] = useState(true);
  const [computerOn, setComputerOn] = useState(false);
  const [model, setModel] = useState<string>('gpt-5.4');
  const [modelOpen, setModelOpen] = useState(false);
  const [perms, setPerms] = useState<string[]>(['read']);
  const [permsOpen, setPermsOpen] = useState(false);
  // v5-??-1: reasoning effort (low/med/high/xhigh) + sandbox mode
  const [reasoningEffort, setReasoningEffort] = useState<'low'|'medium'|'high'|'xhigh'>('medium');
  const [reasoningOpen, setReasoningOpen] = useState(false);
  const [sandbox, setSandbox] = useState<'worktree'|'read-only'>('worktree');
  const [sandboxOpen, setSandboxOpen] = useState(false);
  const [queue, setQueue] = useState<QueueItem[]>([]);
  const [pendingApproval, setPendingApproval] = useState<InlineApprovalRequest | null>(null);
  const [planCards, setPlanCards] = useState<Record<string, PlanCard>>({});
  const [computerStatus, setComputerStatus] = useState<string>('idle');
  const [goalTitle, setGoalTitle] = useState<string>('');
  const [settings, setSettings] = useState<any>(null);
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
      if (!t.closest('[data-menu="model"]')) setModelOpen(false);
      if (!t.closest('[data-menu="perms"]')) setPermsOpen(false);
      if (!t.closest('[data-menu="reasoning"]')) setReasoningOpen(false);
      if (!t.closest('[data-menu="sandbox"]')) setSandboxOpen(false);

    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, []);

  // v10-UX-1: Escape closes any open composer dropdown so keyboard-only
  // operators can dismiss menus without reaching for the mouse.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return;
      if (modelOpen) { setModelOpen(false); e.stopPropagation(); return; }
      if (permsOpen) { setPermsOpen(false); e.stopPropagation(); return; }
      if (reasoningOpen) { setReasoningOpen(false); e.stopPropagation(); return; }
      if (sandboxOpen) { setSandboxOpen(false); e.stopPropagation(); return; }
    };
    document.addEventListener('keydown', onKey, true);
    return () => document.removeEventListener('keydown', onKey, true);
  }, [modelOpen, permsOpen, reasoningOpen, sandboxOpen]);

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
          const res = await workApi.dispatch({
            question: text,
            goal: snap.toggles.goal,
            plan: snap.toggles.plan,
            computer_use: snap.toggles.computer,
            model: snap.model,
            permissions: snap.permissions,
            goal_title: goalTitle,
          });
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
        setMessages((m) => m.map((x) => (x.id === aiMsg.id ? { ...x, pending: false, failed: true, content: e?.message || 'Request failed' } : x)));
        toast.error(e?.message || 'Request failed');
      } finally {
        if (abortRef === ctrl) { setLoading(false); setAbortRef(null); }
        setQueue((q) => {
          if (q.length === 0) return q;
          const [head, ...rest] = q;
          setInput(head.text);
          setGoalOn(head.toggles.goal);
          setPlanOn(head.toggles.plan);
          setComputerOn(head.toggles.computer);
          setModel(head.model);
          setPerms(head.permissions);
          return rest;
        });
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
  const addPlanStep = (id: string) => updatePlan(id, (p) => ({ ...p, steps: [...p.steps, { id: genId('s'), text: 'New step', done: false }] }));
  const removePlanStep = (id: string, stepId: string) => updatePlan(id, (p) => ({ ...p, steps: p.steps.filter((s) => s.id !== stepId) }));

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
      const targetStatus = next ? 'active' : 'idle';
      const tools = next && perms.includes('run') ? ['terminal', 'browser'] : [];
      const ws = await workspaceApi.updateComputerUse({ status: targetStatus, active_tools: tools });
      setComputerStatus(ws?.computerUse?.status || targetStatus);
    } catch (e: any) {
      toast.warning(e?.message || 'Could not update Computer Use');
    }
  };

  const hasText = input.trim().length > 0;
  const sendMode: 'send' | 'stop' | 'queue' = loading ? (hasText ? 'queue' : 'stop') : 'send';
  const sendDisabled = !loading && !hasText && queue.length === 0;
  const isEmpty = messages.length === 0 && !pendingApproval;

  const renderComposer = (compact: boolean) => (
    <div className="composer-shell">
      <div className="composer-toolbar">
        <button
          type="button"
          className={`composer-pill ${goalOn ? 'composer-pill-on' : ''}`}
          onClick={() => setGoalOn((v) => !v)}
          aria-label="Toggle Goal inclusion in this turn"
          aria-pressed={goalOn}
          title="Send the current goal with this turn"
        >
          <Target size={12} /> Goal <span className="composer-pill-dot" aria-hidden="true" />
        </button>
        <button
          type="button"
          className={`composer-pill ${planOn ? 'composer-pill-on' : ''}`}
          onClick={() => setPlanOn((v) => !v)}
          aria-label="Toggle Plan mode"
          aria-pressed={planOn}
          title="Agent auto-plans, you can adjust"
        >
          <ListChecks size={12} /> Plan <span className="composer-pill-dot" aria-hidden="true" />
        </button>
        <button
          type="button"
          className={`composer-pill ${computerOn ? (computerStatus === 'active' ? 'composer-pill-on' : 'composer-pill-warn') : ''}`}
          onClick={() => setComputerOn((v) => !v)}
          aria-label="Toggle Computer Use for this turn" aria-pressed={computerOn}
          title={computerOn ? (computerStatus === 'active' ? 'Computer Use is active and will be included' : 'Computer Use is off \u2014 will be turned on for this turn') : 'Include Computer Use for this turn'}
        >
          <MonitorSmartphone size={12} /> Computer Use <span className="composer-pill-dot" aria-hidden="true" />
        </button>
        <span className="mx-1 inline-block h-4 w-px" style={{ backgroundColor: 'var(--border-subtle)' }} />
        <div className="relative" data-menu="model">
          <button type="button" className="composer-pill" onClick={() => setModelOpen((v) => !v)} aria-label={`Model: ${currentModel.label}. Click to change model`} aria-haspopup="listbox" aria-expanded={modelOpen}>
            <Cpu size={12} /> {currentModel.label} <ChevronDown size={11} />
          </button>
          {modelOpen && (
            <div className="surface absolute left-0 top-[calc(100%+6px)] z-30 min-w-[200px] p-1 animate-soft-in" style={{ boxShadow: '0 8px 28px rgba(0,0,0,0.45)' }}>
              {MODELS.map((m) => (
                <button key={m.id} onClick={() => { setModel(m.id); setModelOpen(false); }} className={`nav-item w-full ${model === m.id ? 'nav-item-active' : ''}`}>
                  <div className="flex flex-col items-start">
                    <span className="text-sm">{m.label}</span>
                    <span className="text-[11px]" style={{ color: 'var(--text-tertiary)' }}>{m.hint}</span>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
        <div className="relative" data-menu="perms">
          <button type="button" className={`composer-pill ${perms.length > 1 ? 'composer-pill-on' : ''}`} onClick={() => setPermsOpen((v) => !v)} aria-label={`Permissions (${perms.length} granted). Click to change`} aria-haspopup="menu" aria-expanded={permsOpen}>
            <ShieldCheck size={12} /> Permissions
            <span className="ml-0.5 inline-flex items-center justify-center min-w-[18px] h-[18px] px-1 rounded-full text-[10px] font-semibold" style={{ backgroundColor: perms.length > 0 ? 'var(--accent-muted)' : 'var(--bg-tertiary)', color: perms.length > 0 ? 'var(--accent)' : 'var(--text-tertiary)' }}>{perms.length}</span>
            <ChevronDown size={11} />
          </button>
          {permsOpen && (
            <div className="surface absolute left-0 top-[calc(100%+6px)] z-30 min-w-[220px] p-1 animate-soft-in" style={{ boxShadow: '0 8px 28px rgba(0,0,0,0.45)' }}>
              {PERMISSIONS.map((p) => {
                const on = perms.includes(p.id);
                return (
                  <button key={p.id} onClick={() => togglePerm(p.id)} className="nav-item w-full justify-between">
                    <span className="flex flex-col items-start">
                      <span className="text-sm">{p.label}</span>
                      <span className="text-[11px]" style={{ color: 'var(--text-tertiary)' }}>{p.hint}</span>
                    </span>
                    <span className="inline-flex h-4 w-7 items-center rounded-full transition-colors" style={{ backgroundColor: on ? 'var(--accent)' : 'var(--bg-tertiary)' }}>
                      <span className="inline-block h-3 w-3 rounded-full bg-white transition-transform" style={{ transform: on ? 'translateX(14px)' : 'translateX(2px)' }} />
                    </span>
                  </button>
                );
              })}
            </div>
          )}
        </div>
        <div className="relative" data-menu="reasoning">
          <button type="button" className="composer-pill" onClick={() => setReasoningOpen((v) => !v)} aria-label={`Reasoning effort: ${reasoningEffort}. Click to change`} aria-haspopup="listbox" aria-expanded={reasoningOpen} title="Reasoning effort (Codex CLI parity)">
            <Brain size={12} /> {REASONING_OPTIONS.find(r => r.id === reasoningEffort)?.label}
            <ChevronDown size={11} />
          </button>
          {reasoningOpen && (
            <div className="surface absolute left-0 top-[calc(100%+6px)] z-30 min-w-[260px] p-1 animate-soft-in" style={{ boxShadow: '0 8px 28px rgba(0,0,0,0.45)' }}>
              {REASONING_OPTIONS.map((r) => (
                <button key={r.id} onClick={() => { setReasoningEffort(r.id); setReasoningOpen(false); }} className={`nav-item w-full ${reasoningEffort === r.id ? 'nav-item-active' : ''}`}>
                  <div className="flex flex-col items-start">
                    <span className="text-sm">{r.label}</span>
                    <span className="text-[11px]" style={{ color: 'var(--text-tertiary)' }}>{r.hint}</span>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
        <div className="relative" data-menu="sandbox">
          <button type="button" className={`composer-pill ${sandbox === 'read-only' ? 'composer-pill-warn' : ''}`} onClick={() => setSandboxOpen((v) => !v)} aria-label={`Sandbox mode: ${sandbox}. Click to change`} aria-haspopup="listbox" aria-expanded={sandboxOpen} title="Sandbox mode (Codex CLI parity)">
            <Lock size={12} /> {SANDBOX_OPTIONS.find(s => s.id === sandbox)?.label}
            <ChevronDown size={11} />
          </button>
          {sandboxOpen && (
            <div className="surface absolute left-0 top-[calc(100%+6px)] z-30 min-w-[260px] p-1 animate-soft-in" style={{ boxShadow: '0 8px 28px rgba(0,0,0,0.45)' }}>
              {SANDBOX_OPTIONS.map((s) => (
                <button key={s.id} onClick={() => { setSandbox(s.id); setSandboxOpen(false); }} className={`nav-item w-full ${sandbox === s.id ? 'nav-item-active' : ''}`}>
                  <div className="flex flex-col items-start">
                    <span className="text-sm">{s.label}</span>
                    <span className="text-[11px]" style={{ color: 'var(--text-tertiary)' }}>{s.hint}</span>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
      <textarea
        aria-label="Your request to Z-code"
        ref={textareaRef}
        value={input}
        onChange={(e) => setInput(e.target.value)}
        onKeyDown={onKeyDown}
        placeholder={loading ? 'Agent is working\u2026 (Enter to queue another message)' : (compact ? 'Message Z-code\u2026' : `Hand a task to Z-code ? reasoning: ${reasoningEffort}, sandbox: ${sandbox}`)}
        className="composer-input"
        rows={compact ? 1 : 2}
      />
      <div className="composer-footer">
        <div className="composer-footer-left">
          {loading ? (
            <>
              <span className="inline-block h-1.5 w-1.5 rounded-full animate-pulse" style={{ backgroundColor: 'var(--accent)' }} />
              Working on {currentModel.label}
              {queue.length > 0 ? <span> &middot; {queue.length} queued</span> : null}
            </>
          ) : (
            <div className="flex items-center gap-2">
              <span>Enter to send &middot; Shift+Enter for new line</span>
              {queue.length > 0 ? <span> &middot; {queue.length} queued</span> : null}
              {computerOn && computerStatus === 'active' && (
                <span
                  className="inline-flex items-center gap-1 rounded-full px-1.5 py-0.5 text-[10px] font-semibold"
                  style={{ backgroundColor: 'rgba(37,99,235,0.18)', color: 'var(--accent)' }}
                >
                  <MonitorSmartphone size={10} /> Computer Use engaged
                </span>
              )}
            </div>
          )}
        </div>
        <div className="composer-footer-right">
          {!loading && !compact && (
            <button type="button" className="btn-ghost text-xs" onClick={() => requestApproval('terminal.exec', 'Run `pytest -q` in workspace', 'Read-only flags')} title="Simulate a tool call that needs approval" aria-label="Simulate a tool call that needs approval">
              <ShieldCheck size={12} /> Test approval
            </button>
          )}
          {!loading && !input.trim() && queue.length > 0 && (
            <button
              type="button"
              onClick={liftNextFromQueue}
              className="btn-ghost text-xs"
              title="Pop the next queued message into the input"
            >
              <ListChecks size={12} /> Next queued
            </button>
          )}
          <button
            type="button"
            onClick={sendOrStop}
            disabled={sendDisabled}
            className={'composer-send-btn ' + (sendMode === 'stop' ? 'composer-send-btn-stop' : sendMode === 'queue' ? 'composer-send-btn-queue' : '')}
            aria-label={sendMode === 'stop' ? 'Stop' : sendMode === 'queue' ? 'Queue message' : 'Send'}
            title={sendMode === 'stop' ? 'Stop generating' : sendMode === 'queue' ? 'Queue this message' : (queue.length > 0 && !input.trim() ? 'Pop next queued' : 'Send')}
          >
            {sendMode === 'stop' ? <Square size={12} fill="currentColor" /> : <Send size={15} />}
          </button>
        </div>
      </div>
    </div>
  );

  const renderPlanCard = (planId: string) => {
    const plan = planCards[planId];
    if (!plan) return null;
    return (
      <div className="surface mt-2 p-3 animate-soft-in" style={{ borderColor: 'rgba(37,99,235,0.25)', backgroundColor: 'rgba(37,99,235,0.04)' }}>
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 text-xs font-semibold" style={{ color: 'var(--accent)' }}>
            <ListChecks size={13} /> Agent plan
            <span className="text-[10px] font-normal" style={{ color: 'var(--text-tertiary)' }}>&middot; {plan.steps.filter((s) => s.done).length}/{plan.steps.length} done</span>
          </div>
          <div className="flex items-center gap-1">
            {plan.editing ? (
              <button className="btn-ghost px-2 py-1 text-[11px]" onClick={() => updatePlan(planId, (p) => ({ ...p, editing: false }))}>
                <Check size={11} /> Done
              </button>
            ) : (
              <button className="btn-ghost px-2 py-1 text-[11px]" onClick={() => updatePlan(planId, (p) => ({ ...p, editing: true }))}>
                <Pencil size={11} /> Edit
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
            <ListChecks size={11} /> Add step
          </button>
        )}
      </div>
    );
  };

  return (
    <div className="flex h-full" style={{ backgroundColor: 'var(--bg-primary)' }}>
      <main className="flex flex-1 flex-col overflow-hidden">
        {isEmpty ? (
          <div className="flex flex-1 flex-col overflow-auto">
            <div className="flex flex-1 items-center justify-center px-6 py-8">
              <div className="w-full max-w-2xl">
                <div className="mb-6 flex flex-col items-center text-center animate-soft-in">
                  <ZCodeLogo size={40} showText={false} />
                  <h1 className="mt-4 text-2xl font-semibold" style={{ color: 'var(--text-primary)' }}>How can I help you today?</h1>
                  <p className="mt-1.5 max-w-md text-sm" style={{ color: 'var(--text-tertiary)' }}>
                    Hand a task to Z-code. Toggle <b style={{ color: 'var(--text-secondary)' }}>Goal</b>, <b style={{ color: 'var(--text-secondary)' }}>Plan</b>, or <b style={{ color: 'var(--text-secondary)' }}>Computer Use</b> to give the agent more context, and pick the permissions it can act with.
                  </p>
                </div>
                {renderComposer(false)}
                <div className="mt-6 grid grid-cols-1 gap-2 sm:grid-cols-2 animate-soft-in">
                  {SUGGESTIONS.map((s) => (
                    <div key={s.t} className="surface-hover p-3 flex items-start gap-2">
                      <button
                        onClick={() => applySuggestion(s)}
                        className="flex-1 text-left"
                        title="Prefill the input"
                      >
                        <div className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>{s.t}</div>
                        <div className="mt-0.5 text-[11px]" style={{ color: 'var(--text-tertiary)' }}>{s.s}</div>
                      </button>
                      <button
                        onClick={() => sendSuggestion(s)}
                        className="btn-ghost p-1.5"
                        title="Send this suggestion now"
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
        ) : (
          <>
            <header className="header-bar">
              <div className="flex items-center gap-2">
                <button
                  onClick={() => { setMessages([]); setPlanCards({}); setQueue([]); setInput(''); workApi.clearHistory().catch(() => {}); }}
                  className="pill"
                  title="New conversation"
                >
                  <Sparkles size={14} style={{ color: 'var(--accent)' }} />
                  <span>New conversation</span>
                </button>
              </div>
              <div className="flex items-center gap-2">
                <button onClick={() => setHistoryOpen((v) => !v)} className="pill" title="History">
                  <History size={14} />
                  <span>History</span>
                  <span className="ml-1 inline-flex items-center justify-center min-w-[20px] h-5 px-1.5 rounded-full text-[10px] font-semibold" style={{ backgroundColor: 'var(--bg-tertiary)', color: 'var(--text-tertiary)' }}>{history.length}</span>
                </button>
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
              <History size={14} /> History
            </div>
            <button className="modal-close" onClick={() => setHistoryOpen(false)} aria-label="Close history">
              <X size={14} />
            </button>
          </div>
          <div className="p-3">
            <div className="py-8 text-center text-sm" style={{ color: 'var(--text-tertiary)' }}>No work history yet.</div>
          </div>
        </aside>
      )}
      <ConfirmModal
        open={!!pendingApproval}
        onClose={denyPending}
        onConfirm={approvePending}
        title={pendingApproval ? `Approve ${pendingApproval.tool}?` : ''}
        description={pendingApproval ? pendingApproval.description : ''}
        confirmText="Approve"
        cancelText="Deny"
      />
    </div>
  );
};

export default WorkPage;




