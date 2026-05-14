import pytest

from core.parser import parse_repo_input


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("owner/repo", ("owner", "repo")),
        ("https://github.com/owner/repo", ("owner", "repo")),
        ("http://github.com/owner/repo", ("owner", "repo")),
        ("github.com/owner/repo", ("owner", "repo")),
        ("https://github.com/owner/repo/", ("owner", "repo")),
        ("owner/repo/", ("owner", "repo")),
    ],
)
def test_parse_repo_input_valid_formats(value, expected):
    assert parse_repo_input(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        "",
        "   ",
        "https://example.com/owner/repo",
        "owner/repo/extra",
        "owner",
        "/repo",
        "owner/",
    ],
)
def test_parse_repo_input_invalid_formats(value):
    with pytest.raises(ValueError):
        parse_repo_input(value)
