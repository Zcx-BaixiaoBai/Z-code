import json, os
from collections import Counter, defaultdict
ROOT = r"C:\Users\22481\Documents\Z-code"
with open(os.path.join(ROOT, "_dev_artifacts", "click_test", "scored_final.json"), encoding="utf-8") as f:
    out = json.load(f)
print(f"Total clicks: {len(out)}")
by_page = defaultdict(list)
for r in out:
    by_page[r["page"]].append(r)
for p, items in by_page.items():
    avg = sum(i["score"] for i in items) / max(len(items), 1)
    high = sum(1 for i in items if i["score"] >= 9)
    pct = round(high / len(items) * 100, 1)
    print(f"  {p:14} clicks={len(items):>2} avg={avg:4.1f} pct_high(9+)={pct}%")
print()
print("Score distribution:")
hist = Counter(i["score"] for i in out)
for s in sorted(hist.keys(), reverse=True):
    print(f"  score={s}: {hist[s]} ({round(hist[s]/len(out)*100,1)}%)")
