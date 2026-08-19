"""Tests for the # FILE: marker split/join helpers (src/sdlc/utils/code_files.py)."""
from src.sdlc.utils.code_files import join_code_files, split_code_files


def _round_trips(code: str) -> None:
    first = split_code_files(code)
    second = split_code_files(join_code_files(first))
    assert second == first


def test_split_single_file_without_markers_falls_back_to_main_py():
    code = "print('hello')"
    assert split_code_files(code) == {"main.py": code}


def test_split_multi_file():
    code = "# FILE: a.py\nprint('a')\n\n# FILE: b.py\nprint('b')\n"
    assert split_code_files(code) == {"a.py": "print('a')", "b.py": "print('b')"}


def test_join_is_inverse_of_split_for_multi_file():
    files = {"a.py": "print('a')", "b.py": "print('b')"}
    joined = join_code_files(files)
    assert split_code_files(joined) == files


def test_round_trip_single_file():
    _round_trips("print('hello')")


def test_round_trip_multi_file():
    _round_trips("# FILE: main.py\nprint('a')\n\n# FILE: utils.py\ndef f():\n    return 1\n")


def test_round_trip_survives_leading_and_trailing_blank_lines():
    code = "# FILE: a.py\n\n\nprint('a')\n\n\n\n# FILE: b.py\n\nprint('b')\n\n"
    _round_trips(code)


def test_round_trip_nested_filename():
    code = "# FILE: models/user.py\nclass User: pass\n\n# FILE: main.py\nfrom models.user import User\n"
    _round_trips(code)
    assert "models/user.py" in split_code_files(code)


def test_join_then_split_preserves_content_exactly():
    files = {"models/user.py": "class User:\n    pass", "main.py": "x = 1"}
    assert split_code_files(join_code_files(files)) == files
