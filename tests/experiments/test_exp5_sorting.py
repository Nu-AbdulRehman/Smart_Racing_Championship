import csv

from experiments import exp5_sorting


def test_k_values_are_distinct_and_in_range():
    assert exp5_sorting.k_values(10) == [1, 10, 5, 9]
    assert exp5_sorting.k_values(1) == [1]


def test_quick_run_writes_csv_inputs_and_charts(tmp_path):
    rows = exp5_sorting.run((10, 30), tmp_path)

    with (tmp_path / "raw" / "exp5_sorting.csv").open(encoding="utf-8") as file:
        assert len(list(csv.DictReader(file))) == len(rows)

    assert (tmp_path / "raw" / "exp5_inputs.json").exists()
    assert len(list((tmp_path / "charts").glob("*.png"))) == 4
    assert "| merge_sort | 10 |" in exp5_sorting.summary_table(rows)
