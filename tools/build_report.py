"""Merges report/sections/*.md into report/report.md, then report.pdf through pandoc and Typst.
Run `python tools/build_report.py`; the PDF step needs requirements-build.txt installed."""

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SECTIONS_DIR = PROJECT_ROOT / "report" / "sections"
TEMPLATE = PROJECT_ROOT / "report" / "template.typ"
REPORT_MD = PROJECT_ROOT / "report" / "report.md"
REPORT_PDF = PROJECT_ROOT / "report" / "report.pdf"
TEAM_FILE = PROJECT_ROOT / "config" / "team.json"
# Sections link charts as ../experiments/results/charts/*.png, relative to report/report.md.
CHARTS_DIR = PROJECT_ROOT / "experiments" / "results" / "charts"

TITLE = "Smart Racing Championship"
SUBTITLE = "Design and Analysis of Algorithms: course project report"

SECTION_ORDER = [
    "01_title_and_introduction.md",
    "03_architecture_and_game_flow.md",
    "04_graph_model_and_cost.md",
    "04b_game_rules.md",
    "05_algorithms_graph_routing_generation.md",
    "05_algorithms_heap_dp_greedy.md",
    "05_algorithms_sorting_and_topk.md",
    "06_integration.md",
    "07_testing.md",
    "08_experiments_1_and_2.md",
    "08_experiment_3_and_4.md",
    "08_experiment_5_sorting.md",
    "09_challenges_1_and_2.md",
    "09_challenge_3.md",
    "10_conclusion.md",
]


def load_team(team_file: Path = TEAM_FILE) -> dict:
    return json.loads(team_file.read_text(encoding="utf-8"))


def title_page(team: dict) -> str:
    """The title page in Markdown, built from config/team.json."""
    lines = [f"# {TITLE}", "", f"**{SUBTITLE}**", "", "| Name | Roll No. |", "| --- | --- |"]
    for member in team["members"]:
        lines.append(f"| {member['name']} | {member['roll_number']} |")

    lines.extend(["", f"Section: {team['section']}", "", "---", ""])
    return "\n".join(lines)


def merge_sections(sections_dir: Path = SECTIONS_DIR) -> str:
    parts = []
    for name in SECTION_ORDER:
        text = (sections_dir / name).read_text(encoding="utf-8")
        parts.append(text.strip() + "\n")

    return "\n".join(parts)


def find_pandoc() -> str | None:
    try:
        import pypandoc

        return pypandoc.get_pandoc_path()
    except (ImportError, OSError):
        return shutil.which("pandoc")


def write_typst(pandoc: str, body: str, team: dict, folder: Path) -> Path:
    """Converts the body to Typst in folder/report, with the charts copied beside it so
    the image links resolve. The title page comes from the metadata, not the body."""
    shutil.copytree(CHARTS_DIR, folder / CHARTS_DIR.relative_to(PROJECT_ROOT))
    folder = folder / "report"
    folder.mkdir()

    body_file = folder / "body.md"
    body_file.write_text(body, encoding="utf-8")

    metadata = {"title": TITLE, "subtitle": SUBTITLE, **team}
    metadata_file = folder / "metadata.json"
    metadata_file.write_text(json.dumps(metadata), encoding="utf-8")

    typst_file = folder / "report.typ"
    command = [pandoc, str(body_file), "-f", "gfm", "-t", "typst", "-o", str(typst_file)]
    command += [f"--template={TEMPLATE}", f"--metadata-file={metadata_file}"]
    command += ["--syntax-highlighting=none", "--wrap=none"]
    subprocess.run(command, check=True)

    return typst_file


def export_pdf(body: str, team: dict) -> None:
    pandoc = find_pandoc()
    try:
        import typst
    except ImportError:
        typst = None

    if pandoc is None or typst is None:
        print("PDF skipped: run `pip install -r requirements-build.txt` first.")
        return

    with tempfile.TemporaryDirectory() as folder:
        typst_file = write_typst(pandoc, body, team, Path(folder))
        typst.compile(str(typst_file), output=str(REPORT_PDF), root=folder)

    print(REPORT_PDF)


def main() -> None:
    team = load_team()
    body = merge_sections()

    REPORT_MD.write_text(title_page(team) + "\n" + body, encoding="utf-8")
    print(REPORT_MD)

    export_pdf(body, team)


if __name__ == "__main__":
    main()
