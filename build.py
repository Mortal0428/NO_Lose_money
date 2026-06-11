"""Build script for No Lose Money.

Usage:
    python build.py

Prerequisites:
    pip install pyinstaller

Output:
    dist/NoLoseMoney/NoLoseMoney.exe

Distribution:
    Copy the entire dist/NoLoseMoney/ folder to users.
    They also need to place config.json beside the exe.
"""
import subprocess
import sys
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
BUILD = ROOT / "build"


def clean() -> None:
    for d in (BUILD, DIST):
        if d.exists():
            shutil.rmtree(d)


def build() -> None:
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "NoLoseMoney_OneFile.spec",
        "--distpath", str(ROOT / "dist"),
        "--workpath", str(BUILD),
        "--noconfirm",
    ]
    subprocess.run(cmd, check=True, cwd=str(ROOT))


def copy_configs() -> None:
    for name in ("config.json", "config.example.json"):
        src = ROOT / name
        if src.exists():
            shutil.copy2(src, DIST / name)


def main() -> None:
    print("=== Building No Lose Money ===")
    clean()
    print("[1/3] PyInstaller building...")
    build()
    print("[2/3] Copying config files...")
    copy_configs()
    print(f"[3/3] Done! Output: {DIST}")
    print(f"  Exe: {DIST / 'NoLoseMoney.exe'}")
    print(f"  You can now distribute the single standalone executable: {DIST / 'NoLoseMoney.exe'}")


if __name__ == "__main__":
    main()