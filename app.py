"""Streamlit app for the GitHub Repo Health Dashboard."""

import os
from datetime import datetime

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from core.charts import commit_line, issue_status_bar, language_bar
from core.exporter import dataframe_to_csv_bytes, to_json_bytes
from core.metrics import (
    calc_activity_score,
    calc_commit_trend,
    calc_issue_summary,
    calc_language_share,
    calc_pr_summary,
    generate_recommendations,
)
from core.parser import parse_repo_input
from services.github_api import GitHubAPIError, GitHubClient


load_dotenv()


@st.cache_data(ttl=600, show_spinner=False)
def fetch_repo(owner, repo, token_state):
    client = GitHubClient()
    data = client.get_repo(owner, repo)
    return _with_rate_limit(data, client)


@st.cache_data(ttl=600, show_spinner=False)
def fetch_languages(owner, repo, token_state):
    client = GitHubClient()
    data = client.get_languages(owner, repo)
    return _with_rate_limit(data, client)


@st.cache_data(ttl=600, show_spinner=False)
def fetch_commits(owner, repo, token_state):
    client = GitHubClient()
    data = client.get_commits(owner, repo, per_page=100)
    return _with_rate_limit(data, client)


@st.cache_data(ttl=600, show_spinner=False)
def fetch_issues(owner, repo, token_state):
    client = GitHubClient()
    data = client.get_issues(owner, repo, per_page=100)
    return _with_rate_limit(data, client)


@st.cache_data(ttl=600, show_spinner=False)
def fetch_pulls(owner, repo, token_state):
    client = GitHubClient()
    data = client.get_pulls(owner, repo, per_page=100)
    return _with_rate_limit(data, client)


def main():
    st.set_page_config(
        page_title="GitHub 仓库健康度分析看板",
        layout="wide",
    )

    _init_session_state()
    _render_sidebar()

    st.title("GitHub 仓库健康度分析看板")
    st.markdown(
        "输入任意公开 GitHub 仓库地址或 `owner/repo`，看板会基于 GitHub REST API "
        "生成仓库概况、活跃度评分、提交趋势、Issue/PR 状态、语言占比和维护建议。"
    )

    submitted_input = st.session_state.get("submitted_input", "")
    if not submitted_input:
        st.info("请在左侧输入仓库地址，或选择一个示例仓库开始分析。")
        return

    if not submitted_input.strip():
        st.warning("请输入 GitHub 仓库地址或 owner/repo。")
        return

    try:
        owner, repo_name = parse_repo_input(submitted_input)
    except ValueError:
        st.error("输入格式不正确，请使用 owner/repo 或 GitHub 仓库 URL。")
        return

    token_state = "configured" if os.getenv("GITHUB_TOKEN") else "anonymous"

    try:
        with st.spinner("正在请求 GitHub API 并生成分析结果..."):
            payloads = _fetch_all(owner, repo_name, token_state)
            report_context = _build_report_context(payloads)
    except GitHubAPIError as exc:
        message = str(exc)
        if _looks_like_rate_limit(message):
            st.warning(message)
        else:
            st.error(message)
        return
    except Exception:
        st.error("分析过程中出现异常，请稍后重试。")
        return

    _render_dashboard(report_context)


def _init_session_state():
    if "repo_input" not in st.session_state:
        st.session_state.repo_input = ""
    if "submitted_input" not in st.session_state:
        st.session_state.submitted_input = ""


def _render_sidebar():
    st.sidebar.header("查询设置")
    st.sidebar.text_input(
        "仓库地址",
        key="repo_input",
        placeholder="owner/repo 或 https://github.com/owner/repo",
    )

    if st.sidebar.button("Analyze", type="primary", use_container_width=True):
        st.session_state.submitted_input = st.session_state.repo_input

    st.sidebar.divider()
    st.sidebar.caption("示例仓库")
    for example in ("streamlit/streamlit", "pallets/flask", "psf/requests"):
        st.sidebar.button(
            example,
            key=f"example_{example}",
            on_click=_select_example,
            args=(example,),
            use_container_width=True,
        )

    st.sidebar.divider()
    if os.getenv("GITHUB_TOKEN"):
        st.sidebar.success("GitHub Token：已配置")
    else:
        st.sidebar.info("GitHub Token：未配置。公开仓库仍可查询，但 API 限流额度较低。")


def _select_example(value):
    st.session_state.repo_input = value
    st.session_state.submitted_input = value


