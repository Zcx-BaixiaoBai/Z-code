import React, {  useEffect, useState, useMemo } from 'react';
import {
  Settings as SettingsIcon, ServerCog, Plug, ShieldCheck, Wrench, Save, RefreshCw, ExternalLink,
  User, Database, Sliders, Plus, Trash2, Bot, TerminalSquare, Puzzle, Cpu,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { settingsApi, kbApi } from '../services/api';

import { useToast } from '../components/Toast';
import { useI18n } from '../i18n';
import { GatewayEditor } from '../components/GatewayEditor';
import { Field } from '../components/Field';
import { Tabs } from '../components/Tabs';
import { PROVIDER_PRESET_LIST, getPreset, type ProviderId } from '../modelProviders';

type TabId = 'general' | 'models' | 'workspace' | 'admin' | 'gateway';

/* TABS moved into SettingsPage component (useMemo) */

export const SettingsPage: React.FC = () => {
  const [settings, setSettings] = useState<any>(null);
  const [tab, setTab] = useState<TabId>('general');
  // v15-fix: bootstrap form state from localStorage so opening Settings doesn't
  // reset the dropdown to en/dark when the operator's stored preference differs.
  // If localStorage has no value, fall back to 'en' / 'dark' (matches backend default).
  const [language, setLanguage] = useState<string>(() => {
    try {
      const saved = (localStorage.getItem('zcode.lang') || '').toLowerCase();
      if (saved === 'zh-cn' || saved === 'zh') return 'zh-CN';
      if (saved === 'en' || saved === 'en-us') return 'en';
      return 'en';
    } catch { return 'en'; }
  });
  const [theme, setTheme] = useState<string>(() => {
    try { return localStorage.getItem('zcode.theme') || 'dark'; } catch { return 'dark'; }
  });
  const [notifications, setNotifications] = useState(true);
  const [defaultKb, setDefaultKb] = useState('');
  const [kbOptions, setKbOptions] = useState<Array<{ id: string; name: string }>>([]);
  const [adminJson, setAdminJson] = useState('{}');
  const [adminLoaded, setAdminLoaded] = useState(false);
  const [adminDirty, setAdminDirty] = useState(false);
  const [saving, setSaving] = useState(false);
  const toast = useToast();
  const { t } = useI18n();

  const TABS: Array<{ id: TabId; label: string; icon: any }> = useMemo(() => [
  { id: 'general', label: t('settings.tab.general'), icon: Sliders },
  { id: 'models', label: t('settings.tab.models'), icon: ServerCog },
  { id: 'workspace', label: t('settings.tab.workspace'), icon: Database },
  { id: 'admin', label: t('settings.tab.admin'), icon: ShieldCheck },
], [t]);

  useEffect(() => { load(); }, []);

  useEffect(() => {
    if (settings?.operator) {
      setLanguage(settings.operator.language || 'en');
      setTheme(settings.operator.theme || 'dark');
      setNotifications(settings.operator.notifications ?? true);
      // v15-fix: do NOT touch localStorage or <html> on load. The user may have
      // a different language/theme than what the backend has stored (e.g. the
      // backend default is en/dark). We only initialize the form fields here;
      // changes propagate to localStorage + <html> when the user clicks Save.
      const lang = (settings.operator.language || 'en').toLowerCase();
      const htmlLang = lang === 'zh' || lang === 'zh-cn' ? 'zh-CN' : 'en';
      document.documentElement.lang = htmlLang;
      // Theme is left untouched on load to honor the current localStorage value.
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
  // localStorage only AFTER the user has actually changed something (not on
  // initial mount, which already loaded the right theme via <head> script).
  const themeTouched = React.useRef(false);
  useEffect(() => {
    if (!themeTouched.current) return;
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
      toast.success(t('settings.general.saved'));
    } catch (e: any) { toast.error(e?.message || t('settings.composer.failed', { msg: e?.message || '' })); } finally { setSaving(false); }
  };

  const handleSaveAdmin = async () => {
    try {
      await settingsApi.updateAdmin(JSON.parse(adminJson));
      toast.success(t('settings.admin.savedToast'));
      setAdminDirty(false);
    } catch (e: any) {
      toast.error(e?.message || t('settings.admin.invalidJson', { msg: '' }));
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
            <div className="text-base font-semibold" style={{ color: 'var(--text-primary)' }}>{t('settings.title')}</div>
            <div className="text-xs" style={{ color: 'var(--text-tertiary)' }}>{t('settings.subtitle')}</div>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <button className="btn-ghost text-xs" onClick={load} title={t('settings.general.reload')} aria-label={t('settings.general.reload')}>
            <RefreshCw size={13} /> {t('settings.general.reload')}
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
            ariaLabel={t('settings.tab.ariaLabel')}
          />
        </div>

        {/* General tab */}
        {tab === 'general' && (
          <section className="surface p-5 max-w-2xl animate-soft-in">
            <div className="mb-4 flex items-center gap-2 text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
              <User size={16} /> {t('settings.title')}
            </div>
            <div className="space-y-4">
              <Field label={t('settings.general.language')} hint={t('settings.general.languageHint')}>
                <select className="input-field" value={language} onChange={(e) => setLanguage(e.target.value)}>
                  <option value="en">{t('settings.general.langEn')}</option>
                  <option value="zh">{t('settings.kb.chinese')}</option>
                </select>
              </Field>
              <Field label={t('settings.general.theme')} hint={t('settings.general.themeHintFull')}>
                <select className="input-field" value={theme} onChange={(e) => { themeTouched.current = true; setTheme(e.target.value); }}>
                  <option value="dark">{t('settings.general.themeDark')}</option>
                  <option value="light">{t('settings.general.themeLight')}</option>
                </select>
              </Field>
              <Field label={t('settings.notifications')} hint={t('settings.notificationsHintFull')}>
                <label className="flex items-center gap-2 text-sm" style={{ color: 'var(--text-primary)' }}>
                  <input
                    type="checkbox"
                    checked={notifications}
                    onChange={(e) => setNotifications(e.target.checked)}
                    className="rounded"
                  />
                  {t('common.enabled')}
                </label>
              </Field>
              <button className="btn-primary" onClick={handleSaveGeneral} disabled={saving}>
                <Save size={15} /> {t('settings.general.save')}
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
            t={t}
          />
        )}

        {/* Workspace tab */}
        {tab === 'workspace' && (
          <section className="surface p-5 max-w-2xl animate-soft-in">
            <div className="mb-4 flex items-center gap-2 text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
              <Database size={16} /> {t('settings.workspace.title')}
            </div>
            <div className="space-y-4">
              <Field label={t('settings.workspace.defaultKb')} hint={t('settings.workspace.defaultKbHint')}>
                <select
                  className="input-field"
                  value={defaultKb}
                  onChange={(e) => setDefaultKb(e.target.value)}
                  style={{ cursor: 'pointer' }}
                >
                  <option value="">{t('settings.kb.all')}</option>
                  {kbOptions.map((k) => (
                    <option key={k.id} value={k.id}>{k.name}</option>
                  ))}
                </select>
              </Field>
              <div className="rounded-xl border p-3" style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-tertiary)' }}>
                <div className="text-[11px] font-semibold uppercase tracking-wider" style={{ color: 'var(--text-tertiary)' }}>{t('settings.workspace.tipTitle')}</div>
                <div className="mt-1 text-xs leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
                  {t('settings.workspace.tipBody')}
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
                <ShieldCheck size={16} /> {t('settings.admin.titleLabel')}
              </div>
              <p className="mb-3 text-xs" style={{ color: 'var(--text-tertiary)' }}>
                {t('settings.admin.jsonHint')}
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
                  <Save size={15} /> {t('settings.admin.save')}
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
                  {t('settings.admin.noPerm')}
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
type ModelRow = {
  id: string;
  label: string;
  hint?: string;
  name?: string;
  description?: string;
  // v15-llm-config: optional LLM provider fields. The server looks up
  // os.environ[apiKeyEnv] at dispatch time, so the key value never leaves
  // the server.
  provider?: 'openai' | 'dashscope' | 'anthropic' | 'ollama' | 'custom' | '';
  baseUrl?: string;
  apiKeyEnv?: string;
  modelName?: string;
  defaultForKb?: string;
};

type AdminObj = {
  models?: ModelRow[];
  skills?: Array<{ id?: string; name?: string; label?: string; suggestion?: string; summary?: string; description?: string; needs?: string[] }>;
  mcp?: Array<{ id: string; label: string; command?: string; url?: string }>;
  plugins?: Array<{ id: string; label: string; enabled?: boolean }>;
  // v14-i18n: gateway settings (audit/block/redact keywords per resource type)
  gateway?: { keywords?: Array<{ keyword: string; action: string; resource?: string }>; detections?: any[] };
};

const ModelsSkillsEditor: React.FC<{
  admin: AdminObj;
  isAdmin: boolean;
  onSaved: (next: AdminObj) => void;
  onJumpToRaw: () => void;
  t: (k: string, v?: Record<string, string | number>) => string;
}> = ({ admin, isAdmin, onSaved, onJumpToRaw, t }) => {
  const toast = useToast();
  const [models, setModels] = useState<any[]>(admin.models || []);
  const [skills, setSkills] = useState<any[]>(admin.skills || []);
  const [mcp, setMcp] = useState<any[]>(admin.mcp || []);
  const [plugins, setPlugins] = useState<any[]>(admin.plugins || []);
  const [saving, setSaving] = useState(false);
  const [testingIdx, setTestingIdx] = useState<number | null>(null);

  useEffect(() => {
    setModels(admin.models || []);
    setSkills(admin.skills || []);
    setMcp(admin.mcp || []);
    setPlugins(admin.plugins || []);
  }, [admin]);

  const save = async () => {
    setSaving(true);
    try {
      // Normalize: server enum validation rejects '' for provider. Strip
    // empty optionals so the backend sees a clean omit.
    const cleanModels: ModelRow[] = models.map((m) => {
      const out: any = { ...m };
      if (!out.provider) delete out.provider;
      if (!out.baseUrl)  delete out.baseUrl;
      if (!out.apiKeyEnv) delete out.apiKeyEnv;
      if (!out.modelName) delete out.modelName;
      if (!out.defaultForKb) delete out.defaultForKb;
      return out;
    });
    const payload: AdminObj = { models: cleanModels, skills, mcp, plugins };
      // Drop empty arrays so backend's "at least one field" rule still
      // accepts our payload even if the operator cleared every list.
      Object.keys(payload).forEach((k) => {
        const v = (payload as any)[k];
        if (Array.isArray(v) && v.length === 0) delete (payload as any)[k];
      });
      await settingsApi.updateAdmin(payload);
      toast.success(t('settings.composer.saved'));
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
            {t('settings.admin.noPerm')}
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
            <Cpu size={16} /> {t('settings.models.title')}
          </div>
          <button className="btn-secondary text-xs" onClick={() => setModels((m) => [...m, { id: '', label: '', provider: '', baseUrl: '', apiKeyEnv: '', modelName: '' } as ModelRow])}>
            <Plus size={13} /> {t('settings.models.addBtn')}
          </button>
        </div>
        <p className="mb-3 text-xs" style={{ color: 'var(--text-tertiary)' }}>
          {t('settings.models.desc')}
        </p>
        <p className="mb-3 text-[11px]" style={{ color: 'var(--text-tertiary)' }}>
          {t('settings.models.apiKeyHint')}
        </p>
        <div className="space-y-3">
          {models.length === 0 && (
            <div className="rounded-xl border p-3 text-xs text-center" style={{ borderColor: 'var(--border-subtle)', color: 'var(--text-tertiary)' }}>
              {t('settings.models.empty')}
            </div>
          )}
          {models.map((row, i) => (
            <div key={i} className="rounded-xl border p-3" style={{ borderColor: 'var(--border-subtle)' }}>
              <div className="mb-2 flex items-center justify-between">
                <div className="text-xs font-semibold" style={{ color: 'var(--text-tertiary)' }}>#{i + 1}</div>
                <button className="btn-ghost p-1" onClick={() => setModels((m) => m.filter((_, j) => j !== i))} aria-label={t('settings.models.title') + ': ' + t('common.remove')} style={{ color: '#f87171' }}>
                  <Trash2 size={13} />
                </button>
              </div>
              <div className="grid gap-2 md:grid-cols-2">
                <input className="input-field text-sm" placeholder={t('settings.models.idHint')} value={row.id || ''} onChange={(e) => setModels((m) => m.map((r, j) => j === i ? { ...r, id: e.target.value } : r))} aria-label={t('settings.models.idHint')} />
                <input className="input-field text-sm" placeholder={t('settings.models.labelHint')} value={row.label || ''} onChange={(e) => setModels((m) => m.map((r, j) => j === i ? { ...r, label: e.target.value } : r))} aria-label={t('settings.models.labelHint')} />
                <input className="input-field text-sm" placeholder={t('settings.models.nameHint')} value={row.name || ''} onChange={(e) => setModels((m) => m.map((r, j) => j === i ? { ...r, name: e.target.value } : r))} aria-label={t('settings.models.nameHint')} />
                <input className="input-field text-sm" placeholder={t('settings.models.hintHint')} value={row.hint || ''} onChange={(e) => setModels((m) => m.map((r, j) => j === i ? { ...r, hint: e.target.value } : r))} aria-label={t('settings.models.hintHint')} />
                <textarea className="input-field text-sm md:col-span-2 min-h-[60px] resize-y" placeholder={t('settings.models.descHint')} value={row.description || ''} onChange={(e) => setModels((m) => m.map((r, j) => j === i ? { ...r, description: e.target.value } : r))} aria-label={t('settings.models.descHint')} />
              </div>
              {/* v15-llm-config: provider fields. Each is optional; unset
                  ones fall back to env vars. */}
              <div className="mt-2 grid gap-2 md:grid-cols-2 border-t pt-2" style={{ borderColor: 'var(--border-subtle)' }}>
                <div className="flex items-center justify-between">
                  <span className="font-medium" style={{ color: 'var(--text-secondary)' }}>{t('settings.models.preset')}</span>
                  {/* L2: when the preset has suggested model names, the
                     operator can click "Add all" to add a row for each.
                     This is a one-shot convenience -- edits stay local
                     until the operator clicks Save at the bottom. */}
                  {(() => {
                    const p = row.provider ? getPreset(row.provider) : null;
                    if (!p || p.defaultModels.length === 0) return null;
                    return (
                      <button
                        type="button"
                        className="btn-ghost text-[10px] py-0.5"
                        onClick={() => {
                          setModels((m) => {
                            const next = [...m];
                            for (const d of p.defaultModels) {
                              next.push({
                                id: d.id, label: d.label, hint: d.hint || '',
                                provider: row.provider, baseUrl: row.baseUrl,
                                apiKeyEnv: row.apiKeyEnv, modelName: d.id,
                                __presetBaseUrl: row.__presetBaseUrl,
                                __presetApiKeyEnv: row.__presetApiKeyEnv,
                              } as any);
                            }
                            return next;
                          });
                        }}
                        title={t('settings.models.appliedPreset', { preset: p.label })}
                      >+ {p.defaultModels.length} {t('settings.models.addAll')}</button>
                    );
                  })()}
                </div>
                <label className="text-xs flex flex-col gap-1">
                  <span className="font-medium" style={{ color: 'var(--text-secondary)' }}>&nbsp;</span>
                  <select
                    className="input-field text-sm"
                    value={row.provider || ''}
                    onChange={(e) => {
                      const v = e.target.value as ProviderId | '';
                      const preset = v ? getPreset(v) : null;
                      setModels((m) => m.map((r, j) => {
                        if (j !== i) return r;
                        const next: any = { ...r, provider: v as any };
                        // Auto-fill baseUrl / apiKeyEnv from the preset
                        // defaults if the operator has not overridden
                        // them by hand. Track this with a tiny flag on
                        // the row so we do not clobber custom URLs.
                        if (preset) {
                          if (!r.baseUrl || r.__presetBaseUrl === r.baseUrl) next.baseUrl = preset.defaultBaseUrl;
                          if (!r.apiKeyEnv || r.__presetApiKeyEnv === r.apiKeyEnv) next.apiKeyEnv = preset.defaultApiKeyEnv;
                          next.__presetBaseUrl = preset.defaultBaseUrl;
                          next.__presetApiKeyEnv = preset.defaultApiKeyEnv;
                        } else {
                          delete next.__presetBaseUrl;
                          delete next.__presetApiKeyEnv;
                        }
                        return next;
                      }));
                    }}
                    aria-label={t('settings.models.preset')}
                  >
                    <option value="">{t('settings.models.presetNone')}</option>
                    {PROVIDER_PRESET_LIST.map((p) => (
                      <option key={p.id} value={p.id}>{p.label}</option>
                    ))}
                  </select>
                  {row.provider ? (
                    <span className="text-[10px]" style={{ color: 'var(--text-tertiary)' }}>
                      {getPreset(row.provider)?.hint}
                    </span>
                  ) : null}
                </label>
                <div className="text-xs flex flex-col gap-1 md:items-end">
                  <span className="font-medium" style={{ color: 'var(--text-secondary)' }}>&nbsp;</span>
                  <button
                    type="button"
                    className="btn-secondary text-xs"
                    disabled={testingIdx === i || !row.baseUrl}
                    onClick={async () => {
                      setTestingIdx(i);
                      try {
                        const r = await settingsApi.testModel({
                          provider: row.provider,
                          baseUrl: row.baseUrl,
                          apiKeyEnv: row.apiKeyEnv,
                          modelName: row.modelName || row.id,
                          modelId: row.id,
                        });
                        if (r.ok) {
                          toast.success(t('settings.models.testOk', { model: row.label || row.id }));
                        } else {
                          toast.error(t('settings.models.testFail', { msg: r.error || 'unknown' }));
                        }
                      } catch (e: any) {
                        toast.error(t('settings.models.testFail', { msg: e?.message || 'network' }));
                      } finally {
                        setTestingIdx(null);
                      }
                    }}
                    aria-label={t('settings.models.testConnection')}
                  >
                    <Wrench size={12} /> {testingIdx === i ? t('settings.models.testing') : t('settings.models.testConnection')}
                  </button>
                </div>
                <label className="text-xs flex flex-col gap-1">
                  <span className="font-medium" style={{ color: 'var(--text-secondary)' }}>{t('settings.models.baseUrl')}</span>
                  <input
                    className="input-field text-sm"
                    placeholder="https://api.example.com/v1/chat/completions"
                    value={row.baseUrl || ''}
                    onChange={(e) => setModels((m) => m.map((r, j) => j === i ? { ...r, baseUrl: e.target.value } : r))}
                    aria-label={t('settings.models.baseUrl')}
                  />
                </label>
                <label className="text-xs flex flex-col gap-1">
                  <span className="font-medium" style={{ color: 'var(--text-secondary)' }}>{t('settings.models.apiKeyEnv')}</span>
                  <input
                    className="input-field text-sm font-mono"
                    placeholder={t('settings.models.apiKeyPh')}
                    value={row.apiKeyEnv || ''}
                    onChange={(e) => setModels((m) => m.map((r, j) => j === i ? { ...r, apiKeyEnv: e.target.value } : r))}
                    aria-label={t('settings.models.apiKeyEnv')}
                    autoComplete="off"
                    spellCheck={false}
                  />
                  <span className="text-[10px]" style={{ color: 'var(--text-tertiary)' }}>{t('settings.models.apiKeyHint')}</span>
                </label>
                <label className="text-xs flex flex-col gap-1">
                  <span className="font-medium" style={{ color: 'var(--text-secondary)' }}>{t('settings.models.modelName')}</span>
                  <input
                    className="input-field text-sm"
                    placeholder={t('settings.models.modelNameHint')}
                    value={row.modelName || ''}
                    onChange={(e) => setModels((m) => m.map((r, j) => j === i ? { ...r, modelName: e.target.value } : r))}
                    aria-label={t('settings.models.modelName')}
                  />
                </label>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Skills */}
      <section className="surface p-5">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2 text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
            <Bot size={16} /> {t('settings.skills.title')}
          </div>
          <button className="btn-secondary text-xs" onClick={() => setSkills((s) => [...s, { id: '', label: '' }])}>
            <Plus size={13} /> {t('settings.skills.addBtn')}
          </button>
        </div>
        <p className="mb-3 text-xs" style={{ color: 'var(--text-tertiary)' }}>
          {t('settings.skills.desc')}
        </p>
        <div className="space-y-3">
          {skills.length === 0 && (
            <div className="rounded-xl border p-3 text-xs text-center" style={{ borderColor: 'var(--border-subtle)', color: 'var(--text-tertiary)' }}>
              {t('settings.skills.empty')}
            </div>
          )}
          {skills.map((row, i) => (
            <div key={i} className="rounded-xl border p-3" style={{ borderColor: 'var(--border-subtle)' }}>
              <div className="mb-2 flex items-center justify-between">
                <div className="text-xs font-semibold" style={{ color: 'var(--text-tertiary)' }}>#{i + 1}</div>
                <button className="btn-ghost p-1" onClick={() => setSkills((s) => s.filter((_, j) => j !== i))} aria-label={t('settings.skills.title') + ': ' + t('common.remove')} style={{ color: '#f87171' }}>
                  <Trash2 size={13} />
                </button>
              </div>
              <div className="grid gap-2 md:grid-cols-2">
                <input className="input-field text-sm" placeholder={t('settings.skills.idHint')} value={row.id || ''} onChange={(e) => setSkills((s) => s.map((r, j) => j === i ? { ...r, id: e.target.value } : r))} aria-label={t('settings.skills.idHint')} />
                <input className="input-field text-sm" placeholder={t('settings.skills.labelHint')} value={row.label || ''} onChange={(e) => setSkills((s) => s.map((r, j) => j === i ? { ...r, label: e.target.value } : r))} aria-label={t('settings.skills.labelHint')} />
                <input className="input-field text-sm" placeholder={t('settings.skills.nameHint')} value={row.name || ''} onChange={(e) => setSkills((s) => s.map((r, j) => j === i ? { ...r, name: e.target.value } : r))} aria-label={t('settings.skills.nameHint')} />
                <input className="input-field text-sm md:col-span-2" placeholder={t('settings.skills.suggestionHint')} value={row.suggestion || ''} onChange={(e) => setSkills((s) => s.map((r, j) => j === i ? { ...r, suggestion: e.target.value } : r))} aria-label={t('settings.skills.suggestionHint')} />
                <input className="input-field text-sm md:col-span-2" placeholder={t('settings.skills.summaryHint')} value={row.summary || ''} onChange={(e) => setSkills((s) => s.map((r, j) => j === i ? { ...r, summary: e.target.value } : r))} aria-label={t('settings.skills.summaryHint')} />
                <textarea className="input-field text-sm md:col-span-2 min-h-[60px] resize-y" placeholder={t('settings.skills.descHint')} value={row.description || ''} onChange={(e) => setSkills((s) => s.map((r, j) => j === i ? { ...r, description: e.target.value } : r))} aria-label={t('settings.skills.descHint')} />
                <input className="input-field text-sm md:col-span-2" placeholder={t('settings.skills.needsHint')} value={Array.isArray(row.needs) ? row.needs.join(', ') : ''} onChange={(e) => setSkills((s) => s.map((r, j) => j === i ? { ...r, needs: e.target.value.split(',').map((x) => x.trim()).filter(Boolean) } : r))} aria-label={t('settings.skills.needsHint')} />
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* MCP servers */}
      <section className="surface p-5">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2 text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
            <TerminalSquare size={16} /> {t('settings.mcp.title')}
          </div>
          <button className="btn-secondary text-xs" onClick={() => setMcp((arr) => [...arr, { id: '', label: '' }])}>
            <Plus size={13} /> {t('settings.mcp.addBtn')}
          </button>
        </div>
        <p className="mb-3 text-xs" style={{ color: 'var(--text-tertiary)' }}>
          {t('settings.mcp.desc')}
        </p>
        <div className="space-y-3">
          {mcp.length === 0 && (
            <div className="rounded-xl border p-3 text-xs text-center" style={{ borderColor: 'var(--border-subtle)', color: 'var(--text-tertiary)' }}>
              {t('settings.mcp.empty')}
            </div>
          )}
          {mcp.map((row, i) => (
            <div key={i} className="rounded-xl border p-3" style={{ borderColor: 'var(--border-subtle)' }}>
              <div className="mb-2 flex items-center justify-between">
                <div className="text-xs font-semibold" style={{ color: 'var(--text-tertiary)' }}>#{i + 1}</div>
                <button className="btn-ghost p-1" onClick={() => setMcp((arr) => arr.filter((_, j) => j !== i))} aria-label={t('settings.mcp.title') + ': ' + t('common.remove')} style={{ color: '#f87171' }}>
                  <Trash2 size={13} />
                </button>
              </div>
              <div className="grid gap-2 md:grid-cols-2">
                <input className="input-field text-sm" placeholder={t('settings.mcp.idHint')} value={row.id || ''} onChange={(e) => setMcp((arr) => arr.map((r, j) => j === i ? { ...r, id: e.target.value } : r))} aria-label={t('settings.mcp.idHint')} />
                <input className="input-field text-sm" placeholder={t('settings.mcp.labelHint')} value={row.label || ''} onChange={(e) => setMcp((arr) => arr.map((r, j) => j === i ? { ...r, label: e.target.value } : r))} aria-label={t('settings.mcp.labelHint')} />
                <input className="input-field text-sm" placeholder={t('settings.mcp.commandHint')} value={row.command || ''} onChange={(e) => setMcp((arr) => arr.map((r, j) => j === i ? { ...r, command: e.target.value } : r))} aria-label={t('settings.mcp.commandHint')} />
                <input className="input-field text-sm" placeholder={t('settings.mcp.urlHint')} value={row.url || ''} onChange={(e) => setMcp((arr) => arr.map((r, j) => j === i ? { ...r, url: e.target.value } : r))} aria-label={t('settings.mcp.urlHint')} />
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Plugins */}
      <section className="surface p-5">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2 text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
            <Puzzle size={16} /> {t('settings.plugins.title')}
          </div>
          <button className="btn-secondary text-xs" onClick={() => setPlugins((p) => [...p, { id: '', label: '', enabled: true }])}>
            <Plus size={13} /> {t('settings.plugins.addBtn')}
          </button>
        </div>
        <p className="mb-3 text-xs" style={{ color: 'var(--text-tertiary)' }}>
          {t('settings.plugins.desc')}
        </p>
        <div className="space-y-3">
          {plugins.length === 0 && (
            <div className="rounded-xl border p-3 text-xs text-center" style={{ borderColor: 'var(--border-subtle)', color: 'var(--text-tertiary)' }}>
              {t('settings.plugins.empty')}
            </div>
          )}
          {plugins.map((row, i) => (
            <div key={i} className="flex items-center gap-2 rounded-xl border p-3" style={{ borderColor: 'var(--border-subtle)' }}>
              <input className="input-field flex-1 text-sm" placeholder={t('settings.mcp.idHint')} value={row.id || ''} onChange={(e) => setPlugins((arr) => arr.map((r, j) => j === i ? { ...r, id: e.target.value } : r))} aria-label={t('settings.plugins.idHint')} />
              <input className="input-field flex-1 text-sm" placeholder={t('settings.mcp.labelHint')} value={row.label || ''} onChange={(e) => setPlugins((arr) => arr.map((r, j) => j === i ? { ...r, label: e.target.value } : r))} aria-label={t('settings.plugins.labelHint')} />
              <label className="flex items-center gap-1 text-xs" style={{ color: 'var(--text-tertiary)' }}>
                <input type="checkbox" checked={row.enabled !== false} onChange={(e) => setPlugins((arr) => arr.map((r, j) => j === i ? { ...r, enabled: e.target.checked } : r))} aria-label={t('settings.plugins.enabledOn')} />
                on
              </label>
              <button className="btn-ghost p-1" onClick={() => setPlugins((arr) => arr.filter((_, j) => j !== i))} aria-label={t('settings.plugins.title') + ': ' + t('common.remove')} style={{ color: '#f87171' }}>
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
          {saving ? t('settings.composer.saving') : t('settings.composer.save')}
        </button>
        <button className="btn-secondary" onClick={onJumpToRaw}>
          <ExternalLink size={13} /> {t('settings.composer.jumpToRaw')}
        </button>
      </div>
    </div>
  );
};




