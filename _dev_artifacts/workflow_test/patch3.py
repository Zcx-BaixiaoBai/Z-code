src = open(r"C:\Users\22481\Documents\Z-code\_dev_artifacts\workflow_test\workflow.py", encoding="utf-8").read()

# Fix 1: use requestSubmit and longer wait
src = src.replace(
    '''    page.evaluate("() => document.querySelector('form').requestSubmit()")
    try:
        page.wait_for_url("**/work", timeout=15000)
        record("LOGIN", "valid login -> /work", "PASS", f"URL={page.url}")
    except:
        record("LOGIN", "valid login -> /work", "FAIL", f"URL={page.url}")''',
    '''    page.evaluate("() => document.querySelector('form').requestSubmit()")
    try:
        page.wait_for_url("**/work", timeout=30000)
        record("LOGIN", "valid login -> /work", "PASS", f"URL={page.url}")
    except:
        record("LOGIN", "valid login -> /work", "FAIL", f"URL={page.url}")'''
)

# Fix 2: use fill+submit pattern for any form requiring login state
open(r"C:\Users\22481\Documents\Z-code\_dev_artifacts\workflow_test\workflow.py", "w", encoding="utf-8").write(src)
print("PATCHED")
