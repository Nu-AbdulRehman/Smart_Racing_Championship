"""Builds a one-folder Windows executable in dist/SmartRacingChampionship with PyInstaller.
Run `python tools/build_exe.py` after `pip install -r requirements-build.txt`."""

import shutil
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
APP_NAME = "SmartRacingChampionship"
DIST_DIR = PROJECT_ROOT / "dist"
WORK_DIR = PROJECT_ROOT / "build"

# The game reads these folders from the app folder, three levels above each module.
DATA_FOLDERS = ["config", "data", "assets"]


def pyinstaller_arguments() -> list[str]:
    return [
        str(PROJECT_ROOT / "main.py"),
        f"--name={APP_NAME}",
        f"--paths={PROJECT_ROOT / 'src'}",
        f"--distpath={DIST_DIR}",
        f"--workpath={WORK_DIR / 'pyinstaller'}",
        f"--specpath={WORK_DIR}",
        "--windowed",
        "--noconfirm",
        "--clean",
    ]


def copy_data(app_dir: Path) -> None:
    for folder in DATA_FOLDERS:
        target = app_dir / folder
        if target.exists():
            shutil.rmtree(target)

        shutil.copytree(PROJECT_ROOT / folder, target)


def main() -> None:
    import PyInstaller.__main__

    PyInstaller.__main__.run(pyinstaller_arguments())

    app_dir = DIST_DIR / APP_NAME
    copy_data(app_dir)
    print(app_dir / f"{APP_NAME}.exe")


if __name__ == "__main__":
    main()
