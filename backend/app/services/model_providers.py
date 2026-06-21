# -*- coding: utf-8 -*-
"""v16-providers: built-in model provider presets.

The frontend has its own copy of this list in
``frontend/src/modelProviders.ts`` so it can pre-fill the editor form.
We keep a server-side mirror so we can:
  - expose ``GET /api/v1/settings/providers`` (read-only, anyone
    authenticated can see the preset list) so a future operator UI can
    pull the latest preset list without re-deploying the SPA.
  - pre-validate a configured model_id (provider + baseUrl + apiKeyEnv)
    before persisting it to the DB, so the operator gets a friendly 422
    when they typo a baseUrl.

The two lists MUST stay in sync; the verify script in
``_dev_artifacts/_verify_providers_v16.py`` diffs them.
"""
from __future__ import annotations

from typing import Dict, List

PROVIDER_PRESETS: Dict[str, Dict] = {
    "openai": {
        "id": "openai",
        "label": "OpenAI",
        "hint": "GPT-4o, o1, GPT-5.x via api.openai.com",
        "defaultBaseUrl": "https://api.openai.com/v1/chat/completions",
        "defaultApiKeyEnv": "OPENAI_API_KEY",
        "requiresKey": True,
        "protocol": "openai-chat",
        "defaultModels": [
            {"id": "gpt-4o",       "label": "GPT-4o",       "hint": "Balanced multimodal"},
            {"id": "gpt-4o-mini",  "label": "GPT-4o mini",  "hint": "Fast, cheap"},
            {"id": "o1",           "label": "o1",           "hint": "Reasoning, slow"},
            {"id": "o1-mini",      "label": "o1-mini",      "hint": "Reasoning, fast"},
            {"id": "gpt-5.5",      "label": "GPT-5.5",      "hint": "Frontier"},
            {"id": "gpt-5.4",      "label": "GPT-5.4",      "hint": "Balanced"},
            {"id": "gpt-5.4-mini", "label": "GPT-5.4 mini", "hint": "Fast"},
        ],
    },
    "dashscope": {
        "id": "dashscope",
        "label": "DashScope (Qwen)",
        "hint": "Alibaba Qwen via dashscope.aliyuncs.com",
        "defaultBaseUrl": "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
        "defaultApiKeyEnv": "DASHSCOPE_API_KEY",
        "requiresKey": True,
        "protocol": "openai-chat",
        "defaultModels": [
            {"id": "qwen3-max",          "label": "Qwen3-Max",          "hint": "Frontier, CN"},
            {"id": "qwen3-plus",         "label": "Qwen3-Plus",         "hint": "Balanced"},
            {"id": "qwen3-turbo",        "label": "Qwen3-Turbo",        "hint": "Fast, cheap"},
            {"id": "qwen-max",           "label": "Qwen-Max (legacy)",  "hint": "Stable CN"},
            {"id": "qwen-plus",          "label": "Qwen-Plus (legacy)", "hint": "Balanced"},
            {"id": "qwen-turbo",         "label": "Qwen-Turbo (legacy)","hint": "Fast"},
            {"id": "qwen-coder-plus",    "label": "Qwen-Coder-Plus",    "hint": "Code-tuned"},
            {"id": "qwen-vl-plus",       "label": "Qwen-VL-Plus",       "hint": "Vision-language"},
        ],
    },
    "anthropic": {
        "id": "anthropic",
        "label": "Anthropic (Claude)",
        "hint": "Claude 3.5 / 3.7 / 4 via api.anthropic.com",
        "defaultBaseUrl": "https://api.anthropic.com/v1/messages",
        "defaultApiKeyEnv": "ANTHROPIC_API_KEY",
        "requiresKey": True,
        "protocol": "anthropic-messages",
        "defaultModels": [
            {"id": "claude-3-5-sonnet-latest", "label": "Claude 3.5 Sonnet", "hint": "Balanced"},
            {"id": "claude-3-5-haiku-latest",  "label": "Claude 3.5 Haiku",  "hint": "Fast"},
            {"id": "claude-3-opus-latest",     "label": "Claude 3 Opus",     "hint": "Deep"},
            {"id": "claude-sonnet-4-5",        "label": "Claude Sonnet 4.5", "hint": "Newest balanced"},
            {"id": "claude-opus-4-1",          "label": "Claude Opus 4.1",   "hint": "Newest deep"},
        ],
    },
    "ollama": {
        "id": "ollama",
        "label": "Ollama (local)",
        "hint": "Self-hosted models on localhost:11434",
        "defaultBaseUrl": "http://localhost:11434/v1/chat/completions",
        "defaultApiKeyEnv": "",
        "requiresKey": False,
        "protocol": "openai-chat",
        "defaultModels": [
            {"id": "qwen2.5:7b",       "label": "Qwen 2.5 7B",       "hint": "Local, fast"},
            {"id": "qwen2.5:14b",      "label": "Qwen 2.5 14B",      "hint": "Local, balanced"},
            {"id": "qwen2.5-coder:7b", "label": "Qwen 2.5 Coder 7B", "hint": "Code-tuned"},
            {"id": "llama3.1:8b",      "label": "Llama 3.1 8B",      "hint": "Local, fast"},
            {"id": "llama3.1:70b",     "label": "Llama 3.1 70B",     "hint": "Local, deep"},
            {"id": "deepseek-r1:7b",   "label": "DeepSeek R1 7B",    "hint": "Local reasoning"},
        ],
    },
    "custom": {
        "id": "custom",
        "label": "Custom",
        "hint": "Any OpenAI-compatible chat endpoint",
        "defaultBaseUrl": "",
        "defaultApiKeyEnv": "",
        "requiresKey": False,
        "protocol": "openai-chat",
        "defaultModels": [],
    },
}


def get_provider_preset(provider_id: str):
    """Return the preset dict for a provider id, or None if unknown."""
    return PROVIDER_PRESETS.get(provider_id)


def list_provider_presets() -> List[Dict]:
    """Return the full preset list, in display order."""
    return [PROVIDER_PRESETS[k] for k in ("openai", "dashscope", "anthropic", "ollama", "custom")]
