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
    print(f"  NOT FOUND: {path}")
    return False

# Computer Use pill - escape em dash
patch("pages/WorkPage.tsx",
'''title={computerOn ? (computerStatus === 'active' ? 'Computer Use is active and will be included' : 'Computer Use is off \u2014 will be turned on for this turn') : 'Include Computer Use for this turn'}
        >
          <MonitorSmartphone size={12} /> Computer Use <span className="composer-pill-dot" />
        </button>''',
'''title={computerOn ? (computerStatus === 'active' ? 'Computer Use is active and will be included' : 'Computer Use is off \u2014 will be turned on for this turn') : 'Include Computer Use for this turn'}
          aria-label="Toggle Computer Use for this turn"
          aria-pressed={computerOn}
        >
          <MonitorSmartphone size={12} /> Computer Use <span className="composer-pill-dot" />
        </button>''')
