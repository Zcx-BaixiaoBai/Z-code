import React, { useEffect, useState } from 'react';
import {
  Settings as SettingsIcon, ServerCog, Plug, ShieldCheck, Wrench, Save, RefreshCw, ExternalLink,
  User, Database, Sliders, Plus, Trash2, Bot, TerminalSquare, Puzzle, Cpu,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { settingsApi, kbApi } from '../services/api';

import { useToast } from '../components/Toast';
import { GatewayEditor } from '../components/GatewayEditor';
import { Field } from '../components/Field';
import { Tabs } from '../components/Tabs';

type TabId = 'general' | 'models' | 'workspace' | 'admin' | 'gateway';

const TABS: Array<{ id: TabId; label: string; icon: any }> = [
  { id: 'general', label: 'General', icon: Sliders },
  { id: 'models', label: 'Models & Skills', icon: ServerCog },
  { id: 'workspace', label: 'Workspace', icon: Database },
  { id: 'admin', label: 'Admin', icon: ShieldCheck },
];

export const SettingsPage: React.FC = () => {
  const [settings, setSettings] = useState<any>(null);
  const [tab, setTab] = useState<TabId>('general');
  const [language, setLanguage] = useState('en');
  const [theme, setTheme] = useState('dark');
  const [notifications, setNotifications] = useState(true);
  const [defaultKb, setDefaultKb] = useState('');
  const [kbOptions, setKbOptions] = useState<Array<{ id: string; name: string }>>([]);
  const [adminJson, setAdminJson] = useState('{}');
  const [adminLoaded, setAdminLoaded] = useState(false);
  const [adminDirty, setAdminDirty] = useState(false);
  const [saving, setSaving] = useState(false);
  const toast = useToast();

  useEffect(() => { load(); }, []);

  useEffect(() => {
    if (settings?.operator) {
      setLanguage(settings.operator.language || 'en');
      setTheme(settings.operator.theme || 'dark');
      setNotifications(settings.operator.notifications ?? true);
      // Apply operator language to <html lang> and persist so subsequent loads
      // bootstrap with the right value before the JS bundle hydrates.
      const lang = (settings.operator.language || 'en').toLowerCase();
      const map: Record<string, string> = { zh: 'zh-CN', 'zh-cn': 'zh-CN', en: 'en', 'en-us': 'en' };
      const htmlLang = map[lang] || 'en';
      try { localStorage.setItem('zcode.lang', lang); } catch {}
      document.documentElement.lang = htmlLang;
      // Apply theme immediately (don't wait for Save) so the user can preview
      // before deciding to commit. Persist to localStorage for early hydration.
      const theme = (settings.operator.theme || 'dark').toLowerCase();
      const allowed = theme === 'light' ? 'light' : 'dark';
      try { localStorage.setItem('zcode.theme', allowed); } catch {}
      document.documentElement.setAttribute('data-theme', allowed);
    }
    if (settings?.operator?.defaultKb) setDefaultKb(settings.operator.defaultKb);
    if (settings?.admin) setAdminJson(JSON.stringify(settings.admin, null, 2));
  }, [settings]);
  useEffect(() => { if (tab === 'admin' && !adminLoaded) load(); }, [tab]);

  const load = async () => {
    try { setSettings(await settingsApi.getSettings()); } catch {}
    try {
      const tree = await kbApi.getTree();
      const opts: Array<{ id: string; name: string }> = [];
      const walk = (n: any, prefix: string) => {
        if (!n) return;
        const label = prefix ? prefix + ' / ' + n.name : n.name;
        if (n.type === 'kb') opts.push({ id: n.id, name: label });
        (n.children || []).forEach((c: any) => walk(c, label));
      };
      (tree?.tree || []).forEach((n: any) => walk(n, ''));
      setKbOptions(opts);
    } catch {}
    setAdminLoaded(true);
    setAdminDirty(false);
  };

  // Live theme preview: when the operator toggles the theme select, flip
  // the data-theme attribute immediately so the page repaints. Persist to
  // localStorage so subsequent page loads come up with the right colors.
  useEffect(() => {
    const t = (theme || 'dark').toLowerCase() === 'light' ? 'light' : 'dark';
    try { localStorage.setItem('zcode.theme', t); } catch {}
    document.documentElement.setAttribute('data-theme', t);
  }, [theme]);

  const handleSaveGeneral = async () => {
    setSaving(true);
    try {
      await settingsApi.updateOperator({ language, theme, notifications, default_kb: defaultKb || null, default_kb_name: null });
      try { localStorage.setItem("zcode.lang", language); } catch {}
      var map: Record<string, string> = { zh: "zh-CN", "zh-cn": "zh-CN", en: "en", "en-us": "en" };
      document.documentElement.lang = map[language?.toLowerCase()] || "en";
      toast.success('Preferences saved');
    } catch (e: any) { toast.error(e?.message || 'Save failed'); } finally { setSaving(false); }
  };

  const handleSaveAdmin = async () => {
    try {
      await settingsApi.updateAdmin(JSON.parse(adminJson));
      toast.success('Admin config saved');
      setAdminDirty(false);
    } catch (e: any) {
      toast.error(e?.message || 'Admin JSON is invalid.');
    }
  };

  const isAdmin = settings?.permissions?.canManageAdmin;

  return (
    <main className="flex h-full flex-col animate-soft-in" style={{ backgroundColor: 'var(--bg-primary)' }}>
      <header className="header-bar">
        <div className="flex items-center gap-3">
          <div
            className="rounded-xl border p-2"
            style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-tertiary)' }}
          >
            <SettingsIcon size={18} style={{ color: 'var(--text-secondary)' }} />
          </div>
          <div>
            <div className="text-base font-semibold" style={{ color: 'var(--text-primary)' }}>Settings</div>
            <div className="text-xs" style={{ color: 'var(--text-tertiary)' }}>Operator controls stay minimal. Admin controls stay powerful.</div>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <button className="btn-ghost text-xs" onClick={load} title="Reload">
            <RefreshCw size={13} /> Reload
          </button>
        </div>
      </header>

      <div className="flex-1 overflow-auto page-gutter">
        {/* Tab bar */}
        <div className="mb-5">
          <Tabs
            items={TABS.map(({ id, label }) => ({ id, label }))}
            value={tab}
            onChange={(v) => setTab(v)}
            ariaLabel="Settings sections"
          />
        </div>

        {/* General tab */}
        {tab === 'general' && (
          <section className="surface p-5 max-w-2xl animate-soft-in">
            <div className="mb-4 flex items-center gap-2 text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
              <User size={16} /> Operator preferences
            </div>
            <div className="space-y-4">
              <Field label="Language" hint="Operator UI language.">
                <select className="input-field" value={language} onChange={(e) => setLanguage(e.target.value)}>
                  <option value="en">English</option>
                  <option value="zh">Chinese</option>
                </select>
              </Field>
              <Field label="Theme" hint="Switch between dark and light. Preview applies immediately; Save persists.">
                <select className="input-field" value={theme} onChange={(e) => setTheme(e.target.value)}>
                  <option value="dark">Dark</option>
                  <option value="light">Light</option>
                </select>
              </Field>
              <Field label="Notifications" hint="Receive workspace updates and Computer Use transitions.">
                <label className="flex items-center gap-2 text-sm" style={{ color: 'var(--text-primary)' }}>
                  <input
                    type="checkbox"
                    checked={notifications}
                    onChange={(e) => setNotifications(e.target.checked)}
                    className="rounded"
                  />
                  Enabled
                </label>
              </Field>
              <button className="btn-primary" onClick={handleSaveGeneral} disabled={saving}>
                <Save size={15} /> Save preferences
              </button>
            </div>
          </section>
        )}

        {/* Models & Skills tab (v7-config-6: real row editor, no longer a placeholder) */}
        {tab === 'models' && (
          <ModelsSkillsEditor
            admin={settings?.admin || {}}
            isAdmin={isAdmin}
            onSaved={(next) => setSettings((s: any) => ({ ...(s || {}), admin: next }))}
            onJumpToRaw={() => setTab('admin')}
          />
        )}

        {/* Workspace tab */}
        {tab === 'workspace' && (
          <section className="surface p-5 max-w-2xl animate-soft-in">
            <div className="mb-4 flex items-center gap-2 text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
              <Database size={16} /> Workspace defaults
            </div>
            <div className="space-y-4">
              <Field label="Default knowledge base" hint="The KB that opens by default in the QA page.">
                <select
                  className="input-field"
                  value={defaultKb}
                  onChange={(e) => setDefaultKb(e.target.value)}
                  style={{ cursor: 'pointer' }}
                >
                  <option value="">All knowledge bases</option>
                  {kbOptions.map((k) => (
                    <option key={k.id} value={k.id}>{k.name}</option>
                  ))}
                </select>
              </Field>
              <div className="rounded-xl border p-3" style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-tertiary)' }}>
                <div className="text-[11px] font-semibold uppercase tracking-wider" style={{ color: 'var(--text-tertiary)' }}>Tip</div>
                <div className="mt-1 text-xs leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
                  For goal, plan, and computer-use controls, open the Workspace page. The Computer Use edge indicator is always visible when active, regardless of where you are.
                </div>
              </div>
            </div>
          </section>
        )}

        {/* v8-Gateway tab */}
        {tab === 'gateway' && (
          <GatewayEditor isAdmin={isAdmin} />
        )}

        {/* Admin tab */}
        {tab === 'admin' && (
          isAdmin ? (
            <section className="surface p-5 max-w-4xl animate-soft-in">
              {!adminLoaded && (
                <div className="mb-4 flex items-center gap-2 text-xs" style={{ color: 'var(--text-tertiary)' }}>
                  <span className="inline-block h-3 w-3 animate-pulse rounded-full" style={{ backgroundColor: 'var(--accent)' }} />
                  Loading remote config��
                </div>
              )}
              <div className="mb-3 flex items-center gap-2 text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
                <ShieldCheck size={16} /> Admin configuration
              </div>
              <p className="mb-3 text-xs" style={{ color: 'var(--text-tertiary)' }}>
                Advanced JSON configuration for models, skills, MCP, plugins, security policies, and KB settings.
              </p>
              <textarea
                aria-label="Admin JSON configuration"
                className="input-field min-h-[360px] font-mono text-xs resize-y"
                value={adminJson}
                onChange={(e) => { setAdminJson(e.target.value); setAdminDirty(true); }}
                spellCheck={false}
              />
              <div className="mt-3 flex items-center gap-3">
                <button
                  className="btn-primary"
                  onClick={handleSaveAdmin}
                  disabled={!adminDirty}
                >
                  <Save size={15} /> Save admin config
                </button>
                <button className="btn-secondary" onClick={load} title="Discard local edits and reload from server">
                  <RefreshCw size={13} /> Reload
                </button>
                {adminDirty && (
                  <span
                    className="inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wider"
                    style={{
                      borderColor: 'rgba(245, 158, 11, 0.35)',
                      backgroundColor: 'rgba(245, 158, 11, 0.08)',
                      color: '#f59e0b',
                    }}
                    role="status"
                    aria-live="polite"
                  >
                    unsaved
                  </span>
                )}
              </div>
            </section>
          ) : (
            <section className="surface p-5 max-w-2xl animate-soft-in">
              <div className="flex flex-col items-center justify-center py-10 text-center">
                <div
                  className="mb-4 rounded-2xl border p-4"
                  style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-tertiary)' }}
                >
                  <ShieldCheck size={28} style={{ color: 'var(--text-tertiary)' }} />
                </div>
                <div className="text-sm" style={{ color: 'var(--text-tertiary)' }}>
                  Admin configuration requires manage permission. Ask an administrator to grant access.
                </div>
              </div>
            </section>
          )
        )}
      </div>
    </main>
  );
};


