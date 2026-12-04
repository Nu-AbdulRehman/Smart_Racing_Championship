import csv
import shutil

from experiments.harness import RAW_RESULTS_DIR
from experiments.resummarize import CSV_SUMMARIES, resummarize


def read_table(path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def test_summaries_rebuilt_from_raw_rows_keep_medians_and_add_means(tmp_path):
    for raw_name in list(CSV_SUMMARIES) + ["exp5_sorting.csv"]:
        shutil.copy(RAW_RESULTS_DIR / raw_name, tmp_path / raw_name)

    resummarize(tmp_path)

    for summary_name, _ in CSV_SUMMARIES.values():
        rebuilt = read_table(tmp_path / summary_name)
        committed = read_table(RAW_RESULTS_DIR / summary_name)

        assert rebuilt == committed
        assert any(column.startswith("mean_ns") for column in rebuilt[0])

    assert "mean ms" in (tmp_path / "exp5_summary.md").read_text(encoding="utf-8")
