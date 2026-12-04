"""Rebuilds the summary tables from the raw per-run CSVs, so no experiment is timed again.
Run: python -m experiments.resummarize"""

from pathlib import Path

from experiments import exp1_traversal, exp2_shortest_path, exp3_dp_greedy, exp4_event_pq
from experiments.exp5_sorting import summary_table as exp5_summary_table
from experiments.harness import RAW_RESULTS_DIR, read_rows, write_csv

# Raw timing file -> (summary file, the experiment's own summary function).
CSV_SUMMARIES = {
    "exp1_traversal.csv": ("exp1_summary.csv", exp1_traversal.summary_table),
    "exp2_shortest_path.csv": ("exp2_summary.csv", exp2_shortest_path.summary_table),
    "exp3_dp_greedy.csv": ("exp3_summary.csv", exp3_dp_greedy.summary_table),
    "exp4_event_pq.csv": ("exp4_summary.csv", exp4_event_pq.summary_table),
}


def resummarize(raw_dir: Path = RAW_RESULTS_DIR) -> list[Path]:
    """Writes every exp*_summary.csv, and exp5_summary.md, from the raw rows in raw_dir."""
    written = []

    for raw_name, (summary_name, summary_table) in CSV_SUMMARIES.items():
        table = summary_table(read_rows(raw_dir / raw_name))
        written.append(write_csv(table, raw_dir / summary_name))

    exp5_path = raw_dir / "exp5_summary.md"
    exp5_table = exp5_summary_table(read_rows(raw_dir / "exp5_sorting.csv"))
    exp5_path.write_text(exp5_table + "\n", encoding="utf-8")
    written.append(exp5_path)

    return written


if __name__ == "__main__":
    for path in resummarize():
        print(path)
