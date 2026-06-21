const BASE_URL = import.meta.env.VITE_API_URL || '';  // empty -> same-origin -> vite proxy in dev, nginx in prod

class ApiClient {
  private token: string | null = null;

  setToken(token: string) {
    this.token = token;
    localStorage.setItem('token', token);
  }

  getToken(): string | null {
    if (!this.token) this.token = localStorage.getItem('token');
    return this.token;
  }

  clearToken() {
    this.token = null;
    localStorage.removeItem('token');
  }

  async request(endpoint: string, options: RequestInit = {}) {
    const token = this.getToken();
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
      ...((options.headers as Record<string, string>) || {}),
    };
    if (token) headers['Authorization'] = `Bearer ${token}`;

    // v7-??????-1: always send the httpOnly cookie too. `credentials: 'include'`
    // is required so the browser attaches cookies for cross-origin requests
    // (Vite dev on :3000 -> FastAPI on :8000 is cross-origin).
    const response = await fetch(`${BASE_URL}${endpoint}`, {
      ...options,
      headers,
      credentials: 'include',
    });
    if (response.status === 401) {
      this.clearToken();
      // v13-fix: try to surface the server's error message (e.g. 'Invalid
      // username or password') instead of the generic 'Unauthorized'.
      let detail = 'Unauthorized';
      try {
        const body = await response.clone().json();
        if (body && body.detail) detail = String(body.detail);
      } catch { /* response not JSON, keep generic message */ }
      // Only force-redirect to /login if we are NOT already there -- otherwise
      // the redirect kills the page state and the LoginPage cannot show the
      // error message we just extracted.
      const path = window.location.pathname;
      if (path !== '/login' && path !== '/register') {
        window.location.href = '/login';
      }
      throw new Error(detail);
    }
    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Request failed' }));
      throw new Error(error.detail || 'Request failed');
    }
    return response.json();
  }

  async get(endpoint: string) { return this.request(endpoint); }
  async post(endpoint: string, data?: any) { return this.request(endpoint, { method: 'POST', body: data ? JSON.stringify(data) : undefined }); }
  async put(endpoint: string, data?: any) { return this.request(endpoint, { method: 'PUT', body: data ? JSON.stringify(data) : undefined }); }
  async delete(endpoint: string) { return this.request(endpoint, { method: 'DELETE' }); }
  async patch(endpoint: string, data?: any) { return this.request(endpoint, { method: 'PATCH', body: data ? JSON.stringify(data) : undefined }); }

  async upload(endpoint: string, file: File) {
    const token = this.getToken();
    const formData = new FormData();
    formData.append('file', file);
    const response = await fetch(`${BASE_URL}${endpoint}`, {
      method: 'POST',
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      credentials: 'include',
      body: formData,
    });
    if (!response.ok) throw new Error('Upload failed');
    return response.json();
  }
}

const client = new ApiClient();

export const authApi = {
  login: (username: string, password: string) => client.post('/api/v1/auth/login?set_cookie=true', { username, password }),
  logout: () => client.post('/api/v1/auth/logout', {}),
  register: (data: { username: string; password: string; display_name?: string; identity_id?: string }) => client.post('/api/v1/auth/register', data),
  getMe: () => client.get('/api/v1/auth/me'),
  createUser: (data: { username: string; password: string; display_name?: string; identity_id?: string }) => client.post('/api/v1/auth/users', data),
  listUsers: () => client.get('/api/v1/auth/users'),
  createIdentity: (name: string, description?: string) => client.post('/api/v1/auth/identities', { name, description }),
  listIdentities: () => client.get('/api/v1/auth/identities'),
  setPermission: (identityId: string, resourceType: string, actions: string[], resourceId?: string) =>
    client.post(`/api/v1/auth/identities/${identityId}/permissions`, { resource_type: resourceType, actions, resource_id: resourceId }),
  getIdentityPermissions: (identityId: string) => client.get(`/api/v1/auth/identities/${identityId}/permissions`),
  // v7-??????-2/3: toggle user is_active / set token_limit
  updateUser: (userId: string, data: { is_active?: boolean; token_limit?: number }) => client.request(`/api/v1/auth/users/${userId}`, { method: 'PATCH', body: JSON.stringify(data) }),
  // v7-??????-4: reset a user's password (admin only). Returns the new password when generated=true.
  resetPassword: (userId: string, data: { new_password?: string; generated?: boolean } = {}) =>
    client.request(`/api/v1/auth/users/${userId}/reset-password`, { method: 'POST', body: JSON.stringify(data) }),
  // v7-??????-5: delete a user, optionally transferring ownership of KBs/docs/QA history.
  deleteUser: (userId: string, opts: { transfer_to?: string; force?: boolean } = {}) => {
    const qs = new URLSearchParams();
    if (opts.transfer_to) qs.set('transfer_to', opts.transfer_to);
    if (opts.force) qs.set('force', 'true');
    const tail = qs.toString();
    return client.request(`/api/v1/auth/users/${userId}` + (tail ? `?${tail}` : ''), { method: 'DELETE' });
  },
};

