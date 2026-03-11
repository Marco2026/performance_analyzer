"""
loader.py — Carga y prepara el CSV exportado de Clockify.

Pipeline:
    1. Lee el CSV con pandas
    2. Elimina columnas innecesarias (Client, Group, Billable, Email, Tags)
    3. Agrega las horas totales por usuario (convirtiendo timedelta → horas decimales)
    4. Aplica el mapping de nombres desde names.yaml (si lo hay)
    5. Ordena por horas ascendente

Función principal:
    load_and_prepare(csv_path, names_file) → pd.DataFrame
        Columnas del resultado: User, Duration (h)
"""

from pathlib import Path

import pandas as pd
import yaml

_DROP_PATTERNS = r"Client|Group|Billable|Email|Tags"


def _load_name_mapping(names_file: str) -> dict[str, str]:
    path = Path(names_file)
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as f:
        mapping = yaml.safe_load(f)
    return mapping or {}


def _remove_unused_columns(df: pd.DataFrame) -> pd.DataFrame:
    return df.loc[:, ~df.columns.str.contains(_DROP_PATTERNS, case=False, regex=True)]


def _aggregate_hours(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["Duration (h)"] = pd.to_timedelta(df["Duration (h)"])
    df_agg = df.groupby("User")["Duration (h)"].sum().reset_index()
    df_agg["Duration (h)"] = df_agg["Duration (h)"].dt.total_seconds() / 3600
    return df_agg


def _apply_name_mapping(df: pd.DataFrame, mapping: dict[str, str]) -> pd.DataFrame:
    if not mapping:
        return df
    df = df.copy()
    df["User"] = df["User"].map(lambda u: mapping.get(u, u))
    return df


def load_and_prepare(csv_path: str, names_file: str | None = None) -> pd.DataFrame:
    """
    Carga el CSV de Clockify y devuelve un DataFrame listo para graficar.

    Args:
        csv_path:   Ruta al CSV exportado desde Clockify (Detailed Report).
        names_file: Ruta al YAML con el mapping nombre_clockify → nombre_real.

    Returns:
        DataFrame con columnas [User, Duration (h)], ordenado por horas ascendente.
    """
    df = pd.read_csv(csv_path)
    mapping = _load_name_mapping(names_file) if names_file else {}

    return (
        df
        .pipe(_remove_unused_columns)
        .pipe(_aggregate_hours)
        .pipe(_apply_name_mapping, mapping)
        .sort_values("Duration (h)", ascending=True)
        .reset_index(drop=True)
    )
