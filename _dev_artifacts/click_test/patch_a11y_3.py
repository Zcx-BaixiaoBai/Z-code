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

# Layout sign-out button — add aria-label
patch("components/Layout.tsx",
'''                <button
                  onClick={() => setShowLogoutConfirm(true)}
                  className="rounded-lg p-1.5 transition-colors duration-150"
                  style={{ color: 'var(--text-tertiary)' }}
                  onMouseEnter={(e) => {
                    e.currentTarget.style.backgroundColor = 'var(--bg-tertiary)';
                    e.currentTarget.style.color = 'var(--text-primary)';
                  }}
                  onMouseLeave={(e) => {
                    e.currentTarget.style.backgroundColor = 'transparent';
                    e.currentTarget.style.color = 'var(--text-tertiary)';
                  }}
                  title="Sign out"
                >
                  <LogOut size={16} />
                </button>''',
'''                <button
                  onClick={() => setShowLogoutConfirm(true)}
                  className="rounded-lg p-1.5 transition-colors duration-150"
                  style={{ color: 'var(--text-tertiary)' }}
                  onMouseEnter={(e) => {
                    e.currentTarget.style.backgroundColor = 'var(--bg-tertiary)';
                    e.currentTarget.style.color = 'var(--text-primary)';
                  }}
                  onMouseLeave={(e) => {
                    e.currentTarget.style.backgroundColor = 'transparent';
                    e.currentTarget.style.color = 'var(--text-tertiary)';
                  }}
                  title="Sign out"
                  aria-label="Sign out"
                >
                  <LogOut size={16} />
                </button>''')

# RightPanel refresh browser button (in browser tab) - look for it
patch("components/RightPanel.tsx",
'''<button
                className="btn-ghost p-2"
                onClick={() => setBrowserUrl(browserUrl)}
                title="Refresh"
                aria-label="Refresh embedded browser"
              >''',
'''<button
                className="btn-ghost p-2"
                onClick={() => setBrowserUrl(browserUrl)}
                title="Refresh embedded browser"
                aria-label="Refresh embedded browser"
              >''')

# Now look at all buttons in the workspace page that might be missing aria
# Look at the Files tab Refresh button