export const qaApi = {
  ask: (question: string, kbId?: string) => client.post('/api/v1/qa/ask', { question, kb_id: kbId }),
  // v8-B10: streaming variant. Returns a StreamHandle; caller wires onEvent.
  askStream: (question: string, kbId?: string | null, token?: string | null) =>
    streamSSE('/api/v1/qa/ask/stream', { question, kb_id: kbId }, { onEvent: () => {} }, token),
  getHistory: () => client.get('/api/v1/qa/history'),
  feedback: (historyId: string, feedback: string) => client.post(`/api/v1/qa/history/${historyId}/feedback`, { feedback }),
};

export const kbApi = {
  create: (name: string, description?: string, parentId?: string) => client.post('/api/v1/kb/', { name, description, parent_id: parentId }),
  getTree: () => client.get('/api/v1/kb/tree'),
  move: (kbId: string, newParentId?: string) => client.put(`/api/v1/kb/${kbId}/move?new_parent_id=${newParentId || ''}`),
  rename: (kbId: string, newName: string) => client.put(`/api/v1/kb/${kbId}/rename?new_name=${encodeURIComponent(newName)}`),
  delete: (kbId: string) => client.delete(`/api/v1/kb/${kbId}`),
  uploadDocument: (kbId: string, file: File) => client.upload(`/api/v1/kb/${kbId}/upload`, file),
  getDocuments: (kbId: string) => client.get(`/api/v1/kb/${kbId}/documents`),
  getDocumentDetail: (docId: string) => client.get(`/api/v1/kb/documents/${docId}`),
  updateKeywords: (docId: string, keywords: string[]) => client.put(`/api/v1/kb/documents/${docId}/keywords`, { keywords }),
  addRelation: (docId: string, targetDocId: string, relationType: string, keywords?: string[]) =>
    client.post(`/api/v1/kb/documents/${docId}/relations`, { target_doc_id: targetDocId, relation_type: relationType, keywords }),
  deleteRelation: (relationId: string) => client.delete(`/api/v1/kb/relations/${relationId}`),
  getRelatedDocuments: (docId: string) => client.get(`/api/v1/kb/documents/${docId}/related`),
  search: (query: string, kbId?: string) => client.get(`/api/v1/kb/search?query=${encodeURIComponent(query)}&kb_id=${kbId || ''}`),
  deleteDocument: (docId: string) => client.delete(`/api/v1/kb/documents/${docId}`),
  reprocessDocument: (docId: string) => client.post(`/api/v1/kb/documents/${docId}/reprocess`),
};

export const workspaceApi = {
  getStatus: () => client.get('/api/v1/workspace/status'),
  updateGoal: (payload: { title?: string; status?: string; summary?: string }) => client.put('/api/v1/workspace/goal', payload),
  updatePlan: (payload: { current_step?: string; steps?: string[] }) => client.put('/api/v1/workspace/plan', payload),
  updateComputerUse: (payload: { status?: string; active_tools?: string[] }) => client.put('/api/v1/workspace/computer-use', payload),
  listFiles: (path?: string) => client.get(`/api/v1/workspace/files?path=${encodeURIComponent(path || '.')}`),
  probeCapabilities: (capabilities: string[]) =>
    client.post('/api/v1/workspace/capabilities/probe', { capabilities }),
  // v12-fix: Code tab preview. Returns {kind, content, ...} for text or base64 for binary.
  getFile: (path: string) => client.get(`/api/v1/workspace/file?path=${encodeURIComponent(path)}`),
};

