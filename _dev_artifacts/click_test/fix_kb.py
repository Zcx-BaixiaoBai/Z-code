import os
ROOT = r"C:\Users\22481\Documents\Z-code\frontend\src"
path = os.path.join(ROOT, "pages/WorkPage.tsx")
src = open(path, encoding="utf-8").read()

# Remove the bad optional chain - kbMenuOpen doesn't exist in WorkPage
src = src.replace("      if (!t.closest('[data-menu=\"kb\"]')) setKbMenuOpen?.(false);", "")

open(path, "w", encoding="utf-8").write(src)
print("Removed bad kbMenuOpen reference")
