from tools.build_report import SECTION_ORDER, SECTIONS_DIR, merge_sections, title_page


def test_order_lists_every_section_once():
    on_disk = []
    for path in SECTIONS_DIR.glob("*.md"):
        on_disk.append(path.name)

    assert len(SECTION_ORDER) == len(set(SECTION_ORDER))
    assert set(SECTION_ORDER) == set(on_disk)


def test_title_page_lists_every_member_and_the_section():
    team = {"section": "B", "members": [{"name": "A. Member", "roll_number": "24I-0001"}]}
    page = title_page(team)

    assert page.startswith("# Smart Racing Championship")
    assert "| A. Member | 24I-0001 |" in page
    assert "Section: B" in page


def test_sections_carry_no_title_page_of_their_own():
    assert merge_sections().startswith("## 2. Introduction")
