"""Merges report/sections/*.md in report order into report/report.md, then report.pdf with pandoc.
Run `python tools/build_report.py`; without pandoc it prints how to export the PDF."""

import shutil
import subprocess
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SECTIONS_DIR = PROJECT_ROOT / "report" / "sections"
REPORT_MD = PROJECT_ROOT / "report" / "report.md"
REPORT_PDF = PROJECT_ROOT / "report" / "report.pdf"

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


def merge_sections(sections_dir: Path = SECTIONS_DIR) -> str:
    parts = []
    for name in SECTION_ORDER:
        text = (sections_dir / name).read_text(encoding="utf-8")
        parts.append(text.strip() + "\n")

    return "\n".join(parts)


def export_pdf() -> None:
    if shutil.which("pandoc") is None:
        print("pandoc not found. Export the PDF with:")
        print("  pandoc report/report.md -o report/report.pdf --resource-path=.")
        return

    command = ["pandoc", str(REPORT_MD), "-o", str(REPORT_PDF), f"--resource-path={PROJECT_ROOT}"]
    subprocess.run(command, cwd=PROJECT_ROOT, check=True)
    print(REPORT_PDF)


def main() -> None:
    REPORT_MD.write_text(merge_sections(), encoding="utf-8")
    print(REPORT_MD)

    export_pdf()


if __name__ == "__main__":
    main()
