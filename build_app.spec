# -*- mode: python ; coding: utf-8 -*-
import os
import sys
from PyInstaller.utils.hooks import collect_data_files

block_cipher = None

# Get the absolute path to the current directory - the working fix we had
current_dir = os.path.abspath(os.getcwd())

a = Analysis(
    ['run_app.py'],
    pathex=[current_dir],
    binaries=[],
    datas=[
        # Explicitly specify paths with exact folder names we want in output
        ('templates', 'templates'),
        ('static', 'static'),
        ('app_icon.ico', '.')
    ],
    hiddenimports=[
        'flask',
        'openai',
        'werkzeug',
        'jinja2',
        'flask.templating',
        'win32api',
        'win32con',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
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
    name='CamelAI',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='app_icon.ico'
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='CamelAI'
)
