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

# Files tab refresh
patch("components/RightPanel.tsx",
'''<button className="btn-ghost p-1.5 ml-auto" onClick={() => loadFiles(currentPath)} title="Refresh">
                <RefreshCcw size={14} />
              </button>''',
'''<button className="btn-ghost p-1.5 ml-auto" onClick={() => loadFiles(currentPath)} title="Refresh file list" aria-label="Refresh file list">
                <RefreshCcw size={14} />
              </button>''')

# Also: file list buttons should have aria-label for screen readers
# They navigate folders — let me add aria-label
