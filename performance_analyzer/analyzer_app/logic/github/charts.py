from datetime import datetime, timedelta
import io
import statistics

import matplotlib.patheffects as pe
import matplotlib.pyplot as plt

from ..common.bar_renderer import BarChartConfig, HorizontalLineSpec, render_bar_chart
from ..common.chart_theme import (
    apply_common_axes_style,
    apply_date_axes_style,
    build_effective_theme,
    build_matplotlib_style,
    save_figure,
    style_legend_title,
)


def _pie_legend(ax, wedges, labels: list[str], theme: dict) -> None:
    legend = ax.legend(wedges, labels, title="Estado", loc="best", frameon=False)
    style_legend_title(legend, theme=theme)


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
    value_label_decimals: int = 1,
    theme: dict | None = None,
) -> str | None:
    effective_theme = build_effective_theme(theme)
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
            value_label_decimals=value_label_decimals,
        ),
        lines=[
            HorizontalLineSpec(
                value=mean_val,
                label="Media",
                color=effective_theme["chart_accent_color"],
            )
        ],
        theme=effective_theme,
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


def plot_deviation_status_pie(completed_count: int, failed_count: int, theme: dict | None = None) -> bytes | None:
    if completed_count + failed_count == 0:
        return None

    effective_theme = build_effective_theme(theme)
    with plt.rc_context(build_matplotlib_style(effective_theme)):
        fig, ax = plt.subplots(figsize=(6.5, 6.5))
        fig.patch.set_facecolor(effective_theme["chart_bg_color"])

        labels = ["Completed", "Failed"]
        sizes = [completed_count, failed_count]
        colors = [
            effective_theme["chart_deviation_completed_color"],
            effective_theme["chart_deviation_failed_color"],
        ]

        wedges, _, pct_texts = ax.pie(
            sizes,
            labels=None,
            colors=colors,
            autopct="%1.1f%%",
            startangle=90,
            pctdistance=0.72,
            wedgeprops={"edgecolor": "white", "linewidth": 2, "joinstyle": "round"},
            textprops={"color": effective_theme["chart_text_color"], "fontsize": 11, "fontweight": "bold"},
        )
        for pct_text in pct_texts:
            pct_text.set_fontsize(11)
            pct_text.set_fontweight("bold")

        if completed_count > 0 and len(pct_texts) > 0:
            pct_texts[0].set_path_effects(
                [
                    pe.withStroke(linewidth=2.2, foreground="black"),
                ]
            )

        if failed_count > 0 and len(pct_texts) > 1:
            pct_texts[1].set_path_effects(
                [
                    pe.withStroke(linewidth=2.2, foreground="black"),
                ]
            )

        _pie_legend(ax, wedges, labels, effective_theme)
        ax.set_title(
            "Completed vs Failed",
            fontsize=15,
            fontweight="bold",
            pad=16,
            fontfamily="Lora",
            color=effective_theme["chart_text_color"],
        )
        ax.axis("equal")
        fig.tight_layout()
        return _fig_to_png_bytes(fig)


