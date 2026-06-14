# Z-code Enterprise - Administrator Guide

## Table of Contents

1. [System Overview](#1-system-overview)
2. [Deployment](#2-deployment)
3. [User Management](#3-user-management)
4. [Permission Management](#4-permission-management)
5. [Knowledge Base Management](#5-knowledge-base-management)
6. [System Configuration](#6-system-configuration)
7. [Monitoring](#7-monitoring)
8. [Troubleshooting](#8-troubleshooting)

---

## 1. System Overview

### Architecture

Z-code Enterprise (based on QwenPaw) uses a frontend-backend separation architecture:
- **Frontend**: React + TypeScript + TailwindCSS
- **Backend**: Python FastAPI + SQLAlchemy
- **Database**: PostgreSQL (relational) + ChromaDB (vector)
- **Deployment**: Docker + Docker Compose

### Core Features

| Module | Description |
|--------|-------------|
| QA Mode | Intelligent Q&A based on knowledge base |
| Knowledge Base | Document upload, indexing, search |
| User Management | Identity-based permission control |
| System Config | Model, channel, plugin configuration |

---

## 2. Deployment

### Requirements

| Component | Minimum | Recommended |
|-----------|---------|-------------|
| CPU | 2 cores | 4 cores |
| RAM | 4GB | 8GB+ |
| Disk | 20GB | 50GB+ |
| OS | Linux/macOS/Windows | Ubuntu 22.04 LTS |

### Quick Deploy

```bash
# 1. Clone the project
git clone <repo-url>
cd z-code-enterprise

# 2. Configure environment
cp .env.example .env
vim .env

# 3. One-click deploy (Docker)
./deploy.sh    # Linux/macOS
deploy.bat     # Windows

# 4. Access the system
# Frontend: http://localhost:3000
# Backend:  http://localhost:8000
# API Docs: http://localhost:8000/docs
```

### Local Development

```bash
# Use the one-click dev script
start-dev.bat  # Windows

# Or manually:
cd backend && pip install -r requirements.txt && python -m uvicorn app.main:app --reload
cd frontend && npm install && npm run dev
```

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| DATABASE_URL | Database connection string | sqlite:///./zcode_enterprise.db |
| SECRET_KEY | JWT signing key | (must change in production) |
| CHROMA_HOST | ChromaDB address | chromadb |
| UPLOAD_DIR | File upload directory | ./uploads |
| LOG_LEVEL | Log level | info |
| DEFAULT_ADMIN_USERNAME | Default admin username | admin |
| DEFAULT_ADMIN_PASSWORD | Default admin password | admin123 |

### Service Ports

| Service | Port | Description |
|---------|------|-------------|
| Frontend | 3000 | Web UI |
| Backend API | 8000 | REST API |
| PostgreSQL | 5432 | Relational DB |
| ChromaDB | 8001 | Vector DB |

---

## 3. User Management

### Accessing User Management

1. Login with admin account
2. Click **Users** in the left sidebar

### Creating an Identity

1. Enter identity name in the left panel
2. Click **Create Identity**
3. Configure permissions for the identity

### Creating a User

1. Select an identity
2. Enter username, password, and display name
3. Click **Create User**

### Recommended Identity Structure

- **Admin**: Full access to all resources
- **Editor**: Can manage knowledge bases, no system config access
- **Viewer**: Read-only access to QA and KB

---

## 4. Permission Management

### Permission Types

| Resource | Actions |
|----------|---------|
| Knowledge Base (kb) | read, write, manage |
| Skills | read, write, manage |
| MCP | read, write, manage |
| Plugins | read, write, manage |
| Models | read, write, manage |
| Tokens | read, write, manage |

### Setting Permissions

1. Select an identity in User Management
2. Click the permission buttons (read/write/manage) for each resource type
3. Changes take effect immediately

---

## 5. Knowledge Base Management

### Creating a Knowledge Base

1. Click **KB** in the left sidebar
2. Click the **+** button to create a new KB
3. Enter name and description

### Uploading Documents

1. Select a knowledge base
2. Click **Upload** or drag files into the upload area
3. Supported formats: PDF, Word, TXT, MD, HTML, CSV, JSON

### Managing Documents

- **View Details**: Click a document to see metadata, keywords, and relations
- **Edit Keywords**: Modify keywords for better retrieval
- **Reindex**: Re-process a document
- **Delete**: Remove a document from the KB

### Document Relations

Create relations between documents to improve context retrieval:
1. Open document details
2. In the Relations section, enter the target document ID
3. Select relation type (reference, keyword, similar)
4. Click **Create Relation**

---

## 6. System Configuration

### Admin Configuration (JSON)

Access via **Settings** > **Admin Configuration** (admin only):

```json
{
  "models": [],
  "skills": [],
  "mcp": [],
  "plugins": [],
  "security": {
    "tokenQuotas": true,
    "approvals": true
  },
  "kb": {
    "allowedUploadTypes": ["pdf", "doc", "docx", "txt", "md", "html", "csv", "json"]
  }
}
```

### Operator Preferences

Each user can configure:
- Language (Chinese/English)
- Theme (Dark/Light)
- Notifications (On/Off)

---

## 7. Monitoring

### Health Check

```bash
curl http://localhost:8000/health
# Returns: {"status": "healthy"}
```

### API Documentation

Access interactive API docs at: `http://localhost:8000/docs`

### Logs

```bash
# Docker deployment
docker-compose logs -f

# Local deployment
tail -f backend/logs/app.log
```

---

## 8. Troubleshooting

### Cannot Login

1. Verify username and password
2. Check network connection
3. Contact admin to verify account status

### QA Answers Inaccurate

1. Try rephrasing the question
2. Select a more relevant knowledge base
3. Click 👎 to provide feedback
4. Contact admin to update KB content

### Upload Fails

1. Check file format is supported
2. Verify file size is under the limit (default 50MB)
3. Check server logs for errors

---

*Document Version: 2.0*
*Updated: 2026-06-13*
*Based on QwenPaw Enterprise (Apache License 2.0)*
