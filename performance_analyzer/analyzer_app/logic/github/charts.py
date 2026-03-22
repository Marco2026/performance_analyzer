from datetime import datetime, timedelta
import io
import statistics

import matplotlib.pyplot as plt

from ..common.bar_renderer import BarChartConfig, HorizontalLineSpec, render_bar_chart
from ..common.chart_theme import (
    CHART_ACCENT_COLOR,
    CHART_BG_COLOR,
    CHART_COLOR_DURATION,
    CHART_COLOR_ISSUES,
    CHART_COLOR_SP_ASSIGNED,
    CHART_COLOR_SP_COMPLETED,
    CHART_DEVIATION_COMPLETED_COLOR,
    CHART_DEVIATION_FAILED_COLOR,
    CHART_DEVIATION_REFERENCE_COLOR,
    CHART_STYLE,
    CHART_TEXT_COLOR,
    apply_common_axes_style,
    apply_date_axes_style,
    save_figure,
    style_legend_title,
)


def _pie_legend(ax, wedges, labels: list[str]) -> None:
    legend = ax.legend(wedges, labels, title="Estado", loc="best", frameon=False)
    style_legend_title(legend)


def _bar_chart(
    values: dict[str, float | int],
    xlabel: str,
    ylabel: str,
    title: str,
    filename: str,
    output_dir: str,
    color: str,
    save: bool,
    show: bool,
) -> str | None:
    mean_val = statistics.mean(values.values()) if values else 0
    return render_bar_chart(
        values=values,
        config=BarChartConfig(
            xlabel=xlabel,
            ylabel=ylabel,
            title=title,
            filename=filename,
            output_dir=output_dir,
            color=color,
            save=save,
            show=show,
            sort_values=True,
            legend_fontsize=11,
        ),
        lines=[
            HorizontalLineSpec(
                value=mean_val,
                label="Media",
                color=CHART_ACCENT_COLOR,
            )
        ],
    )


def _fig_to_png_bytes(fig) -> bytes:
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", dpi=150, bbox_inches="tight", facecolor=fig.get_facecolor())
    buffer.seek(0)
    payload = buffer.getvalue()
    buffer.close()
    plt.close(fig)
    return payload


def _scatter_limits(
    points: list[tuple[datetime, datetime]],
    min_date: datetime | None,
    max_date: datetime | None,
) -> tuple[datetime, datetime] | None:
    if not points:
        return None

    if min_date and max_date:
        lower = min_date
        upper = max_date
    else:
        values = [value for point in points for value in point]
        lower = min(values)
        upper = max(values)

    if lower == upper:
        upper = upper + timedelta(days=1)
    return lower, upper


def plot_deviation_status_pie(completed_count: int, failed_count: int) -> bytes | None:
    if completed_count + failed_count == 0:
        return None

    with plt.rc_context(CHART_STYLE):
        fig, ax = plt.subplots(figsize=(6.5, 6.5))
        fig.patch.set_facecolor(CHART_BG_COLOR)

        labels = ["Completed", "Failed"]
        sizes = [completed_count, failed_count]
        colors = [CHART_DEVIATION_COMPLETED_COLOR, CHART_DEVIATION_FAILED_COLOR]

        wedges, _, pct_texts = ax.pie(
            sizes,
            labels=None,
            colors=colors,
            autopct="%1.1f%%",
            startangle=90,
            pctdistance=0.72,
            wedgeprops={"edgecolor": "white", "linewidth": 2, "joinstyle": "round"},
            textprops={"color": CHART_TEXT_COLOR, "fontsize": 11, "fontweight": "bold"},
        )
        for pct_text in pct_texts:
            pct_text.set_fontsize(10)
            pct_text.set_fontweight("bold")

        _pie_legend(ax, wedges, labels)
        ax.set_title(
            "Completed vs Failed",
            fontsize=15,
            fontweight="bold",
            pad=16,
            fontfamily="Lora",
            color=CHART_TEXT_COLOR,
        )
        ax.axis("equal")
        fig.tight_layout()
        return _fig_to_png_bytes(fig)


