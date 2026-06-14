import os
path = r"C:\Users\22481\Documents\Z-code\frontend\src\pages\SettingsPage.tsx"
src = open(path, encoding="utf-8", errors="replace").read()
# The structure: ... </div> </div> </div> ) ; } - the third </div> is wrong
old = '''      </div>
</div>
    </div>
  );
};'''
new = '''      </div>
    </div>
  );
};'''
if old in src:
    src = src.replace(old, new, 1)
    open(path, "w", encoding="utf-8").write(src)
    print("PATCHED: removed extra </div>")
else:
    print("NOT FOUND exact pattern")
