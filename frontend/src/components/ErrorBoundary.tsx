import React from 'react';
import { ZCodeLogo } from './ZCodeLogo';
import { AlertTriangle, RefreshCcw, Home } from 'lucide-react';
import { Link } from 'react-router-dom';

interface ErrorBoundaryProps {
  children: React.ReactNode;
}

interface ErrorBoundaryState {
  hasError: boolean;
  error: Error | null;
  errorInfo: React.ErrorInfo | null;
}

/**
 * Top-level error boundary. Catches render-phase errors so the user never
 * sees a white screen; gives them a clear recovery path (reload / go home)
 * and a copy-to-clipboard button for the stack trace. Sits as the very last
 * node inside <BrowserRouter> so route changes still work after recovery.
 */
export class ErrorBoundary extends React.Component<ErrorBoundaryProps, ErrorBoundaryState> {
  constructor(props: ErrorBoundaryProps) {
    super(props);
    this.state = { hasError: false, error: null, errorInfo: null };
  }

  static getDerivedStateFromError(error: Error): Partial<ErrorBoundaryState> {
    return { hasError: true, error };
  }

  override componentDidCatch(error: Error, errorInfo: React.ErrorInfo) {
    this.setState({ errorInfo });
    // Mirror to console for the dev console; production will see this in any
    // installed error reporter.
    // eslint-disable-next-line no-console
    console.error('[ErrorBoundary] uncaught render error:', error, errorInfo);
  }

  private handleReset = () => {
    this.setState({ hasError: false, error: null, errorInfo: null });
  };

  private handleReload = () => {
    if (typeof window !== 'undefined') {
      window.location.reload();
    }
  };

  override render() {
    if (!this.state.hasError) return this.props.children;

    const stack = this.state.error?.stack || '';
    const componentStack = this.state.errorInfo?.componentStack || '';
    const detail = `${this.state.error?.name || 'Error'}: ${this.state.error?.message || 'Unknown error'}\n\nStack:\n${stack}\n\nComponent stack:\n${componentStack}`;

    return (
      <div
        className="min-h-screen flex items-center justify-center p-6 animate-soft-in"
        style={{ backgroundColor: 'var(--bg-primary)' }}
        role="alert"
        aria-live="assertive"
      >
        <div
          className="surface w-full max-w-2xl p-8"
          style={{ boxShadow: '0 16px 48px rgba(0,0,0,0.45)' }}
        >
          <div className="flex items-start gap-4">
            <div
              className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl"
              style={{
                backgroundColor: 'rgba(245, 158, 11, 0.12)',
                color: '#f59e0b',
                border: '1px solid rgba(245, 158, 11, 0.3)',
              }}
            >
              <AlertTriangle size={22} />
            </div>
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-2">
                <ZCodeLogo size={18} />
                <span className="text-[10px] font-semibold uppercase tracking-[0.18em]" style={{ color: 'var(--text-tertiary)' }}>
                  Z-code Enterprise
                </span>
              </div>
              <h1 className="mt-2 text-xl font-semibold" style={{ color: 'var(--text-primary)' }}>
                Something went wrong
              </h1>
              <p className="mt-1.5 text-sm leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
                The page crashed before it could finish rendering. Your work is safe — this only affects the current view.
                You can try reloading, or go back to the Work page.
              </p>
            </div>
          </div>

          <div className="mt-6 flex flex-wrap gap-2">
            <button className="btn-primary" onClick={this.handleReload}>
              <RefreshCcw size={14} /> Reload
            </button>
            <Link to="/work" className="btn-secondary" onClick={this.handleReset}>
              <Home size={14} /> Back to Work
            </Link>
            <button
              className="btn-ghost ml-auto"
              onClick={() => {
                try {
                  if (navigator?.clipboard) navigator.clipboard.writeText(detail);
                } catch {
                  /* no-op */
                }
              }}
              title="Copy stack trace"
            >
              Copy stack
            </button>
          </div>

          <details className="mt-5 group">
            <summary
              className="cursor-pointer text-xs font-semibold uppercase tracking-wider"
              style={{ color: 'var(--text-tertiary)' }}
            >
              Show technical details
            </summary>
            <pre
              className="mt-2 max-h-72 overflow-auto rounded-xl border p-3 text-[11px] leading-relaxed"
              style={{
                borderColor: 'var(--border-subtle)',
                backgroundColor: 'rgba(0,0,0,0.25)',
                color: 'var(--text-secondary)',
                fontFamily: 'ui-monospace, SFMono-Regular, Menlo, monospace',
              }}
            >
{detail}
            </pre>
          </details>
        </div>
      </div>
    );
  }
}

export default ErrorBoundary;
