# Z-code Enterprise

Enterprise knowledge workspace built on [QwenPaw](https://github.com/agentscope-ai/QwenPaw) (Apache License 2.0), tailored for operators and administrators.

## Architecture

- **Frontend**: React 18 + TypeScript + Vite + Tailwind CSS
- **Backend**: FastAPI + SQLAlchemy + SQLite/PostgreSQL
- **Design**: Codex-aligned dark theme with modal dialogs, toast notifications, and smooth animations

## Quick Start

### Backend
```bash
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

## Features

- **QA Mode**: Enterprise knowledge Q&A backed by LLM-wiki
- **Knowledge Base**: Upload, index, and manage documents with keyword relations
- **Workspace**: Goal, plan, and computer-use cockpit
- **User Management**: Identity-based permissions (read/write/manage per resource)
- **Settings**: Minimal operator preferences + powerful admin JSON configuration
- **Computer Use**: Top-edge bright indicator when computer use is active

## Default Admin

Register via `/api/v1/auth/register` then login at the web UI.

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | sqlite:///./zcode_enterprise.db | Database connection string |
| `AUTH_SECRET_KEY` | your-secret-key-change-in-production | JWT signing key |
| `LLM_WIKI_ENDPOINT` | (empty) | OpenAI-compatible chat endpoint for QA |
| `LLM_WIKI_MODEL` | default | Model name for QA |
| `WORKSPACE_ROOT` | ./workspace | File browsing root directory |