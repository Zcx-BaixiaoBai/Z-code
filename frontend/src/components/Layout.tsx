import React, { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  MessageSquare,
  BookOpen,
  Users,
  Settings as SettingsIcon,
  ChevronLeft,
  ChevronRight,
  LogOut,
  Target,
  Sparkles,
  Menu,
  X as XIcon,
  Plus,
  Folder,
  History,
} from 'lucide-react';
import { ZCodeLogo } from './ZCodeLogo';
import { ConfirmModal } from './Modal';
import { useToast } from './Toast';
import { ComputerUseBanner } from './ComputerUseBanner';
import { StatusBadge } from './StatusBadge';
import { authApi, workApi } from '../services/api';
import { useI18n } from '../i18n';
import {
  CommandPalette,
  defaultCommands,
  useCommandPaletteHotkey,
} from './CommandPalette';

interface LayoutProps {
  children: React.ReactNode;
  user?: {
    username: string;
    display_name: string;
    identity_id?: string;
  };
}

function relTime(iso: string): string {
  try {
    const d = new Date(iso);
    const diff = Date.now() - d.getTime();
    const m = Math.floor(diff / 60000);
    if (m < 1) return 'just now';
    if (m < 60) return m + 'm';
    const h = Math.floor(m / 60);
    if (h < 24) return h + 'h';
    const days = Math.floor(h / 24);
    return days + 'd';
  } catch { return ''; }
}

