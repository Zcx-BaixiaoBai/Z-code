// Apply operator language and theme to <html> early so the first paint
// is in the right colors (no dark→light flash on reload).
(function() {
  try {
    var lang = (localStorage.getItem("zcode.lang") || "").toLowerCase();
    if (lang) {
      var langMap: Record<string, string> = { zh: "zh-CN", "zh-cn": "zh-CN", en: "en", "en-us": "en" };
      document.documentElement.lang = langMap[lang] || "en";
    }
  } catch (e) {}
  try {
    // v5-a11y-4 fix: only set data-theme if the user has an explicit preference.
    // When unset, the @media (prefers-color-scheme) rule in index.css can
    // honor the OS-level light/dark preference.
    var saved = localStorage.getItem("zcode.theme");
    if (saved) {
      var theme = saved.toLowerCase();
      document.documentElement.setAttribute("data-theme", theme === "light" ? "light" : "dark");
    }
  } catch (e) {}
})();
import React, { useEffect, useState } from 'react';
import ReactDOM from 'react-dom/client';
import { BrowserRouter, Routes, Route, Navigate, useNavigate } from 'react-router-dom';
import { Layout } from './components/Layout';
import { ToastProvider } from './components/Toast';
import { I18nProvider } from './i18n';
import { LoginPage } from './pages/LoginPage';
import { RegisterPage } from './pages/RegisterPage';
import { QAPage } from './pages/QAPage';
import { WorkPage } from './pages/WorkPage';
import { KBPage } from './pages/KBPage';
import { UserManagementPage } from './pages/UserManagementPage';
import { WorkspacePage } from './pages/WorkspacePage';
import { SettingsPage } from './pages/SettingsPage';
import { NotFoundPage } from './pages/NotFoundPage';
import { ErrorBoundary } from './components/ErrorBoundary';
import './index.css';

// ProtectedRoute now does a one-shot token-validity probe on mount. A
// user who closed the tab yesterday and comes back with an expired or
// signed-with-the-wrong-key token will be bounced to /login instead of
// landing on /work and watching every API call 401. We do NOT block render
// (no spinner) so the app stays snappy when the token IS valid; we just
// redirect if the probe says no.
const ProtectedRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const token = localStorage.getItem('token');
  const navigate = useNavigate();
  const [state, setState] = useState<'unknown' | 'ok' | 'expired'>('unknown');
  useEffect(() => {
    let cancelled = false;
    if (!token) { setState('expired'); return; }
    (async () => {
      try {
        const r = await fetch('/api/v1/auth/me', { headers: { Authorization: 'Bearer ' + token } });
        if (cancelled) return;
        if (r.status === 401) {
          localStorage.removeItem('token');
          localStorage.removeItem('user');
          // v5-N1-bis definitive fix: when the server says the token is bad,
          // hard-reload to /login. Previous soft-redirect (Navigate or
          // useEffect+navigate) left the URL on /work in React 18
          // StrictMode + nested Routes. A full page load guarantees the
          // URL is /login and ProtectedRoute sees no token on the next mount.
          window.location.replace('/login');
        } else {
          setState('ok');
        }
      } catch {
        // Network errors: keep the user in. We only bounce on explicit 401.
        if (!cancelled) setState('ok');
      }
    })();
    return () => { cancelled = true; };
  }, [token]);
  // v5-N1-bis fix: the 401 handler in the useEffect above does a hard
  // window.location.replace('/login'), so we don't need any soft-redirect
  // here. Keep the null-returns so the (briefly) broken subtree does
  // not flash protected content to the user.
  if (!token) return null;
  if (state === 'expired') return null;
  return <>{children}</>;
};

const App: React.FC = () => {
  const userStr = localStorage.getItem('user');
  const user = userStr ? JSON.parse(userStr) : undefined;

  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route
          path="/*"
          element={
            <ProtectedRoute>
              <Layout user={user}>
                <Routes>
                  <Route path="/" element={<Navigate to="/work" replace />} />
                  <Route path="/work" element={<WorkPage />} />
                  <Route path="/workspace" element={<WorkspacePage />} />
                  <Route path="/qa" element={<QAPage />} />
                  <Route path="/kb" element={<KBPage />} />
                  <Route path="/admin/users" element={<UserManagementPage />} />
                  <Route path="/settings" element={<SettingsPage />} />
                  <Route path="*" element={<NotFoundPage />} />
                </Routes>
              </Layout>
            </ProtectedRoute>
          }
        />
      </Routes>
    </BrowserRouter>
  );
};

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <I18nProvider>
      <ToastProvider>
        <ErrorBoundary>
          <App />
        </ErrorBoundary>
      </ToastProvider>
    </I18nProvider>
  </React.StrictMode>
);
