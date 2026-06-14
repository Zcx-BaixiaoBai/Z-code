import React from 'react';
import { Globe, FolderOpen, Code2 } from 'lucide-react';

interface WorkspaceControlsProps {
  rightTab: 'none' | 'browser' | 'files' | 'code';
  onChangeRightTab: (tab: 'none' | 'browser' | 'files' | 'code') => void;
}

export const WorkspaceControls: React.FC<WorkspaceControlsProps> = ({ rightTab, onChangeRightTab }) => {
  const buttons = [
    { id: 'browser' as const, icon: Globe, label: 'Browser' },
    { id: 'files' as const, icon: FolderOpen, label: 'Files' },
    { id: 'code' as const, icon: Code2, label: 'Code' },
  ];

  return (
    <div className="flex items-center gap-1.5">
      {buttons.map(({ id, icon: Icon, label }) => (
        <button
          key={id}
          className={`pill text-xs ${rightTab === id ? 'pill-active' : ''}`}
          onClick={() => onChangeRightTab(rightTab === id ? 'none' : id)}
        >
          <Icon size={14} /> {label}
        </button>
      ))}
    </div>
  );
};