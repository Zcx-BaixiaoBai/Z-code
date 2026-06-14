import os
ROOT = r"C:\Users\22481\Documents\Z-code\frontend\src"
path = os.path.join(ROOT, "pages/WorkPage.tsx")
src = open(path, encoding="utf-8").read()
import re
# Match the Computer Use pill block
old_pattern = r"className=\{`composer-pill \$\{computerOn \? \(computerStatus === 'active' \? 'composer-pill-on' : 'composer-pill-warn'\) : ''\}`\}\s*\n\s*onClick=\{.*?\}\s*\n\s*title=\{.*?\}\s*\n\s*>\s*\n\s*<MonitorSmartphone.*?Computer Use.*?\n\s*</button>"
m = re.search(old_pattern, src, re.DOTALL)
if m:
    print("FOUND block, replacing")
    new_block = m.group(0)
    # Insert aria-label and aria-pressed before the closing >
    new_block = new_block.replace(
        "title={computerOn",
        'aria-label="Toggle Computer Use for this turn" aria-pressed={computerOn}\n          title={computerOn'
    )
    src = src.replace(m.group(0), new_block)
    open(path, "w", encoding="utf-8").write(src)
    print("PATCHED")
else:
    print("PATTERN NOT FOUND")
    # fallback: literal match with proper escape
    old = '''title={computerOn ? (computerStatus === 'active' ? 'Computer Use is active and will be included' : 'Computer Use is off — will be turned on for this turn') : 'Include Computer Use for this turn'}
        >'''
    new = '''title={computerOn ? (computerStatus === 'active' ? 'Computer Use is active and will be included' : 'Computer Use is off — will be turned on for this turn') : 'Include Computer Use for this turn'}
          aria-label="Toggle Computer Use for this turn"
          aria-pressed={computerOn}
        >'''
    if old in src:
        src = src.replace(old, new)
        open(path, "w", encoding="utf-8").write(src)
        print("PATCHED via fallback")
