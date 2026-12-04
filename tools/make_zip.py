"""Builds the submission ZIP from the last commit plus the built game, as <roll>_..._<section>.zip.
Run `python tools/build_exe.py` first; roll numbers and section come from config/team.json."""

import json
import subprocess
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TEAM_FILE = PROJECT_ROOT / "config" / "team.json"
EXECUTABLE_DIR = PROJECT_ROOT / "dist" / "SmartRacingChampionship"


def zip_name(team: dict) -> str:
    parts = []
    for member in team["members"]:
        parts.append(member["roll_number"])

    parts.append(team["section"])
    return "_".join(parts) + ".zip"


def working_notes() -> list[str]:
    """Root Markdown files other than the README, and docs/plan: team notes, not the submission."""
    listing = subprocess.run(
        ["git", "ls-tree", "--name-only", "HEAD"],
        cwd=PROJECT_ROOT,
        check=True,
        capture_output=True,
        text=True,
    )

    notes = ["docs/plan"]
    for name in listing.stdout.split():
        if name.endswith(".md") and name != "README.md":
            notes.append(name)

    return notes


def add_executable(output: Path, executable_dir: Path) -> None:
    """Copies the one-folder build into the archive under executable/."""
    prefix = output.stem + "/executable/" + executable_dir.name + "/"

    with zipfile.ZipFile(output, "a", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(executable_dir.rglob("*")):
            if path.is_file():
                archive.write(path, prefix + path.relative_to(executable_dir).as_posix())


def make_zip(
    output_dir: Path = PROJECT_ROOT / "dist", executable_dir: Path | None = EXECUTABLE_DIR
) -> Path:
    team = json.loads(TEAM_FILE.read_text(encoding="utf-8"))
    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / zip_name(team)

    # Only committed files go in, so caches, virtual environments and local settings stay out.
    prefix = output.stem + "/"
    command = ["git", "archive", "--format=zip", f"--prefix={prefix}", "-o", str(output), "HEAD"]
    command += ["--", "."]
    for note in working_notes():
        command.append(f":(exclude){note}")

    subprocess.run(command, cwd=PROJECT_ROOT, check=True)

    if executable_dir is not None:
        add_executable(output, executable_dir)

    return output


if __name__ == "__main__":
    if not EXECUTABLE_DIR.is_dir():
        raise SystemExit(f"Missing {EXECUTABLE_DIR}. Run `python tools/build_exe.py` first.")

    print(make_zip())
