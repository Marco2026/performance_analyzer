import pandas as pd

from ..common.bar_renderer import BarChartConfig, HorizontalLineSpec, render_bar_chart
from ..common.chart_theme import (
    CHART_ACCENT_COLOR,
    CHART_THRESHOLD_IDEAL_COLOR,
    CHART_THRESHOLD_MIN_COLOR,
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
) -> str | None:
    if df.empty:
        return None

    values = {
        str(row["User"]): float(row["Duration (h)"])
        for _, row in df.iterrows()
    }

    lines: list[HorizontalLineSpec] = []
    ideal = thresholds.get("ideal")
    min_hours = thresholds.get("min")
    if ideal is not None:
        lines.append(
            HorizontalLineSpec(
                value=float(ideal),
                label=f"Compromiso ideal ({ideal:.0f}h)",
                color=CHART_THRESHOLD_IDEAL_COLOR,
            )
        )
    if min_hours is not None:
        lines.append(
            HorizontalLineSpec(
                value=float(min_hours),
                label=f"Compromiso minimo ({min_hours:.0f}h)",
                color=CHART_THRESHOLD_MIN_COLOR,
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
            color=CHART_ACCENT_COLOR,
            save=save,
            show=show,
            sort_values=False,
            legend_fontsize=10,
        ),
        lines=lines,
    )


def plot_total_hours(
    df: pd.DataFrame,
    thresholds: dict,
    output_dir: str,
    save: bool,
    show: bool,
    labels: dict | None = None,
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
    )


def plot_weekly_avg(
    df: pd.DataFrame,
    weeks: int,
    thresholds: dict,
    output_dir: str,
    save: bool,
    show: bool,
    labels: dict | None = None,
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
    )
