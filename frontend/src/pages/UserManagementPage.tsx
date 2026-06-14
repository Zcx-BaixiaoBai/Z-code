import React, { useEffect, useState } from 'react';
import { Shield, Users, Plus, Save, RefreshCcw, Check } from 'lucide-react';
import { authApi } from '../services/api';
import { useToast } from '../components/Toast';
import { ConfirmModal, Modal } from '../components/Modal';

interface Identity {
  id: string;
  name: string;
  description?: string;
  user_count?: number;
}

interface Permission {
  id: string;
  resource_type: string;
  resource_id?: string;
  actions: string[];
}

const permissionResources = [
  { type: 'kb', label: 'Knowledge Base', desc: 'Access to KB management and documents' },
  { type: 'skill', label: 'Skills', desc: 'Access to skill execution and configuration' },
  { type: 'mcp', label: 'MCP', desc: 'Access to MCP server connections' },
  { type: 'plugin', label: 'Plugins', desc: 'Access to plugin management' },
  { type: 'model', label: 'Model Config', desc: 'Access to model endpoint configuration' },
  { type: 'token', label: 'Token Quotas', desc: 'Access to token usage limits' },
];

export const UserManagementPage: React.FC = () => {
  const [identities, setIdentities] = useState<Identity[]>([]);
  const [selectedIdentity, setSelectedIdentity] = useState<Identity | null>(null);
  const [permissions, setPermissions] = useState<Permission[]>([]);
  const [users, setUsers] = useState<any[]>([]);
  const [newIdentityName, setNewIdentityName] = useState('');
  const [newIdentityDesc, setNewIdentityDesc] = useState('');
  const [newUsername, setNewUsername] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [displayName, setDisplayName] = useState('');
  // Explicit identity picker for the Create User form (decoupled from the
  // sidebar selection). Defaults to the identity the current operator belongs
  // to so the most common flow (admin adds a teammate to their own team) still
  // works in one click.
  const [chosenIdentityId, setChosenIdentityId] = useState<string>('');
  const [selfAssignPending, setSelfAssignPending] = useState<null | {
    username: string; password: string; displayName: string; identityId: string;
  }>(null);
  // v5-??-4 fix: explicit confirmation modal for Identity creation
  // (the previous version called the API directly with no warning).
  const [identityCreatePending, setIdentityCreatePending] = useState<null | {
    name: string; description: string | undefined;
  }>(null);
  const [creatingIdentity, setCreatingIdentity] = useState(false);
  const [creating, setCreating] = useState(false);

  // v7-字段-2/3/4/5: per-user edit modal (is_active / token_limit / reset pw / delete+transfer).
  const [editingUser, setEditingUser] = useState<any | null>(null);
  const [editIsActive, setEditIsActive] = useState(true);
  const [editTokenLimit, setEditTokenLimit] = useState<string>('0');
  const [savingUser, setSavingUser] = useState(false);
  // Reset-password modal
  const [resetPwUser, setResetPwUser] = useState<any | null>(null);
  const [resetPwMode, setResetPwMode] = useState<'generated' | 'custom'>('generated');
  const [resetPwValue, setResetPwValue] = useState('');
  const [resetPwResult, setResetPwResult] = useState<string | null>(null);
  const [resettingPw, setResettingPw] = useState(false);
  // Delete-user modal
  const [deleteUserPending, setDeleteUserPending] = useState<any | null>(null);
  const [transferToId, setTransferToId] = useState<string>('');
  const [deletingUser, setDeletingUser] = useState(false);
  const [userActionLoading, setUserActionLoading] = useState<string | null>(null);

  // Identity of the currently logged-in operator (for self-assign detection)
  const [operatorIdentityId, setOperatorIdentityId] = useState<string>('');
  const toast = useToast();

  useEffect(() => {
    try {
      const u = JSON.parse(localStorage.getItem('user') || 'null');
      if (u && (u.identity_id || u.identityId)) {
        setOperatorIdentityId(String(u.identity_id || u.identityId));
        // Pre-select the operator own identity in the new-user picker.
        setChosenIdentityId(String(u.identity_id || u.identityId));
      }
    } catch {}
  }, []);

  useEffect(() => { loadIdentities(); loadUsers(); }, []);
  useEffect(() => {
    if (selectedIdentity) loadPermissions(selectedIdentity.id);
    else setPermissions([]);
  }, [selectedIdentity]);

  const loadIdentities = async () => { setIdentities((await authApi.listIdentities()) || []); };
  const loadPermissions = async (identityId: string) => { setPermissions((await authApi.getIdentityPermissions(identityId)) || []); };
  const loadUsers = async () => { setUsers((await authApi.listUsers()) || []); };

  

  const handleCreateIdentity = async () => {
    if (!newIdentityName.trim()) return;
    // v5-??-4 fix: gate the destructive-ish operation behind a confirm modal
    setIdentityCreatePending({
      name: newIdentityName.trim(),
      description: newIdentityDesc.trim() || undefined,
    });
  };

  const doCreateIdentity = async (payload: { name: string; description?: string }) => {
    setCreatingIdentity(true);
    try {
      await authApi.createIdentity(payload.name, payload.description);
      setNewIdentityName(''); setNewIdentityDesc('');
      await loadIdentities();
      toast.success('Identity created');
    } catch (e: any) {
      toast.error(e?.message || 'Create identity failed');
    } finally {
      setCreatingIdentity(false);
      setIdentityCreatePending(null);
    }
  };

  const handleCreateUser = async () => {
    if (!newUsername.trim() || !newPassword.trim()) return;
    const username = newUsername.trim();
    const password = newPassword.trim();
    const dn = displayName.trim();
    const identityId = chosenIdentityId || selectedIdentity?.id || '';
    if (!identityId) {
      toast.error('Pick an identity for the new account');
      return;
    }
    // Self-assign: the new user will land in the same identity the current
    // operator belongs to. Show an explicit confirmation so the admin does
    // not accidentally grant their own permission set to a stranger.
    if (operatorIdentityId && identityId === operatorIdentityId) {
      setSelfAssignPending({ username, password, displayName: dn, identityId });
      return;
    }
    await doCreateUser({ username, password, displayName: dn, identityId });
  };

  const doCreateUser = async (payload: { username: string; password: string; displayName: string; identityId: string }) => {
    setCreating(true);
    try {
      await authApi.createUser({
        username: payload.username,
        password: payload.password,
        display_name: payload.displayName || undefined,
        identity_id: payload.identityId,
      });
      setNewUsername(''); setNewPassword(''); setDisplayName('');
      await loadUsers();
      toast.success('User created');
    } catch (e: any) {
      toast.error(e?.message || 'Create user failed');
    } finally {
      setCreating(false);
      setSelfAssignPending(null);
    }
  };

  const handleTogglePermission = async (resourceType: string, action: string) => {
    if (!selectedIdentity) return;
    const existing = permissions.find((p) => p.resource_type === resourceType);
    const current = new Set<string>(existing?.actions || []);
    if (current.has(action)) current.delete(action); else current.add(action);
    await authApi.setPermission(selectedIdentity.id, resourceType, Array.from(current));
    await loadPermissions(selectedIdentity.id);
  };

  const hasAction = (resourceType: string, action: string) =>
    permissions.some((p) => p.resource_type === resourceType && p.actions?.includes(action));

  // ---- v7-字段-2/3/4/5: per-user CRUD actions ----
  const openUserEdit = (u: any) => {
    setEditingUser(u);
    setEditIsActive(u.is_active === '1' || u.is_active === true);
    setEditTokenLimit(String(u.token_limit ?? 0));
  };
  const saveUserEdit = async () => {
    if (!editingUser) return;
    setSavingUser(true);
    try {
      const limitNum = Number(editTokenLimit);
      await authApi.updateUser(editingUser.id, {
        is_active: editIsActive,
        token_limit: Number.isFinite(limitNum) && limitNum >= 0 ? limitNum : 0,
      });
      toast.success('User updated');
      setEditingUser(null);
      await loadUsers();
    } catch (e: any) {
      toast.error(e?.message || 'Update failed');
    } finally { setSavingUser(false); }
  };
  const toggleUserActive = async (u: any) => {
    setUserActionLoading('toggle:' + u.id);
    try {
      const next = !(u.is_active === '1' || u.is_active === true);
      await authApi.updateUser(u.id, { is_active: next });
      toast.success(next ? 'User enabled' : 'User disabled');
      await loadUsers();
    } catch (e: any) {
      toast.error(e?.message || 'Toggle failed');
    } finally { setUserActionLoading(null); }
  };
  const openResetPw = (u: any) => {
    setResetPwUser(u);
    setResetPwMode('generated');
    setResetPwValue('');
    setResetPwResult(null);
  };
  const submitResetPw = async () => {
    if (!resetPwUser) return;
    setResettingPw(true);
    try {
      const payload: any = { generated: resetPwMode === 'generated' };
      if (resetPwMode === 'custom') {
        if (!resetPwValue || resetPwValue.length < 8) {
          toast.error('Password must be at least 8 characters');
          setResettingPw(false);
          return;
        }
        payload.new_password = resetPwValue;
      }
      const res: any = await authApi.resetPassword(resetPwUser.id, payload);
      if (res?.new_password) {
        setResetPwResult(res.new_password);
        toast.success('Password reset. Copy it now — it will not be shown again.');
      } else {
        toast.success('Password reset');
        setResetPwUser(null);
      }
    } catch (e: any) {
      toast.error(e?.message || 'Reset failed');
    } finally { setResettingPw(false); }
  };
  const openDeleteUser = (u: any) => {
    setDeleteUserPending(u);
    setTransferToId('');
  };
  const submitDeleteUser = async () => {
    if (!deleteUserPending) return;
    setDeletingUser(true);
    try {
      await authApi.deleteUser(deleteUserPending.id, {
        transfer_to: transferToId || undefined,
        force: !transferToId,
      });
      toast.success(transferToId ? 'User deleted and ownership transferred' : 'User deleted');
      setDeleteUserPending(null);
      setTransferToId('');
      await loadUsers();
    } catch (e: any) {
      // 409 is "owns stuff, need transfer_to or force"; let the admin re-pick.
      const msg = e?.message || 'Delete failed';
      toast.error(msg);
    } finally { setDeletingUser(false); }
  };
  const copyText = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      toast.success('Copied to clipboard');
    } catch {
      toast.error('Copy failed');
    }
  };

  return (
    <div className="flex h-full" style={{ backgroundColor: 'var(--bg-primary)' }}>
      {/* Left sidebar - Identities */}
      <aside
        className="w-80 border-r flex flex-col"
        style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-secondary)' }}
      >
        <div className="flex items-center justify-between border-b px-4 py-3" style={{ borderColor: 'var(--border-subtle)' }}>
          <div className="flex items-center gap-2 text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
            <Shield size={16} /> Identities
          </div>
          <button onClick={loadIdentities} className="btn-ghost p-1.5" title="Refresh identities" aria-label="Refresh identities list">
            <RefreshCcw size={15} />
          </button>
        </div>
        <div className="flex-1 overflow-auto space-y-3 p-3">
          {/* Create identity form */}
          <div className="rounded-xl border p-3" style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'rgba(255,255,255,0.02)' }}>
            <div className="mb-2 text-xs font-semibold" style={{ color: 'var(--text-tertiary)' }}>Create identity</div>
            <input aria-label="Identity name"
              className="input-field mb-2 text-sm"
              placeholder="Identity name"
              value={newIdentityName}
              onChange={(e) => setNewIdentityName(e.target.value)}
            />
            <input aria-label="Description (optional)"
              className="input-field mb-2 text-sm"
              placeholder="Description (optional)"
              value={newIdentityDesc}
              onChange={(e) => setNewIdentityDesc(e.target.value)}
            />
            <button className="btn-primary w-full justify-center text-sm" onClick={handleCreateIdentity}>
              <Plus size={15} /> Create
            </button>
          </div>

          {/* Identity list */}
          <div className="space-y-1">
            {identities.map((identity) => (
              <button
                key={identity.id}
                className={`w-full flex items-center justify-between rounded-xl px-3 py-2.5 text-left text-sm transition-colors duration-150 ${
                  selectedIdentity?.id === identity.id ? 'nav-item-active' : ''
                }`}
                style={{
                  color: selectedIdentity?.id === identity.id ? 'var(--text-primary)' : 'var(--text-secondary)',
                }}
                onClick={() => setSelectedIdentity(identity)}
                onMouseEnter={(e) => { if (selectedIdentity?.id !== identity.id) e.currentTarget.style.backgroundColor = 'var(--bg-tertiary)'; }}
                onMouseLeave={(e) => { if (selectedIdentity?.id !== identity.id) e.currentTarget.style.backgroundColor = 'transparent'; }}
              >
                <div className="truncate font-medium">{identity.name}</div>
                <div className="text-xs" style={{ color: 'var(--text-tertiary)' }}>{identity.user_count ?? 0}</div>
              </button>
            ))}
          </div>
        </div>
      </aside>

      {/* Main content */}
      <main className="flex-1 overflow-auto p-6">
        <header className="header-bar">
          <div className="flex items-center gap-3">
            <div className="rounded-xl border p-2" style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-tertiary)' }}>
              <Users size={18} style={{ color: 'var(--accent)' }} />
            </div>
            <div>
              <div className="text-base font-semibold" style={{ color: 'var(--text-primary)' }}>Identities &amp; users</div>
              <div className="text-xs" style={{ color: 'var(--text-tertiary)' }}>Manage who can do what, and reset credentials.</div>
            </div>
          </div>
        </header>



        {selectedIdentity ? (
          <div className="space-y-6 animate-soft-in">
            {/* Identity header */}
            <div>
              <div className="text-lg font-semibold" style={{ color: 'var(--text-primary)' }}>{selectedIdentity.name}</div>
              <div className="text-sm" style={{ color: 'var(--text-tertiary)' }}>{selectedIdentity.description || 'No description'}</div>
            </div>

            {/* Permissions */}
            <section className="surface p-5">
              <h2 className="mb-1 text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>Permissions by resource</h2>
              <p className="mb-4 text-xs" style={{ color: 'var(--text-tertiary)' }}>
                Grant read / write / manage per resource type. Permissions travel with the identity, not the individual account.
              </p>
              <div className="space-y-3">
                {permissionResources.map((res) => (
                  <div
                    key={res.type}
                    className="flex flex-wrap items-center justify-between gap-3 rounded-xl border p-4"
                    style={{ borderColor: 'var(--border-subtle)' }}
                  >
                    <div>
                      <div className="text-sm font-medium" style={{ color: 'var(--text-primary)' }}>{res.label}</div>
                      <div className="text-xs" style={{ color: 'var(--text-tertiary)' }}>{res.desc}</div>
                    </div>
                    <div className="flex gap-1.5">
                      {['read', 'write', 'manage'].map((action) => {
                        const active = hasAction(res.type, action);
                        return (
                          <button
                            key={action}
                            className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors duration-150 ${
                              active ? 'text-white' : ''
                            }`}
                            style={{
                              backgroundColor: active ? 'rgba(34,197,94,0.2)' : 'var(--bg-tertiary)',
                              color: active ? '#4ade80' : 'var(--text-tertiary)',
                              border: `1px solid ${active ? 'rgba(34,197,94,0.3)' : 'var(--border-subtle)'}`,
                            }}
                            onClick={() => handleTogglePermission(res.type, action)}
                          >
                            {action}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                ))}
              </div>
            </section>

            {/* Account assignment */}
            <section className="surface p-5">
              <h2 className="mb-1 flex items-center gap-2 text-sm font-semibold" style={{ color: 'var(--text-primary)' }}>
                <Users size={16} /> Assign account to identity
              </h2>
              <p className="mb-4 text-xs" style={{ color: 'var(--text-tertiary)' }}>
                Create an account and bind it to the selected identity. The account inherits the identity's permission set.
              </p>
              <div className="mb-3 grid gap-2 md:grid-cols-4">
                <input aria-label="Username" className="input-field text-sm" placeholder="Username" value={newUsername} onChange={(e) => setNewUsername(e.target.value)} />
                <input aria-label="Password" type="password" className="input-field text-sm" placeholder="Password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} />
                <input aria-label="Display name (max 64)" className="input-field text-sm" placeholder="Display name (max 64)" value={displayName} onChange={(e) => setDisplayName(e.target.value)} maxLength={64} />
                <select
                  className="input-field text-sm"
                  value={chosenIdentityId}
                  onChange={(e) => setChosenIdentityId(e.target.value)}
                  style={{ cursor: 'pointer' }}
                  title="Identity"
                >
                  <option value="" disabled>Identity…</option>
                  {identities.map((i) => (
                    <option key={i.id} value={i.id}>{i.name}</option>
                  ))}
                </select>
              </div>
              <button
                className="btn-primary"
                onClick={handleCreateUser}
                disabled={!newUsername.trim() || !newPassword.trim() || !chosenIdentityId || creating}
              >
                <Save size={15} />
                {creating ? ' Creating...' : ' Create user under '}
                {!creating && (identities.find((i) => i.id === chosenIdentityId)?.name || selectedIdentity.name)}
              </button>

              {/* Users table */}
              <div className="mt-4 overflow-hidden rounded-xl border" style={{ borderColor: 'var(--border-subtle)' }}>
                <table className="w-full text-left text-sm">
                  <thead style={{ backgroundColor: 'var(--bg-tertiary)' }}>
                    <tr>
                      <th className="px-4 py-2.5 text-xs font-medium" style={{ color: 'var(--text-tertiary)' }}>Username</th>
                      <th className="px-4 py-2.5 text-xs font-medium" style={{ color: 'var(--text-tertiary)' }}>Display</th>
                      <th className="px-4 py-2.5 text-xs font-medium" style={{ color: 'var(--text-tertiary)' }}>Token quota</th>
                      <th className="px-4 py-2.5 text-xs font-medium" style={{ color: 'var(--text-tertiary)' }}>Status</th>
                      <th className="px-4 py-2.5 text-xs font-medium text-right" style={{ color: 'var(--text-tertiary)' }}>Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {users.filter((u) => u.identity_id === selectedIdentity.id).map((u) => {
                      const isActive = u.is_active === '1' || u.is_active === true;
                      const tokenLimit = Number(u.token_limit ?? 0);
                      const tokenUsed = Number(u.token_used ?? 0);
                      return (
                        <tr key={u.id} className="border-t" style={{ borderColor: 'var(--border-subtle)' }}>
                          <td className="px-4 py-2.5" style={{ color: 'var(--text-primary)' }}>{u.username}</td>
                          <td className="px-4 py-2.5" style={{ color: 'var(--text-secondary)' }}>{u.display_name}</td>
                          <td className="px-4 py-2.5 text-xs" style={{ color: 'var(--text-secondary)' }}>
                            {tokenLimit === 0 ? <span style={{ color: 'var(--text-tertiary)' }}>unlimited</span> : (
                              <span title={`Used ${tokenUsed.toLocaleString()} of ${tokenLimit.toLocaleString()}`}>
                                {tokenUsed.toLocaleString()} / {tokenLimit.toLocaleString()}
                              </span>
                            )}
                          </td>
                          <td className="px-4 py-2.5">
                            <button
                              className="rounded-lg px-2 py-0.5 text-xs"
                              style={{
                                backgroundColor: isActive ? 'rgba(34,197,94,0.1)' : 'rgba(239,68,68,0.1)',
                                color: isActive ? '#4ade80' : '#f87171',
                                border: '1px solid transparent',
                                cursor: 'pointer',
                              }}
                              title={isActive ? 'Click to disable' : 'Click to enable'}
                              onClick={() => toggleUserActive(u)}
                              disabled={userActionLoading === 'toggle:' + u.id}
                            >
                              {isActive ? 'active' : 'disabled'}
                            </button>
                          </td>
                          <td className="px-4 py-2.5">
                            <div className="flex items-center justify-end gap-1.5">
                              <button
                                className="btn-ghost px-2 py-1 text-[11px]"
                                onClick={() => openUserEdit(u)}
                                title="Edit quota / status"
                                aria-label={`Edit ${u.username}`}
                              >
                                Edit
                              </button>
                              <button
                                className="btn-ghost px-2 py-1 text-[11px]"
                                onClick={() => openResetPw(u)}
                                title="Reset password"
                                aria-label={`Reset password for ${u.username}`}
                              >
                                Reset pw
                              </button>
                              <button
                                className="btn-ghost px-2 py-1 text-[11px]"
                                onClick={() => openDeleteUser(u)}
                                title="Delete user"
                                aria-label={`Delete ${u.username}`}
                                style={{ color: '#f87171' }}
                              >
                                Delete
                              </button>
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                    {users.filter((u) => u.identity_id === selectedIdentity.id).length === 0 && (
                      <tr>
                        <td colSpan={5} className="px-4 py-6 text-center text-sm" style={{ color: 'var(--text-tertiary)' }}>
                          No users assigned to this identity yet.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </section>
          </div>
        ) : (
          <div className="flex h-full flex-col items-center justify-center animate-soft-in">
            <div
              className="mb-4 rounded-2xl border p-4"
              style={{ borderColor: 'var(--border-subtle)', backgroundColor: 'var(--bg-secondary)' }}
            >
              <Shield size={32} style={{ color: 'var(--text-tertiary)' }} />
            </div>
            <div className="text-sm" style={{ color: 'var(--text-tertiary)' }}>
              Select an identity to configure resource permissions and account assignments.
            </div>
          </div>
        )}
      </main>

      <ConfirmModal
        open={!!selfAssignPending}
        onClose={() => setSelfAssignPending(null)}
        onConfirm={() => { if (selfAssignPending) doCreateUser(selfAssignPending); }}
        title="Assign to your own identity?"
        description={`This account will join the same identity you currently belong to and inherit its permission set (including manage). Continue?`}
        confirmText="Yes, assign"
        cancelText="Pick another identity"
        variant="primary"
        loading={creating}
      />
      {/* v7-字段-2/3: edit user (status + token quota) */}
      <Modal
        open={!!editingUser}
        onClose={() => setEditingUser(null)}
        title={editingUser ? `Edit ${editingUser.username}` : 'Edit user'}
        size="sm"
      >
        {editingUser && (
          <div className="space-y-4">
            <label className="flex items-center gap-2 text-sm" style={{ color: 'var(--text-primary)' }}>
              <input
                type="checkbox"
                checked={editIsActive}
                onChange={(e) => setEditIsActive(e.target.checked)}
                aria-label="Active toggle"
              />
              Account active
            </label>
            <div>
              <label htmlFor="tokenLimit" className="mb-1 block text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
                Token quota
              </label>
              <input
                id="tokenLimit"
                type="number"
                min={0}
                step={1000}
                className="input-field w-full"
                value={editTokenLimit}
                onChange={(e) => setEditTokenLimit(e.target.value)}
                aria-label="Token quota"
              />
              <div className="mt-1 text-[11px]" style={{ color: 'var(--text-tertiary)' }}>
                0 = unlimited. Tokens used this period: {(Number(editingUser.token_used) || 0).toLocaleString()}.
              </div>
            </div>
            <div className="modal-actions">
              <button className="btn-secondary" onClick={() => setEditingUser(null)} disabled={savingUser}>Cancel</button>
              <button className="btn-primary" onClick={saveUserEdit} disabled={savingUser}>
                {savingUser ? 'Saving...' : 'Save'}
              </button>
            </div>
          </div>
        )}
      </Modal>

      {/* v7-字段-4: reset password */}
      <Modal
        open={!!resetPwUser}
        onClose={() => { setResetPwUser(null); setResetPwResult(null); }}
        title={resetPwUser ? `Reset password for ${resetPwUser.username}` : 'Reset password'}
        size="sm"
      >
        {resetPwUser && (
          <div className="space-y-4">
            {resetPwResult ? (
              <>
                <div className="rounded-xl border p-3 text-sm" style={{ borderColor: 'rgba(34,197,94,0.3)', backgroundColor: 'rgba(34,197,94,0.05)' }}>
                  <div className="font-semibold" style={{ color: '#4ade80' }}>Password reset</div>
                  <div className="mt-1 font-mono text-base break-all" style={{ color: 'var(--text-primary)' }}>{resetPwResult}</div>
                  <div className="mt-1 text-[11px]" style={{ color: 'var(--text-tertiary)' }}>Copy it now — it will not be shown again.</div>
                </div>
                <div className="modal-actions">
                  <button className="btn-secondary" onClick={() => copyText(resetPwResult)}>Copy</button>
                  <button className="btn-primary" onClick={() => { setResetPwUser(null); setResetPwResult(null); }}>Done</button>
                </div>
              </>
            ) : (
              <>
                <div className="flex gap-2">
                  <button
                    className={'flex-1 rounded-lg px-3 py-2 text-sm transition-colors ' + (resetPwMode === 'generated' ? 'btn-primary' : 'btn-secondary')}
                    onClick={() => setResetPwMode('generated')}
                  >
                    Generate random
                  </button>
                  <button
                    className={'flex-1 rounded-lg px-3 py-2 text-sm transition-colors ' + (resetPwMode === 'custom' ? 'btn-primary' : 'btn-secondary')}
                    onClick={() => setResetPwMode('custom')}
                  >
                    Set manually
                  </button>
                </div>
                {resetPwMode === 'custom' && (
                  <div>
                    <label htmlFor="resetPw" className="mb-1 block text-sm font-medium" style={{ color: 'var(--text-primary)' }}>New password</label>
                    <input
                      id="resetPw"
                      type="text"
                      className="input-field w-full font-mono"
                      placeholder="At least 8 characters"
                      value={resetPwValue}
                      onChange={(e) => setResetPwValue(e.target.value)}
                      aria-label="New password"
                    />
                  </div>
                )}
                <div className="modal-actions">
                  <button className="btn-secondary" onClick={() => setResetPwUser(null)} disabled={resettingPw}>Cancel</button>
                  <button className="btn-primary" onClick={submitResetPw} disabled={resettingPw}>
                    {resettingPw ? 'Resetting...' : 'Reset password'}
                  </button>
                </div>
              </>
            )}
          </div>
        )}
      </Modal>

      {/* v7-字段-5: delete user, optionally transfer ownership */}
      <ConfirmModal
        open={!!deleteUserPending}
        onClose={() => { setDeleteUserPending(null); setTransferToId(''); }}
        onConfirm={submitDeleteUser}
        title={deleteUserPending ? `Delete ${deleteUserPending.username}?` : 'Delete user?'}
        description="Picking a target reassigns their KB nodes and QA history to that user. Force-delete removes the account even if they own things (use only for empty accounts)."
        confirmText={deletingUser ? 'Deleting...' : 'Delete user'}
        cancelText="Cancel"
        variant="danger"
        loading={deletingUser}
      >
        {deleteUserPending && (
          <div className="mt-3">
            <label htmlFor="transferTo" className="mb-1 block text-sm font-medium" style={{ color: 'var(--text-primary)' }}>
              Transfer KBs and history to
            </label>
            <select
              id="transferTo"
              className="input-field w-full"
              value={transferToId}
              onChange={(e) => setTransferToId(e.target.value)}
              aria-label="Transfer target user"
            >
              <option value="">(Force-delete without transfer)</option>
              {users
                .filter((x) => x.id !== deleteUserPending.id)
                .map((x) => (
                  <option key={x.id} value={x.id}>{x.username} ({x.display_name || 'no display'})</option>
                ))}
            </select>
            <div className="mt-1 text-[11px]" style={{ color: 'var(--text-tertiary)' }}>
              Leaving empty = force-delete; pick a user to reassign ownership of KBs and history first.
            </div>
          </div>
        )}
      </ConfirmModal>

      <ConfirmModal
        open={!!identityCreatePending}
        onClose={() => setIdentityCreatePending(null)}
        onConfirm={() => { if (identityCreatePending) doCreateIdentity(identityCreatePending); }}
        title={`Create identity "${identityCreatePending?.name || ''}"?`}
        description={`A new identity gets its own permission set. Users added to it will inherit those permissions. Identity creation cannot be undone without explicit cleanup of all assigned users.`}
        confirmText="Create identity"
        cancelText="Cancel"
        variant="primary"
        loading={creatingIdentity}
      />
    </div>
  );
};