export const Layout: React.FC<LayoutProps> = ({ children, user }) => {
  const { t, locale, toggle: toggleLanguage } = useI18n();
  const [collapsed, setCollapsed] = useState(false);
  // v5-响应式-1: drawer mode for narrow viewports (< 768px).
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [isNarrow, setIsNarrow] = useState<boolean>(() => {
    if (typeof window === 'undefined') return false;
    return window.innerWidth < 768;
  });
  const [showLogoutConfirm, setShowLogoutConfirm] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();
  const toast = useToast();
  // v5-响应式-1: collapse sidebar on narrow screens; close drawer on route change.
  React.useEffect(() => {
    const onResize = () => {
      const narrow = window.innerWidth < 768;
      setIsNarrow(narrow);
      if (narrow) setCollapsed(true);
    };
    window.addEventListener('resize', onResize);
    onResize();
    return () => window.removeEventListener('resize', onResize);
  }, []);
  React.useEffect(() => { setDrawerOpen(false); }, [location.pathname]);
  // v7-快捷-1: command palette (Cmd+K / Ctrl+K / "/")
  const [paletteOpen, setPaletteOpen] = useCommandPaletteHotkey();

  const toggleTheme = () => {
    const cur = (document.documentElement.getAttribute('data-theme') || 'dark').toLowerCase();
    const next = cur === 'light' ? 'dark' : 'light';
    try { localStorage.setItem('zcode.theme', next); } catch {}
    document.documentElement.setAttribute('data-theme', next);
  };
  const refreshPage = () => {
    try {
      // Trigger a soft refresh by reloading the current route.
      window.dispatchEvent(new Event('zcode:refresh'));
      toast.info('Refreshing current page');
    } catch {}
  };
  const handleLogout = async () => {
    try { await authApi.logout(); } catch {}
    localStorage.removeItem('token');
    localStorage.removeItem('user');
    toast.success('Signed out successfully');
    navigate('/login');
  };
  const paletteCommands = defaultCommands({
    toggleTheme,
    cycleLanguage: () => {
      toggleLanguage();
      toast.success(locale === 'zh-CN' ? t('lang.toEn') : t('lang.toZh'));
    },
    refresh: refreshPage,
    signOut: handleLogout,
    t,
  });

  // v13: Codex-style left sidebar: top action buttons + Projects (sessions) + Main + Settings
  const [sessions, setSessions] = useState<Array<{id: string; label: string; turns: number; last_at: string | null; model: string}>>([]);
  useEffect(() => {
    let alive = true;
    (async () => {
      try {
        const rows = await workApi.sessions();
        if (alive) setSessions(Array.isArray(rows) ? rows : []);
      } catch { /* swallow - non-critical */ }
    })();
    return () => { alive = false; };
  }, [location.pathname]); // refetch on route change so a new dispatch shows up

  // 1-level navigation: two groups only (codex-style: main features + system)
  const mainNav = [
    { icon: Sparkles, label: t('nav.work'), path: '/work' },
    { icon: MessageSquare, label: t('nav.qa'), path: '/qa' },
    { icon: Target, label: t('nav.workspace'), path: '/workspace' },
    { icon: BookOpen, label: t('nav.kb'), path: '/kb' },
  ];

  const systemNav = [
    { icon: Users, label: t('nav.users'), path: '/admin/users' },
    { icon: SettingsIcon, label: t('nav.settings'), path: '/settings' },
  ];

  const isActive = (path: string) =>
    location.pathname === path || location.pathname.startsWith(path + '/');

  const renderNavGroup = (items: typeof mainNav, label: string) => (
    <>
      {!collapsed && <div className="section-label mt-4 mb-1 px-3">{label}</div>}
      {collapsed && <div className="mt-4" />}
      {items.map((item) => {
        const Icon = item.icon;
        const active = isActive(item.path);
        return (
          <Link
            key={item.path}
            to={item.path}
            className={`nav-item ${active ? 'nav-item-active' : ''}`}
            title={collapsed ? item.label : undefined}
          >
            <Icon size={18} style={active ? { color: 'var(--accent)' } : undefined} />
            {!collapsed && <span className="truncate">{item.label}</span>}
          </Link>
        );
      })}
    </>
  );

  return (
    <>
      <ComputerUseBanner />
      <div className="flex h-screen" style={{ backgroundColor: 'var(--bg-primary)' }}>
        {/* v5-响应式-1: dark backdrop on narrow screens when drawer is open */}
        {isNarrow && drawerOpen && (
          <button
            aria-label="Close navigation"
            onClick={() => setDrawerOpen(false)}
            className="fixed inset-0 z-30 animate-soft-in"
            style={{ backgroundColor: 'rgba(0,0,0,0.4)', backdropFilter: 'blur(2px)' }}
          />
        )}
        <aside
          className={
            (isNarrow
              ? `fixed inset-y-0 left-0 z-40 w-64 transform border-r transition-transform duration-200 ease-in-out ${
                  drawerOpen ? 'translate-x-0' : '-translate-x-full'
                }`
              : `flex flex-col border-r transition-[width] duration-200 ease-in-out ${collapsed ? 'w-16' : 'w-60'}`
            ) + ' flex flex-col'
          }
          style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-secondary)' }}
          aria-hidden={isNarrow && !drawerOpen}
        >
          {/* Logo area */}
          <div className="flex items-center justify-between px-4 py-4">
            {!collapsed && <ZCodeLogo size={24} showText />}
            {/* v5-响应式-1: hamburger on narrow viewports opens the drawer */}
            {isNarrow && (
              <button
                onClick={() => setDrawerOpen(true)}
                className="rounded-lg p-1.5 transition-colors duration-150"
                style={{ color: 'var(--text-tertiary)' }}
                aria-label="Open navigation"
              >
                <Menu size={16} />
              </button>
            )}
            <button
              onClick={() => setCollapsed(!collapsed)}
              className="rounded-lg p-1.5 transition-colors duration-150"
              style={{ color: 'var(--text-tertiary)' }}
              onMouseEnter={(e) => {
                e.currentTarget.style.backgroundColor = 'var(--bg-tertiary)';
                e.currentTarget.style.color = 'var(--text-primary)';
              }}
              onMouseLeave={(e) => {
                e.currentTarget.style.backgroundColor = 'transparent';
                e.currentTarget.style.color = 'var(--text-tertiary)';
              }}
              aria-label="Toggle sidebar"
            >
              {collapsed ? <ChevronRight size={16} /> : <ChevronLeft size={16} />}
            </button>
          </div>

          {/* v13: Codex-style sessions list in sidebar */}
          <nav className="flex-1 space-y-0.5 overflow-auto px-2 pb-6">
            {/* New chat + Search shortcuts */}
            {!collapsed && (
              <div className="px-1 pt-1 space-y-1">
                <button
                  type="button"
                  className="nav-item w-full"
                  onClick={() => navigate('/work')}
                  aria-label={t('nav.newChat')}
                >
                  <Plus size={16} />
                  <span className="truncate">{t('nav.newChat')}</span>
                </button>
                <div className="nav-item w-full opacity-60 cursor-default" title="Search coming in v14">
                  <History size={16} />
                  <span className="truncate">{t('nav.search')}</span>
                </div>
              </div>
            )}
            {/* Projects (sessions) block - Codex-style */}
            {!collapsed && (
              <div className="mt-4">
                <div className="section-label mb-1 px-3">{t('nav.projects')}</div>
                {sessions.length === 0 ? (
                  <div className="px-3 py-2 text-[11px]" style={{ color: 'var(--text-tertiary)' }}>
                    Z-code
                    <div className="mt-2 px-1 text-[11px] opacity-70">{t('work.noHistory')}</div>
                  </div>
                ) : (
                  <div className="px-1 space-y-0.5">
                    {sessions.slice(0, 12).map((s) => (
                      <Link
                        key={s.id}
                        to={`/work?goal=${encodeURIComponent(s.label)}`}
                        className={`nav-item ${location.search.includes(encodeURIComponent(s.label)) ? 'nav-item-active' : ''}`}
                        title={s.label}
                      >
                        <Folder size={15} style={{ color: 'var(--text-tertiary)' }} />
                        <div className="min-w-0 flex-1">
                          <div className="truncate text-sm">{s.label}</div>
                          <div className="truncate text-[10px]" style={{ color: 'var(--text-tertiary)' }}>
                            {s.turns} turn{s.turns === 1 ? '' : 's'}{s.last_at ? ' · ' + relTime(s.last_at) : ''}
                          </div>
                        </div>
                      </Link>
                    ))}
                  </div>
                )}
              </div>
            )}
            {collapsed && (
              <div className="mt-4 space-y-0.5">
                {sessions.slice(0, 8).map((s) => (
                  <Link
                    key={s.id}
                    to={`/work?goal=${encodeURIComponent(s.label)}`}
                    className="nav-item justify-center"
                    title={s.label}
                  >
                    <Folder size={16} />
                  </Link>
                ))}
              </div>
            )}
            {renderNavGroup(mainNav, t('nav.main'))}
            {renderNavGroup(systemNav, t('nav.settings'))}
          </nav>

          {/* v8-B11: token status badge */}
          <div className="px-3 pb-2 flex items-center justify-between">
            <span className="text-[10px] uppercase tracking-wider" style={{ color: 'var(--text-tertiary)' }}>{t('nav.status')}</span>
            <StatusBadge />
          </div>

          {/* User area */}
          <div className="border-t p-3" style={{ borderColor: 'var(--border-subtle)' }}>
            {user ? (
              <div className="flex items-center gap-3">
                <div
                  className="flex h-8 w-8 items-center justify-center rounded-full text-xs font-semibold"
                  style={{ backgroundColor: 'var(--accent-muted)', color: 'var(--accent)' }}
                >
                  {user.display_name?.[0] || user.username[0]}
                </div>
                {!collapsed && (
                  <div className="min-w-0 flex-1">
                    <div className="truncate text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
                      {user.display_name || user.username}
                    </div>
                    <div className="truncate text-xs" style={{ color: 'var(--text-tertiary)' }}>
                      {user.username}
                    </div>
                  </div>
                )}
                <button
                  onClick={() => setShowLogoutConfirm(true)}
                  className="rounded-lg p-1.5 transition-colors duration-150"
                  style={{ color: 'var(--text-tertiary)' }}
                  onMouseEnter={(e) => {
                    e.currentTarget.style.backgroundColor = 'var(--bg-tertiary)';
                    e.currentTarget.style.color = 'var(--text-primary)';
                  }}
                  onMouseLeave={(e) => {
                    e.currentTarget.style.backgroundColor = 'transparent';
                    e.currentTarget.style.color = 'var(--text-tertiary)';
                  }}
                  title={t('common.signOut')}
                  aria-label={t('common.signOut')}
                >
                  <LogOut size={16} />
                </button>
              </div>
            ) : (
              <div className="text-sm" style={{ color: 'var(--text-tertiary)' }}>{t('nav.status')}</div>
            )}
          </div>
        </aside>

        {/* Main content (v5-响应式-1: min-w-0 lets overflow-auto children shrink) */}
        <div className="flex min-w-0 flex-1 flex-col overflow-hidden">{children}</div>
      </div>

      {/* Logout confirmation modal */}
      <ConfirmModal
        open={showLogoutConfirm}
        onClose={() => setShowLogoutConfirm(false)}
        onConfirm={handleLogout}
        title={t('confirm.signOutTitle')}
        description={t('confirm.signOutBody')}
        confirmText={t('common.signOut')}
        variant="danger"
      />

      {/* v7-快捷-1: Cmd+K / Ctrl+K command palette */}
      <CommandPalette open={paletteOpen} onClose={() => setPaletteOpen(false)} commands={paletteCommands} t={t} />
    </>
  );
};
