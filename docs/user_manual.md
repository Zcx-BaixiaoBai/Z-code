# Z-code Enterprise User Manual

## Table of Contents

1. [Quick Start](#1-quick-start)
2. [Login](#2-login)
3. [QA Mode](#3-qa-mode)
4. [Knowledge Base](#4-knowledge-base)
5. [Workspace](#5-workspace)
6. [Settings](#6-settings)

---

## 1. Quick Start

### System Requirements

- Modern browser (Chrome, Edge, Firefox, Safari)
- Network access to the Z-code backend server

### Accessing the System

1. Open your browser and navigate to `http://localhost:3000`
2. Register an account via the API: `POST /api/v1/auth/register`
3. Login with your credentials

---

## 2. Login

Enter your username and password on the login page. The system will redirect you to the QA page upon successful authentication.

### Forgot Password

Contact your system administrator to reset your password.

### Logout

Click the user avatar in the bottom-left corner and select **Logout**.

---

## 3. QA Mode

### Asking Questions

1. Click the **QA** icon in the left sidebar
2. Type your question in the input field at the bottom
3. Press **Enter** or click the **Send** button
4. The system retrieves relevant knowledge and generates an answer

### Selecting a Knowledge Base

Use the dropdown at the top to select a specific knowledge base:
- **All knowledge bases**: Search across all KBs
- **Specific KB**: Search only within the selected KB

### Viewing Sources

Each answer shows **citation sources** at the bottom. Click to view the source documents.

### Confidence Score

Each answer displays a confidence score:
- **Green (>80%)**: High confidence
- **Yellow (50-80%)**: Medium confidence
- **Red (<50%)**: Low confidence - verify manually

### Feedback

Click 👍 for helpful answers or 👎 for unhelpful ones to improve the system.

---

## 4. Knowledge Base

### Browsing

Click the **KB** icon in the left sidebar to enter the knowledge base management interface.

### Document Operations

- **Upload**: Drag files or click to upload documents
- **Search**: Enter keywords to search documents
- **View Details**: Click a document to see keywords, relations, and metadata
- **Reindex**: Re-process a document for better search results
- **Manage Keywords**: Edit document keywords for improved retrieval

### Supported Formats

- PDF (.pdf)
- Word (.doc, .docx)
- Text (.txt)
- Markdown (.md)
- HTML (.html, .htm)
- CSV (.csv)
- JSON (.json)

---

## 5. Workspace

The Workspace page provides a cockpit for goals, plans, and computer-use monitoring.

### Goals Tab

Set and track your current work goal with title, status, and summary.

### Plan Tab

Define your current plan step and track progress through plan steps.

### Computer Use Tab

Monitor computer-use status. When computer use is active, a bright blue banner appears at the top of the screen.

### Right Panel

Use the Browser, Files, and Code buttons in the header to open the right-side panel for file browsing and code management.

---

## 6. Settings

### General Settings

- **Language**: Choose Chinese or English
- **Theme**: Dark (default) or Light
- **Notifications**: Enable/disable workspace updates

### Admin Settings (Admin Only)

- **Models**: Configure model endpoints
- **Skills**: Control skill visibility per identity
- **MCP / Plugins**: Manage plugin access
- **Admin JSON**: Advanced configuration for all settings

---

*Document Version: 2.0*
*Updated: 2026-06-13*
*Based on QwenPaw Enterprise (Apache License 2.0)*
