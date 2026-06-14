import json, os
ROOT = r"C:\Users\22481\Documents\Z-code"
with open(os.path.join(ROOT, "_dev_artifacts", "click_test", "scored_final.json"), encoding="utf-8") as f:
    out = json.load(f)
# Find work #19
for i in out:
    if i["page"] == "work" and i["idx"] == 19:
        print(f"work #19: {i}")
    if i["page"] == "workspace" and i["idx"] in (8,9,10):
        print(f"workspace #{i['idx']}: {i}")
