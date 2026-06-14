import React from 'react';
import { ShieldAlert, Check, X } from 'lucide-react';

export interface InlineApprovalRequest {
  id: string;
  tool: string;
  description: string;
  detail?: string;
}

interface InlineApprovalBarProps {
  request: InlineApprovalRequest;
  onApprove: (id: string) => void;
  onDeny: (id: string) => void;
  busy?: boolean;
}

/**
 * Inline approval bar rendered at the top of the chat transcript while the
 * agent is awaiting tool-call permission. Shares state with the desktop
 * `ConfirmModal` so a single approval fires once, regardless of channel.
 */
export const InlineApprovalBar: React.FC<InlineApprovalBarProps> = ({ request, onApprove, onDeny, busy }) => {
  return (
    <div className="inline-approval" role="alert">
      <div className="inline-approval-icon">
        <ShieldAlert size={16} />
      </div>
      <div className="inline-approval-body">
        <div className="inline-approval-title">
          Permission requested: <span style={{ color: '#fde68a' }}>{request.tool}</span>
        </div>
        <div className="inline-approval-desc" title={request.description}>
          {request.description}
          {request.detail ? <span style={{ color: 'var(--text-tertiary)' }}> &middot; {request.detail}</span> : null}
        </div>
      </div>
      <div className="inline-approval-actions">
        <button
          className="inline-approval-deny"
          onClick={() => onDeny(request.id)}
          disabled={busy}
          aria-label="Deny"
        >
          <X size={12} /> Deny
        </button>
        <button
          className="inline-approval-approve"
          onClick={() => onApprove(request.id)}
          disabled={busy}
          aria-label="Approve"
        >
          <Check size={12} /> Approve
        </button>
      </div>
    </div>
  );
};