def plot_deviation_scatter(
    points: list[tuple[datetime, datetime, str]],
    min_date: datetime | None = None,
    max_date: datetime | None = None,
    theme: dict | None = None,
) -> bytes | None:
    basic_points = [(expected, actual) for expected, actual, _ in points]
    limits = _scatter_limits(basic_points, min_date, max_date)
    if not limits:
        return None

    lower, upper = limits
    effective_theme = build_effective_theme(theme)
    with plt.rc_context(build_matplotlib_style(effective_theme)):
        fig, ax = plt.subplots(figsize=(8.5, 6.5))
        fig.patch.set_facecolor(effective_theme["chart_bg_color"])

        completed_x = [expected for expected, _, status in points if status == "completed"]
        completed_y = [actual for _, actual, status in points if status == "completed"]
        failed_x = [expected for expected, _, status in points if status == "failed"]
        failed_y = [actual for _, actual, status in points if status == "failed"]

        marker_size = 78
        if completed_x:
            ax.scatter(
                completed_x,
                completed_y,
                color=effective_theme["chart_deviation_completed_color"],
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
                color=effective_theme["chart_deviation_failed_color"],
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
            color=effective_theme["chart_deviation_reference_color"],
            linewidth=1.8,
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
            color=effective_theme["chart_text_color"],
        )
        ax.set_xlabel("Fecha objetivo", fontsize=11, labelpad=10)
        ax.set_ylabel("Fecha real de cierre", fontsize=11, labelpad=10)

        apply_common_axes_style(ax, with_y_grid=True, theme=effective_theme)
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
    theme: dict | None = None,
) -> bytes | None:
    if completed_count + failed_count == 0:
        return None

    basic_points = [(expected, actual) for expected, actual, _ in points]
    limits = _scatter_limits(basic_points, min_date, max_date)
    if not limits:
        return None

    lower, upper = limits
    effective_theme = build_effective_theme(theme)
    with plt.rc_context(build_matplotlib_style(effective_theme)):
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.5, 6.2))
        fig.patch.set_facecolor(effective_theme["chart_bg_color"])

        labels = ["Completed", "Failed"]
        sizes = [completed_count, failed_count]
        colors = [
            effective_theme["chart_deviation_completed_color"],
            effective_theme["chart_deviation_failed_color"],
        ]
        wedges, _, pct_texts = ax1.pie(
            sizes,
            labels=None,
            colors=colors,
            autopct="%1.1f%%",
            startangle=90,
            pctdistance=0.72,
            wedgeprops={"edgecolor": "white", "linewidth": 2, "joinstyle": "round"},
            textprops={"color": effective_theme["chart_text_color"], "fontsize": 11, "fontweight": "bold"},
        )
        for pct_text in pct_texts:
            pct_text.set_fontsize(15)
            pct_text.set_fontweight("bold")

        if completed_count > 0 and len(pct_texts) > 0:
            pct_texts[0].set_path_effects(
                [
                    pe.withStroke(linewidth=2.2, foreground="black"),
                ]
            )

        if failed_count > 0 and len(pct_texts) > 1:
            pct_texts[1].set_path_effects(
                [
                    pe.withStroke(linewidth=2.2, foreground="black"),
                ]
            )
        _pie_legend(ax1, wedges, labels, effective_theme)
        ax1.set_title(
            "Deadlines completados",
            fontsize=14,
            fontweight="bold",
            pad=14,
            fontfamily="Lora",
            color=effective_theme["chart_text_color"],
        )
        ax1.axis("equal")

        completed_x = [expected for expected, _, status in points if status == "completed"]
        completed_y = [actual for _, actual, status in points if status == "completed"]
        failed_x = [expected for expected, _, status in points if status == "failed"]
        failed_y = [actual for _, actual, status in points if status == "failed"]

        marker_size = 200
        if completed_x:
            ax2.scatter(
                completed_x,
                completed_y,
                color=effective_theme["chart_deviation_completed_color"],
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
                color=effective_theme["chart_deviation_failed_color"],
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
            color=effective_theme["chart_deviation_reference_color"],
            linewidth=1.8,
            zorder=2,
        )
        ax2.set_xlim(lower, upper)
        ax2.set_ylim(lower, upper)
        ax2.set_title(
            "Fecha real de cierre vs. Fecha objetivo",
            fontsize=14,
            fontweight="bold",
            pad=14,
            fontfamily="Lora",
            color=effective_theme["chart_text_color"],
        )
        ax2.set_xlabel("Fecha objetivo", fontsize=11, labelpad=10)
        ax2.set_ylabel("Fecha real de cierre", fontsize=11, labelpad=10)
        apply_common_axes_style(ax2, with_y_grid=True, theme=effective_theme)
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
    theme: dict | None = None,
) -> str | None:
    effective_theme = build_effective_theme(theme)
    labels = labels or {}
    title = labels.get("title") or f"Numero de issues por persona{title_suffix}"
    return _bar_chart(
        values=data,
        xlabel=labels.get("xlabel") or "Usuario",
        ylabel=labels.get("ylabel") or "N issues",
        title=title,
        filename="issues_per_user.png",
        output_dir=output_dir,
        color=effective_theme["chart_color_issues"],
        save=save,
        show=show,
        theme=effective_theme,
    )


def plot_avg_duration_per_user(
    data: dict[str, float],
    output_dir: str,
    title_suffix: str,
    save: bool,
    show: bool,
    labels: dict | None = None,
    theme: dict | None = None,
) -> str | None:
    effective_theme = build_effective_theme(theme)
    labels = labels or {}
    title = labels.get("title") or f"Lead Time medio por persona (dias){title_suffix}"
    return _bar_chart(
        values=data,
        xlabel=labels.get("xlabel") or "Usuario",
        ylabel=labels.get("ylabel") or "Dias (media)",
        title=title,
        filename="avg_duration_per_user.png",
        output_dir=output_dir,
        color=effective_theme["chart_color_lead_time"],
        save=save,
        show=show,
        theme=effective_theme,
    )


