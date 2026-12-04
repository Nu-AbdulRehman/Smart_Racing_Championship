"""Builds the submission ZIP from the last commit: 24I-XXXX_24I-YYYY_24I-ZZZZ_Section.zip.
Run `python tools/make_zip.py`; roll numbers and section come from config/team.json."""

import json
import subprocess
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TEAM_FILE = PROJECT_ROOT / "config" / "team.json"


def zip_name(team: dict) -> str:
    parts = []
    for member in team["members"]:
        parts.append(member["roll_number"])

    parts.append(team["section"])
    return "_".join(parts) + ".zip"


def make_zip(output_dir: Path = PROJECT_ROOT / "dist") -> Path:
    team = json.loads(TEAM_FILE.read_text(encoding="utf-8"))
    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / zip_name(team)

    # Only committed files go in, so caches, virtual environments and local settings stay out.
    prefix = output.stem + "/"
    command = ["git", "archive", "--format=zip", f"--prefix={prefix}", "-o", str(output), "HEAD"]
    subprocess.run(command, cwd=PROJECT_ROOT, check=True)

    return output


if __name__ == "__main__":
    print(make_zip())
