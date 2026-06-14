import React from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Compass, ArrowLeft, Home } from 'lucide-react';
import { ZCodeLogo } from '../components/ZCodeLogo';

export const NotFoundPage: React.FC = () => {
  const navigate = useNavigate();
  return (
    <div
      className="flex h-full w-full items-center justify-center animate-soft-in"
      style={{ backgroundColor: 'var(--bg-primary)' }}
    >
      <div
        className="surface relative mx-4 flex w-full max-w-md flex-col items-center px-8 py-10 text-center"
        style={{ boxShadow: '0 12px 40px rgba(0,0,0,0.35)' }}
      >
        <div
          className="mb-5 inline-flex h-14 w-14 items-center justify-center rounded-2xl"
          style={{
            backgroundColor: 'var(--bg-tertiary)',
            border: '1px solid var(--border-subtle)',
          }}
        >
          <ZCodeLogo size={28} />
        </div>
        <div
          className="text-[10px] font-semibold uppercase tracking-[0.18em]"
          style={{ color: 'var(--text-tertiary)' }}
        >
          Z-code Enterprise
        </div>
        <h1
          className="mt-1 text-3xl font-semibold leading-none"
          style={{ color: 'var(--text-primary)' }}
        >
          404
        </h1>
        <div
          className="mt-3 inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px]"
          style={{
            color: 'var(--text-secondary)',
            backgroundColor: 'var(--bg-tertiary)',
            borderColor: 'var(--border-subtle)',
          }}
        >
          <Compass size={11} /> Page not found
        </div>
        <p
          className="mt-4 max-w-sm text-sm leading-relaxed"
          style={{ color: 'var(--text-secondary)' }}
        >
          The page you were looking for has been moved, deleted, or never existed.
          Head back to your workspace and continue where you left off.
        </p>
        <div className="mt-6 flex w-full flex-col gap-2 sm:flex-row sm:justify-center">
          <button
            className="btn-primary justify-center"
            onClick={() => navigate(-1)}
          >
            <ArrowLeft size={14} /> Go back
          </button>
          <Link to="/work" className="btn-secondary justify-center">
            <Home size={14} /> Go to Work
          </Link>
        </div>
        <div
          className="mt-6 text-[11px]"
          style={{ color: 'var(--text-tertiary)' }}
        >
          Tip: use the sidebar to jump between Work, QA, KB, Users, and Settings.
        </div>
      </div>
    </div>
  );
};

export default NotFoundPage;
