from datetime import datetime, timezone

import pandas as pd

from core.metrics import (
    calc_activity_score,
    calc_commit_trend,
    calc_issue_summary,
    calc_language_share,
    calc_pr_summary,
    generate_recommendations,
)


def test_calc_commit_trend_aggregates_by_date():
    commits = [
        {"commit": {"author": {"date": "2026-05-01T10:00:00Z"}}},
        {"commit": {"author": {"date": "2026-05-01T12:00:00Z"}}},
        {"commit": {"author": {"date": "2026-05-02T09:00:00Z"}}},
        {"commit": {"author": {"date": "invalid-date"}}},
    ]

    result = calc_commit_trend(commits)

    assert list(result.columns) == ["date", "commits"]
    assert [str(value) for value in result["date"].tolist()] == [
        "2026-05-01",
        "2026-05-02",
    ]
    assert result["commits"].tolist() == [2, 1]


def test_calc_commit_trend_empty_list_keeps_columns():
    result = calc_commit_trend([])

    assert result.empty
    assert list(result.columns) == ["date", "commits"]


def test_calc_issue_summary_filters_pull_requests_and_calculates_rate():
    issues = [
        {
            "state": "closed",
            "created_at": "2026-05-01T00:00:00Z",
            "closed_at": "2026-05-03T00:00:00Z",
        },
        {
            "state": "closed",
            "created_at": "2026-05-02T00:00:00Z",
            "closed_at": "2026-05-06T00:00:00Z",
        },
        {"state": "open", "created_at": "2026-05-04T00:00:00Z"},
        {"state": "open", "pull_request": {"url": "https://api.github.com/pulls/1"}},
    ]

    result = calc_issue_summary(issues)

    assert result["total_issues"] == 3
    assert result["open_issues"] == 1
    assert result["closed_issues"] == 2
    assert result["close_rate"] == 66.67
    assert result["avg_close_days"] == 3
    assert result["median_close_days"] == 3


def test_calc_issue_summary_without_closed_issues_returns_zero_close_days():
    result = calc_issue_summary([{"state": "open", "created_at": "2026-05-01T00:00:00Z"}])

    assert result["total_issues"] == 1
    assert result["closed_issues"] == 0
    assert result["close_rate"] == 0
    assert result["avg_close_days"] == 0
    assert result["median_close_days"] == 0


def test_calc_issue_summary_empty_list():
    result = calc_issue_summary([])

    assert result == {
        "total_issues": 0,
        "open_issues": 0,
        "closed_issues": 0,
        "close_rate": 0,
        "avg_close_days": 0,
        "median_close_days": 0,
    }


def test_calc_pr_summary_counts_states_and_merged_prs():
    pulls = [
        {"state": "open", "merged_at": None},
        {"state": "closed", "merged_at": "2026-05-01T00:00:00Z"},
        {"state": "closed", "merged_at": None},
    ]

    result = calc_pr_summary(pulls)

    assert result == {
        "total_prs": 3,
        "open_prs": 1,
        "closed_prs": 2,
        "merged_prs": 1,
    }


def test_calc_pr_summary_empty_list():
    assert calc_pr_summary([]) == {
        "total_prs": 0,
        "open_prs": 0,
        "closed_prs": 0,
        "merged_prs": 0,
    }


def test_calc_language_share_calculates_percent_and_sorts():
    result = calc_language_share({"Python": 300, "JavaScript": 100})

    assert list(result.columns) == ["language", "bytes", "percent"]
    assert result["language"].tolist() == ["Python", "JavaScript"]
    assert result["bytes"].tolist() == [300, 100]
    assert result["percent"].tolist() == [75.0, 25.0]
    assert not pd.isnull(result).any().any()


def test_calc_language_share_empty_dict_keeps_columns():
    result = calc_language_share({})

    assert result.empty
    assert list(result.columns) == ["language", "bytes", "percent"]


def test_calc_activity_score_returns_score_in_zero_to_100_range():
    now = datetime.now(timezone.utc).isoformat()
    repo = {"updated_at": now}
    commits = [{"commit": {"author": {"date": now}}}]
    issue_summary = {"open_issues": 5}

    result = calc_activity_score(repo, commits, issue_summary)

    assert 0 <= result["score"] <= 100
    assert 0 <= result["commit_score"] <= 100
    assert 0 <= result["update_score"] <= 100
    assert 0 <= result["issue_score"] <= 100
    assert result["explanation"]


def test_calc_activity_score_handles_empty_data():
    result = calc_activity_score({}, [], {})

    assert 0 <= result["score"] <= 100
    assert 0 <= result["commit_score"] <= 100
    assert 0 <= result["update_score"] <= 100
    assert 0 <= result["issue_score"] <= 100


def test_generate_recommendations_returns_three_chinese_items():
    activity_score = {
        "score": 72,
        "commit_score": 60,
        "update_score": 80,
        "issue_score": 80,
    }
    issue_summary = {
        "total_issues": 10,
        "open_issues": 2,
        "close_rate": 80,
        "avg_close_days": 4,
    }
    commit_trend = pd.DataFrame(
        [{"date": datetime(2026, 5, 1).date(), "commits": 2}]
    )
    language_df = pd.DataFrame(
        [{"language": "Python", "bytes": 300, "percent": 75.0}]
    )

    result = generate_recommendations(
        activity_score, issue_summary, commit_trend, language_df
    )

    assert len(result) == 3
    assert all(isinstance(item, str) and item for item in result)
    assert all(any("\u4e00" <= char <= "\u9fff" for char in item) for item in result)


def test_generate_recommendations_handles_empty_data():
    result = generate_recommendations(
        {}, {}, pd.DataFrame(columns=["date", "commits"]), pd.DataFrame()
    )

    assert len(result) == 3
    assert all(isinstance(item, str) and item for item in result)