def plot_deviation_scatter(
    points: list[tuple[datetime, datetime, str]],
    min_date: datetime | None = None,
    max_date: datetime | None = None,
) -> bytes | None:
    basic_points = [(expected, actual) for expected, actual, _ in points]
    limits = _scatter_limits(basic_points, min_date, max_date)
    if not limits:
        return None

    lower, upper = limits
    with plt.rc_context(CHART_STYLE):
        fig, ax = plt.subplots(figsize=(8.5, 6.5))
        fig.patch.set_facecolor(CHART_BG_COLOR)

        completed_x = [expected for expected, _, status in points if status == "completed"]
        completed_y = [actual for _, actual, status in points if status == "completed"]
        failed_x = [expected for expected, _, status in points if status == "failed"]
        failed_y = [actual for _, actual, status in points if status == "failed"]

        marker_size = 64
        if completed_x:
            ax.scatter(
                completed_x,
                completed_y,
                color=CHART_DEVIATION_COMPLETED_COLOR,
                edgecolors="white",
                linewidths=0.8,
                s=marker_size,
                label="Completed",
                alpha=0.9,
                zorder=3,
            )
        if failed_x:
            ax.scatter(
                failed_x,
                failed_y,
                color=CHART_DEVIATION_FAILED_COLOR,
                edgecolors="white",
                linewidths=0.8,
                s=marker_size,
                label="Failed",
                alpha=0.9,
                zorder=3,
            )

        ax.plot(
            [lower, upper],
            [lower, upper],
            linestyle="--",
            color=CHART_DEVIATION_REFERENCE_COLOR,
            linewidth=1.8,
            label="y = x",
            zorder=2,
        )
        ax.set_xlim(lower, upper)
        ax.set_ylim(lower, upper)
        ax.set_title(
            "Fecha real vs fecha objetivo",
            fontsize=15,
            fontweight="bold",
            pad=16,
            fontfamily="Lora",
            color=CHART_TEXT_COLOR,
        )
        ax.set_xlabel("Fecha objetivo", fontsize=11, labelpad=10)
        ax.set_ylabel("Fecha real de cierre", fontsize=11, labelpad=10)

        apply_common_axes_style(ax, with_y_grid=True)
        apply_date_axes_style(ax)
        ax.legend(loc="best", frameon=False, fontsize=11)
        fig.autofmt_xdate()
        fig.tight_layout()
        return _fig_to_png_bytes(fig)


def plot_deviation_combined(
    completed_count: int,
    failed_count: int,
    points: list[tuple[datetime, datetime, str]],
    min_date: datetime | None = None,
    max_date: datetime | None = None,
) -> bytes | None:
    if completed_count + failed_count == 0:
        return None

    basic_points = [(expected, actual) for expected, actual, _ in points]
    limits = _scatter_limits(basic_points, min_date, max_date)
    if not limits:
        return None

    lower, upper = limits
    with plt.rc_context(CHART_STYLE):
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.5, 6.2))
        fig.patch.set_facecolor(CHART_BG_COLOR)

        labels = ["Completed", "Failed"]
        sizes = [completed_count, failed_count]
        colors = [CHART_DEVIATION_COMPLETED_COLOR, CHART_DEVIATION_FAILED_COLOR]
        wedges, _, pct_texts = ax1.pie(
            sizes,
            labels=None,
            colors=colors,
            autopct="%1.1f%%",
            startangle=90,
            pctdistance=0.72,
            wedgeprops={"edgecolor": "white", "linewidth": 2, "joinstyle": "round"},
            textprops={"color": CHART_TEXT_COLOR, "fontsize": 10, "fontweight": "bold"},
        )
        for pct_text in pct_texts:
            pct_text.set_fontsize(9)
            pct_text.set_fontweight("bold")
        _pie_legend(ax1, wedges, labels)
        ax1.set_title(
            "Completed vs Failed",
            fontsize=14,
            fontweight="bold",
            pad=14,
            fontfamily="Lora",
            color=CHART_TEXT_COLOR,
        )
        ax1.axis("equal")

        completed_x = [expected for expected, _, status in points if status == "completed"]
        completed_y = [actual for _, actual, status in points if status == "completed"]
        failed_x = [expected for expected, _, status in points if status == "failed"]
        failed_y = [actual for _, actual, status in points if status == "failed"]

        marker_size = 60
        if completed_x:
            ax2.scatter(
                completed_x,
                completed_y,
                color=CHART_DEVIATION_COMPLETED_COLOR,
                edgecolors="white",
                linewidths=0.8,
                s=marker_size,
                label="Completed",
                alpha=0.9,
                zorder=3,
            )
        if failed_x:
            ax2.scatter(
                failed_x,
                failed_y,
                color=CHART_DEVIATION_FAILED_COLOR,
                edgecolors="white",
                linewidths=0.8,
                s=marker_size,
                label="Failed",
                alpha=0.9,
                zorder=3,
            )

        ax2.plot(
            [lower, upper],
            [lower, upper],
            linestyle="--",
            color=CHART_DEVIATION_REFERENCE_COLOR,
            linewidth=1.8,
            label="y = x",
            zorder=2,
        )
        ax2.set_xlim(lower, upper)
        ax2.set_ylim(lower, upper)
        ax2.set_title(
            "Fecha real vs fecha objetivo",
            fontsize=14,
            fontweight="bold",
            pad=14,
            fontfamily="Lora",
            color=CHART_TEXT_COLOR,
        )
        ax2.set_xlabel("Fecha objetivo", fontsize=11, labelpad=10)
        ax2.set_ylabel("Fecha real de cierre", fontsize=11, labelpad=10)
        apply_common_axes_style(ax2, with_y_grid=True)
        apply_date_axes_style(ax2)
        ax2.legend(loc="best", frameon=False, fontsize=10)

        fig.autofmt_xdate()
        fig.tight_layout()
        return _fig_to_png_bytes(fig)


