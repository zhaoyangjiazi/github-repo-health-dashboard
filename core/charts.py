"""Plotly chart builders for repository health metrics."""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


def commit_line(commit_df):
    if _is_empty(commit_df):
        return _empty_figure("提交趋势", "暂无提交数据")

    fig = px.line(
        commit_df,
        x="date",
        y="commits",
        markers=True,
        title="提交趋势",
        labels={"date": "日期", "commits": "提交数"},
    )
    fig.update_traces(line={"width": 3})
    return _apply_layout(fig)


def language_bar(language_df):
    if _is_empty(language_df):
        return _empty_figure("语言占比", "暂无语言统计数据")

    fig = px.bar(
        language_df,
        x="language",
        y="percent",
        text="percent",
        title="语言占比",
        labels={"language": "语言", "percent": "占比 (%)", "bytes": "字节数"},
        hover_data={"bytes": True, "percent": ":.2f"},
    )
    fig.update_traces(texttemplate="%{text:.2f}%", textposition="outside")
    fig.update_yaxes(range=[0, max(100, float(language_df["percent"].max()) * 1.15)])
    return _apply_layout(fig)


def issue_status_bar(issue_summary, pr_summary):
    issue_summary = issue_summary or {}
    pr_summary = pr_summary or {}
    labels = ["未关闭 Issue", "已关闭 Issue", "未关闭 PR", "已关闭 PR", "已合并 PR"]
    values = [
        _safe_int(issue_summary.get("open_issues")),
        _safe_int(issue_summary.get("closed_issues")),
        _safe_int(pr_summary.get("open_prs")),
        _safe_int(pr_summary.get("closed_prs")),
        _safe_int(pr_summary.get("merged_prs")),
    ]

    if not any(values):
        return _empty_figure("Issue / PR 状态", "暂无 Issue 或 PR 数据")

    fig = go.Figure(
        data=[
            go.Bar(
                x=labels,
                y=values,
                text=values,
                textposition="outside",
                marker_color=["#2563eb", "#16a34a", "#7c3aed", "#ea580c", "#0891b2"],
            )
        ]
    )
    fig.update_layout(title="Issue / PR 状态")
    fig.update_xaxes(title_text="状态")
    fig.update_yaxes(title_text="数量", rangemode="tozero")
    return _apply_layout(fig)


def _empty_figure(title, message):
    fig = go.Figure()
    fig.update_layout(title=title)
    fig.add_annotation(
        text=message,
        x=0.5,
        y=0.5,
        xref="paper",
        yref="paper",
        showarrow=False,
        font={"size": 16, "color": "#64748b"},
    )
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return _apply_layout(fig)


def _apply_layout(fig):
    fig.update_layout(
        template="plotly_white",
        font={"family": "Microsoft YaHei, SimHei, Arial, sans-serif"},
        margin={"l": 40, "r": 24, "t": 64, "b": 40},
        hovermode="x unified",
    )
    return fig


def _is_empty(df):
    return not isinstance(df, pd.DataFrame) or df.empty


def _safe_int(value):
    try:
        if pd.isnull(value):
            return 0
        return max(int(value), 0)
    except (TypeError, ValueError):
        return 0
