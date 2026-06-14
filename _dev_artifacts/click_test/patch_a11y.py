"""Apply a11y optimizations to icon-only buttons across pages.
Adds aria-label to icon-only buttons + aria-pressed to toggle pills.
"""
import os, re

ROOT = r"C:\Users\22481\Documents\Z-code\frontend\src"

def patch(path, old, new):
    full = os.path.join(ROOT, path)
    src = open(full, encoding="utf-8").read()
    if old in src:
        src = src.replace(old, new)
        open(full, "w", encoding="utf-8").write(src)
        print(f"  PATCHED: {path}")
        return True
    else:
        print(f"  NOT FOUND: {path}")
        return False

# === 1. WorkPage composer pills (Goal/Plan/Computer Use) — add aria-label + aria-pressed
patch("pages/WorkPage.tsx",
'''<button
          type="button"
          className={`composer-pill ${goalOn ? 'composer-pill-on' : ''}`}
          onClick={() => setGoalOn((v) => !v)}
          title="Send the current goal with this turn"
        >
          <Target size={12} /> Goal <span className="composer-pill-dot" />
        </button>''',
'''<button
          type="button"
          className={`composer-pill ${goalOn ? 'composer-pill-on' : ''}`}
          onClick={() => setGoalOn((v) => !v)}
          aria-label="Toggle Goal inclusion in this turn"
          aria-pressed={goalOn}
          title="Send the current goal with this turn"
        >
          <Target size={12} /> Goal <span className="composer-pill-dot" />
        </button>''')

patch("pages/WorkPage.tsx",
'''<button
          type="button"
          className={`composer-pill ${planOn ? 'composer-pill-on' : ''}`}
          onClick={() => setPlanOn((v) => !v)}
          title="Agent auto-plans, you can adjust"
        >
          <ListChecks size={12} /> Plan <span className="composer-pill-dot" />
        </button>''',
'''<button
          type="button"
          className={`composer-pill ${planOn ? 'composer-pill-on' : ''}`}
          onClick={() => setPlanOn((v) => !v)}
          aria-label="Toggle Plan mode"
          aria-pressed={planOn}
          title="Agent auto-plans, you can adjust"
        >
          <ListChecks size={12} /> Plan <span className="composer-pill-dot" />
        </button>''')

patch("pages/WorkPage.tsx",
'''<button
          type="button"
          className={`composer-pill ${computerOn ? (computerStatus === 'active' ? 'composer-pill-on' : 'composer-pill-warn') : ''}`}
          onClick={() => setComputerOn((v) => !v)}
          title={computerOn ? (computerStatus === 'active' ? 'Computer Use is active and will be included' : 'Computer Use is off — will be turned on for this turn') : 'Include Computer Use for this turn'}
        >
          <MonitorSmartphone size={12} /> Computer Use <span className="composer-pill-dot" />
        </button>''',
'''<button
          type="button"
          className={`composer-pill ${computerOn ? (computerStatus === 'active' ? 'composer-pill-on' : 'composer-pill-warn') : ''}`}
          onClick={() => setComputerOn((v) => !v)}
          aria-label="Toggle Computer Use for this turn"
          aria-pressed={computerOn}
          title={computerOn ? (computerStatus === 'active' ? 'Computer Use is active and will be included' : 'Computer Use is off — will be turned on for this turn') : 'Include Computer Use for this turn'}
        >
          <MonitorSmartphone size={12} /> Computer Use <span className="composer-pill-dot" />
        </button>''')

# === 2. WorkPage dropdown triggers — add aria-label + aria-expanded + aria-haspopup
patch("pages/WorkPage.tsx",
'''<div className="relative" data-menu="model">
          <button type="button" className="composer-pill" onClick={() => setModelOpen((v) => !v)}>
            <Cpu size={12} /> {currentModel.label} <ChevronDown size={11} />
          </button>''',
'''<div className="relative" data-menu="model">
          <button type="button" className="composer-pill" onClick={() => setModelOpen((v) => !v)} aria-label={`Model: ${currentModel.label}. Click to change model`} aria-haspopup="listbox" aria-expanded={modelOpen}>
            <Cpu size={12} /> {currentModel.label} <ChevronDown size={11} />
          </button>''')

patch("pages/WorkPage.tsx",
'''<div className="relative" data-menu="perms">
          <button type="button" className={`composer-pill ${perms.length > 1 ? 'composer-pill-on' : ''}`} onClick={() => setPermsOpen((v) => !v)}>
            <ShieldCheck size={12} /> Permissions''',
'''<div className="relative" data-menu="perms">
          <button type="button" className={`composer-pill ${perms.length > 1 ? 'composer-pill-on' : ''}`} onClick={() => setPermsOpen((v) => !v)} aria-label={`Permissions (${perms.length} granted). Click to change`} aria-haspopup="menu" aria-expanded={permsOpen}>
            <ShieldCheck size={12} /> Permissions''')

