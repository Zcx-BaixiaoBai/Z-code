import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { UserPlus, LogIn } from 'lucide-react';
import { authApi } from '../services/api';
import client from '../services/api';
import { ZCodeLogo } from '../components/ZCodeLogo';
import { useToast } from '../components/Toast';

export const RegisterPage: React.FC = () => {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();
  const toast = useToast();

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (!username.trim() || !password.trim()) return;
    if (password !== confirm) {
      setError('Passwords do not match');
      return;
    }
    setLoading(true);
    try {
      await authApi.register({
        username: username.trim(),
        password,
        display_name: displayName.trim() || username.trim(),
      });
      toast.success('Account created. Signing you in...');
      // Auto-login after registration
      const loginRes = await authApi.login(username.trim(), password);
      client.setToken(loginRes.access_token);
      localStorage.setItem('user', JSON.stringify(loginRes.user));
      navigate('/');
    } catch (err: any) {
      setError(err?.message || 'Registration failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      className="min-h-screen flex items-center justify-center"
      style={{ backgroundColor: 'var(--bg-primary)' }}
    >
      <div className="surface mx-4 w-full max-w-md p-8 sm:mx-0 animate-soft-in">
        <div className="text-center mb-8">
          <div className="mx-auto mb-4 flex items-center justify-center">
            <ZCodeLogo size={48} />
          </div>
          <h1 className="text-2xl font-bold" style={{ color: 'var(--text-primary)' }}>
            Create your Z-code account
          </h1>
          <p className="mt-1 text-sm" style={{ color: 'var(--text-tertiary)' }}>
            Enterprise knowledge workspace
          </p>
        </div>
        <form onSubmit={handleRegister} className="space-y-4">
          <div>
            <label htmlFor="register-username" className="block text-sm mb-1.5" style={{ color: 'var(--text-secondary)' }}>
              Username
            </label>
            <input
              id="register-username"
              type="text"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className="input-field"
              placeholder="3-32 chars, letters / digits / . _ -"
              disabled={loading}
              autoComplete="username"
              autoFocus
              maxLength={32}
            />
          </div>
          <div>
            <label htmlFor="register-displayname" className="block text-sm mb-1.5" style={{ color: 'var(--text-secondary)' }}>
              Display name <span style={{ color: 'var(--text-tertiary)' }}>(optional)</span>
            </label>
            <input
              id="register-displayname"
              type="text"
              value={displayName}
              onChange={(e) => setDisplayName(e.target.value)}
              className="input-field"
              placeholder="How should we greet you?"
              disabled={loading}
              autoComplete="name"
              maxLength={64}
            />
          </div>
          <div>
            <label htmlFor="register-password" className="block text-sm mb-1.5" style={{ color: 'var(--text-secondary)' }}>
              Password
            </label>
            <input
              id="register-password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="input-field"
              placeholder="At least 8 chars, 1 letter and 1 digit"
              disabled={loading}
              autoComplete="new-password"
              maxLength={128}
            />
          </div>
          <div>
            <label htmlFor="register-confirm" className="block text-sm mb-1.5" style={{ color: 'var(--text-secondary)' }}>
              Confirm password
            </label>
            <input
              id="register-confirm"
              type="password"
              value={confirm}
              onChange={(e) => setConfirm(e.target.value)}
              className="input-field"
              placeholder="Re-enter your password"
              disabled={loading}
              autoComplete="new-password"
              maxLength={128}
            />
          </div>
          {error && (
            <div
              className="rounded-xl border px-4 py-3 text-sm text-center"
              style={{
                borderColor: 'rgba(239,68,68,0.3)',
                backgroundColor: 'rgba(239,68,68,0.05)',
                color: '#f87171',
              }}
            >
              {error}
            </div>
          )}
          <button
            type="submit"
            disabled={loading || !username.trim() || !password.trim()}
            className="btn-primary w-full justify-center py-3"
          >
            <UserPlus size={18} />
            {loading ? 'Creating account...' : 'Create account'}
          </button>
          <div className="text-center pt-2">
            <Link
              to="/login"
              className="inline-flex items-center gap-1.5 text-sm transition-colors duration-150"
              style={{ color: 'var(--text-secondary)' }}
            >
              <LogIn size={14} /> Already have an account? Sign in
            </Link>
          </div>
        </form>
      </div>
    </div>
  );
};
