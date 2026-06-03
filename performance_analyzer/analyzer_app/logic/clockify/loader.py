from pathlib import Path

import pandas as pd
import yaml

_DROP_PATTERNS = r"Client|Group|Billable|Email|Tags"


def _load_name_mapping(names_file: str) -> dict[str, str]:
    path = Path(names_file)
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as handle:
        mapping = yaml.safe_load(handle)
    return mapping or {}


def _normalize_mapping(mapping: dict | None) -> dict[str, str]:
    if not isinstance(mapping, dict):
        return {}
    return {str(key): str(value) for key, value in mapping.items()}


def _remove_unused_columns(df: pd.DataFrame) -> pd.DataFrame:
    return df.loc[:, ~df.columns.str.contains(_DROP_PATTERNS, case=False, regex=True)]


def _aggregate_hours(df: pd.DataFrame) -> pd.DataFrame:
    normalized = df.copy()
    normalized["Duration (h)"] = pd.to_timedelta(normalized["Duration (h)"])
    aggregated = normalized.groupby("User")["Duration (h)"].sum().reset_index()
    aggregated["Duration (h)"] = aggregated["Duration (h)"].dt.total_seconds() / 3600
    return aggregated


def _apply_name_mapping(df: pd.DataFrame, mapping: dict[str, str]) -> pd.DataFrame:
    if not mapping:
        return df
    normalized = df.copy()
    normalized["User"] = normalized["User"].map(lambda user: mapping.get(user, user))
    return normalized


def load_and_prepare(
    csv_path: str,
    names_file: str | None = None,
    names_map: dict | None = None,
    sort_alphabetically: bool = False,
) -> pd.DataFrame:
    dataframe = pd.read_csv(csv_path)
    mapping = _normalize_mapping(names_map)
    if not mapping and names_file:
        mapping = _load_name_mapping(names_file)

    df = (
        dataframe.pipe(_remove_unused_columns)
        .pipe(_aggregate_hours)
        .pipe(_apply_name_mapping, mapping)
    )

    if sort_alphabetically:
        df = df.sort_values("User", ascending=True)
    else:
        df = df.sort_values("Duration (h)", ascending=True)

    return df.reset_index(drop=True)
