"""No Lose Money - Entry point for PyInstaller packaging."""
import sys
import os


def _frozen_base() -> str | None:
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return None


def _setup_playwright_driver() -> None:
    """Point Playwright to its bundled driver when frozen."""
    if not getattr(sys, "frozen", False):
        return
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass is None:
        return
    driver_dir = os.path.join(meipass, "playwright", "driver")
    if os.path.isdir(driver_dir):
        os.environ["PLAYWRIGHT_DRIVER_PATH"] = driver_dir


def _patch_config_path() -> None:
    """Ensure config.json is loaded from beside the exe, not inside _MEIPASS."""
    base = _frozen_base()
    if base is None:
        return
    cfg = os.path.join(base, "config.json")
    if not os.path.exists(cfg):
        example = os.path.join(base, "config.example.json")
        if os.path.exists(example):
            import shutil
            shutil.copy2(example, cfg)


def main() -> None:
    _setup_playwright_driver()
    _patch_config_path()
    from no_lose.gui import main as gui_main
    gui_main()


if __name__ == "__main__":
    main()