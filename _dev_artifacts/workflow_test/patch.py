path = r"C:\Users\22481\Documents\Z-code\_dev_artifacts\workflow_test\workflow.py"
src = open(path, encoding="utf-8").read()
old = '''    # Check that Sign in is disabled when fields empty
    submit_btn = page.locator('button[type="submit"]').first
    disabled = submit_btn.get_attribute("disabled")
    if disabled is not None:
        record("LOGIN", "empty fields disable submit", "PASS", f"disabled={disabled}")
    else:
        record("LOGIN", "empty fields disable submit", "WARN", "button not disabled")'''
new = '''    # Check that Sign in is disabled when fields empty
    try:
        submit_btn = page.locator('form button[type="submit"]').first
        disabled = submit_btn.is_disabled()
        if disabled:
            record("LOGIN", "empty fields disable submit", "PASS")
        else:
            record("LOGIN", "empty fields disable submit", "WARN", "button not disabled")
    except Exception as e:
        record("LOGIN", "check submit disabled", "WARN", str(e)[:60])'''
if old in src:
    src = src.replace(old, new)
    open(path, "w", encoding="utf-8").write(src)
    print("PATCHED")
else:
    print("NOT FOUND")
