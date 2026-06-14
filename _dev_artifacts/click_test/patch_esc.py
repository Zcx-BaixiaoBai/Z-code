import os
ROOT = r"C:\Users\22481\Documents\Z-code\frontend\src"
path = os.path.join(ROOT, "pages/WorkPage.tsx")
src = open(path, encoding="utf-8").read()

# Extend the existing mousedown handler to also close reasoning/sandbox dropdowns,
# and add a keyboard handler to close any open dropdown on Escape.
old_block = """  useEffect(() => {
    const handler = (e: MouseEvent) => {
      const t = e.target as HTMLElement;
      if (!t.closest('[data-menu="model"]')) setModelOpen(false);
      if (!t.closest('[data-menu="perms"]')) setPermsOpen(false);
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, []);"""

new_block = """  useEffect(() => {
    const handler = (e: MouseEvent) => {
      const t = e.target as HTMLElement;
      if (!t.closest('[data-menu="model"]')) setModelOpen(false);
      if (!t.closest('[data-menu="perms"]')) setPermsOpen(false);
      if (!t.closest('[data-menu="reasoning"]')) setReasoningOpen(false);
      if (!t.closest('[data-menu="sandbox"]')) setSandboxOpen(false);
      if (!t.closest('[data-menu="kb"]')) setKbMenuOpen?.(false);
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, []);

  // v10-UX-1: Escape closes any open composer dropdown so keyboard-only
  // operators can dismiss menus without reaching for the mouse.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return;
      if (modelOpen) { setModelOpen(false); e.stopPropagation(); return; }
      if (permsOpen) { setPermsOpen(false); e.stopPropagation(); return; }
      if (reasoningOpen) { setReasoningOpen(false); e.stopPropagation(); return; }
      if (sandboxOpen) { setSandboxOpen(false); e.stopPropagation(); return; }
    };
    document.addEventListener('keydown', onKey, true);
    return () => document.removeEventListener('keydown', onKey, true);
  }, [modelOpen, permsOpen, reasoningOpen, sandboxOpen]);"""

if old_block in src:
    src = src.replace(old_block, new_block)
    open(path, "w", encoding="utf-8").write(src)
    print("PATCHED: WorkPage Escape handler")
else:
    print("NOT FOUND: WorkPage Escape handler")
