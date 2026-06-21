// v16-providers: built-in model provider presets (QwenPaw-style).
//
// A preset is a (provider type, default baseUrl, default apiKeyEnv,
// suggested model names) bundle. The operator picks a preset in the
// Settings -> Models & Skills editor and the form auto-fills baseUrl +
// apiKeyEnv; both can still be overridden by hand.
//
// All built-in presets speak OpenAI's /v1/chat/completions protocol,
// except `anthropic` which uses Anthropic's /v1/messages and `ollama`
// which is OpenAI-compatible on its own server. The dispatch layer
// (`backend/app/routers/work_router.py:_compose_dispatch_answer`) only
// understands the OpenAI shape today; anthropic / ollama entries are
// surfaced as presets so the operator can configure them, but the
// request body shape we POST is the OpenAI one. Operators who need the
// Anthropic Messages API should switch to `custom` and point baseUrl
// at a translation proxy.

export type ProviderId = 'openai' | 'dashscope' | 'anthropic' | 'ollama' | 'custom';

export interface ProviderPreset {
  id: ProviderId;
  // Human label shown in the preset dropdown.
  label: string;
  // Short hint shown in the row.
  hint: string;
  // Default chat-completions URL. Custom = empty (operator fills in).
  defaultBaseUrl: string;
  // Default env-var name (server-side) for the API key.
  defaultApiKeyEnv: string;
  // Suggested model names so the operator can pick one quickly.
  defaultModels: Array<{ id: string; label: string; hint?: string }>;
  // Whether the provider needs a key at all. Ollama is local and
  // typically has none, so we mark it `requiresKey: false`.
  requiresKey: boolean;
  // Protocol hint for the dispatch layer.
  protocol: 'openai-chat' | 'anthropic-messages';
}

export const PROVIDER_PRESETS: Record<ProviderId, ProviderPreset> = {
  openai: {
    id: 'openai',
    label: 'OpenAI',
    hint: 'GPT-4o, o1, GPT-5.x via api.openai.com',
    defaultBaseUrl: 'https://api.openai.com/v1/chat/completions',
    defaultApiKeyEnv: 'OPENAI_API_KEY',
    defaultModels: [
      { id: 'gpt-4o',        label: 'GPT-4o',         hint: 'Balanced multimodal' },
      { id: 'gpt-4o-mini',   label: 'GPT-4o mini',    hint: 'Fast, cheap' },
      { id: 'o1',            label: 'o1',             hint: 'Reasoning, slow' },
      { id: 'o1-mini',       label: 'o1-mini',        hint: 'Reasoning, fast' },
      { id: 'gpt-5.5',       label: 'GPT-5.5',        hint: 'Frontier' },
      { id: 'gpt-5.4',       label: 'GPT-5.4',        hint: 'Balanced' },
      { id: 'gpt-5.4-mini',  label: 'GPT-5.4 mini',   hint: 'Fast' },
    ],
    requiresKey: true,
    protocol: 'openai-chat',
  },
  dashscope: {
    id: 'dashscope',
    label: 'DashScope (Qwen)',
    hint: 'Alibaba Qwen via dashscope.aliyuncs.com',
    defaultBaseUrl: 'https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions',
    defaultApiKeyEnv: 'DASHSCOPE_API_KEY',
    defaultModels: [
      { id: 'qwen3-max',          label: 'Qwen3-Max',          hint: 'Frontier, CN' },
      { id: 'qwen3-plus',         label: 'Qwen3-Plus',         hint: 'Balanced' },
      { id: 'qwen3-turbo',        label: 'Qwen3-Turbo',        hint: 'Fast, cheap' },
      { id: 'qwen-max',           label: 'Qwen-Max (legacy)',  hint: 'Stable CN' },
      { id: 'qwen-plus',          label: 'Qwen-Plus (legacy)', hint: 'Balanced' },
      { id: 'qwen-turbo',         label: 'Qwen-Turbo (legacy)',hint: 'Fast' },
      { id: 'qwen-coder-plus',    label: 'Qwen-Coder-Plus',    hint: 'Code-tuned' },
      { id: 'qwen-vl-plus',       label: 'Qwen-VL-Plus',       hint: 'Vision-language' },
    ],
    requiresKey: true,
    protocol: 'openai-chat',
  },
  anthropic: {
    id: 'anthropic',
    label: 'Anthropic (Claude)',
    hint: 'Claude 3.5 / 3.7 / 4 via api.anthropic.com',
    defaultBaseUrl: 'https://api.anthropic.com/v1/messages',
    defaultApiKeyEnv: 'ANTHROPIC_API_KEY',
    defaultModels: [
      { id: 'claude-3-5-sonnet-latest', label: 'Claude 3.5 Sonnet', hint: 'Balanced' },
      { id: 'claude-3-5-haiku-latest',  label: 'Claude 3.5 Haiku',  hint: 'Fast' },
      { id: 'claude-3-opus-latest',     label: 'Claude 3 Opus',     hint: 'Deep' },
      { id: 'claude-sonnet-4-5',        label: 'Claude Sonnet 4.5', hint: 'Newest balanced' },
      { id: 'claude-opus-4-1',          label: 'Claude Opus 4.1',   hint: 'Newest deep' },
    ],
    // Anthropic uses x-api-key + /v1/messages (not OpenAI chat). The
    // dispatch path today only POSTs the OpenAI shape, so we surface the
    // preset for the operator to configure + see in the UI, and we mark
    // `protocol: 'anthropic-messages'` so future dispatch work can branch
    // on it. Until then, an Anthropic model will fall back to KB-grounded
    // answers (with a clear "configured model unreachable" message).
    requiresKey: true,
    protocol: 'anthropic-messages',
  },
  ollama: {
    id: 'ollama',
    label: 'Ollama (local)',
    hint: 'Self-hosted models on localhost:11434',
    defaultBaseUrl: 'http://localhost:11434/v1/chat/completions',
    defaultApiKeyEnv: '',
    defaultModels: [
      { id: 'qwen2.5:7b',      label: 'Qwen 2.5 7B',     hint: 'Local, fast' },
      { id: 'qwen2.5:14b',     label: 'Qwen 2.5 14B',    hint: 'Local, balanced' },
      { id: 'qwen2.5-coder:7b',label: 'Qwen 2.5 Coder 7B',hint: 'Code-tuned' },
      { id: 'llama3.1:8b',     label: 'Llama 3.1 8B',    hint: 'Local, fast' },
      { id: 'llama3.1:70b',    label: 'Llama 3.1 70B',   hint: 'Local, deep' },
      { id: 'deepseek-r1:7b',  label: 'DeepSeek R1 7B',  hint: 'Local reasoning' },
    ],
    requiresKey: false,
    protocol: 'openai-chat',
  },
  custom: {
    id: 'custom',
    label: 'Custom',
    hint: 'Any OpenAI-compatible chat endpoint',
    defaultBaseUrl: '',
    defaultApiKeyEnv: '',
    defaultModels: [],
    requiresKey: false,
    protocol: 'openai-chat',
  },
};

export const PROVIDER_PRESET_LIST: ProviderPreset[] = [
  PROVIDER_PRESETS.openai,
  PROVIDER_PRESETS.dashscope,
  PROVIDER_PRESETS.anthropic,
  PROVIDER_PRESETS.ollama,
  PROVIDER_PRESETS.custom,
];

export function getPreset(id: string | undefined | null): ProviderPreset | null {
  if (!id) return null;
  return (PROVIDER_PRESETS as Record<string, ProviderPreset>)[id] || null;
}