def plot_avg_lead_time_per_user(
    data: dict[str, float],
    output_dir: str,
    title_suffix: str,
    save: bool,
    show: bool,
    labels: dict | None = None,
    theme: dict | None = None,
) -> str | None:
    effective_theme = build_effective_theme(theme)
    labels = labels or {}
    title = labels.get("title") or f"Lead Time medio por persona (dias){title_suffix}"
    return _bar_chart(
        values=data,
        xlabel=labels.get("xlabel") or "Usuario",
        ylabel=labels.get("ylabel") or "Dias (media)",
        title=title,
        filename="avg_lead_time_per_user.png",
        output_dir=output_dir,
        color=effective_theme["chart_color_lead_time"],
        save=save,
        show=show,
        theme=effective_theme,
    )


def plot_avg_cycle_time_per_user(
    data: dict[str, float],
    output_dir: str,
    title_suffix: str,
    save: bool,
    show: bool,
    labels: dict | None = None,
    theme: dict | None = None,
) -> str | None:
    effective_theme = build_effective_theme(theme)
    labels = labels or {}
    title = labels.get("title") or f"Cycle Time medio por persona (dias){title_suffix}"
    return _bar_chart(
        values=data,
        xlabel=labels.get("xlabel") or "Usuario",
        ylabel=labels.get("ylabel") or "Dias (media)",
        title=title,
        filename="avg_cycle_time_per_user.png",
        output_dir=output_dir,
        color=effective_theme["chart_color_cycle_time"],
        save=save,
        show=show,
        theme=effective_theme,
    )


def plot_performance_per_user(
    data: dict[str, float],
    output_dir: str,
    title_suffix: str,
    save: bool,
    show: bool,
    labels: dict | None = None,
    theme: dict | None = None,
) -> str | None:
    effective_theme = build_effective_theme(theme)
    labels = labels or {}
    title = labels.get("title") or f"Rendimiento por persona (SP/dia){title_suffix}"
    return _bar_chart(
        values=data,
        xlabel=labels.get("xlabel") or "Usuario",
        ylabel=labels.get("ylabel") or "SP por dia",
        title=title,
        filename="performance_per_user.png",
        output_dir=output_dir,
        color=effective_theme["chart_color_performance"],
        save=save,
        show=show,
        value_label_decimals=2,
        theme=effective_theme,
    )


def plot_performance_quadrant_per_user(
    cycle_time_data: dict[str, float],
    completed_story_points_data: dict[str, float],
    output_dir: str,
    title_suffix: str,
    save: bool,
    show: bool,
    labels: dict | None = None,
    theme: dict | None = None,
) -> str | None:
    users = sorted(set(cycle_time_data.keys()) | set(completed_story_points_data.keys()))
    points = [
        (
            user,
            float(cycle_time_data.get(user, 0.0)),
            float(completed_story_points_data.get(user, 0.0)),
        )
        for user in users
        if float(completed_story_points_data.get(user, 0.0)) > 0
    ]
    if not points:
        return None

    labels = labels or {}
    effective_theme = build_effective_theme(theme)
    x_values = [point[1] for point in points]
    y_values = [point[2] for point in points]
    median_x = statistics.median(x_values)
    median_y = statistics.median(y_values)

    x_span = max(x_values) - min(x_values)
    y_span = max(y_values) - min(y_values)
    x_padding = max(0.25, x_span * 0.15)
    y_padding = max(0.25, y_span * 0.15)
    x_min = max(0.0, min(x_values) - x_padding)
    x_max = max(x_values) + x_padding
    y_min = max(0.0, min(y_values) - y_padding)
    y_max = max(y_values) + y_padding
    if x_min == x_max:
        x_max = x_min + 1.0
    if y_min == y_max:
        y_max = y_min + 1.0

    with plt.rc_context(build_matplotlib_style(effective_theme)):
        fig, ax = plt.subplots(figsize=(10.5, 7.0))
        fig.patch.set_facecolor(effective_theme["chart_bg_color"])

        for user, cycle_time, completed_sp in points:
            ax.scatter(
                cycle_time,
                completed_sp,
                color=effective_theme["chart_color_performance"],
                edgecolors="white",
                linewidths=1.0,
                s=170,
                alpha=0.92,
                zorder=3,
            )
            ax.annotate(
                user,
                (cycle_time, completed_sp),
                textcoords="offset points",
                xytext=(0, -12),
                ha="center",
                va="top",
                fontsize=10,
                color=effective_theme["chart_text_color"],
                zorder=4,
            )

        ax.axvline(
            median_x,
            linestyle="--",
            color=effective_theme["chart_accent_color"],
            linewidth=1.8,
            zorder=2,
            label=f"Mediana Cycle Time: {median_x:.2f}",
        )
        ax.axhline(
            median_y,
            linestyle="--",
            color=effective_theme["chart_accent_color"],
            linewidth=1.8,
            zorder=2,
            label=f"Mediana SP completados: {median_y:.2f}",
        )

        ax.set_xlim(x_min, x_max)
        ax.set_ylim(y_min, y_max)
        ax.set_xlabel(labels.get("xlabel") or "Cycle Time medio (dias)", fontsize=11, labelpad=10)
        ax.set_ylabel(labels.get("ylabel") or "Story points completados", fontsize=11, labelpad=10)
        ax.set_title(
            labels.get("title") or f"Cuadrante de rendimiento por persona{title_suffix}",
            fontsize=15,
            fontweight="bold",
            pad=16,
            fontfamily="Lora",
            color=effective_theme["chart_text_color"],
        )

        apply_common_axes_style(ax, with_y_grid=True, theme=effective_theme)
        ax.legend(loc="upper left", frameon=False, fontsize=10)
        plt.tight_layout()

    out_path = None
    if save:
        out_path = f"{output_dir}/performance_quadrant_per_user.png"
        save_figure(fig, out_path)
    if show:
        plt.show()

    plt.close(fig)
    return out_path


