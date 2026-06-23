# -*- mode: python ; coding: utf-8 -*-
# Z-code Enterprise desktop spec. Run: pyinstaller --clean --noconfirm zcode-desktop.spec
from PyInstaller.utils.hooks import collect_data_files, collect_submodules
import os, sys

block_cipher = None

PROJECT_ROOT = os.getcwd()

# Frontend dist (the React build) — bundle as data files. The bundled
# FastAPI mounts them at "/" so the desktop window loads them from the
# local FastAPI directly (no Vite, no separate static server).
frontend_dist = os.path.join(PROJECT_ROOT, 'frontend', 'dist')
datas = []
if os.path.isdir(frontend_dist):
    datas.append((frontend_dist, 'frontend_dist'))
# .env so the backend picks up the same config as dev.
if os.path.exists(os.path.join(PROJECT_ROOT, '.env')):
    datas.append((os.path.join(PROJECT_ROOT, '.env'), '.'))
# v24: brand icon for the window + exe.
if os.path.exists(os.path.join(PROJECT_ROOT, 'build_assets', 'zcode.ico')):
    datas.append((os.path.join(PROJECT_ROOT, 'build_assets', 'zcode.ico'), '.'))
    print(f"[build] bundling zcode.ico")
# Backend source: bundle the whole `app` package so `import app.*` works.
datas.append((os.path.join(PROJECT_ROOT, 'backend', 'app'), 'app'))

a = Analysis(
    ['desktop.py'],
    pathex=[PROJECT_ROOT, os.path.join(PROJECT_ROOT, 'backend')],
    binaries=[],
    datas=datas,
    hiddenimports=(
        # ASGI / server
        collect_submodules('uvicorn')
        + collect_submodules('uvicorn.lifespan')
        + collect_submodules('uvicorn.loops')
        + collect_submodules('uvicorn.protocols')
        + collect_submodules('fastapi')
        # auth / DB / file-handling libs the backend imports
        + ['jose', 'jose.backends', 'jose.constants', 'jose.exceptions',
           'jose.jwe', 'jose.jwk', 'jose.jws', 'jose.jwt', 'jose.utils',
           'passlib', 'passlib.apache', 'passlib.context',
           'passlib.handlers', 'passlib.handlers.bcrypt',
           'passlib.handlers.pbkdf2', 'passlib.handlers.sha1_crypt',
           'passlib.handlers.sha256_crypt', 'passlib.handlers.sha512_crypt',
           'passlib.hash', 'passlib.ifc', 'passlib.utils', 'passlib.totp',
           'multipart', 'python_multipart',
           'python_multipart.multipart', 'python_multipart.decoders',
           'email_validator',
           'sqlalchemy.dialects.sqlite', 'sqlalchemy.dialects.postgresql',
           'aiosqlite',
           'pydantic', 'pydantic_settings', 'pydantic_core',
           'pydantic.deprecated', 'pydantic.experimental',
           'pydantic.json', 'pydantic.types',
           'pydantic_core.core', 'pydantic_core._pydantic_core',
           'httpx', 'httpx_sse', 'aiohttp', 'httpcore', 'websockets',
           'anyio', 'sniffio', 'certifi', 'charset_normalizer',
           'requests', 'urllib3', 'h11', 'idna',
           'packaging', 'typing_extensions', 'annotated_types',
           'PIL', 'PIL.Image']
        # our app
        + collect_submodules('app')
        + collect_submodules('app.routers')
        + collect_submodules('app.services')
        + collect_submodules('app.models')
        + collect_submodules('app.database')
    ),
    hookspath=[],
    runtime_hooks=[],
    excludes=[
        'tkinter', 'matplotlib', 'numpy', 'scipy', 'pandas',
        'pytest', 'IPython', 'jupyter', 'notebook',
        'PyQt5', 'PySide2',  # only need PyQt6
        'chromadb',  # we use SQLite-only QA, not vector db
        'onnxruntime', 'torch', 'tensorflow',
        'test', 'tests', 'unittest',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='zcode-desktop',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
    icon=os.path.join(PROJECT_ROOT, "build_assets", "zcode.ico")
        if os.path.exists(os.path.join(PROJECT_ROOT, "build_assets", "zcode.ico"))
        else None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    name='zcode-desktop',
)