patch("pages/WorkPage.tsx",
'''<div className="relative" data-menu="reasoning">
          <button type="button" className="composer-pill" onClick={() => setReasoningOpen((v) => !v)} title="Reasoning effort (Codex CLI parity)">
            <Brain size={12} /> {REASONING_OPTIONS.find(r => r.id === reasoningEffort)?.label}''',
'''<div className="relative" data-menu="reasoning">
          <button type="button" className="composer-pill" onClick={() => setReasoningOpen((v) => !v)} aria-label={`Reasoning effort: ${REASONING_OPTIONS.find(r => r.id === reasoningEffort)?.label}. Click to change`} aria-haspopup="listbox" aria-expanded={reasoningOpen} title="Reasoning effort (Codex CLI parity)">
            <Brain size={12} /> {REASONING_OPTIONS.find(r => r.id === reasoningEffort)?.label}''')

patch("pages/WorkPage.tsx",
'''<div className="relative" data-menu="sandbox">
          <button type="button" className={`composer-pill ${sandbox === 'read-only' ? 'composer-pill-warn' : ''}`} onClick={() => setSandboxOpen((v) => !v)} title="Sandbox mode (Codex CLI parity)">
            <Lock size={12} /> {SANDBOX_OPTIONS.find(s => s.id === sandbox)?.label}''',
'''<div className="relative" data-menu="sandbox">
          <button type="button" className={`composer-pill ${sandbox === 'read-only' ? 'composer-pill-warn' : ''}`} onClick={() => setSandboxOpen((v) => !v)} aria-label={`Sandbox mode: ${SANDBOX_OPTIONS.find(s => s.id === sandbox)?.label}. Click to change`} aria-haspopup="listbox" aria-expanded={sandboxOpen} title="Sandbox mode (Codex CLI parity)">
            <Lock size={12} /> {SANDBOX_OPTIONS.find(s => s.id === sandbox)?.label}''')

# === 3. WorkPage Send button
patch("pages/WorkPage.tsx",
'''<button
          type="button"
          className="btn-primary"
          onClick={send}
          disabled={loading || !input.trim()}
        >''',
'''<button
          type="button"
          className="btn-primary"
          onClick={send}
          disabled={loading || !input.trim()}
          aria-label={loading ? 'Stop generation' : 'Send message'}
        >''')

# === 4. WorkPage Stop button (Square icon)
patch("pages/WorkPage.tsx",
'''<button type="button" onClick={stop} className="btn-ghost p-2" title="Stop generation">
            <Square size={14} />
          </button>''',
'''<button type="button" onClick={stop} className="btn-ghost p-2" title="Stop generation" aria-label="Stop generation">
            <Square size={14} />
          </button>''')

# === 5. RightPanel icon-only buttons
patch("components/RightPanel.tsx",
'''<button className="btn-ghost p-1.5" onClick={onClose}>
          <X size={16} />
        </button>''',
'''<button className="btn-ghost p-1.5" onClick={onClose} aria-label="Close panel" title="Close">
          <X size={16} />
        </button>''')

patch("components/RightPanel.tsx",
'''<button
                className="btn-ghost p-2"
                onClick={() => setBrowserUrl(browserUrl)}
                title="Refresh"
              >
                <RefreshCcw size={14} />
              </button>''',
'''<button
                className="btn-ghost p-2"
                onClick={() => setBrowserUrl(browserUrl)}
                title="Refresh"
                aria-label="Refresh embedded browser"
              >
                <RefreshCcw size={14} />
              </button>''')

patch("components/RightPanel.tsx",
'''<a
              href={browserUrl}
              target="_blank"
              rel="noreferrer"
              className="btn-ghost p-2"
              title="Open in new tab"
            >
              <ArrowUpRight size={14} />
            </a>''',
'''<a
              href={browserUrl}
              target="_blank"
              rel="noreferrer"
              className="btn-ghost p-2"
              title="Open in new tab"
              aria-label="Open URL in new browser tab"
            >
              <ArrowUpRight size={14} />
            </a>''')

patch("components/RightPanel.tsx",
'''<button className="btn-ghost p-1.5" onClick={() => navigateTo('.')} title="Home">
                <Home size={14} />
              </button>''',
'''<button className="btn-ghost p-1.5" onClick={() => navigateTo('.')} title="Home" aria-label="Go to workspace root">
                <Home size={14} />
              </button>''')

patch("components/RightPanel.tsx",
'''<button className="btn-ghost p-1 text-xs" onClick={goUp}>
                    ..
                  </button>''',
'''<button className="btn-ghost p-1 text-xs" onClick={goUp} aria-label="Go up one directory">
                    ..
                  </button>''')

# === 6. KBPage refresh button
patch("pages/KBPage.tsx",
'''<button className="btn-ghost p-1.5" onClick={loadTree} title="Refresh">
              <RefreshCcw size={15} />
            </button>''',
'''<button className="btn-ghost p-1.5" onClick={loadTree} title="Refresh tree" aria-label="Refresh knowledge base tree">
              <RefreshCcw size={15} />
            </button>''')

# === 7. UserManagementPage refresh button
patch("pages/UserManagementPage.tsx",
'''<button onClick={loadIdentities} className="btn-ghost p-1.5" title="Refresh">
            <RefreshCcw size={15} />
          </button>''',
'''<button onClick={loadIdentities} className="btn-ghost p-1.5" title="Refresh identities" aria-label="Refresh identities list">
            <RefreshCcw size={15} />
          </button>''')

print("\nDone.")
