import React, { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { LogIn } from 'lucide-react';
import { authApi } from '../services/api';
import client from '../services/api';
import { ZCodeLogo } from '../components/ZCodeLogo';
import { useI18n } from '../i18n';

export const LoginPage: React.FC = () => {
  const { t } = useI18n();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!username.trim() || !password.trim()) return;

    setLoading(true);
    setError('');

    try {
      const result = await authApi.login(username, password);
      client.setToken(result.access_token);
      localStorage.setItem('user', JSON.stringify(result.user));
      // v8-fix B9: navigate('/') lands on a redirect component that races with the auth check. Go straight to /work.
      navigate('/work', { replace: true });
    } catch (err: any) {
      setError(err.message || t('login.failed'));
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="min-h-screen flex items-center justify-center" style={{ backgroundColor: 'var(--bg-primary)' }}>
      <div className="surface mx-4 w-full max-w-md p-8 sm:mx-0 animate-soft-in">
        <div className="text-center mb-8">
          <div className="mx-auto mb-4 flex items-center justify-center">
            <ZCodeLogo size={48} />
          </div>
          <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>{t('login.title')}</h1>
          <p className="mt-1 text-sm" style={{ color: 'var(--text-tertiary)' }}>
            {t('login.subtitle')}
          </p>
        </div>
        <form onSubmit={handleLogin} className="space-y-4">
          <div>
            <label htmlFor="login-username" className="block text-sm mb-1.5" style={{ color: 'var(--text-secondary)' }}>
              {t('login.username')}
            </label>
            <input
              id="login-username"
              type="text"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className="input-field"
              placeholder={t('login.usernamePh')}
              disabled={loading}
              autoComplete="username"
              autoFocus
            />
          </div>
          <div>
            <label htmlFor="login-password" className="block text-sm mb-1.5" style={{ color: 'var(--text-secondary)' }}>
              {t('login.password')}
            </label>
            <input
              id="login-password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="input-field"
              placeholder={t('login.passwordPh')}
              disabled={loading}
              autoComplete="current-password"
            />
          </div>
          {error && (
            <div className="rounded-xl border px-4 py-3 text-sm text-center" style={{ borderColor: 'rgba(239,68,68,0.3)', backgroundColor: 'rgba(239,68,68,0.05)', color: '#f87171' }}>
              {error}
            </div>
          )}
          <button
            type="submit"
            disabled={loading || !username.trim() || !password.trim()}
            className="btn-primary w-full justify-center py-3"
          >
            <LogIn size={18} />
            {loading ? (
              <span className="inline-flex items-center gap-2">
                <span className="inline-block h-3 w-3 rounded-full animate-pulse" style={{ backgroundColor: 'rgba(255,255,255,0.5)' }} />
                {t('common.signingIn')}
              </span>
            ) : (
              t('login.submit')
            )}
          </button>
          <div className="text-center pt-2">
            <Link
              to="/register"
              className="text-sm transition-colors duration-150"
              style={{ color: 'var(--text-secondary)' }}
            >
              {t('login.toRegister')}
            </Link>
          </div>
        </form>
      </div>
    </main>
  );
};
