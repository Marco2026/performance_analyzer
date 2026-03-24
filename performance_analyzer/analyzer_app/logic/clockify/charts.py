import pandas as pd

from ..common.bar_renderer import BarChartConfig, HorizontalLineSpec, render_bar_chart
from ..common.chart_theme import (
    build_effective_theme,
)


def _bar_chart(
    df: pd.DataFrame,
    title: str,
    xlabel: str,
    ylabel: str,
    thresholds: dict,
    output_dir: str,
    filename: str,
    save: bool,
    show: bool,
    theme: dict | None = None,
) -> str | None:
    if df.empty:
        return None

    values = {
        str(row["User"]): float(row["Duration (h)"])
        for _, row in df.iterrows()
    }

    effective_theme = build_effective_theme(theme)
    lines: list[HorizontalLineSpec] = []
    ideal = thresholds.get("ideal")
    min_hours = thresholds.get("min")
    if ideal is not None:
        lines.append(
            HorizontalLineSpec(
                value=float(ideal),
                label=f"Compromiso ideal ({ideal:.0f}h)",
                color=effective_theme["chart_threshold_ideal_color"],
            )
        )
    if min_hours is not None:
        lines.append(
            HorizontalLineSpec(
                value=float(min_hours),
                label=f"Compromiso minimo ({min_hours:.0f}h)",
                color=effective_theme["chart_threshold_min_color"],
            )
        )

    return render_bar_chart(
        values=values,
        config=BarChartConfig(
            xlabel=xlabel,
            ylabel=ylabel,
            title=title,
            filename=filename,
            output_dir=output_dir,
            color=effective_theme["chart_accent_color"],
            save=save,
            show=show,
            sort_values=False,
            legend_fontsize=10,
        ),
        lines=lines,
        theme=effective_theme,
    )


def plot_total_hours(
    df: pd.DataFrame,
    thresholds: dict,
    output_dir: str,
    save: bool,
    show: bool,
    labels: dict | None = None,
    theme: dict | None = None,
) -> str | None:
    labels = labels or {}
    return _bar_chart(
        df=df,
        title=labels.get("title") or "Tiempo total (horas) trabajado por miembro",
        xlabel=labels.get("xlabel") or "Miembro",
        ylabel=labels.get("ylabel") or "Horas trabajadas",
        thresholds=thresholds,
        output_dir=output_dir,
        filename="clockify_total_hours.png",
        save=save,
        show=show,
        theme=theme,
    )


def plot_weekly_avg(
    df: pd.DataFrame,
    weeks: int,
    thresholds: dict,
    output_dir: str,
    save: bool,
    show: bool,
    labels: dict | None = None,
    theme: dict | None = None,
) -> str | None:
    labels = labels or {}
    weekly = df.copy()
    weekly["Duration (h)"] = weekly["Duration (h)"] / weeks

    return _bar_chart(
        df=weekly,
        title=labels.get("title") or "Tiempo medio semanal (horas) trabajado por miembro",
        xlabel=labels.get("xlabel") or "Miembro",
        ylabel=labels.get("ylabel") or "Horas / semana",
        thresholds=thresholds,
        output_dir=output_dir,
        filename="clockify_weekly_avg.png",
        save=save,
        show=show,
        theme=theme,
    )