def plot_issues_per_user(
    data: dict[str, int],
    output_dir: str,
    title_suffix: str,
    save: bool,
    show: bool,
    labels: dict | None = None,
) -> str | None:
    labels = labels or {}
    title = labels.get("title") or f"Numero de issues por persona{title_suffix}"
    return _bar_chart(
        values=data,
        xlabel=labels.get("xlabel") or "Usuario",
        ylabel=labels.get("ylabel") or "N issues",
        title=title,
        filename="issues_per_user.png",
        output_dir=output_dir,
        color=CHART_COLOR_ISSUES,
        save=save,
        show=show,
    )


def plot_avg_duration_per_user(
    data: dict[str, float],
    output_dir: str,
    title_suffix: str,
    save: bool,
    show: bool,
    labels: dict | None = None,
) -> str | None:
    labels = labels or {}
    title = labels.get("title") or f"Duracion media de issues por persona (dias){title_suffix}"
    return _bar_chart(
        values=data,
        xlabel=labels.get("xlabel") or "Usuario",
        ylabel=labels.get("ylabel") or "Dias (media)",
        title=title,
        filename="avg_duration_per_user.png",
        output_dir=output_dir,
        color=CHART_COLOR_DURATION,
        save=save,
        show=show,
    )


def plot_story_points_assigned(
    data: dict[str, float],
    output_dir: str,
    title_suffix: str,
    save: bool,
    show: bool,
    labels: dict | None = None,
) -> str | None:
    labels = labels or {}
    title = labels.get("title") or f"Story points asignados por persona{title_suffix}"
    return _bar_chart(
        values=data,
        xlabel=labels.get("xlabel") or "Usuario",
        ylabel=labels.get("ylabel") or "SP asignados",
        title=title,
        filename="story_points_assigned_per_user.png",
        output_dir=output_dir,
        color=CHART_COLOR_SP_ASSIGNED,
        save=save,
        show=show,
    )


def plot_story_points_completed(
    data: dict[str, float],
    output_dir: str,
    title_suffix: str,
    save: bool,
    show: bool,
    labels: dict | None = None,
) -> str | None:
    labels = labels or {}
    title = labels.get("title") or f"Story points completados por persona{title_suffix}"
    return _bar_chart(
        values=data,
        xlabel=labels.get("xlabel") or "Usuario",
        ylabel=labels.get("ylabel") or "SP completados",
        title=title,
        filename="story_points_completed_per_user.png",
        output_dir=output_dir,
        color=CHART_COLOR_SP_COMPLETED,
        save=save,
        show=show,
    )


def plot_all(
    summary: dict[str, dict],
    story_points_summary: dict[str, dict[str, float]] | None,
    output_dir: str,
    title_suffix: str,
    save: bool,
    show: bool,
    customizations: dict[str, dict[str, str]] | None = None,
) -> list[str]:
    customizations = customizations or {}
    num_issues = {user: values["num_issues"] for user, values in summary.items()}
    avg_duration = {user: values["avg_duration_days"] for user, values in summary.items()}
    story_points_summary = story_points_summary or {}
    sp_assigned = {
        user: values["assigned_story_points"] for user, values in story_points_summary.items()
    }
    sp_completed = {
        user: values["completed_story_points"] for user, values in story_points_summary.items()
    }

    paths = []
    for path in [
        plot_issues_per_user(
            num_issues,
            output_dir,
            title_suffix,
            save,
            show,
            labels=customizations.get("github_issues_per_user"),
        ),
        plot_avg_duration_per_user(
            avg_duration,
            output_dir,
            title_suffix,
            save,
            show,
            labels=customizations.get("github_avg_duration_per_user"),
        ),
        plot_story_points_assigned(
            sp_assigned,
            output_dir,
            title_suffix,
            save,
            show,
            labels=customizations.get("github_story_points_assigned_per_user"),
        ),
        plot_story_points_completed(
            sp_completed,
            output_dir,
            title_suffix,
            save,
            show,
            labels=customizations.get("github_story_points_completed_per_user"),
        ),
    ]:
        if path:
            paths.append(path)
    return paths