def plot_story_points_assigned(
    data: dict[str, float],
    output_dir: str,
    title_suffix: str,
    save: bool,
    show: bool,
    labels: dict | None = None,
    theme: dict | None = None,
) -> str | None:
    effective_theme = build_effective_theme(theme)
    labels = labels or {}
    title = labels.get("title") or f"Story points asignados por persona{title_suffix}"
    return _bar_chart(
        values=data,
        xlabel=labels.get("xlabel") or "Usuario",
        ylabel=labels.get("ylabel") or "SP asignados",
        title=title,
        filename="story_points_assigned_per_user.png",
        output_dir=output_dir,
        color=effective_theme["chart_color_sp_assigned"],
        save=save,
        show=show,
        theme=effective_theme,
    )


def plot_story_points_completed(
    data: dict[str, float],
    output_dir: str,
    title_suffix: str,
    save: bool,
    show: bool,
    labels: dict | None = None,
    theme: dict | None = None,
) -> str | None:
    effective_theme = build_effective_theme(theme)
    labels = labels or {}
    title = labels.get("title") or f"Story points completados por persona{title_suffix}"
    return _bar_chart(
        values=data,
        xlabel=labels.get("xlabel") or "Usuario",
        ylabel=labels.get("ylabel") or "SP completados",
        title=title,
        filename="story_points_completed_per_user.png",
        output_dir=output_dir,
        color=effective_theme["chart_color_sp_completed"],
        save=save,
        show=show,
        theme=effective_theme,
    )