export const terminalApi = {
  run: (command: string, cwd?: string, timeout_s = 10) =>
    client.post('/api/v1/workspace/terminal/run', { command, cwd, timeout_s }),
  buffer: (pid: string) => client.get(`/api/v1/workspace/terminal/buffer/${pid}`),
  kill: (pid: string) => client.post('/api/v1/workspace/terminal/kill', { pid }),
};

export const workSessionsApi = {
  list: () => client.get('/api/v1/work/sessions'),
  get: (id: string) => client.get(`/api/v1/work/sessions/${id}`),
  create: (title: string, initial_goal: string, session_id?: string) =>
    client.post('/api/v1/work/sessions', { title, initial_goal, session_id }),
  update: (id: string, body: { title?: string; initial_goal?: string }) =>
    client.request(`/api/v1/work/sessions/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
  remove: (id: string) => client.request(`/api/v1/work/sessions/${id}`, { method: 'DELETE' }),
};

export const settingsApi = {
  getSettings: () => client.get('/api/v1/settings'),
  updateOperator: (payload: { language?: string; theme?: string; notifications?: boolean; default_kb?: string | null; default_kb_name?: string | null }) => client.put('/api/v1/settings/operator', payload),
  updateAdmin: (payload: Record<string, unknown>) => client.put('/api/v1/settings/admin', payload),
  listProviders: () => client.get('/api/v1/settings/providers'),
  testModel: (payload: { provider?: string; baseUrl?: string; apiKeyEnv?: string; modelName?: string; modelId?: string }) =>
    client.post('/api/v1/settings/test-model', payload),
};

export default client;
export const workApi = {
  dispatch: (body: {
    question: string;
    goal?: boolean;
    plan?: boolean;
    computer_use?: boolean;
    model?: string;
    permissions?: string[];
    goal_title?: string;
  }) => client.post('/api/v1/work/dispatch', body),
  // v8-B10: streaming variant. Returns a StreamHandle; caller wires onEvent.
  dispatchStream: (body: {
    question: string;
    goal?: boolean;
    plan?: boolean;
    computer_use?: boolean;
    model?: string;
    permissions?: string[];
    goal_title?: string;
  }, token?: string | null) =>
    streamSSE('/api/v1/work/dispatch/stream', body, { onEvent: () => {} }, token),
  // v8-B12: history endpoints (per-user, persisted on backend)
  history: (limit = 50) => client.get('/api/v1/work/history?limit=' + limit),
  clearHistory: () => client.delete('/api/v1/work/history'),
  // v13: sessions endpoint (group history by goal_title for left sidebar)
  sessions: () => client.get('/api/v1/work/sessions'),
};



// v8-Gateway: admin-only model gateway endpoints. The backend has matching
// routes under /api/v1/gateway/* (see backend/app/routers/model_gateway_router.py).
export interface GatewayKeyword {
  id: string;
  name: string;
  description: string;
  patterns: string[];
  intercept: boolean;
  semantic: boolean;
  context_window: number;
  enabled: boolean;
  action: string;
  created_at: string | null;
  updated_at: string | null;
}

export interface GatewayKeywordStats extends GatewayKeyword {
  detection_count: number;
  exact_count: number;
  semantic_count: number;
  interception_count: number;
  interception_rate: number;
  last_detected_at: string | null;
}

export interface GatewayDetection {
  id: string;
  keyword_id: string;
  keyword_name: string;
  detection_type: 'exact' | 'semantic';
  intercepted: boolean;
  source: string;
  matched_text: string;
  context_excerpt: string;
  user_id: string | null;
  confidence: number;
  created_at: string | null;
}

export interface GatewayStatsResponse {
  summary: {
    keyword_count: number;
    total_detections: number;
    total_intercepted: number;
    total_semantic: number;
    overall_interception_rate: number;
  };
  keywords: GatewayKeywordStats[];
}

export const gatewayApi = {
  listKeywords: () => client.get('/api/v1/gateway/keywords'),
  createKeyword: (body: {
    name: string;
    description?: string;
    patterns: string[];
    intercept?: boolean;
    semantic?: boolean;
    context_window?: number;
    enabled?: boolean;
    action?: 'block' | 'warn' | 'redact' | 'audit';
  }) => client.post('/api/v1/gateway/keywords', body),
  updateKeyword: (id: string, body: Partial<{
    name: string;
    description: string;
    patterns: string[];
    intercept: boolean;
    semantic: boolean;
    context_window: number;
    enabled: boolean;
    action: string;
  }>) => client.patch(`/api/v1/gateway/keywords/${id}`, body),
  deleteKeyword: (id: string) => client.delete(`/api/v1/gateway/keywords/${id}`),
  toggleKeyword: (id: string) => client.post(`/api/v1/gateway/keywords/${id}/toggle`, {}),
  getStats: () => client.get('/api/v1/gateway/stats'),
  getDetections: (limit = 100) => client.get(`/api/v1/gateway/detections?limit=${limit}`),
  dryRunCheck: (text: string, source = 'settings.test', extraContext = '') =>
    client.post('/api/v1/gateway/check', { text, source, extra_context: extraContext }),
};

// v8-B10: streaming helpers. The backend emits `data: <json>\n\n` per
// chunk; we read the body with ReadableStream and call the onToken /
// onEvent / onDone callbacks as events arrive.
export interface StreamEvent {
  type: 'token' | 'done' | 'error' | 'meta';
  content?: string;
  answer?: string;
  confidence?: number;
  sources?: any[];
  plan_steps?: string[];
  tools?: string[];
  model?: string;
  history_id?: string;
  // error path
  code?: number;
  message?: string;
  reasons?: string[];
  detections?: any[];
}

export interface StreamHandle {
  abort: () => void;
  done: Promise<void>;
}

export function streamSSE(
  url: string,
  body: any,
  handlers: {
    onEvent: (ev: StreamEvent) => void;
    onError?: (err: Error) => void;
  },
  token?: string | null,
): StreamHandle {
  const ctrl = new AbortController();
  const done = (async () => {
    try {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      if (token) headers['Authorization'] = `Bearer ${token}`;
      const resp = await fetch(url, {
        method: 'POST',
        headers,
        body: JSON.stringify(body),
        credentials: 'include',
        signal: ctrl.signal,
      });
      if (resp.status === 401) {
        client.clearToken();
        window.location.href = '/login';
        throw new Error('Unauthorized');
      }
      if (!resp.ok && !resp.headers.get('content-type')?.includes('event-stream')) {
        const errPayload = await resp.json().catch(() => ({ detail: 'Request failed' }));
        handlers.onEvent({ type: 'error', code: resp.status, message: errPayload.detail || 'Request failed' });
        return;
      }
      const reader = resp.body?.getReader();
      if (!reader) {
        handlers.onError?.(new Error('No response body'));
        return;
      }
      const decoder = new TextDecoder();
      let buf = '';
      // Read raw bytes; SSE spec splits on blank line.
      while (true) {
        const { value, done: rdone } = await reader.read();
        if (rdone) break;
        buf += decoder.decode(value, { stream: true });
        let idx;
        while ((idx = buf.indexOf('\n\n')) >= 0) {
          const frame = buf.slice(0, idx);
          buf = buf.slice(idx + 2);
          const line = frame.split('\n').find((l) => l.startsWith('data:'));
          if (!line) continue;
          const payload = line.slice(5).trim();
          if (!payload) continue;
          try {
            const ev = JSON.parse(payload) as StreamEvent;
            handlers.onEvent(ev);
          } catch (e) {
            // tolerate non-JSON keep-alive comments
          }
        }
      }
    } catch (e: any) {
      if (e?.name === 'AbortError') return;
      handlers.onError?.(e instanceof Error ? e : new Error(String(e)));
    }
  })();
  return { abort: () => ctrl.abort(), done };
}

