import statistics

import matplotlib.pyplot as plt
import pandas as pd

from ..common.bar_renderer import BarChartConfig, HorizontalLineSpec, render_bar_chart
from ..common.chart_theme import (
    add_rounded_bars,
    apply_common_axes_style,
    build_effective_theme,
    build_bar_palette,
    build_matplotlib_style,
    save_figure,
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


def plot_standard_deviation(
    df: pd.DataFrame,
    output_dir: str,
    save: bool,
    show: bool,
    labels: dict | None = None,
    theme: dict | None = None,
) -> str | None:
    if df.empty:
        return None

    labels = labels or {}
    effective_theme = build_effective_theme(theme)
    values = [float(value) for value in df["Duration (h)"].tolist()]
    if not values:
        return None

    users = [str(user) for user in df["User"].tolist()]
    mean_val = statistics.mean(values)
    std_val = statistics.pstdev(values) if len(values) > 1 else 0.0
    lower = max(mean_val - 2.0, 0.0)
    upper = mean_val + 2.0

    with plt.rc_context(build_matplotlib_style(effective_theme)):
        fig, ax = plt.subplots(figsize=(max(8, len(users) * 0.9), 6.2))
        fig.patch.set_facecolor(effective_theme["chart_bg_color"])

        x_positions = list(range(len(values)))
        shaded_label = labels.get("shade_label") or "Desviacion tipica (± 2h)"
        ax.axhspan(
            lower,
            upper,
            color=effective_theme["chart_deviation_reference_color"],
            alpha=0.38,
            label=shaded_label,
            zorder=1,
        )
        ax.axhline(
            mean_val,
            color=effective_theme["chart_accent_color"],
            linestyle="--",
            linewidth=1.8,
            label=f"Media ({mean_val:.2f}h)",
            zorder=4,
        )

        bar_colors = build_bar_palette(effective_theme["chart_accent_color"], len(values))
        ax.bar(x_positions, values, color="none", edgecolor="none", width=0.6)
        ax.figure.canvas.draw()
        add_rounded_bars(
            ax,
            values,
            bar_colors,
            bar_width=0.6,
            radius=effective_theme.get("chart_bar_radius", 0.3),
        )

        max_val = max(values + [upper])
        y_max = max(max_val * 1.22, upper * 1.12, 1.0)
        ax.set_ylim(0, y_max)

        label_offset = max(y_max * 0.02, 0.02)
        for idx, value in enumerate(values):
            ax.text(
                idx,
                value + label_offset,
                f"{value:.1f}",
                ha="center",
                va="bottom",
                fontsize=10,
                fontweight="bold",
            )

        ax.set_xlabel(labels.get("xlabel") or "Miembro", fontsize=11, labelpad=10)
        ax.set_ylabel(labels.get("ylabel") or "Horas trabajadas", fontsize=11, labelpad=10)
        ax.set_title(
            labels.get("title") or "Desviacion tipica del tiempo trabajado por miembro",
            fontsize=15,
            fontweight="bold",
            pad=16,
            fontfamily="Lora",
            color=effective_theme["chart_text_color"],
        )

        ax.set_xticks(x_positions)
        ax.set_xticklabels(users, rotation=45, ha="right", fontsize=11, fontweight="bold")

        apply_common_axes_style(ax, with_y_grid=True, theme=effective_theme)
        ax.legend(loc="upper left", frameon=False, fontsize=10)

        plt.tight_layout()

    out_path = None
    if save:
        out_path = f"{output_dir}/clockify_standard_deviation.png"
        save_figure(fig, out_path)
    if show:
        plt.show()

    plt.close(fig)
    return out_path
