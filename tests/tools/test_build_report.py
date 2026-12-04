from tools.build_report import SECTION_ORDER, SECTIONS_DIR, merge_sections


def test_order_lists_every_section_once():
    on_disk = []
    for path in SECTIONS_DIR.glob("*.md"):
        on_disk.append(path.name)

    assert len(SECTION_ORDER) == len(set(SECTION_ORDER))
    assert set(SECTION_ORDER) == set(on_disk)


def test_merged_report_starts_with_the_title_page():
    report = merge_sections()

    assert report.startswith("# Smart Racing Championship")
    assert "24I-XXXX" in report
    assert "[SECTION]" in report