def _fetch_all(owner, repo_name, token_state):
    repo_payload = fetch_repo(owner, repo_name, token_state)
    languages_payload = fetch_languages(owner, repo_name, token_state)
    commits_payload = fetch_commits(owner, repo_name, token_state)
    issues_payload = fetch_issues(owner, repo_name, token_state)
    pulls_payload = fetch_pulls(owner, repo_name, token_state)

    return {
        "repo": repo_payload,
        "languages": languages_payload,
        "commits": commits_payload,
        "issues": issues_payload,
        "pulls": pulls_payload,
    }


def _build_report_context(payloads):
    repo = payloads["repo"]["data"]
    languages = payloads["languages"]["data"]
    commits = payloads["commits"]["data"]
    issues = payloads["issues"]["data"]
    pulls = payloads["pulls"]["data"]

    commit_df = calc_commit_trend(commits)
    issue_summary = calc_issue_summary(issues)
    pr_summary = calc_pr_summary(pulls)
    language_df = calc_language_share(languages)
    activity_score = calc_activity_score(repo, commits, issue_summary)
    recommendations = generate_recommendations(
        activity_score, issue_summary, commit_df, language_df
    )
    summary_df = _build_summary_dataframe(repo, activity_score, issue_summary, pr_summary)
    report = _build_json_report(
        repo,
        activity_score,
        issue_summary,
        pr_summary,
        recommendations,
        commit_df,
        language_df,
        payloads,
    )

    return {
        "repo": repo,
        "commit_df": commit_df,
        "issue_summary": issue_summary,
        "pr_summary": pr_summary,
        "language_df": language_df,
        "activity_score": activity_score,
        "recommendations": recommendations,
        "summary_df": summary_df,
        "report": report,
        "rate_limit": _collect_rate_limit(payloads),
    }


def _render_dashboard(context):
    repo = context["repo"]
    st.subheader("仓库概况")
    _render_repo_overview(repo)
    _render_rate_limit(context["rate_limit"])

    st.subheader("活跃度评分")
    score = context["activity_score"]["score"]
    score_col, detail_col = st.columns([1, 3])
    score_col.metric("综合评分", f"{score:.2f} / 100")
    score_col.progress(int(score) / 100)
    detail_col.write(context["activity_score"]["explanation"])
    metric_cols = detail_col.columns(3)
    metric_cols[0].metric("提交活跃分", context["activity_score"]["commit_score"])
    metric_cols[1].metric("更新时间分", context["activity_score"]["update_score"])
    metric_cols[2].metric("Issue 压力分", context["activity_score"]["issue_score"])

    st.subheader("维护建议")
    for item in context["recommendations"]:
        st.write(f"- {item}")

    st.subheader("图表分析")
    st.plotly_chart(commit_line(context["commit_df"]), use_container_width=True)

    chart_cols = st.columns(2)
    with chart_cols[0]:
        st.plotly_chart(
            issue_status_bar(context["issue_summary"], context["pr_summary"]),
            use_container_width=True,
        )
    with chart_cols[1]:
        st.plotly_chart(language_bar(context["language_df"]), use_container_width=True)

    st.subheader("数据预览")
    tab_summary, tab_commits, tab_languages = st.tabs(["指标汇总", "提交趋势", "语言占比"])
    with tab_summary:
        st.dataframe(context["summary_df"], use_container_width=True)
    with tab_commits:
        st.dataframe(context["commit_df"], use_container_width=True)
    with tab_languages:
        st.dataframe(context["language_df"], use_container_width=True)

    st.subheader("导出报告")
    download_cols = st.columns(2)
    with download_cols[0]:
        st.download_button(
            "下载 JSON 报告",
            data=to_json_bytes(context["report"]),
            file_name=_download_name(repo, "json"),
            mime="application/json",
            use_container_width=True,
        )
    with download_cols[1]:
        st.download_button(
            "下载 CSV 数据",
            data=dataframe_to_csv_bytes(context["summary_df"]),
            file_name=_download_name(repo, "csv"),
            mime="text/csv",
            use_container_width=True,
        )


def _render_repo_overview(repo):
    name = repo.get("full_name") or repo.get("name") or "-"
    st.markdown(f"**{name}**")
    if repo.get("description"):
        st.caption(repo.get("description"))

    cols = st.columns(5)
    cols[0].metric("Stars", _safe_value(repo.get("stargazers_count")))
    cols[1].metric("Forks", _safe_value(repo.get("forks_count")))
    cols[2].metric("Watchers", _safe_value(repo.get("watchers_count")))
    cols[3].metric("Open Issues", _safe_value(repo.get("open_issues_count")))
    cols[4].metric("默认分支", repo.get("default_branch") or "-")

    meta_cols = st.columns(3)
    meta_cols[0].write(f"主要语言：{repo.get('language') or '-'}")
    meta_cols[1].write(f"创建时间：{_format_datetime(repo.get('created_at'))}")
    meta_cols[2].write(f"更新时间：{_format_datetime(repo.get('updated_at'))}")

    if repo.get("html_url"):
        st.link_button("打开 GitHub 仓库", repo["html_url"])


