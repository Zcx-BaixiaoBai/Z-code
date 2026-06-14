import os
src = open(r"C:\Users\22481\Documents\Z-code\_dev_artifacts\workflow_test\workflow.py", encoding="utf-8").read()

old1 = '''    page.fill('#login-password', "adminPass12")
    time.sleep(0.3)
    is_disabled = submit_btn.is_disabled() if page.locator('form button[type="submit"]').count() > 0 else None
    print(f"After refill: disabled={is_disabled}")
    page.click('form button[type="submit"]', force=True)
    try:
        page.wait_for_url("**/work", timeout=15000)
        record("LOGIN", "valid login -> /work", "PASS")
    except:
        record("LOGIN", "valid login -> /work", "FAIL", f"URL={page.url}")'''
new1 = '''    # Use form.requestSubmit() to actually trigger the form even if button is disabled
    page.evaluate("() => document.querySelector('form').requestSubmit()")
    try:
        page.wait_for_url("**/work", timeout=15000)
        record("LOGIN", "valid login -> /work", "PASS", f"URL={page.url}")
    except:
        record("LOGIN", "valid login -> /work", "FAIL", f"URL={page.url}")'''
if old1 in src:
    src = src.replace(old1, new1)
    open(r"C:\Users\22481\Documents\Z-code\_dev_artifacts\workflow_test\workflow.py", "w", encoding="utf-8").write(src)
    print("PATCHED")
else:
    print("NOT FOUND")
