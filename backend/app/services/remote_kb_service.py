# -*- coding: utf-8 -*-
"""RemoteKBService - client for the corporate KB API.

When the admin configures KB_API_URL + KB_API_TOKEN, the QA router and
the KB page route through this client instead of the local SQLite KB.

The client is stateless except for the cached config. No local caching
of search results per the v1 spec.
"""
from __future__ import annotations

import os
import logging
from typing import List, Optional, Dict, Any

import httpx

logger = logging.getLogger(__name__)


class RemoteKBError(Exception):
    pass


class RemoteKBService:
    """HTTP client for the standalone KB API service.

    Reads KB_API_URL and KB_API_TOKEN from environment or from the admin
    settings (passed in via configure()).
    """

    def __init__(self) -> None:
        self.base_url: str = ""
        self.token: str = ""
        self.timeout: float = 30.0
        self._configured = False

    def configure(self, base_url: str, token: str, timeout: float = 30.0) -> None:
        self.base_url = (base_url or "").rstrip("/")
        self.token = token or ""
        self.timeout = float(timeout) if timeout else 30.0
        self._configured = bool(self.base_url and self.token)

    def is_configured(self) -> bool:
        return self._configured

    def _headers(self) -> Dict[str, str]:
        if not self.token:
            raise RemoteKBError("KB_API_TOKEN not set")
        return {"Authorization": f"Bearer {self.token}"}

    async def health(self) -> Dict[str, Any]:
        if not self._configured:
            raise RemoteKBError("KB API not configured")
        url = f"{self.base_url}/v1/health"
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.get(url)
            r.raise_for_status()
            return r.json()

    async def list_kbs(self) -> List[Dict[str, Any]]:
        if not self._configured:
            raise RemoteKBError("KB API not configured")
        url = f"{self.base_url}/v1/kbs"
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            r = await client.get(url, headers=self._headers())
            r.raise_for_status()
            return r.json()

    async def search(self, query: str, top_k: int = 10, kb_ids: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        if not self._configured:
            raise RemoteKBError("KB API not configured")
        url = f"{self.base_url}/v1/search"
        payload: Dict[str, Any] = {"query": query, "top_k": top_k}
        if kb_ids:
            payload["kb_ids"] = kb_ids
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            r = await client.post(url, json=payload, headers=self._headers())
            r.raise_for_status()
            data = r.json()
            return data.get("results", [])

    async def get_document(self, doc_id: str) -> Dict[str, Any]:
        if not self._configured:
            raise RemoteKBError("KB API not configured")
        url = f"{self.base_url}/v1/documents/{doc_id}"
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            r = await client.get(url, headers=self._headers())
            r.raise_for_status()
            return r.json()

    async def get_chunks(self, doc_id: str) -> List[Dict[str, Any]]:
        if not self._configured:
            raise RemoteKBError("KB API not configured")
        url = f"{self.base_url}/v1/documents/{doc_id}/chunks"
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            r = await client.get(url, headers=self._headers())
            r.raise_for_status()
            data = r.json()
            return data.get("chunks", [])


# Module-level singleton. The Z-code admin can configure it at startup
# by reading from settings; if not configured, callers fall back to
# the local KB service.
remote_kb = RemoteKBService()


def configure_from_env() -> bool:
    """Configure the singleton from env vars. Returns True if configured."""
    base = os.getenv("KB_API_URL", "").strip()
    token = os.getenv("KB_API_TOKEN", "").strip()
    if base and token:
        try:
            timeout = float(os.getenv("KB_API_TIMEOUT", "30"))
        except ValueError:
            timeout = 30.0
        remote_kb.configure(base, token, timeout=timeout)
        logger.info(f"[remote_kb] configured: {base}")
        return True
    return False
