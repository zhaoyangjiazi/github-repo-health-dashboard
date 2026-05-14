"""Pure metric calculations for GitHub repository health reports."""

from datetime import datetime, timedelta, timezone
from statistics import mean, median

import pandas as pd


def calc_commit_trend(commits):
    rows = []
    for commit in commits or []:
        parsed_date = _parse_datetime(
            _get_nested(commit, ("commit", "author", "date"))
        )
        if parsed_date is not None:
            rows.append({"date": parsed_date.date()})

    if not rows:
        return pd.DataFrame(columns=["date", "commits"])

    trend_df = (
        pd.DataFrame(rows)
        .groupby("date")
        .size()
        .reset_index(name="commits")
        .sort_values("date")
        .reset_index(drop=True)
    )
    trend_df["commits"] = trend_df["commits"].astype(int)
    return trend_df[["date", "commits"]]


def calc_issue_summary(issues):
    clean_issues = [
        issue for issue in issues or [] if isinstance(issue, dict) and "pull_request" not in issue
    ]
    total_issues = len(clean_issues)
    open_issues = sum(1 for issue in clean_issues if issue.get("state") == "open")
    closed_issues = sum(1 for issue in clean_issues if issue.get("state") == "closed")
    close_rate = round(closed_issues / total_issues * 100, 2) if total_issues else 0

    close_days = []
    for issue in clean_issues:
        if issue.get("state") != "closed":
            continue

        created_at = _parse_datetime(issue.get("created_at"))
        closed_at = _parse_datetime(issue.get("closed_at"))
        if created_at is None or closed_at is None or closed_at < created_at:
            continue

        close_days.append((closed_at - created_at).total_seconds() / 86400)

    avg_close_days = round(mean(close_days), 2) if close_days else 0
    median_close_days = round(median(close_days), 2) if close_days else 0

    return {
        "total_issues": total_issues,
        "open_issues": open_issues,
        "closed_issues": closed_issues,
        "close_rate": close_rate,
        "avg_close_days": avg_close_days,
        "median_close_days": median_close_days,
    }


def calc_pr_summary(pulls):
    pull_items = [pull for pull in pulls or [] if isinstance(pull, dict)]
    total_prs = len(pull_items)

    return {
        "total_prs": total_prs,
        "open_prs": sum(1 for pull in pull_items if pull.get("state") == "open"),
        "closed_prs": sum(1 for pull in pull_items if pull.get("state") == "closed"),
        "merged_prs": sum(1 for pull in pull_items if pull.get("merged_at")),
    }


def calc_language_share(languages):
    rows = []
    for language, byte_count in (languages or {}).items():
        numeric_bytes = _to_number(byte_count)
        if language and numeric_bytes is not None and numeric_bytes >= 0:
            rows.append({"language": str(language), "bytes": int(numeric_bytes)})

    if not rows:
        return pd.DataFrame(columns=["language", "bytes", "percent"])

    language_df = pd.DataFrame(rows).sort_values("bytes", ascending=False).reset_index(drop=True)
    total_bytes = int(language_df["bytes"].sum())
    if total_bytes <= 0:
        language_df["percent"] = 0
    else:
        language_df["percent"] = (language_df["bytes"] / total_bytes * 100).round(2)

    return language_df[["language", "bytes", "percent"]].fillna(0)


def calc_activity_score(repo, commits, issue_summary):
    now = datetime.now(timezone.utc)
    commit_score = _calc_commit_score(commits, now)
    update_score = _calc_update_score((repo or {}).get("updated_at"), now)
    issue_score = _calc_issue_score((issue_summary or {}).get("open_issues", 0))

    score = round(commit_score * 0.45 + update_score * 0.30 + issue_score * 0.25, 2)
    score = _clamp_score(score)

    return {
        "score": score,
        "commit_score": _clamp_score(commit_score),
        "update_score": _clamp_score(update_score),
        "issue_score": _clamp_score(issue_score),
        "explanation": (
            "活跃度评分基于近 30 天提交活跃天数、仓库更新时间和未关闭 Issue 数量，"
            "仅反映公开 GitHub API 样本，不代表真实代码质量。"
        ),
    }


