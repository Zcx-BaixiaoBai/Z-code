import os
ROOT = r"C:\Users\22481\Documents\Z-code\frontend\src"
path = os.path.join(ROOT, "pages/KBPage.tsx")
src = open(path, encoding="utf-8").read()

old = '''            <button
              className="rounded p-0.5"
              style={{ color: 'var(--text-tertiary)' }}
              onClick={(e) => { e.stopPropagation(); setEditing(true); setEditName(node.name); }}
              title="Rename"
            >
              <Pencil size={12} />
            </button>
            <button
              className="rounded p-0.5"
              style={{ color: 'var(--text-tertiary)' }}
              onClick={(e) => { e.stopPropagation(); onDelete(node.id); }}
              title="Delete"
            >
              <Trash2 size={12} />
            </button>'''
new = '''            <button
              className="rounded p-0.5"
              style={{ color: 'var(--text-tertiary)' }}
              onClick={(e) => { e.stopPropagation(); setEditing(true); setEditName(node.name); }}
              title={`Rename ${node.name}`}
              aria-label={`Rename ${node.name}`}
            >
              <Pencil size={12} />
            </button>
            <button
              className="rounded p-0.5"
              style={{ color: 'var(--text-tertiary)' }}
              onClick={(e) => { e.stopPropagation(); onDelete(node.id); }}
              title={`Delete ${node.name}`}
              aria-label={`Delete ${node.name}`}
            >
              <Trash2 size={12} />
            </button>'''
if old in src:
    src = src.replace(old, new)
    open(path, "w", encoding="utf-8").write(src)
    print("PATCHED: KB tree rename/delete aria-labels")
else:
    print("NOT FOUND")
