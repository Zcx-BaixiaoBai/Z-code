import json, os
ROOT = r"C:\Users\22481\Documents\Z-code"
with open(os.path.join(ROOT, "_dev_artifacts", "click_test", "click_log.json"), encoding="utf-8") as f:
    data = json.load(f)
results = data["results"]
errors = data["console_errors"]
print(f"Total clicks: {len(results)}")
print(f"Console errors: {len(errors)}")
print()
# Score each click on 5 dimensions, 0-2 each = max 10
def score(r):
    s = 0
    issues = []
    # 1. Functional (no click error)
    if not r.get("click_error"):
        s += 2
    else:
        issues.append(f"click_error: {r['click_error'][:50]}")
    # 2. Feedback (modal opened, URL changed, or toast appeared = visual confirmation)
    if r.get("modal_opened") or r.get("url_changed") or r.get("toasts_after", 0) > 0:
        s += 2
    else:
        # No visible feedback = score 0 or 1
        # Buttons that toggle state without modal/URL change still get 1
        s += 1
    # 3. A11y (aria-label or text content present)
    if r.get("aria") or (r.get("text") and len(r.get("text", "").strip()) > 0):
        s += 2
    else:
        issues.append("no aria-label and no text")
    # 4. Confirmation (dangerous actions should have modal/confirm)
    # Heuristic: destructive words like "delete", "reset", "remove"
    text = (r.get("text") or "").lower()
    href = r.get("href") or ""
    is_destructive = any(k in text for k in ["delete", "remove", "reset password", "force"])
    if is_destructive and r.get("modal_opened"):
        s += 2
    elif is_destructive:
        issues.append("destructive action WITHOUT confirmation")
        s += 0
    elif is_destructive is False:
        s += 2  # not destructive, no need for confirm
    else:
        s += 1
    # 5. Discoverability (tag a/button vs div with role)
    if r.get("tag") in ("BUTTON", "A"):
        s += 2
    elif r.get("tag") == "DIV":
        s += 1  # div with role=button is a11y pattern but not native
    else:
        s += 1
    return s, issues

scored = []
for r in results:
    if "error" in r and "navigation" in r.get("error", ""):
        continue
    if "error" in r:
        scored.append({**r, "score": 0, "issues": [r.get("error", "")]})
        continue
    s, issues = score(r)
    scored.append({**r, "score": s, "issues": issues})

# Stats per page
from collections import defaultdict
by_page = defaultdict(list)
for r in scored:
    by_page[r["page"]].append(r)
for p, items in by_page.items():
    avg = sum(i["score"] for i in items) / max(len(items), 1)
    low = [i for i in items if i["score"] <= 4]
    print(f"  {p:14} avg={avg:4.1f} low_count={len(low)}/{len(items)}")

print()
print("=== Bottom quartile (score <= 5) ===")
low_items = sorted([i for i in scored if i["score"] <= 5], key=lambda x: x["score"])
for i in low_items[:30]:
    print(f"  score={i['score']:2} {i['page']:14} #{i.get('index','?'):2} {i.get('text','?'):30}  issues={i.get('issues',[])[:1]}")

print()
print("=== Score distribution ===")
from collections import Counter
hist = Counter(i["score"] for i in scored)
for s in sorted(hist.keys(), reverse=True):
    print(f"  score={s}: {hist[s]} clicks")

# Save scored
with open(os.path.join(ROOT, "_dev_artifacts", "click_test", "scored.json"), "w", encoding="utf-8") as f:
    json.dump(scored, f, ensure_ascii=False, indent=2)
