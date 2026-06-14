import json, os
ROOT = r"C:\Users\22481\Documents\Z-code"
with open(os.path.join(ROOT, "_dev_artifacts", "click_test", "scored.json"), encoding="utf-8") as f:
    scored = json.load(f)
ws = [r for r in scored if r["page"] == "workspace"]
print("=== Workspace clicks ===")
for r in ws:
    keys = list(r.keys())
    safe = {k: (v if isinstance(v,(str,int,bool,float)) else str(v)[:50]) for k,v in r.items()}
    print(f"  #{safe.get('index','?'):>2} score={safe.get('score','?')} tag={safe.get('tag','-')} text='{safe.get('text','')}' modal={safe.get('modal_opened','-')} issues={safe.get('issues',[])[:1]}")
