"""Export helpers for repository health reports."""

import json

import pandas as pd


def to_json_bytes(report: dict) -> bytes:
    return json.dumps(report or {}, ensure_ascii=False, indent=2, default=str).encode(
        "utf-8"
    )


def dataframe_to_csv_bytes(df: pd.DataFrame) -> bytes:
    if not isinstance(df, pd.DataFrame):
        df = pd.DataFrame()

    return df.to_csv(index=False).encode("utf-8-sig")
