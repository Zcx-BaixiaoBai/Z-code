import os, sys, runpy
for p in [r"C:\Users\22481\Documents\Z-code\backend\.uv.out", r"C:\Users\22481\Documents\Z-code\backend\.uv.err", r"C:\Users\22481\Documents\Z-code\backend\zcode_enterprise.db"]:
    try: os.remove(p)
    except OSError: pass
for d in [r"C:\Users\22481\Documents\Z-code\backend\__pycache__", r"C:\Users\22481\Documents\Z-code\backend\app\__pycache__", r"C:\Users\22481\Documents\Z-code\backend\app\routers\__pycache__"]:
    import shutil
    shutil.rmtree(d, ignore_errors=True)
sys.argv = [r"C:\Users\22481\Documents\Z-code\tests_regress_v3.py"]
runpy.run_path(r"C:\Users\22481\Documents\Z-code\tests_regress_v3.py", run_name="__main__")