/* v7-config-6: real row editor for Models / Skills / MCP / Plugins.

The editor renders one row per entry in the corresponding admin array. Adding
a new row inserts a typed empty object; removing a row deletes it. Save sends
the typed Pydantic payload via settingsApi.updateAdmin so unknown fields are
rejected (422) by the backend before they ever land on disk.

We deliberately keep the structure close to the backend Pydantic models so
that the wire format never drifts:
  ModelItem   { id, label, hint?, name?, description? }
  SkillItem   { id?, name?, label?, suggestion?, summary?, description?, needs? }
  McpItem     { id, label, command?, url? }
  PluginItem  { id, label, enabled? }
*/
type AdminObj = {
  models?: Array<{ id: string; label: string; hint?: string; name?: string; description?: string }>;
  skills?: Array<{ id?: string; name?: string; label?: string; suggestion?: string; summary?: string; description?: string; needs?: string[] }>;
  mcp?: Array<{ id: string; label: string; command?: string; url?: string }>;
  plugins?: Array<{ id: string; label: string; enabled?: boolean }>;
};

const ModelsSkillsEditor: React.FC<{
  admin: AdminObj;
  isAdmin: boolean;
  onSaved: (next: AdminObj) => void;
  onJumpToRaw: () => void;
}> = ({ admin, isAdmin, onSaved, onJumpToRaw }) => {
  const toast = useToast();
  const [models, setModels] = useState<any[]>(admin.models || []);
  const [skills, setSkills] = useState<any[]>(admin.skills || []);
  const [mcp, setMcp] = useState<any[]>(admin.mcp || []);
  const [plugins, setPlugins] = useState<any[]>(admin.plugins || []);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    setModels(admin.models || []);
    setSkills(admin.skills || []);
    setMcp(admin.mcp || []);
    setPlugins(admin.plugins || []);
  }, [admin]);

  const save = async () => {
    setSaving(true);
    try {
      const payload: AdminObj = { models, skills, mcp, plugins };
      // Drop empty arrays so backend's "at least one field" rule still
      // accepts our payload even if the operator cleared every list.
      Object.keys(payload).forEach((k) => {
        const v = (payload as any)[k];
        if (Array.isArray(v) && v.length === 0) delete (payload as any)[k];
      });
      await settingsApi.updateAdmin(payload);
      toast.success('Models & Skills saved');
      onSaved(payload);
    } catch (e: any) {
      toast.error(e?.message || 'Save failed');
    } finally { setSaving(false); }
  };

  if (!isAdmin) {
    return (
      <section className="surface p-5 max-w-2xl animate-soft-in">
        <div className="flex flex-col items-center justify-center py-10 text-center">
          <div className="mb-4 rounded-2xl border p-4" style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-tertiary)' }}>
            <ServerCog size={28} style={{ color: 'var(--text-tertiary)' }} />
          </div>
          <div className="text-sm" style={{ color: 'var(--text-tertiary)' }}>
            Models & Skills configuration requires manage permission. Ask an administrator to grant access.
          </div>
        </div>
      </section>
    );
  }

  return (
    <div className="space-y-4 max-w-4xl animate-soft-in">
      {/* Models */}
      <section className="surface p-5">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2 text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
            <Cpu size={16} /> Models
          </div>
          <button className="btn-secondary text-xs" onClick={() => setModels((m) => [...m, { id: '', label: '' }])}>
            <Plus size={13} /> Add model
          </button>
        </div>
        <p className="mb-3 text-xs" style={{ color: 'var(--text-tertiary)' }}>
          Each model has an id (used by code), a label (shown in the UI), and an optional hint / description.
        </p>
        <div className="space-y-3">
          {models.length === 0 && (
            <div className="rounded-xl border p-3 text-xs text-center" style={{ borderColor: 'var(--border-subtle)', color: 'var(--text-tertiary)' }}>
              No models yet. Click "Add model" to register one.
            </div>
          )}
          {models.map((row, i) => (
            <div key={i} className="rounded-xl border p-3" style={{ borderColor: 'var(--border-subtle)' }}>
              <div className="mb-2 flex items-center justify-between">
                <div className="text-xs font-semibold" style={{ color: 'var(--text-tertiary)' }}>#{i + 1}</div>
                <button className="btn-ghost p-1" onClick={() => setModels((m) => m.filter((_, j) => j !== i))} aria-label="Remove model" style={{ color: '#f87171' }}>
                  <Trash2 size={13} />
                </button>
              </div>
              <div className="grid gap-2 md:grid-cols-2">
                <input className="input-field text-sm" placeholder="id (e.g. gpt-5.4)" value={row.id || ''} onChange={(e) => setModels((m) => m.map((r, j) => j === i ? { ...r, id: e.target.value } : r))} aria-label="Model id" />
                <input className="input-field text-sm" placeholder="Label (e.g. GPT-5.4)" value={row.label || ''} onChange={(e) => setModels((m) => m.map((r, j) => j === i ? { ...r, label: e.target.value } : r))} aria-label="Model label" />
                <input className="input-field text-sm md:col-span-2" placeholder="Hint (optional, shown in the picker)" value={row.hint || ''} onChange={(e) => setModels((m) => m.map((r, j) => j === i ? { ...r, hint: e.target.value } : r))} aria-label="Model hint" />
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Skills */}
      <section className="surface p-5">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2 text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
            <Bot size={16} /> Skills
          </div>
          <button className="btn-secondary text-xs" onClick={() => setSkills((s) => [...s, { id: '', label: '' }])}>
            <Plus size={13} /> Add skill
          </button>
        </div>
        <p className="mb-3 text-xs" style={{ color: 'var(--text-tertiary)' }}>
          Skills are reusable prompts an operator can launch from the composer. id is a slug, label is the human-readable name.
        </p>
        <div className="space-y-3">
          {skills.length === 0 && (
            <div className="rounded-xl border p-3 text-xs text-center" style={{ borderColor: 'var(--border-subtle)', color: 'var(--text-tertiary)' }}>
              No skills yet. Click "Add skill" to register one.
            </div>
          )}
          {skills.map((row, i) => (
            <div key={i} className="rounded-xl border p-3" style={{ borderColor: 'var(--border-subtle)' }}>
              <div className="mb-2 flex items-center justify-between">
                <div className="text-xs font-semibold" style={{ color: 'var(--text-tertiary)' }}>#{i + 1}</div>
                <button className="btn-ghost p-1" onClick={() => setSkills((s) => s.filter((_, j) => j !== i))} aria-label="Remove skill" style={{ color: '#f87171' }}>
                  <Trash2 size={13} />
                </button>
              </div>
              <div className="grid gap-2 md:grid-cols-2">
                <input className="input-field text-sm" placeholder="id (slug)" value={row.id || ''} onChange={(e) => setSkills((s) => s.map((r, j) => j === i ? { ...r, id: e.target.value } : r))} aria-label="Skill id" />
                <input className="input-field text-sm" placeholder="Label" value={row.label || ''} onChange={(e) => setSkills((s) => s.map((r, j) => j === i ? { ...r, label: e.target.value } : r))} aria-label="Skill label" />
                <input className="input-field text-sm md:col-span-2" placeholder="Suggestion (shown in the suggestion bar)" value={row.suggestion || ''} onChange={(e) => setSkills((s) => s.map((r, j) => j === i ? { ...r, suggestion: e.target.value } : r))} aria-label="Skill suggestion" />
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* MCP servers */}
      <section className="surface p-5">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2 text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
            <TerminalSquare size={16} /> MCP servers
          </div>
          <button className="btn-secondary text-xs" onClick={() => setMcp((arr) => [...arr, { id: '', label: '' }])}>
            <Plus size={13} /> Add MCP
          </button>
        </div>
        <p className="mb-3 text-xs" style={{ color: 'var(--text-tertiary)' }}>
          Model Context Protocol endpoints the agent can reach. command is a stdio command; url is for HTTP transports.
        </p>
        <div className="space-y-3">
          {mcp.length === 0 && (
            <div className="rounded-xl border p-3 text-xs text-center" style={{ borderColor: 'var(--border-subtle)', color: 'var(--text-tertiary)' }}>
              No MCP servers yet.
            </div>
          )}
          {mcp.map((row, i) => (
            <div key={i} className="rounded-xl border p-3" style={{ borderColor: 'var(--border-subtle)' }}>
              <div className="mb-2 flex items-center justify-between">
                <div className="text-xs font-semibold" style={{ color: 'var(--text-tertiary)' }}>#{i + 1}</div>
                <button className="btn-ghost p-1" onClick={() => setMcp((arr) => arr.filter((_, j) => j !== i))} aria-label="Remove MCP" style={{ color: '#f87171' }}>
                  <Trash2 size={13} />
                </button>
              </div>
              <div className="grid gap-2 md:grid-cols-2">
                <input className="input-field text-sm" placeholder="id (slug)" value={row.id || ''} onChange={(e) => setMcp((arr) => arr.map((r, j) => j === i ? { ...r, id: e.target.value } : r))} aria-label="MCP id" />
                <input className="input-field text-sm" placeholder="Label" value={row.label || ''} onChange={(e) => setMcp((arr) => arr.map((r, j) => j === i ? { ...r, label: e.target.value } : r))} aria-label="MCP label" />
                <input className="input-field text-sm" placeholder="Command (stdio)" value={row.command || ''} onChange={(e) => setMcp((arr) => arr.map((r, j) => j === i ? { ...r, command: e.target.value } : r))} aria-label="MCP command" />
                <input className="input-field text-sm" placeholder="URL (HTTP transport)" value={row.url || ''} onChange={(e) => setMcp((arr) => arr.map((r, j) => j === i ? { ...r, url: e.target.value } : r))} aria-label="MCP URL" />
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Plugins */}
      <section className="surface p-5">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2 text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
            <Puzzle size={16} /> Plugins
          </div>
          <button className="btn-secondary text-xs" onClick={() => setPlugins((p) => [...p, { id: '', label: '', enabled: true }])}>
            <Plus size={13} /> Add plugin
          </button>
        </div>
        <p className="mb-3 text-xs" style={{ color: 'var(--text-tertiary)' }}>
          UI extensions shipped as separate bundles. Toggle enabled to opt-in / opt-out without deleting.
        </p>
        <div className="space-y-3">
          {plugins.length === 0 && (
            <div className="rounded-xl border p-3 text-xs text-center" style={{ borderColor: 'var(--border-subtle)', color: 'var(--text-tertiary)' }}>
              No plugins yet.
            </div>
          )}
          {plugins.map((row, i) => (
            <div key={i} className="flex items-center gap-2 rounded-xl border p-3" style={{ borderColor: 'var(--border-subtle)' }}>
              <input className="input-field flex-1 text-sm" placeholder="id (slug)" value={row.id || ''} onChange={(e) => setPlugins((arr) => arr.map((r, j) => j === i ? { ...r, id: e.target.value } : r))} aria-label="Plugin id" />
              <input className="input-field flex-1 text-sm" placeholder="Label" value={row.label || ''} onChange={(e) => setPlugins((arr) => arr.map((r, j) => j === i ? { ...r, label: e.target.value } : r))} aria-label="Plugin label" />
              <label className="flex items-center gap-1 text-xs" style={{ color: 'var(--text-tertiary)' }}>
                <input type="checkbox" checked={row.enabled !== false} onChange={(e) => setPlugins((arr) => arr.map((r, j) => j === i ? { ...r, enabled: e.target.checked } : r))} aria-label="Plugin enabled" />
                on
              </label>
              <button className="btn-ghost p-1" onClick={() => setPlugins((arr) => arr.filter((_, j) => j !== i))} aria-label="Remove plugin" style={{ color: '#f87171' }}>
                <Trash2 size={13} />
              </button>
            </div>
          ))}
        </div>
      </section>

      {/* Save bar */}
      <div className="flex items-center gap-2 pb-6">
        <button className="btn-primary" onClick={save} disabled={saving}>
          <Save size={15} />
          {saving ? ' Saving...' : ' Save Models & Skills'}
        </button>
        <button className="btn-secondary" onClick={onJumpToRaw}>
          <ExternalLink size={13} /> Edit raw JSON
        </button>
      </div>
    </div>
  );
};




