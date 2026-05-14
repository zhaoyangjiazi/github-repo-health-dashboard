"""GitHub REST API client for public repository health analysis."""

import os
from typing import Any, Dict, List, Optional

import requests


class GitHubAPIError(Exception):
    """User-facing GitHub API error."""


class GitHubClient:
    """Small wrapper around the GitHub REST API."""

    base_url = "https://api.github.com"

    def __init__(self, token: Optional[str] = None, timeout: int = 10) -> None:
        self.timeout = timeout
        self.token = token if token is not None else os.getenv("GITHUB_TOKEN")
        self.rate_limit_remaining: Optional[int] = None
        self.rate_limit_reset: Optional[int] = None

        self.headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "github-repo-health-dashboard",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self.token:
            self.headers["Authorization"] = f"Bearer {self.token}"

    def get_repo(self, owner: str, repo: str) -> Dict[str, Any]:
        return self._request("GET", f"/repos/{owner}/{repo}")

    def get_languages(self, owner: str, repo: str) -> Dict[str, int]:
        return self._request("GET", f"/repos/{owner}/{repo}/languages")

    def get_commits(
        self, owner: str, repo: str, per_page: int = 100
    ) -> List[Dict[str, Any]]:
        return self._request(
            "GET",
            f"/repos/{owner}/{repo}/commits",
            params={"per_page": self._clamp_per_page(per_page)},
        )

    def get_issues(
        self, owner: str, repo: str, per_page: int = 100
    ) -> List[Dict[str, Any]]:
        return self._request(
            "GET",
            f"/repos/{owner}/{repo}/issues",
            params={"state": "all", "per_page": self._clamp_per_page(per_page)},
        )

    def get_pulls(
        self, owner: str, repo: str, per_page: int = 100
    ) -> List[Dict[str, Any]]:
        return self._request(
            "GET",
            f"/repos/{owner}/{repo}/pulls",
            params={"state": "all", "per_page": self._clamp_per_page(per_page)},
        )

    def _request(
        self,
        method: str,
        path: str,
        params: Optional[Dict[str, Any]] = None,
    ) -> Any:
        url = f"{self.base_url}{path}"

        try:
            response = requests.request(
                method,
                url,
                headers=self.headers,
                params=params,
                timeout=self.timeout,
            )
        except requests.Timeout as exc:
            raise GitHubAPIError("GitHub API 请求超时，请稍后重试。") from exc
        except requests.ConnectionError as exc:
            raise GitHubAPIError("无法连接到 GitHub API，请检查网络连接后重试。") from exc
        except requests.RequestException as exc:
            raise GitHubAPIError("GitHub API 请求失败，请稍后重试。") from exc

        self._update_rate_limit(response)

        if response.status_code == 404:
            raise GitHubAPIError("仓库不存在，或该仓库不是公开仓库。")
        if response.status_code in {403, 429}:
            raise GitHubAPIError(self._rate_limit_message(response))
        if not response.ok:
            raise GitHubAPIError(
                f"GitHub API 请求失败，状态码：{response.status_code}。"
            )

        try:
            return response.json()
        except ValueError as exc:
            raise GitHubAPIError("GitHub API 返回了无法解析的数据。") from exc

    def _update_rate_limit(self, response: requests.Response) -> None:
        remaining = response.headers.get("x-ratelimit-remaining")
        reset = response.headers.get("x-ratelimit-reset")

        self.rate_limit_remaining = _to_int_or_none(remaining)
        self.rate_limit_reset = _to_int_or_none(reset)

    def _rate_limit_message(self, response: requests.Response) -> str:
        message = "GitHub API 访问受限或已触发限流。"
        if self.rate_limit_remaining == 0:
            message = "GitHub API 限流额度已用完。"

        reset_text = ""
        if self.rate_limit_reset is not None:
            reset_text = f" 限流重置时间戳：{self.rate_limit_reset}。"

        api_message = self._extract_api_message(response)
        detail = f" GitHub 返回：{api_message}。" if api_message else ""

        return (
            f"{message}{reset_text}{detail}"
            "可以配置 GITHUB_TOKEN 提高公开仓库查询的稳定性。"
        )

    def _extract_api_message(self, response: requests.Response) -> str:
        try:
            payload = response.json()
        except ValueError:
            return ""

        if isinstance(payload, dict):
            raw_message = payload.get("message")
            if isinstance(raw_message, str):
                return raw_message
        return ""

    def _clamp_per_page(self, per_page: int) -> int:
        return max(1, min(int(per_page), 100))


def _to_int_or_none(value: Optional[str]) -> Optional[int]:
    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None
