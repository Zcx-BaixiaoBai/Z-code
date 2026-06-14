import json, os
ROOT = r"C:\Users\22481\Documents\Z-code"
with open(os.path.join(ROOT, "_dev_artifacts", "click_test", "click_log.json"), encoding="utf-8") as f:
    data = json.load(f)
results = data["results"]

def score(r):
    s = 0
    issues = []
    if not r.get("click_error"):
        s += 2
    else:
        issues.append(f"click_err={r['click_error'][:30]}")
    if r.get("modal_opened") or r.get("url_changed") or r.get("toasts_after", 0) > 0:
        s += 2
    else:
        s += 1
    aria = r.get("aria", "") or ""
    text = r.get("text", "") or ""
    if aria or (text and len(text.strip()) > 0):
        s += 2
    else:
        issues.append("no_aria_no_text")
    txt_l = text.lower()
    is_destructive = any(k in txt_l for k in ["delete", "remove", "reset password", "force"])
    if is_destructive and r.get("modal_opened"):
        s += 2
    elif is_destructive:
        issues.append("destructive_no_confirm")
        s += 0
    elif not is_destructive:
        s += 2
    else:
        s += 1
    tag = r.get("tag", "")
    if tag in ("BUTTON", "A"):
        s += 2
    elif tag == "DIV":
        s += 1
    return s, issues

# Get score breakdown per button
out = []
for r in results:
    if "error" in r and "navigation" in r.get("error", ""):
        continue
    s, issues = score(r)
    out.append({
        "page": r["page"],
        "idx": r["index"],
        "tag": r.get("tag", "-"),
        "text": (r.get("text") or "").strip()[:40],
        "aria": r.get("aria", "") or "",
        "score": s,
        "issues": issues,
        "modal_opened": r.get("modal_opened", False),
        "screenshot": r.get("screenshot", ""),
    })

with open(os.path.join(ROOT, "_dev_artifacts", "click_test", "scored_final.json"), "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)
print(f"Total scored: {len(out)}")
from collections import Counter
hist = Counter(i["score"] for i in out)
print(f"Score distribution: {dict(sorted(hist.items()))}")
print()
print("=== Low scores (need attention) ===")
for i in sorted(out, key=lambda x: x["score"]):
    if i["score"] < 8 and not (i["text"] == "" and "timeout" in str(i.get("issues", []))):
        print(f"  page={i['page']:14} #{i['idx']:>2} score={i['score']} text='{i['text']}' issues={i['issues']}")
