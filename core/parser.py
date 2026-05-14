"""Input parsing helpers for GitHub repository identifiers."""

import re
from typing import Pattern
from urllib.parse import urlparse


_OWNER_PATTERN = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")
_REPO_PATTERN = re.compile(r"^[A-Za-z0-9._-]+$")


def parse_repo_input(value: str) -> "tuple[str, str]":
    """Parse a GitHub repository input into an ``(owner, repo)`` tuple.

    Supported formats:
    - owner/repo
    - https://github.com/owner/repo
    - http://github.com/owner/repo
    - github.com/owner/repo
    - any supported format with a trailing slash
    """
    if value is None:
        raise ValueError("Repository input is required.")

    raw_value = value.strip()
    if not raw_value:
        raise ValueError("Repository input is required.")

    if raw_value.startswith(("http://", "https://")):
        owner, repo = _parse_github_url(raw_value)
    elif raw_value.lower().startswith("github.com/"):
        owner, repo = _parse_github_url(f"https://{raw_value}")
    else:
        owner, repo = _parse_owner_repo(raw_value)

    _validate_segment(owner, "owner", _OWNER_PATTERN)
    _validate_segment(repo, "repo", _REPO_PATTERN)
    return owner, repo


def _parse_github_url(value: str) -> "tuple[str, str]":
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or parsed.netloc.lower() != "github.com":
        raise ValueError("Only GitHub repository URLs are supported.")

    if parsed.params or parsed.query or parsed.fragment:
        raise ValueError("Repository URL must not include params, query, or fragment.")

    return _split_repo_path(parsed.path)


def _parse_owner_repo(value: str) -> "tuple[str, str]":
    if "://" in value:
        raise ValueError("Only GitHub repository URLs are supported.")

    return _split_repo_path(value)


def _split_repo_path(path: str) -> "tuple[str, str]":
    normalized_path = path.strip().strip("/")
    parts = normalized_path.split("/")

    if len(parts) != 2:
        raise ValueError("Repository input must be in owner/repo format.")

    owner, repo = parts
    if not owner:
        raise ValueError("Repository owner is required.")
    if not repo:
        raise ValueError("Repository name is required.")

    return owner, repo


def _validate_segment(value: str, label: str, pattern: Pattern[str]) -> None:
    if not pattern.fullmatch(value):
        raise ValueError(f"Invalid repository {label}.")
