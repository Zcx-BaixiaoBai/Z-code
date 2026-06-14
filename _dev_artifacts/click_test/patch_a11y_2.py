import os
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

# Computer Use pill - dynamic title
patch("pages/WorkPage.tsx",
'''className={`composer-pill ${computerOn ? (computerStatus === 'active' ? 'composer-pill-on' : 'composer-pill-warn') : ''}`}
          onClick={() => setComputerOn((v) => !v)}
          title={computerOn ? (computerStatus === 'active' ? 'Computer Use is active and will be included' : 'Computer Use is off — will be turned on for this turn') : 'Include Computer Use for this turn'}
        >''',
'''className={`composer-pill ${computerOn ? (computerStatus === 'active' ? 'composer-pill-on' : 'composer-pill-warn') : ''}`}
          onClick={() => setComputerOn((v) => !v)}
          aria-label="Toggle Computer Use for this turn"
          aria-pressed={computerOn}
          title={computerOn ? (computerStatus === 'active' ? 'Computer Use is active and will be included' : 'Computer Use is off — will be turned on for this turn') : 'Include Computer Use for this turn'}
        >''')

# Send button
patch("pages/WorkPage.tsx",
'''<button
          type="button"
          className="btn-primary"
          onClick={send}
          disabled={loading || !input.trim()}
        >
          <Send size={14} />
          Send
        </button>''',
'''<button
          type="button"
          className="btn-primary"
          onClick={send}
          disabled={loading || !input.trim()}
          aria-label={loading ? "Send disabled while generating" : "Send message"}
        >
          <Send size={14} />
          Send
        </button>''')

# Stop button (Square icon)
patch("pages/WorkPage.tsx",
'''<button type="button" onClick={stop} className="btn-ghost p-2" title="Stop">
            <Square size={14} />
          </button>''',
'''<button type="button" onClick={stop} className="btn-ghost p-2" title="Stop generation" aria-label="Stop generation">
            <Square size={14} />
          </button>''')

# RightPanel open in new tab link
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

print("Done.")