def generate_recommendations(activity_score, issue_summary, commit_trend, language_df):
    recommendations = []
    score = _to_number((activity_score or {}).get("score")) or 0
    commit_score = _to_number((activity_score or {}).get("commit_score")) or 0
    update_score = _to_number((activity_score or {}).get("update_score")) or 0
    open_issues = int(_to_number((issue_summary or {}).get("open_issues")) or 0)
    close_rate = _to_number((issue_summary or {}).get("close_rate")) or 0
    avg_close_days = _to_number((issue_summary or {}).get("avg_close_days")) or 0

    if score >= 80:
        recommendations.append("仓库公开活跃度样本表现较稳定，建议继续保持提交和 Issue 响应节奏。")
    elif commit_score < 40 or update_score < 40:
        recommendations.append("近期提交或更新时间偏弱，建议补充维护计划、发布节奏或阶段性更新说明。")
    else:
        recommendations.append("仓库活跃度处于中等水平，建议优先稳定提交频率并明确近期维护目标。")

    if open_issues > 50:
        recommendations.append("未关闭 Issue 数量较多，建议按优先级分组处理，并关闭已解决或无效的问题。")
    elif close_rate < 50 and (issue_summary or {}).get("total_issues", 0):
        recommendations.append("Issue 关闭率偏低，建议完善标签、复现模板和处理流程以提升响应效率。")
    elif avg_close_days > 30:
        recommendations.append("Issue 平均关闭时长较长，建议定期安排 triage，先处理影响范围明确的问题。")
    else:
        recommendations.append("Issue 处理压力相对可控，建议继续保持清晰的反馈和关闭标准。")

    if _is_empty_dataframe(commit_trend):
        recommendations.append("最近提交样本为空，建议确认仓库是否有公开提交记录或后续补充活跃度数据。")
    elif _is_empty_dataframe(language_df):
        recommendations.append("语言统计样本为空，建议确认仓库是否包含 GitHub 可识别的源码文件。")
    else:
        top_language = language_df.iloc[0].to_dict()
        top_percent = _to_number(top_language.get("percent")) or 0
        if top_percent >= 80:
            recommendations.append(
                "主要语言占比较高，建议在 README 中说明技术栈边界和关键模块职责。"
            )
        else:
            recommendations.append(
                "语言分布较分散，建议在文档中说明各语言或目录的用途，降低理解成本。"
            )

    return recommendations[:3]


def _calc_commit_score(commits, now):
    active_days = set()
    cutoff = now - timedelta(days=30)
    for commit in commits or []:
        parsed_date = _parse_datetime(
            _get_nested(commit, ("commit", "author", "date"))
        )
        if parsed_date is not None and parsed_date >= cutoff:
            active_days.add(parsed_date.date())

    return min(len(active_days) / 15 * 100, 100)


def _calc_update_score(updated_at, now):
    parsed_date = _parse_datetime(updated_at)
    if parsed_date is None:
        return 20

    age_days = max((now - parsed_date).days, 0)
    if age_days <= 7:
        return 100
    if age_days <= 30:
        return 80
    if age_days <= 90:
        return 60
    if age_days <= 180:
        return 40
    return 20


def _calc_issue_score(open_issues):
    count = int(_to_number(open_issues) or 0)
    if count <= 10:
        return 100
    if count <= 50:
        return 80
    if count <= 200:
        return 60
    if count <= 500:
        return 40
    return 20


def _parse_datetime(value):
    if not value:
        return None

    parsed = pd.to_datetime(value, utc=True, errors="coerce")
    if pd.isnull(parsed):
        return None

    if hasattr(parsed, "to_pydatetime"):
        return parsed.to_pydatetime()
    if isinstance(parsed, datetime):
        return parsed
    return None


def _get_nested(data, keys):
    current = data
    for key in keys:
        if not isinstance(current, dict):
            return None
        current = current.get(key)
    return current


def _to_number(value):
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if pd.isnull(number):
        return None
    return number


def _clamp_score(value):
    number = _to_number(value)
    if number is None:
        return 0
    return round(max(0, min(number, 100)), 2)


def _is_empty_dataframe(value):
    return not isinstance(value, pd.DataFrame) or value.empty
