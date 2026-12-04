import zipfile

from tools.make_zip import make_zip, zip_name


def test_name_joins_roll_numbers_and_section():
    team = {"section": "BCS-5A", "members": [{"roll_number": "24I-1"}, {"roll_number": "24I-2"}]}

    assert zip_name(team) == "24I-1_24I-2_BCS-5A.zip"


def test_zip_holds_committed_files_only(tmp_path):
    output = make_zip(tmp_path, executable_dir=None)

    names = zipfile.ZipFile(output).namelist()
    prefix = output.stem + "/"

    assert prefix + "pyproject.toml" in names
    for name in names:
        assert "__pycache__" not in name
        assert ".venv/" not in name


def test_zip_leaves_out_the_team_notes(tmp_path):
    output = make_zip(tmp_path, executable_dir=None)

    prefix = output.stem + "/"
    root_markdown = []
    for name in zipfile.ZipFile(output).namelist():
        relative = name.removeprefix(prefix)
        assert not relative.startswith("docs/plan/")
        if relative.endswith(".md") and "/" not in relative:
            root_markdown.append(relative)

    assert root_markdown == ["README.md"]


def test_zip_carries_the_built_game(tmp_path):
    build = tmp_path / "build" / "SmartRacingChampionship"
    (build / "_internal").mkdir(parents=True)
    (build / "SmartRacingChampionship.exe").write_bytes(b"exe")
    (build / "_internal" / "base.dll").write_bytes(b"dll")

    output = make_zip(tmp_path / "out", executable_dir=build)

    prefix = output.stem + "/executable/SmartRacingChampionship/"
    names = zipfile.ZipFile(output).namelist()
    assert prefix + "SmartRacingChampionship.exe" in names
    assert prefix + "_internal/base.dll" in names
