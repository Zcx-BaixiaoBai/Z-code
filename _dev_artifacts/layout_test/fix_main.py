import os
path = r"C:\Users\22481\Documents\Z-code\frontend\src\pages\SettingsPage.tsx"
src = open(path, encoding="utf-8", errors="replace").read()
old = '''    <div className="flex h-full flex-col animate-soft-in" style={{ backgroundColor: 'var(--bg-primary)' }}>
      <header className="header-bar">'''
new = '''    <main className="flex h-full flex-col animate-soft-in" style={{ backgroundColor: 'var(--bg-primary)' }} aria-label="Settings">
      <header className="header-bar">'''
if old in src:
    src = src.replace(old, new)
    # Find the matching closing — search for "    </div>\n  );\n" pattern
    closing_patterns = ['    </div>\n  );', '  );\n}']
    for pat in closing_patterns:
        idx = src.rfind(pat)
        if idx > 0:
            src = src[:idx] + '</main>\n' + pat + src[idx+len(pat):]
            break
    open(path, "w", encoding="utf-8").write(src)
    print("PATCHED SettingsPage with <main>")
else:
    print("NOT FOUND")
