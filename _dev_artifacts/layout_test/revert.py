path = r"C:\Users\22481\Documents\Z-code\frontend\src\pages\SettingsPage.tsx"
src = open(path, encoding="utf-8", errors="replace").read()
# Revert main back to div
src = src.replace('<main className="flex h-full flex-col animate-soft-in" style={{ backgroundColor: \'var(--bg-primary)\' }} aria-label="Settings">', '<div className="flex h-full flex-col animate-soft-in" style={{ backgroundColor: \'var(--bg-primary)\' }}>')
src = src.replace('</main>', '</div>', 1)
open(path, "w", encoding="utf-8").write(src)
print("REVERTED")