def _render_rate_limit(rate_limit):
    remaining = rate_limit.get("remaining")
    reset = rate_limit.get("reset")
    if remaining is None:
        st.caption("API rate limit 剩余额度：暂无响应头数据")
        return

    reset_text = _format_timestamp(reset) if reset is not None else "未知"
    st.caption(f"API rate limit 剩余额度：{remaining}，重置时间：{reset_text}")


def _build_summary_dataframe(repo, activity_score, issue_summary, pr_summary):
    rows = [
        ("仓库", repo.get("full_name") or "-"),
        ("Stars", _safe_value(repo.get("stargazers_count"))),
        ("Forks", _safe_value(repo.get("forks_count"))),
        ("Open Issues", _safe_value(repo.get("open_issues_count"))),
        ("活跃度评分", activity_score.get("score", 0)),
        ("提交活跃分", activity_score.get("commit_score", 0)),
        ("更新时间分", activity_score.get("update_score", 0)),
        ("Issue 压力分", activity_score.get("issue_score", 0)),
        ("Issue 总数", issue_summary.get("total_issues", 0)),
        ("未关闭 Issue", issue_summary.get("open_issues", 0)),
        ("已关闭 Issue", issue_summary.get("closed_issues", 0)),
        ("Issue 关闭率", f"{issue_summary.get('close_rate', 0)}%"),
        ("Issue 平均关闭天数", issue_summary.get("avg_close_days", 0)),
        ("PR 总数", pr_summary.get("total_prs", 0)),
        ("未关闭 PR", pr_summary.get("open_prs", 0)),
        ("已关闭 PR", pr_summary.get("closed_prs", 0)),
        ("已合并 PR", pr_summary.get("merged_prs", 0)),
    ]
    return pd.DataFrame(rows, columns=["指标", "值"])


def _build_json_report(
    repo,
    activity_score,
    issue_summary,
    pr_summary,
    recommendations,
    commit_df,
    language_df,
    payloads,
):
    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "repository": {
            "full_name": repo.get("full_name"),
            "html_url": repo.get("html_url"),
            "description": repo.get("description"),
            "stars": repo.get("stargazers_count", 0),
            "forks": repo.get("forks_count", 0),
            "watchers": repo.get("watchers_count", 0),
            "open_issues": repo.get("open_issues_count", 0),
            "default_branch": repo.get("default_branch"),
            "language": repo.get("language"),
            "created_at": repo.get("created_at"),
            "updated_at": repo.get("updated_at"),
        },
        "activity_score": activity_score,
        "issue_summary": issue_summary,
        "pr_summary": pr_summary,
        "recommendations": recommendations,
        "commit_trend": commit_df.to_dict(orient="records"),
        "language_share": language_df.to_dict(orient="records"),
        "rate_limit": _collect_rate_limit(payloads),
    }


def _collect_rate_limit(payloads):
    remaining_values = []
    reset_values = []
    for payload in payloads.values():
        remaining = payload.get("rate_limit_remaining")
        reset = payload.get("rate_limit_reset")
        if remaining is not None:
            remaining_values.append(remaining)
        if reset is not None:
            reset_values.append(reset)

    return {
        "remaining": min(remaining_values) if remaining_values else None,
        "reset": max(reset_values) if reset_values else None,
    }


def _with_rate_limit(data, client):
    return {
        "data": data,
        "rate_limit_remaining": client.rate_limit_remaining,
        "rate_limit_reset": client.rate_limit_reset,
    }


def _looks_like_rate_limit(message):
    keywords = ("限流", "访问受限", "rate limit", "GITHUB_TOKEN")
    return any(keyword in message for keyword in keywords)


def _safe_value(value):
    return 0 if value is None else value


def _format_datetime(value):
    if not value:
        return "-"
    return str(value).replace("T", " ").replace("Z", "")


def _format_timestamp(value):
    try:
        return datetime.fromtimestamp(int(value)).strftime("%Y-%m-%d %H:%M:%S")
    except (TypeError, ValueError, OSError):
        return "未知"


def _download_name(repo, suffix):
    full_name = repo.get("full_name") or "github-repo-health"
    safe_name = full_name.replace("/", "_")
    return f"{safe_name}_health_report.{suffix}"


if __name__ == "__main__":
    main()
