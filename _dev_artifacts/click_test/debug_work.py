import json, os
ROOT = r"C:\Users\22481\Documents\Z-code"
with open(os.path.join(ROOT, "_dev_artifacts", "click_test", "scored.json"), encoding="utf-8") as f:
    scored = json.load(f)
work = [r for r in scored if r["page"] == "work"]
print("=== Work clicks ===")
for r in work:
    safe = {k: (v if isinstance(v,(str,int,bool,float)) else str(v)[:50]) for k,v in r.items()}
    print(f"  #{safe.get('index','?'):>2} score={safe.get('score','?'):>2} text='{safe.get('text','')}' aria='{safe.get('aria_label','')}' modal={safe.get('modal_opened','-')}")
