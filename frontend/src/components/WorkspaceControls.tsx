import React from 'react';
import { Globe, FolderOpen, Code2, TerminalSquare, MessageSquare } from 'lucide-react';

export type RightTabId = 'none' | 'browser' | 'files' | 'code' | 'terminal' | 'sidechat';

interface WorkspaceControlsProps {
  rightTab: RightTabId;
  onChangeRightTab: (tab: RightTabId) => void;
}

export const WorkspaceControls: React.FC<WorkspaceControlsProps> = ({ rightTab, onChangeRightTab }) => {
  const buttons = [
    { id: 'browser' as RightTabId, icon: Globe, label: 'Browser' },
    { id: 'files' as RightTabId, icon: FolderOpen, label: 'Files' },
    { id: 'code' as RightTabId, icon: Code2, label: 'Code' },
    { id: 'terminal' as RightTabId, icon: TerminalSquare, label: 'Terminal' },
    { id: 'sidechat' as RightTabId, icon: MessageSquare, label: 'Side Chat' },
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