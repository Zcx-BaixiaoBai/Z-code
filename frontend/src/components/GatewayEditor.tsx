import React, { useEffect, useState } from 'react';
import { Plus, Trash2, Save, RefreshCw } from 'lucide-react';
import { gatewayApi, type GatewayKeywordStats, type GatewayDetection } from '../services/api';
import { useToast } from './Toast';
import { Field } from './Field';

interface Props { isAdmin: boolean }

/**
 * v8-Gateway: admin UI for the model gateway.
 * - Lists keyword rules with per-keyword metrics
 * - Allows CRUD on keywords (admin only)
 * - Shows recent detection log
 * - Provides a "dry-run check" that runs the gateway without recording
 */
export const GatewayEditor: React.FC<Props> = ({ isAdmin }) => {
  const [keywords, setKeywords] = useState<GatewayKeywordStats[]>([]);
  const [detections, setDetections] = useState<GatewayDetection[]>([]);
  const [summary, setSummary] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);
  const [dryText, setDryText] = useState('');
  const [dryResult, setDryResult] = useState<any>(null);
  const [draft, setDraft] = useState({
    name: '',
    description: '',
    patterns: '',
    intercept: true,
    semantic: false,
    context_window: 24,
    action: 'block',
  });
  const toast = useToast();

  const load = async () => {
    setLoading(true);
    try {
      const s = await gatewayApi.getStats();
      setKeywords(s.keywords || []);
      setSummary(s.summary || null);
      const d = await gatewayApi.getDetections(50);
      setDetections(d || []);
    } catch (e: any) {
      toast.error('Failed to load gateway data: ' + (e.message || 'unknown'));
    } finally { setLoading(false); }
  };
  useEffect(() => { load(); }, []);

  const submitCreate = async () => {
    const patterns = draft.patterns.split(/\r?\n/).map((s) => s.trim()).filter(Boolean);
    if (!draft.name.trim() || patterns.length === 0) {
      toast.error('name and at least one pattern are required');
      return;
    }
    try {
      await gatewayApi.createKeyword({
        name: draft.name.trim(),
        description: draft.description,
        patterns,
        intercept: draft.intercept,
        semantic: draft.semantic,
        context_window: draft.context_window,
        action: draft.action as any,
      });
      toast.success('Keyword created');
      setShowCreate(false);
      setDraft({ name: '', description: '', patterns: '', intercept: true, semantic: false, context_window: 24, action: 'block' });
      load();
    } catch (e: any) {
      toast.error('Create failed: ' + (e.message || 'unknown'));
    }
  };

  const onToggle = async (id: string) => { try { await gatewayApi.toggleKeyword(id); load(); } catch (e: any) { toast.error(e.message || 'unknown'); } };
  const onDelete = async (id: string) => {
    if (!confirm('Delete this keyword and all its detection history?')) return;
    try { await gatewayApi.deleteKeyword(id); load(); } catch (e: any) { toast.error(e.message || 'unknown'); }
  };

  const onDryRun = async () => {
    if (!dryText.trim()) return;
    try {
      const r = await gatewayApi.dryRunCheck(dryText, 'settings.test');
      setDryResult(r);
    } catch (e: any) {
      toast.error(e.message || 'unknown');
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-lg font-semibold">Model Gateway</h2>
          <p className="text-sm" style={{ color: 'var(--text-tertiary)' }}>
            All model calls (<code>/work/dispatch</code>, <code>/qa/ask</code>) are inspected against the rules below.
            Matched prompts are blocked or audited depending on each keyword's action and intercept settings.
          </p>
        </div>
        {isAdmin && (
          <button className="btn-primary" onClick={() => setShowCreate(true)} aria-label="Add keyword">
            <Plus size={16} /> Add keyword
          </button>
        )}
      </div>

      {summary && (
        <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
          <Stat label="Keywords" value={summary.keyword_count} />
          <Stat label="Total detections" value={summary.total_detections} />
          <Stat label="Semantic hits" value={summary.total_semantic} />
          <Stat label="Interceptions" value={summary.total_intercepted} />
          <Stat label="Interception rate" value={`${Math.round((summary.overall_interception_rate || 0) * 100)}%`} />
        </div>
      )}

      <section className="surface p-5 max-w-6xl">
        <h3 className="font-semibold mb-2">Configured keywords</h3>
        {loading ? <p>Loading…</p> : keywords.length === 0 ? (
          <p className="text-sm" style={{ color: 'var(--text-tertiary)' }}>
            No keywords yet. {isAdmin && 'Add one to start intercepting model calls.'}
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left" style={{ color: 'var(--text-tertiary)' }}>
                  <th className="py-1">Name</th>
                  <th>Patterns</th>
                  <th>Action</th>
                  <th>Detections</th>
                  <th>Semantic</th>
                  <th>Interceptions</th>
                  <th>Rate</th>
                  {isAdmin && <th></th>}
                </tr>
              </thead>
              <tbody>
                {keywords.map((k) => (
                  <tr key={k.id} className="border-t" style={{ borderColor: 'var(--border-subtle)' }}>
                    <td className="py-1 font-medium">{k.name}</td>
                    <td className="max-w-[200px] truncate" title={k.patterns.join(', ')}>{k.patterns.join(', ')}</td>
                    <td>{k.action}{k.intercept ? '' : ' (audit-only)'}{!k.enabled ? ' · disabled' : ''}</td>
                    <td>{k.detection_count}</td>
                    <td>{k.semantic_count}</td>
                    <td>{k.interception_count}</td>
                    <td>{Math.round(k.interception_rate * 100)}%</td>
                    {isAdmin && (
                      <td className="space-x-1">
                        <button className="btn-secondary btn-sm" onClick={() => onToggle(k.id)} aria-label={`Toggle ${k.name}`}>
                          {k.enabled ? 'Disable' : 'Enable'}
                        </button>
                        <button className="btn-secondary btn-sm" onClick={() => onDelete(k.id)} aria-label={`Delete ${k.name}`}>
                          <Trash2 size={14} />
                        </button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {isAdmin && (
        <section className="surface p-5 max-w-4xl">
          <h3 className="font-semibold mb-2">Dry-run check</h3>
          <p className="text-xs mb-2" style={{ color: 'var(--text-tertiary)' }}>
            Test a prompt against current rules. The check does NOT record a detection.
          </p>
          <textarea
            value={dryText}
            onChange={(e) => setDryText(e.target.value)}
            placeholder="Paste a prompt here to see which keywords would match…"
            aria-label="Dry-run text"
            className="input-field w-full h-24 font-mono text-xs"
          />
          <div className="flex gap-2 mt-2 items-center">
            <button className="btn-primary btn-sm" onClick={onDryRun} aria-label="Run dry check">Run dry check</button>
            <button className="btn-secondary btn-sm" onClick={() => { setDryText(''); setDryResult(null); }} aria-label="Clear dry-run">
              <RefreshCw size={13} /> Clear
            </button>
            {dryResult && (
              <span className="text-sm" style={{ color: dryResult.blocked ? 'var(--danger, #ef4444)' : 'var(--success, #10b981)' }}>
                {dryResult.blocked
                  ? `BLOCKED (${dryResult.block_reasons.length} reason${dryResult.block_reasons.length === 1 ? '' : 's'})`
                  : 'Allowed'}
              </span>
            )}
          </div>
          {dryResult && (
            <pre className="mt-2 text-xs p-2 rounded overflow-auto" aria-label="Dry-run result" style={{ backgroundColor: 'var(--bg-tertiary)' }}>
{JSON.stringify(dryResult, null, 2)}
            </pre>
          )}
        </section>
      )}

      <section className="surface p-5 max-w-6xl">
        <h3 className="font-semibold mb-2">Recent detections</h3>
        {detections.length === 0 ? (
          <p className="text-sm" style={{ color: 'var(--text-tertiary)' }}>No detections yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left" style={{ color: 'var(--text-tertiary)' }}>
                  <th className="py-1">When</th>
                  <th>Keyword</th>
                  <th>Type</th>
                  <th>Source</th>
                  <th>Matched</th>
                  <th>Intercepted</th>
                </tr>
              </thead>
              <tbody>
                {detections.map((d) => (
                  <tr key={d.id} className="border-t" style={{ borderColor: 'var(--border-subtle)' }}>
                    <td className="py-1">{d.created_at ? new Date(d.created_at).toLocaleString() : ''}</td>
                    <td>{d.keyword_name}</td>
                    <td>{d.detection_type}</td>
                    <td>{d.source}</td>
                    <td className="max-w-[200px] truncate" title={d.matched_text}>{d.matched_text}</td>
                    <td>{d.intercepted ? 'yes' : 'no'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {showCreate && (
        <div className="modal-backdrop" onClick={() => setShowCreate(false)}>
          <div className="modal-content surface p-5 max-w-xl" onClick={(e) => e.stopPropagation()}>
            <h3 className="font-semibold mb-2">New keyword</h3>
            <Field label="Name">
              <input className="input-field" value={draft.name} onChange={(e) => setDraft({ ...draft, name: e.target.value })} aria-label="Keyword name" />
            </Field>
            <Field label="Description">
              <input className="input-field" value={draft.description} onChange={(e) => setDraft({ ...draft, description: e.target.value })} aria-label="Keyword description" />
            </Field>
            <Field label="Patterns (one per line; prefix with re: for regex)">
              <textarea className="input-field h-24 font-mono text-xs" value={draft.patterns} onChange={(e) => setDraft({ ...draft, patterns: e.target.value })} aria-label="Keyword patterns" />
            </Field>
            <div className="grid grid-cols-2 gap-2">
              <Field label="Action">
                <select className="input-field" value={draft.action} onChange={(e) => setDraft({ ...draft, action: e.target.value })} aria-label="Keyword action">
                  <option value="block">block</option>
                  <option value="warn">warn</option>
                  <option value="redact">redact</option>
                  <option value="audit">audit</option>
                </select>
              </Field>
              <Field label="Context window (tokens)">
                <input type="number" min={0} max={512} className="input-field" value={draft.context_window} onChange={(e) => setDraft({ ...draft, context_window: Number(e.target.value) || 0 })} aria-label="Context window" />
              </Field>
            </div>
            <div className="flex items-center gap-3 mt-2">
              <label className="flex items-center gap-1 text-sm">
                <input type="checkbox" checked={draft.intercept} onChange={(e) => setDraft({ ...draft, intercept: e.target.checked })} aria-label="Intercept" /> Intercept (block call)
              </label>
              <label className="flex items-center gap-1 text-sm">
                <input type="checkbox" checked={draft.semantic} onChange={(e) => setDraft({ ...draft, semantic: e.target.checked })} aria-label="Enable semantic" /> Enable semantic check
              </label>
            </div>
            <div className="flex justify-end gap-2 mt-3">
              <button className="btn-secondary" onClick={() => setShowCreate(false)} aria-label="Cancel">Cancel</button>
              <button className="btn-primary" onClick={submitCreate} aria-label="Save keyword"><Save size={14} /> Save</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

const Stat: React.FC<{ label: string; value: string | number }> = ({ label, value }) => (
  <div className="surface p-3">
    <div className="text-[11px] uppercase tracking-wider" style={{ color: 'var(--text-tertiary)' }}>{label}</div>
    <div className="text-xl font-semibold">{value}</div>
  </div>
);

