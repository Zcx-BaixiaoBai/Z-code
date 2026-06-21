/* v7-workflow-1: tiny inline markdown renderer.

Scope is intentionally narrow — we render the subset of markdown that
actually shows up in our QA answers (bold, italic, inline code, links,
paragraphs). We escape HTML up front so user-supplied content cannot inject
markup; the only hrefs we ever emit are from explicit [text](url) syntax.
*/

function escapeHtml(s: string): string {
  return s
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function renderInline(text: string): string {
  let s = escapeHtml(text);
  // inline code `...`
  s = s.replace(/`([^`]+)`/g, (_m, c) => `<code style="background:rgba(255,255,255,0.06);padding:0 4px;border-radius:4px;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:0.9em">${c}</code>`);
  // links [text](url) — only http(s)://
  s = s.replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g, (_m, label, href) =>
    `<a href="${href}" target="_blank" rel="noreferrer noopener" style="color:var(--accent);text-decoration:underline">${label}</a>`);
  // bold **...**
  s = s.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
  // italic *...* (avoid swallowing **)
  s = s.replace(/(^|[^*])\*([^*\n]+)\*/g, '$1<em>$2</em>');
  return s;
}

function renderMarkdown(input: string): string {
  const text = (input || '').replace(/\r\n/g, '\n');
  const paragraphs = text.split(/\n{2,}/);
  return paragraphs
    .map((p) => {
      const inline = renderInline(p).replace(/\n/g, '<br/>');
      return `<p style="margin:0 0 8px 0">${inline}</p>`;
    })
    .join('');
}

import React, { useEffect, useRef, useState } from 'react';
import {
  Send,
  ChevronDown,
  Sparkles,
  History,
  ThumbsUp,
  ThumbsDown,
  X,
  BookOpen,
  MessageSquare,
  Search,
  Copy,
  Check,
} from 'lucide-react';
import qaApi_default, { qaApi, kbApi, streamSSE, type StreamEvent } from '../services/api';

const client = qaApi_default;

import { useToast } from '../components/Toast';
import { ZCodeLogo } from '../components/ZCodeLogo';
import { useI18n } from '../i18n';

interface QAHistoryItem {
  id: string;
  question: string;
  answer: string;
  sources?: Array<{ doc_id: string; content: string }>;
  confidence?: number;
  created_at?: string;
}

interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  sources?: Array<{ doc_id: string; content: string }>;
  confidence?: number;
  pending?: boolean;
  failed?: boolean;
}

interface KBOpt { id: string; name: string; }

export const QAPage: React.FC = () => {
  const { t } = useI18n();
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [abortRef, setAbortRef] = useState<AbortController | null>(null);

  // KB picker
  const [kbId, setKbId] = useState('');
  const [kbOptions, setKbOptions] = useState<KBOpt[]>([]);
  const [kbMenuOpen, setKbMenuOpen] = useState(false);

  // History
  const [history, setHistory] = useState<QAHistoryItem[]>([]);
  const [historyOpen, setHistoryOpen] = useState(false);

  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const chatRef = useRef<HTMLDivElement>(null);
  const toast = useToast();

  const SUGGESTIONS = [
    { t: t('qa.suggestion.onboarding') },
    { t: t('qa.suggestion.design') },
    { t: t('qa.suggestion.deploy') },
    { t: t('qa.suggestion.api') },
  ];

  useEffect(() => {
    (async () => {
      try {
        const [tree, h] = await Promise.all([
          kbApi.getTree(),
          qaApi.getHistory().catch(() => []),
        ]);
        const flat: KBOpt[] = [];
        const walk = (nodes: any[]) => {
          for (const n of nodes) {
            flat.push({ id: n.id, name: n.name });
            if (n.children?.length) walk(n.children);
          }
        };
        if (Array.isArray(tree)) walk(tree);
        setKbOptions(flat);
        setHistory(h as QAHistoryItem[]);
      } catch {}
    })();
  }, []);

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = Math.min(el.scrollHeight, 200) + 'px';
  }, [input]);

  useEffect(() => {
    const el = chatRef.current;
    if (!el) return;
    el.scrollTop = el.scrollHeight;
  }, [messages]);

  useEffect(() => {
    const handler = (e: MouseEvent) => {
      const tg = e.target as HTMLElement;
      if (!tg.closest('[data-menu="kb"]')) setKbMenuOpen(false);
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, []);

  const ask = async (textArg?: string) => {
    const text = (textArg ?? input).trim();
    if (!text || loading) return;
    setInput('');
    const userMsg: Message = { id: genId('u'), role: 'user', content: text };
    const aiMsg: Message = { id: genId('a'), role: 'assistant', content: '', pending: true };
    setMessages((m) => [...m, userMsg, aiMsg]);
    setLoading(true);
    const ctrl = new AbortController();
    setAbortRef(ctrl);
    try {
      let assembled = '';
      const handle = streamSSE('/api/v1/qa/ask/stream', { question: text, kb_id: kbId || null },
        { onEvent: (ev: StreamEvent) => {
          if (ev.type === 'token' && ev.content) {
            assembled += ev.content;
            setMessages((m) => m.map((x) => x.id === aiMsg.id ? { ...x, pending: false, content: assembled } : x));
          } else if (ev.type === 'done') {
            setMessages((m) => m.map((x) => x.id === aiMsg.id ? { ...x, pending: false, content: ev.answer || assembled, sources: ev.sources, confidence: ev.confidence } : x));
            qaApi.getHistory().then((h) => setHistory(h as QAHistoryItem[])).catch(() => {});
          } else if (ev.type === 'error') {
            setMessages((m) => m.map((x) => x.id === aiMsg.id ? { ...x, pending: false, failed: true, content: ev.message || t('common.error') } : x));
            toast.error(ev.message || t('common.error'));
          }
        } },
        client.getToken(),
      );
      ctrl.signal.addEventListener('abort', () => handle.abort(), { once: true });
      await handle.done;
      qaApi.getHistory().then((h) => setHistory(h as QAHistoryItem[])).catch(() => {});
    } catch (e: any) {
      if (ctrl.signal.aborted) return;
      setMessages((m) =>
        m.map((x) => (x.id === aiMsg.id ? { ...x, pending: false, failed: true, content: e?.message || t('common.error') } : x))
      );
      toast.error(e?.message || t('common.error'));
    } finally {
      if (abortRef === ctrl) { setLoading(false); setAbortRef(null); }
    }
  };

  const stop = () => {
    abortRef?.abort();
    setLoading(false);
    setAbortRef(null);
  };

  const onKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      if (loading) stop();
      else ask();
    }
  };

  const hasText = input.trim().length > 0;
  const isEmpty = messages.length === 0;
  const selectedKB = kbOptions.find((k) => k.id === kbId);

  const renderComposer = (compact: boolean) => (
    <div className="qa-composer-shell">
      {compact && (
        <div className="px-3 pt-2 flex items-center gap-2 text-[11px]" style={{ color: 'var(--text-tertiary)' }}>
          <Search size={11} /> {t('qa.searching')} {selectedKB ? t('qa.searchingOne', { name: selectedKB.name }) : t('qa.searchingAll')}
        </div>
      )}
      <textarea
        ref={textareaRef}
        value={input}
        onChange={(e) => setInput(e.target.value)}
        onKeyDown={onKeyDown}
        placeholder={loading ? t('qa.searching') + '…' : t('qa.placeholder')}
        className="qa-composer-input"
        rows={compact ? 1 : 2}
      />
      <div className="qa-composer-footer">
        <div className="text-[11px]" style={{ color: 'var(--text-tertiary)' }}>
          {loading ? t('qa.thinking') : t('qa.shortcutHint')}
        </div>
        <button
          type="button"
          onClick={loading ? stop : () => ask()}
          disabled={!loading && !hasText}
          className={'qa-send-btn ' + (loading ? 'qa-send-btn-stop' : '')}
          aria-label={loading ? t('common.stop') : t('common.send')}
          title={loading ? t('common.stop') : t('common.send')}
        >
          {loading ? (
            <span style={{ width: 12, height: 12, background: 'currentColor', borderRadius: 2, display: 'inline-block' }} />
          ) : (
            <Send size={15} />
          )}
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex h-full" style={{ backgroundColor: 'var(--bg-primary)' }}>
      <main className="flex flex-1 flex-col overflow-hidden">
        <header className="header-bar">
          <div className="flex items-center gap-3">
            <div className="rounded-xl border p-2" style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-tertiary)' }}>
              <MessageSquare size={18} style={{ color: 'var(--accent)' }} />
            </div>
            <div>
              <div className="text-base font-semibold" style={{ color: 'var(--text-primary)' }}>{t('qa.title')}</div>
              <div className="text-xs" style={{ color: 'var(--text-tertiary)' }}>{t('qa.header.subtitle')}</div>
            </div>
          </div>
        </header>
        {isEmpty ? (
          <div className="flex flex-1 flex-col overflow-auto">
            <div className="flex flex-1 items-center justify-center px-6 py-8">
              <div className="w-full max-w-2xl">
                <div className="mb-6 flex flex-col items-center text-center animate-soft-in">
                  <ZCodeLogo size={40} showText={false} />
                  <h1 className="mt-4 text-2xl font-semibold" style={{ color: 'var(--text-primary)' }}>
                    {t('qa.greeting')}
                  </h1>
                  <p className="mt-1.5 max-w-md text-sm" style={{ color: 'var(--text-tertiary)' }}>
                    {t('qa.intro')} <b style={{ color: 'var(--text-secondary)' }}>{t('nav.work')}</b>.
                  </p>
                </div>
                {renderComposer(false)}
                <div className="mt-6 grid grid-cols-1 gap-2 sm:grid-cols-2 animate-soft-in">
                  {SUGGESTIONS.map((s) => (
                    <button
                      key={s.t}
                      onClick={() => setInput(s.t)}
                      className="surface-hover p-3 text-left"
                    >
                      <div className="flex items-start gap-2">
                        <MessageSquare size={14} style={{ color: 'var(--text-tertiary)', marginTop: 2, flexShrink: 0 }} />
                        <div>
                          <div className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>{s.t}</div>
                          <div className="mt-0.5 text-[11px]" style={{ color: 'var(--text-tertiary)' }}>{t('qa.readonly')}</div>
                        </div>
                      </div>
                    </button>
                  ))}
                </div>
              </div>
            </div>
          </div>
        ) : (
          <>
            <header className="header-bar">
              <div className="flex items-center gap-3">
                <div className="rounded-xl border p-2" style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-tertiary)' }}>
                  <MessageSquare size={18} style={{ color: 'var(--accent)' }} />
                </div>
                <div>
                  <div className="text-base font-semibold" style={{ color: 'var(--text-primary)' }}>{t('qa.title')}</div>
                  <div className="text-xs" style={{ color: 'var(--text-tertiary)' }}>{t('qa.header.subtitle')}</div>
                </div>
                <div className="relative" data-menu="kb">
                  <button onClick={() => setKbMenuOpen((v) => !v)} className="pill" title={t('qa.kb.choose')}>
                    <BookOpen size={14} />
                    <span className="truncate max-w-[160px]">{selectedKB?.name || t('qa.kb.all')}</span>
                    <ChevronDown size={12} />
                  </button>
                  {kbMenuOpen && (
                    <div className="surface absolute left-0 top-[calc(100%+4px)] z-30 min-w-[220px] p-1 animate-soft-in" style={{ boxShadow: '0 8px 28px rgba(0,0,0,0.45)' }}>
                      <button onClick={() => { setKbId(''); setKbMenuOpen(false); }} className={`nav-item w-full ${kbId === '' ? 'nav-item-active' : ''}`}>
                        <span>{t('qa.kb.all')}</span>
                      </button>
                      {kbOptions.map((k) => (
                        <button key={k.id} onClick={() => { setKbId(k.id); setKbMenuOpen(false); }} className={`nav-item w-full ${kbId === k.id ? 'nav-item-active' : ''}`}>
                          <BookOpen size={14} />
                          <span className="truncate">{k.name}</span>
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              </div>
              <div className="flex items-center gap-2">
                <button onClick={() => setHistoryOpen((v) => !v)} className="pill" title={t('qa.history.title')}>
                  <History size={14} />
                  <span>{t('qa.history.title')}</span>
                  <span className="ml-1 inline-flex items-center justify-center min-w-[20px] h-5 px-1.5 rounded-full text-[10px] font-semibold" style={{ backgroundColor: 'var(--bg-tertiary)', color: 'var(--text-tertiary)' }}>{history.length}</span>
                </button>
              </div>
            </header>
            <div ref={chatRef} className="flex-1 overflow-auto px-6 py-5">
              <div className="mx-auto max-w-3xl">
                {messages.map((msg) => (
                  <div key={msg.id} className={`chat-message ${msg.role === 'user' ? 'chat-message-user' : ''}`}>
                    <div className={`chat-avatar ${msg.role === 'user' ? 'chat-avatar-user' : 'chat-avatar-assistant'}`}>
                      {msg.role === 'user' ? 'U' : <Sparkles size={14} />}
                    </div>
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
                        <AssistantBubble
                          content={msg.content}
                          sources={msg.sources}
                          confidence={msg.confidence}
                          t={t}
                        />
                      )}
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
              <History size={14} /> {t('qa.history.title')}
            </div>
            <button className="modal-close" onClick={() => setHistoryOpen(false)} aria-label={t('common.close')}>
              <X size={14} />
            </button>
          </div>
          <div className="p-3">
            {history.map((h) => (
              <div
                key={h.id}
                className="surface-hover cursor-pointer p-3 mb-2"
                onClick={() => {
                  setMessages((m) => [
                    ...m,
                    { id: 'h-u-' + h.id, role: 'user', content: h.question },
                    { id: 'h-a-' + h.id, role: 'assistant', content: h.answer, sources: h.sources, confidence: h.confidence },
                  ]);
                  setHistoryOpen(false);
                }}
              >
                <div className="text-[11px]" style={{ color: 'var(--text-tertiary)' }}>{h.created_at ? new Date(h.created_at).toLocaleString() : ''}</div>
                <div className="mt-1 text-sm font-medium line-clamp-2" style={{ color: 'var(--text-primary)' }}>{h.question}</div>
                <div className="mt-1 line-clamp-2 text-xs" style={{ color: 'var(--text-tertiary)' }}>{h.answer}</div>
                <div className="mt-2 flex items-center gap-2">
                  <button className="btn-ghost px-2 py-1 text-[11px]" onClick={(e) => { e.stopPropagation(); qaApi.feedback(h.id, 'positive').then(() => toast.success(t('qa.history.feedbackThanks'))); }}>
                    <ThumbsUp size={11} />
                  </button>
                  <button className="btn-ghost px-2 py-1 text-[11px]" onClick={(e) => { e.stopPropagation(); qaApi.feedback(h.id, 'negative').then(() => toast.success(t('qa.history.feedbackThanks'))); }}>
                    <ThumbsDown size={11} />
                  </button>
                </div>
              </div>
            ))}
            {history.length === 0 && (
              <div className="py-8 text-center text-sm" style={{ color: 'var(--text-tertiary)' }}>{t('qa.history.empty')}</div>
            )}
          </div>
        </aside>
      )}
    </div>
  );
};

function genId(prefix: string) {
  return prefix + '-' + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
}

export default QAPage;

/* v7-workflow-1: per-message assistant bubble. */

const AssistantBubble: React.FC<{
  content: string;
  sources?: Array<{ doc_id: string; content: string; title?: string }>;
  confidence?: number;
  t: (k: string, v?: Record<string, string | number>) => string;
}> = ({ content, sources, confidence, t }) => {
  const [copied, setCopied] = useState(false);
  const html = React.useMemo(() => renderMarkdown(content), [content]);
  const onCopy = async () => {
    try {
      await navigator.clipboard.writeText(content || '');
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch { /* clipboard may be blocked */ }
  };
  const jumpToSource = (docId: string) => {
    try {
      const url = '/kb?doc=' + encodeURIComponent(docId);
      window.open(url, '_blank', 'noopener');
    } catch { /* no-op */ }
  };
  return (
    <div>
      <div
        className="markdown-body"
        style={{ lineHeight: 1.55 }}
        dangerouslySetInnerHTML={{ __html: html }}
      />
      <div className="mt-2 flex flex-wrap items-center gap-2">
        <button
          className="btn-ghost px-2 py-0.5 text-[11px]"
          onClick={onCopy}
          aria-label={t('qa.copyAria')}
          title={t('qa.copyAria')}
        >
          {copied ? <><Check size={11} /> {t('qa.copied')}</> : <><Copy size={11} /> {t('qa.copy')}</>}
        </button>
        {sources && sources.length > 0 && (
          <div className="flex flex-wrap gap-1.5">
            {sources.map((s, i) => (
              <button
                key={i}
                className="inline-flex items-center gap-1 rounded-md border px-1.5 py-0.5 text-[10px] transition-colors"
                style={{ borderColor: 'var(--border-subtle)', color: 'var(--text-tertiary)', backgroundColor: 'rgba(255,255,255,0.02)', cursor: 'pointer' }}
                title={s.content}
                onClick={() => jumpToSource(s.doc_id)}
              >
                <BookOpen size={10} /> {t('qa.source', { n: i + 1 })}
              </button>
            ))}
          </div>
        )}
        {confidence !== undefined && confidence !== null && (
          <span className="text-[10px]" style={{ color: 'var(--text-tertiary)' }}>
            {t('qa.confidence', { n: Math.round(confidence * 100) })}
          </span>
        )}
      </div>
    </div>
  );
};
