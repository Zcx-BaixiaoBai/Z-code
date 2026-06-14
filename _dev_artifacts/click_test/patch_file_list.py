import os
ROOT = r"C:\Users\22481\Documents\Z-code\frontend\src"
path = os.path.join(ROOT, "components/RightPanel.tsx")
src = open(path, encoding="utf-8").read()

old = '''                {files.map((file) => (
                  <button
                    key={file.path}
                    className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm text-left transition-colors duration-100"
                    style={{ color: 'var(--text-secondary)' }}
                    onClick={() => file.is_dir ? navigateTo(file.path) : undefined}
                    onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = 'var(--bg-tertiary)'; }}
                    onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = 'transparent'; }}
                  >'''
new = '''                {files.map((file) => (
                  <button
                    key={file.path}
                    className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm text-left transition-colors duration-100"
                    style={{ color: 'var(--text-secondary)' }}
                    onClick={() => file.is_dir ? navigateTo(file.path) : undefined}
                    onMouseEnter={(e) => { e.currentTarget.style.backgroundColor = 'var(--bg-tertiary)'; }}
                    onMouseLeave={(e) => { e.currentTarget.style.backgroundColor = 'transparent'; }}
                    aria-label={file.is_dir ? `Open folder ${file.name}` : `File ${file.name}${file.size ? ', ' + formatSize(file.size) : ''}`}
                  >'''
if old in src:
    src = src.replace(old, new)
    open(path, "w", encoding="utf-8").write(src)
    print("PATCHED: file list buttons aria-label")
else:
    print("NOT FOUND: file list buttons")
