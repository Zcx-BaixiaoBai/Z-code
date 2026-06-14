import React from 'react';

interface TabItem<T extends string> {
  id: T;
  label: string;
}

interface TabsProps<T extends string> {
  items: TabItem<T>[];
  value: T;
  onChange: (value: T) => void;
  ariaLabel?: string;
}

export function Tabs<T extends string>({ items, value, onChange, ariaLabel }: TabsProps<T>) {
  return (
    <div
      className="inline-flex rounded-xl border p-1"
      style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-tertiary)' }}
      role="tablist"
      aria-label={ariaLabel}
    >
      {items.map((item) => (
        <button
          key={item.id}
          type="button"
          role="tab"
          aria-selected={value === item.id}
          tabIndex={value === item.id ? 0 : -1}
          className={`rounded-lg px-3 py-1.5 text-sm transition-colors duration-150 ${
            value === item.id ? 'font-medium' : ''
          }`}
          style={{
            backgroundColor: value === item.id ? 'var(--accent-muted)' : 'transparent',
            color: value === item.id ? 'var(--text-primary)' : 'var(--text-tertiary)',
          }}
          onClick={() => onChange(item.id)}
        >
          {item.label}
        </button>
      ))}
    </div>
  );
}