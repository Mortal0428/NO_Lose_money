# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for No Lose Money."""

import os
from pathlib import Path

block_cipher = None
src = Path("src/no_lose")

a = Analysis(
    ["main.py"],
    pathex=["src"],
    binaries=[],
    datas=[
        (str(src / "assets"), "no_lose/assets"),
        ("E:\\python\\Lib\\site-packages\\playwright\\driver", "playwright/driver"),
        ("E:\\python\\Lib\\site-packages\\ddddocr\\*.onnx", "ddddocr"),
    ],
    hiddenimports=[
        "no_lose",
        "no_lose.gui",
        "no_lose.browser_flow",
        "no_lose.config",
        "no_lose.pet_window",
        "no_lose.time_source",
        "no_lose.demo_flow",
        "no_lose.audit_log",
        "no_lose.runner",
        "no_lose.notifier",
        "ddddocr",
        "playwright",
        "PIL",
        "plyer",
        "pystray",
        "pystray._base",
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
    name="NoLoseMoney",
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
    icon="assets/NoLoseMoney.ico",
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="NoLoseMoney",
)