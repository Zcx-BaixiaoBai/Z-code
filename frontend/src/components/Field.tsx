import React from 'react';

interface FieldProps {
  label: string;
  htmlFor?: string;
  hint?: string;
  children: React.ReactNode;
}

export const Field: React.FC<FieldProps> = ({ label, htmlFor, hint, children }) => {
  return (
    <label htmlFor={htmlFor} className="block text-left">
      <div className="mb-1.5 text-sm font-medium" style={{ color: 'var(--text-primary)' }}>{label}</div>
      {children}
      {hint && <div className="mt-1 text-xs" style={{ color: 'var(--text-tertiary)' }}>{hint}</div>}
    </label>
  );
};