def plot_story_points_assigned_vs_completed(
    assigned_data: dict[str, float],
    completed_data: dict[str, float],
    output_dir: str,
    title_suffix: str,
    save: bool,
    show: bool,
    labels: dict | None = None,
    theme: dict | None = None,
) -> str | None:
    users = sorted(
        set(assigned_data.keys()) | set(completed_data.keys()),
        key=lambda user: (float(assigned_data.get(user, 0.0)), user.lower()),
    )
    if not users:
        return None

    effective_theme = build_effective_theme(theme)
    labels = labels or {}
    assigned_vals = [float(assigned_data.get(user, 0.0)) for user in users]
    completed_vals = [float(completed_data.get(user, 0.0)) for user in users]
    max_val = max(assigned_vals + completed_vals) if (assigned_vals or completed_vals) else 0.0
    y_max = max(max_val * 1.18, 1)
    label_offset = max(y_max * 0.02, 0.05)
    title = labels.get("title") or f"Story points asignados vs completados por persona{title_suffix}"
    bar_width = 0.38
    x_positions = list(range(len(users)))
    assigned_positions = [x - (bar_width / 2) for x in x_positions]
    completed_positions = [x + (bar_width / 2) for x in x_positions]

    with plt.rc_context(build_matplotlib_style(effective_theme)):
        fig, ax = plt.subplots(figsize=(max(8, len(users) * 0.9), 6))
        ax.set_ylim(0, y_max)

        assigned_bars = ax.bar(
            assigned_positions,
            assigned_vals,
            width=bar_width,
            color=effective_theme["chart_color_sp_assigned"],
            edgecolor="white",
            linewidth=0.8,
            zorder=3,
            label="SP asignados",
        )
        completed_bars = ax.bar(
            completed_positions,
            completed_vals,
            width=bar_width,
            color=effective_theme["chart_color_sp_completed"],
            edgecolor="white",
            linewidth=0.8,
            zorder=3,
            label="SP completados",
        )

        ax.set_xlabel(labels.get("xlabel") or "Usuario", fontsize=11, labelpad=10)
        ax.set_ylabel(labels.get("ylabel") or "Story points", fontsize=11, labelpad=10)
        ax.set_title(
            title,
            fontsize=15,
            fontweight="bold",
            pad=16,
            fontfamily="Lora",
            color=effective_theme["chart_text_color"],
        )

        ax.set_xticks(x_positions)
        ax.set_xticklabels(users, rotation=45, ha="right", fontsize=11, fontweight="bold")
        apply_common_axes_style(ax, with_y_grid=True, theme=effective_theme)
        legend = ax.legend(loc="upper left", frameon=False, fontsize=11, title="Serie")
        style_legend_title(legend, theme=effective_theme)

        for bars in [assigned_bars, completed_bars]:
            for bar in bars:
                value = float(bar.get_height())
                ax.text(
                    bar.get_x() + bar.get_width() / 2,
                    value + label_offset,
                    f"{value:.1f}",
                    ha="center",
                    va="bottom",
                    fontsize=10,
                    fontweight="bold",
                )

        plt.tight_layout()

    out_path = None
    if save:
        out_path = f"{output_dir}/story_points_assigned_vs_completed_per_user.png"
        save_figure(fig, out_path)
    if show:
        plt.show()

    plt.close(fig)
    return out_path


def plot_all(
    summary: dict[str, dict],
    story_points_summary: dict[str, dict[str, float]] | None,
    performance_summary: dict[str, dict[str, float]] | None,
    output_dir: str,
    title_suffix: str,
    save: bool,
    show: bool,
    customizations: dict[str, dict[str, str]] | None = None,
    theme: dict | None = None,
) -> list[str]:
    customizations = customizations or {}
    num_issues = {user: values["num_issues"] for user, values in summary.items()}
    avg_lead_time = {user: values["avg_lead_time_days"] for user, values in summary.items()}
    avg_cycle_time = {user: values["avg_cycle_time_days"] for user, values in summary.items()}
    story_points_summary = story_points_summary or {}
    performance_summary = performance_summary or {}
    sp_assigned = {
        user: values["assigned_story_points"] for user, values in story_points_summary.items()
    }
    sp_completed = {
        user: values["completed_story_points"] for user, values in story_points_summary.items()
    }
    performance = {
        user: values["performance_sp_per_day"] for user, values in performance_summary.items()
    }
    performance_cycle_time = {
        user: values["avg_cycle_time_days"] for user, values in summary.items()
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
            theme=theme,
        ),
        plot_avg_lead_time_per_user(
            avg_lead_time,
            output_dir,
            title_suffix,
            save,
            show,
            labels=customizations.get("github_avg_lead_time_per_user"),
            theme=theme,
        ),
        plot_avg_cycle_time_per_user(
            avg_cycle_time,
            output_dir,
            title_suffix,
            save,
            show,
            labels=customizations.get("github_avg_cycle_time_per_user"),
            theme=theme,
        ),
        plot_story_points_assigned(
            sp_assigned,
            output_dir,
            title_suffix,
            save,
            show,
            labels=customizations.get("github_story_points_assigned_per_user"),
            theme=theme,
        ),
        plot_story_points_completed(
            sp_completed,
            output_dir,
            title_suffix,
            save,
            show,
            labels=customizations.get("github_story_points_completed_per_user"),
            theme=theme,
        ),
        plot_story_points_assigned_vs_completed(
            sp_assigned,
            sp_completed,
            output_dir,
            title_suffix,
            save,
            show,
            labels=customizations.get("github_story_points_assigned_vs_completed_per_user"),
            theme=theme,
        ),
        plot_performance_per_user(
            performance,
            output_dir,
            title_suffix,
            save,
            show,
            labels=customizations.get("github_performance_per_user"),
            theme=theme,
        ),
        plot_performance_quadrant_per_user(
            performance_cycle_time,
            sp_completed,
            output_dir,
            title_suffix,
            save,
            show,
            labels=customizations.get("github_performance_quadrant_per_user"),
            theme=theme,
        ),
    ]:
        if path:
            paths.append(path)
    return paths
