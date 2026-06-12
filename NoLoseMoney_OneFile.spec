# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for No Lose Money (Single File)."""

import os
from pathlib import Path
import playwright
import ddddocr

playwright_driver_path = str(Path(playwright.__file__).resolve().parent / "driver")
ddddocr_onnx_pattern = str(Path(ddddocr.__file__).resolve().parent / "*.onnx")

block_cipher = None
src = Path("src/no_lose")

a = Analysis(
    ["main.py"],
    pathex=["src"],
    binaries=[],
    datas=[
        (str(src / "assets"), "no_lose/assets"),
        (playwright_driver_path, "playwright/driver"),
        (ddddocr_onnx_pattern, "ddddocr"),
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
    a.binaries,
    a.zipfiles,
    a.datas,
    name="NoLoseMoney",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="assets/NoLoseMoney.ico",
)
