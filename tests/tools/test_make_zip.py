import zipfile

from tools.make_zip import make_zip, zip_name


def test_name_joins_roll_numbers_and_section():
    team = {"section": "BCS-5A", "members": [{"roll_number": "24I-1"}, {"roll_number": "24I-2"}]}

    assert zip_name(team) == "24I-1_24I-2_BCS-5A.zip"


def test_zip_holds_committed_files_only(tmp_path):
    output = make_zip(tmp_path)

    names = zipfile.ZipFile(output).namelist()
    prefix = output.stem + "/"

    assert prefix + "pyproject.toml" in names
    for name in names:
        assert "__pycache__" not in name
        assert ".venv/" not in name
