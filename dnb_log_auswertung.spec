# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

added_files = [
    ('templates', 'templates'),
    ('static', 'static'),
    ('docs', 'docs'),
]

hidden_imports = [
    'uvicorn.loops.auto',
    'uvicorn.protocols.http.auto',
    'uvicorn.protocols.websockets.auto',
    'uvicorn.lifespan.on',
    'fastapi',
    'jinja2',
    'reportlab',
    'matplotlib',
    'bz2',
    'app.application.import_service',
    'app.application.report_service',
    'app.domain.entities',
    'app.domain.ip_utils',
    'app.domain.requester_classification',
    'app.domain.service_catalog',
    'app.infrastructure.parser',
    'app.infrastructure.pdf_export',
    'app.infrastructure.remote_storage',
    'app.infrastructure.report_writer',
    'app.infrastructure.repository',
    'app.infrastructure.settings',
    'app.interfaces.cli',
    'app.interfaces.web',
]

a = Analysis(
    ['app/main.py'],
    pathex=[],
    binaries=[],
    datas=added_files,
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['pytest', 'tkinter', 'IPython', 'jupyter'],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='dnb_log_auswertung',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
