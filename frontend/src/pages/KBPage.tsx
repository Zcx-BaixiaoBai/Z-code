import React, { useEffect, useMemo, useState, useCallback, useRef } from 'react';
import {
  BookOpen, FolderOpen, FileText, Upload, Link2, RefreshCcw, Save, Trash2,
  ChevronRight, ChevronDown, FolderPlus, Pencil, Check, X, Search, MoreHorizontal,
  ArrowUpRight, GripVertical, FileUp
} from 'lucide-react';
import { kbApi } from '../services/api';
import { ConfirmModal } from '../components/Modal';
import { useToast } from '../components/Toast';

interface KBNode {
  id: string;
  name: string;
  type: 'folder' | 'kb';
  description?: string;
  children?: KBNode[];
}

interface Document {
  id: string;
  title: string;
  file_type: string;
  file_size: number;
  status: string;
  summary?: string;
  keywords: string[];
  created_at: string;
}

interface Relation {
  id: string;
  relation_type: string;
  keywords?: string[];
  related_doc_id: string;
  related_title?: string;
}

interface DocumentDetail extends Document {
  kb_id: string;
  chunk_count: number;
  relations: Relation[];
  updated_at: string;
}

const TreeNode: React.FC<{
  node: KBNode;
  depth: number;
  selectedKB: string | null;
  onSelect: (id: string) => void;
  onRename: (id: string, name: string) => void;
  onDelete: (id: string) => void;
  onMove: (id: string, parentId: string | null) => void;
}> = ({ node, depth, selectedKB, onSelect, onRename, onDelete, onMove }) => {
  const [expanded, setExpanded] = useState(true);
  const [editing, setEditing] = useState(false);
  const [editName, setEditName] = useState(node.name);
  const [showMenu, setShowMenu] = useState(false);
  const hasChildren = node.children && node.children.length > 0;
  const isSelected = selectedKB === node.id;

  const handleRename = () => {
    if (editName.trim() && editName.trim() !== node.name) {
      onRename(node.id, editName.trim());
    }
    setEditing(false);
  };

  return (
    <div>
      <div
        className={`group flex items-center gap-1 rounded-lg px-2 py-1.5 text-sm cursor-pointer transition-colors duration-100 ${
          isSelected ? '' : ''
        }`}
        style={{
          paddingLeft: 8 + depth * 16,
          backgroundColor: isSelected ? 'var(--accent-muted)' : 'transparent',
          color: isSelected ? 'var(--text-primary)' : 'var(--text-secondary)',
        }}
        onClick={() => onSelect(node.id)}
        draggable
        onDragStart={(e) => { e.dataTransfer.setData('text/plain', node.id); }}
        onDragOver={(e) => { e.preventDefault(); e.currentTarget.style.backgroundColor = 'var(--bg-tertiary)'; }}
        onDragLeave={(e) => { e.currentTarget.style.backgroundColor = isSelected ? 'var(--accent-muted)' : 'transparent'; }}
        onDrop={(e) => {
          e.preventDefault();
          e.currentTarget.style.backgroundColor = isSelected ? 'var(--accent-muted)' : 'transparent';
          const dragId = e.dataTransfer.getData('text/plain');
          if (dragId && dragId !== node.id) {
            onMove(dragId, node.id);
          }
        }}
      >
        {/* Expand/collapse */}
        <button
          className="shrink-0 p-0.5"
          style={{ color: 'var(--text-tertiary)' }}
          onClick={(e) => { e.stopPropagation(); setExpanded(!expanded); }}
        >
          {hasChildren ? (
            expanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />
          ) : (
            <span className="w-3.5" />
          )}
        </button>

        {/* Icon */}
        <span className="shrink-0" style={{ color: isSelected ? 'var(--accent)' : 'var(--text-tertiary)' }}>
          {node.type === 'folder' ? <FolderOpen size={15} /> : <FileText size={15} />}
        </span>

        {/* Name */}
        {editing ? (
          <div className="flex flex-1 items-center gap-1 min-w-0">
            <input
              className="input-field py-0.5 px-1.5 text-xs flex-1 min-w-0"
              value={editName}
              onChange={(e) => setEditName(e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter') handleRename(); if (e.key === 'Escape') setEditing(false); }}
              onBlur={handleRename}
              autoFocus
              onClick={(e) => e.stopPropagation()}
            />
          </div>
        ) : (
          <span className="truncate flex-1 min-w-0">{node.name}</span>
        )}

        {/* Actions */}
        {!editing && (
          <div className="opacity-0 group-hover:opacity-100 flex items-center gap-0.5 transition-opacity">
            <button
              className="rounded p-0.5"
              style={{ color: 'var(--text-tertiary)' }}
              onClick={(e) => { e.stopPropagation(); setEditing(true); setEditName(node.name); }}
              title={`Rename ${node.name}`}
              aria-label={`Rename ${node.name}`}
            >
              <Pencil size={12} />
            </button>
            <button
              className="rounded p-0.5"
              style={{ color: 'var(--text-tertiary)' }}
              onClick={(e) => { e.stopPropagation(); onDelete(node.id); }}
              title={`Delete ${node.name}`}
              aria-label={`Delete ${node.name}`}
            >
              <Trash2 size={12} />
            </button>
          </div>
        )}
      </div>

      {/* Children */}
      {expanded && hasChildren && (
        <div>
          {node.children!.map((child) => (
            <TreeNode
              key={child.id}
              node={child}
              depth={depth + 1}
              selectedKB={selectedKB}
              onSelect={onSelect}
              onRename={onRename}
              onDelete={onDelete}
              onMove={onMove}
            />
          ))}
        </div>
      )}
    </div>
  );
};

export const KBPage: React.FC = () => {
  const [tree, setTree] = useState<KBNode[]>([]);
  const [selectedKB, setSelectedKB] = useState<string | null>(null);
  const [documents, setDocuments] = useState<Document[]>([]);
  const [selectedDocId, setSelectedDocId] = useState<string | null>(null);
  const [detail, setDetail] = useState<DocumentDetail | null>(null);
  const [uploading, setUploading] = useState(false);
  // v7-字段-8: drag-and-drop upload state
  const [dragOver, setDragOver] = useState(false);
  const dragDepthRef = useRef(0);
  const [search, setSearch] = useState('');
  const [keywordsDraft, setKeywordsDraft] = useState('');
  const [targetDocId, setTargetDocId] = useState('');
  const [relationType, setRelationType] = useState('reference');
  const [newFolderName, setNewFolderName] = useState('');
  const [showNewFolder, setShowNewFolder] = useState(false);
  const [deleteConfirm, setDeleteConfirm] = useState<{type: 'kb'|'doc', id: string} | null>(null);
  const toast = useToast();

  useEffect(() => { loadTree(); }, []);
  useEffect(() => { if (selectedKB) loadDocuments(selectedKB); }, [selectedKB]);
  useEffect(() => { if (selectedDocId) loadDetail(selectedDocId); else setDetail(null); }, [selectedDocId]);
  useEffect(() => { setKeywordsDraft(detail?.keywords?.join(', ') || ''); }, [detail]);

  const loadTree = async () => { setTree((await kbApi.getTree()).tree || []); };
  const loadDocuments = async (kbId: string) => {
    setDocuments(await kbApi.getDocuments(kbId));
    setSelectedDocId(null);
  };
  const loadDetail = async (docId: string) => { setDetail(await kbApi.getDocumentDetail(docId)); };

  const uploadFile = async (file: File) => {
    if (!selectedKB || !file) return;
    setUploading(true);
    try {
      await kbApi.uploadDocument(selectedKB, file);
      await loadDocuments(selectedKB);
      toast.success(`Uploaded ${file.name}`);
    } catch (e: any) {
      toast.error(e?.message || 'Upload failed');
    } finally { setUploading(false); }
  };
  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    await uploadFile(file);
    // Reset the input so re-selecting the same file fires onChange again.
    e.target.value = '';
  };
  // v7-字段-8: drag-and-drop. We track enter/leave depth so child elements
  // bubbling up do not flicker the highlight off prematurely.
  const onDragEnter = (e: React.DragEvent) => {
    e.preventDefault();
    if (!e.dataTransfer.types.includes('Files')) return;
    dragDepthRef.current += 1;
    setDragOver(true);
  };
  const onDragLeave = (e: React.DragEvent) => {
    e.preventDefault();
    dragDepthRef.current = Math.max(0, dragDepthRef.current - 1);
    if (dragDepthRef.current === 0) setDragOver(false);
  };
  const onDragOver = (e: React.DragEvent) => {
    e.preventDefault();
    if (!e.dataTransfer.types.includes('Files')) return;
    e.dataTransfer.dropEffect = 'copy';
  };
  const onDrop = async (e: React.DragEvent) => {
    e.preventDefault();
    dragDepthRef.current = 0;
    setDragOver(false);
    if (!selectedKB) {
      toast.warning('Pick a knowledge base first, then drop files');
      return;
    }
    const files = Array.from(e.dataTransfer.files || []);
    if (files.length === 0) return;
    for (const f of files) {
      await uploadFile(f);
    }
  };

  const handleCreateFolder = async () => {
    if (!newFolderName.trim()) return;
    await kbApi.create(newFolderName.trim(), undefined, selectedKB || undefined);
    setNewFolderName('');
    setShowNewFolder(false);
    await loadTree();
  };

  const handleRename = async (id: string, name: string) => {
    try {
      await kbApi.rename(id, name);
      await loadTree();
      toast.success('Renamed');
    } catch (e: any) {
      await loadTree();
      toast.error(e?.message || 'Rename failed');
    }
  };

  const handleDelete = async (id: string) => {
    await kbApi.delete(id);
    if (selectedKB === id) setSelectedKB(null);
    await loadTree();
  };
  const confirmDeleteKB = (id: string) => setDeleteConfirm({ type: 'kb', id });

  const handleMove = async (id: string, parentId: string | null) => {
    try {
      await kbApi.move(id, parentId ?? undefined);
      await loadTree();
      toast.success('Moved');
    } catch (e: any) {
      await loadTree();
      toast.error(e?.message || 'Move failed');
    }
  };

  const handleSaveKeywords = async () => {
    if (!selectedDocId) return;
    await kbApi.updateKeywords(selectedDocId, keywordsDraft.split(',').map((k) => k.trim()).filter(Boolean));
    await loadDetail(selectedDocId);
  };

  const handleAddRelation = async () => {
    if (!selectedDocId || !targetDocId.trim()) return;
    await kbApi.addRelation(selectedDocId, targetDocId.trim(), relationType);
    setTargetDocId('');
    await loadDetail(selectedDocId);
  };

  const handleDeleteRelation = async (relationId: string) => {
    await kbApi.deleteRelation(relationId);
    if (selectedDocId) await loadDetail(selectedDocId);
  };

  const handleReprocess = async () => {
    if (!selectedDocId) return;
    await kbApi.reprocessDocument(selectedDocId);
    await loadDetail(selectedDocId);
  };

  const handleDeleteDocument = async () => {
    if (!selectedDocId || !selectedKB) return;
    await kbApi.deleteDocument(selectedDocId);
    setSelectedDocId(null);
    await loadDocuments(selectedKB);
  };
  const confirmDeleteDoc = () => {
    if (selectedDocId) setDeleteConfirm({ type: 'doc', id: selectedDocId });
  };

  const filteredDocs = useMemo(() => {
    if (!search.trim()) return documents;
    return documents.filter((d) => d.title.toLowerCase().includes(search.toLowerCase()));
  }, [documents, search]);

  const formatFileSize = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  return (
    <div className="flex h-full" style={{ backgroundColor: 'var(--bg-primary)' }}>
      {/* Left sidebar - Tree */}
      <aside
        className="w-80 border-r flex flex-col"
        style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-secondary)' }}
      >
        <div className="flex items-center justify-between border-b px-4 py-3" style={{ borderColor: 'var(--border-subtle)' }}>
          <div className="flex items-center gap-2 text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
            <BookOpen size={16} /> Knowledge Base
          </div>
          <div className="flex items-center gap-1">
            <button
              className="btn-ghost p-1.5"
              onClick={() => setShowNewFolder(!showNewFolder)}
              title="New folder"
              aria-label="New folder"
            >
              <FolderPlus size={15} />
            </button>
            <button className="btn-ghost p-1.5" onClick={loadTree} title="Refresh tree" aria-label="Refresh knowledge base tree">
              <RefreshCcw size={15} />
            </button>
          </div>
        </div>

        {/* New folder input */}
        {showNewFolder && (
          <div className="border-b px-3 py-2" style={{ borderColor: 'var(--border-subtle)' }}>
            <div className="flex gap-1.5">
              <input aria-label="Folder name"
                className="input-field py-1.5 text-xs flex-1"
                placeholder="Folder name"
                value={newFolderName}
                onChange={(e) => setNewFolderName(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter') handleCreateFolder(); }}
                autoFocus
              />
              <button className="btn-ghost p-1.5" onClick={handleCreateFolder} style={{ color: '#4ade80' }}>
                <Check size={14} />
              </button>
              <button className="btn-ghost p-1.5" onClick={() => setShowNewFolder(false)}>
                <X size={14} />
              </button>
            </div>
          </div>
        )}

        {/* Tree */}
        <div className="flex-1 overflow-auto p-2">
          {tree.map((node) => (
            <TreeNode
              key={node.id}
              node={node}
              depth={0}
              selectedKB={selectedKB}
              onSelect={setSelectedKB}
              onRename={handleRename}
              onDelete={confirmDeleteKB}
              onMove={handleMove}
            />
          ))}
          {tree.length === 0 && (
            <div className="py-8 text-center text-sm" style={{ color: 'var(--text-tertiary)' }}>
              No knowledge bases yet. Create a folder to get started.
            </div>
          )}
        </div>
      </aside>

      {/* Main content - Documents (v7-字段-8: drop zone covers entire main pane) */}
      <main
        className="relative flex flex-1 flex-col overflow-hidden"
        onDragEnter={onDragEnter}
        onDragLeave={onDragLeave}
        onDragOver={onDragOver}
        onDrop={onDrop}
      >
        {dragOver && (
          <div
            className="pointer-events-none absolute inset-2 z-20 flex items-center justify-center rounded-2xl border-2 border-dashed"
            style={{
              borderColor: 'var(--accent)',
              backgroundColor: 'rgba(99, 102, 241, 0.08)',
              backdropFilter: 'blur(2px)',
            }}
            role="status"
            aria-live="polite"
          >
            <div className="flex flex-col items-center gap-2 text-sm font-medium" style={{ color: 'var(--accent)' }}>
              <FileUp size={28} />
              <div>Drop to upload into {tree.find((n) => n.id === selectedKB)?.name || 'this KB'}</div>
            </div>
          </div>
        )}
        <div className="header-bar">
          <div className="flex items-center gap-3 flex-1">
            <div className="relative flex-1 max-w-md">
              <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2" style={{ color: 'var(--text-tertiary)' }} />
              <input aria-label="Search documents..."
                className="input-field pl-8 py-2 text-sm"
                placeholder="Search documents..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </div>
          </div>
          <div className="flex items-center gap-2">
            <label className="btn-secondary cursor-pointer text-sm">
              <Upload size={15} />
              {uploading ? 'Uploading...' : 'Upload'}
              <input type="file" className="hidden" onChange={handleUpload} disabled={!selectedKB || uploading} />
            </label>
          </div>
        </div>

        <div className="flex-1 overflow-auto">
          <table className="w-full text-left text-sm">
            <thead style={{ backgroundColor: 'var(--bg-tertiary)' }}>
              <tr>
                <th className="px-4 py-2.5 text-xs font-medium" style={{ color: 'var(--text-tertiary)' }}>Title</th>
                <th className="px-4 py-2.5 text-xs font-medium w-24" style={{ color: 'var(--text-tertiary)' }}>Type</th>
                <th className="px-4 py-2.5 text-xs font-medium w-24" style={{ color: 'var(--text-tertiary)' }}>Size</th>
                <th className="px-4 py-2.5 text-xs font-medium w-24" style={{ color: 'var(--text-tertiary)' }}>Status</th>
                <th className="px-4 py-2.5 text-xs font-medium" style={{ color: 'var(--text-tertiary)' }}>Summary</th>
              </tr>
            </thead>
            <tbody>
              {filteredDocs.map((doc) => (
                <tr
                  key={doc.id}
                  className="border-t cursor-pointer transition-colors duration-100"
                  style={{
                    borderColor: 'var(--border-subtle)',
                    backgroundColor: selectedDocId === doc.id ? 'var(--accent-muted)' : 'transparent',
                  }}
                  onClick={() => setSelectedDocId(doc.id)}
                  onMouseEnter={(e) => { if (selectedDocId !== doc.id) e.currentTarget.style.backgroundColor = 'var(--bg-tertiary)'; }}
                  onMouseLeave={(e) => { if (selectedDocId !== doc.id) e.currentTarget.style.backgroundColor = 'transparent'; }}
                >
                  <td className="px-4 py-3 font-medium" style={{ color: 'var(--text-primary)' }}>{doc.title}</td>
                  <td className="px-4 py-3">
                    <span
                      className="rounded-lg px-2 py-0.5 text-xs"
                      style={{ backgroundColor: 'var(--bg-tertiary)', color: 'var(--text-secondary)' }}
                    >
                      {doc.file_type}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-xs" style={{ color: 'var(--text-tertiary)' }}>{formatFileSize(doc.file_size)}</td>
                  <td className="px-4 py-3">
                    <span
                      className="rounded-lg px-2 py-0.5 text-xs"
                      style={{
                        backgroundColor: doc.status === 'indexed' ? 'rgba(34,197,94,0.1)' : doc.status === 'error' ? 'rgba(239,68,68,0.1)' : 'rgba(234,179,8,0.1)',
                        color: doc.status === 'indexed' ? '#4ade80' : doc.status === 'error' ? '#f87171' : '#facc15',
                      }}
                    >
                      {doc.status}
                    </span>
                  </td>
                  <td className="px-4 py-3 line-clamp-2 max-w-[320px] text-xs" style={{ color: 'var(--text-tertiary)' }}>
                    {doc.summary || '-'}
                  </td>
                </tr>
              ))}
              {filteredDocs.length === 0 && (
                <tr>
                  <td colSpan={5} className="px-4 py-12 text-center" style={{ color: 'var(--text-tertiary)' }}>
                    {selectedKB ? 'No documents found. Upload files to get started.' : 'Select a knowledge base node to view documents.'}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </main>

      {/* Right sidebar - Document detail */}
      <aside
        className="w-[380px] border-l flex flex-col"
        style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-secondary)' }}
      >
        {detail ? (
          <div className="flex-1 overflow-auto p-5 space-y-4 animate-panel-in">
            {/* Doc header */}
            <div>
              <div className="text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>{detail.title}</div>
              <div className="text-xs mt-0.5" style={{ color: 'var(--text-tertiary)' }}>
                {detail.file_type} · {formatFileSize(detail.file_size)} · {new Date(detail.created_at).toLocaleString()}
              </div>
              <div
                className="mt-2 rounded-xl border p-3 text-xs"
                style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'rgba(255,255,255,0.02)', color: 'var(--text-secondary)' }}
              >
                Chunks: {detail.chunk_count} · Status: {detail.status}
              </div>
            </div>

            {/* Summary */}
            <div className="rounded-xl border p-3" style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'rgba(255,255,255,0.02)' }}>
              <div className="text-xs font-semibold mb-1.5" style={{ color: 'var(--text-tertiary)' }}>Summary</div>
              <div className="text-sm leading-relaxed" style={{ color: 'var(--text-secondary)' }}>
                {detail.summary || 'No summary generated.'}
              </div>
            </div>

            {/* Keywords */}
            <div>
              <div className="text-xs font-semibold mb-1.5" style={{ color: 'var(--text-tertiary)' }}>Indexed keywords</div>
              <textarea
                aria-label="Document keywords (comma-separated)"
                className="input-field min-h-[80px] text-sm resize-y"
                value={keywordsDraft}
                onChange={(e) => setKeywordsDraft(e.target.value)}
              />
              <button className="btn-secondary mt-2 text-sm" onClick={handleSaveKeywords}>
                <Save size={14} /> Save keywords
              </button>
            </div>

            {/* Relations */}
            <div className="rounded-xl border p-3" style={{ borderColor: 'var(--border-subtle)' }}>
              <div className="flex items-center gap-1.5 text-xs font-semibold mb-2" style={{ color: 'var(--text-tertiary)' }}>
                <Link2 size={13} /> Relations
              </div>
              <div className="space-y-2 mb-3">
                {detail.relations.map((r) => (
                  <div
                    key={r.id}
                    className="flex items-center justify-between rounded-lg border p-2"
                    style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'rgba(255,255,255,0.02)' }}
                  >
                    <div className="min-w-0 pr-2">
                      <div className="truncate text-xs font-medium" style={{ color: 'var(--text-primary)' }}>
                        {r.related_title || r.related_doc_id}
                      </div>
                      <div className="text-[11px] mt-0.5" style={{ color: 'var(--text-tertiary)' }}>
                        {r.relation_type} · {(r.keywords || []).slice(0, 3).join(', ')}
                      </div>
                    </div>
                    <button
                      className="btn-ghost p-1"
                      onClick={() => handleDeleteRelation(r.id)}
                      style={{ color: 'var(--error)' }}
                    >
                      <Trash2 size={13} />
                    </button>
                  </div>
                ))}
                {detail.relations.length === 0 && (
                  <div className="text-xs py-2" style={{ color: 'var(--text-tertiary)' }}>No relations yet.</div>
                )}
              </div>
              <div className="space-y-2">
                <input aria-label="Target document ID"
                  className="input-field text-sm"
                  placeholder="Target document ID"
                  value={targetDocId}
                  onChange={(e) => setTargetDocId(e.target.value)}
                />
                <select
                  className="input-field text-sm"
                  value={relationType}
                  onChange={(e) => setRelationType(e.target.value)}
                >
                  <option value="reference">reference</option>
                  <option value="keyword">keyword</option>
                  <option value="similar">similar</option>
                </select>
                <button className="btn-primary w-full text-sm" onClick={handleAddRelation}>
                  Create relation
                </button>
              </div>
            </div>

            {/* Actions */}
            <div className="space-y-2">
              <button
                className="btn-secondary w-full text-sm"
                onClick={handleReprocess}
              >
                <RefreshCcw size={14} /> Reindex document
              </button>
              <button
                className="w-full inline-flex items-center justify-center gap-2 rounded-xl border px-4 py-2.5 text-sm font-medium transition-colors"
                style={{ borderColor: 'rgba(239,68,68,0.3)', color: '#f87171', backgroundColor: 'rgba(239,68,68,0.05)' }}
                onClick={confirmDeleteDoc}
              >
                <Trash2 size={14} /> Delete document
              </button>
            </div>
          </div>
        ) : (
          <div className="flex flex-1 flex-col items-center justify-center animate-soft-in">
            <div
              className="mb-4 rounded-2xl border p-4"
              style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-tertiary)' }}
            >
              <BookOpen size={32} style={{ color: 'var(--text-tertiary)' }} />
            </div>
            <div className="text-sm" style={{ color: 'var(--text-tertiary)' }}>
              Select a document to manage indexing, keywords, and relations.
            </div>
          </div>
        )}
      </aside>

      <ConfirmModal
        open={deleteConfirm !== null}
        onClose={() => setDeleteConfirm(null)}
        onConfirm={async () => {
          if (!deleteConfirm) return;
          if (deleteConfirm.type === 'kb') await handleDelete(deleteConfirm.id);
          else await handleDeleteDocument();
          setDeleteConfirm(null);
        }}
        title={deleteConfirm?.type === 'doc' ? 'Delete document' : 'Delete KB node'}
        description={
          deleteConfirm?.type === 'doc'
            ? 'This will permanently remove the document and all its indexed chunks and relations.'
            : 'This will permanently remove the node and all its documents and subfolders.'
        }
        confirmText="Delete"
        variant="danger"
      />
    </div>
  );
};