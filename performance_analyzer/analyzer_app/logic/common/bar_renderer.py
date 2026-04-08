from dataclasses import dataclass
import os

import matplotlib.pyplot as plt

from .chart_theme import (
    CHART_BAR_RADIUS,
    CHART_TEXT_COLOR,
    add_rounded_bars,
    apply_common_axes_style,
    build_effective_theme,
    build_bar_palette,
    build_matplotlib_style,
    save_figure,
)


@dataclass(frozen=True)
class HorizontalLineSpec:
    value: float
    label: str
    color: str
    linestyle: str = "--"
    linewidth: float = 1.8


@dataclass(frozen=True)
class BarChartConfig:
    xlabel: str
    ylabel: str
    title: str
    filename: str
    output_dir: str
    color: str
    save: bool
    show: bool
    sort_values: bool = True
    legend_fontsize: int = 11
    value_label_decimals: int = 1


def render_bar_chart(
    values: dict[str, float | int],
    config: BarChartConfig,
    lines: list[HorizontalLineSpec] | None = None,
    theme: dict | None = None,
) -> str | None:
    if not values:
        return None

    os.makedirs(config.output_dir, exist_ok=True)

    items = sorted(values.items(), key=lambda item: item[1]) if config.sort_values else list(values.items())
    users = [user for user, _ in items]
    vals = [val for _, val in items]
    effective_theme = build_effective_theme(theme)

    max_val = max(vals)
    if max_val <= 0:
        y_max = 1
    elif max_val < 1:
        # Keep fractional metrics (e.g., SP/day) visually legible.
        y_max = max(max_val * 1.15, 0.08)
    else:
        y_max = max_val * 1.18

    with plt.rc_context(build_matplotlib_style(effective_theme)):
        fig, ax = plt.subplots(figsize=(max(8, len(users) * 0.9), 6))

        ax.set_ylim(0, y_max)
        colors = build_bar_palette(config.color, len(users))
        x_positions = add_rounded_bars(
            ax,
            vals,
            colors,
            bar_width=0.6,
            radius=effective_theme.get("chart_bar_radius", CHART_BAR_RADIUS),
        )

        ax.set_xlabel(config.xlabel, fontsize=11, labelpad=10)
        ax.set_ylabel(config.ylabel, fontsize=11, labelpad=10)
        ax.set_title(
            config.title,
            fontsize=15,
            fontweight="bold",
            pad=16,
            fontfamily="Lora",
            color=effective_theme.get("chart_text_color", CHART_TEXT_COLOR),
        )

        ax.set_xticks(x_positions)
        ax.set_xticklabels(users, rotation=45, ha="right", fontsize=11, fontweight="bold")
        apply_common_axes_style(ax, with_y_grid=True, theme=effective_theme)

        has_lines = bool(lines)
        for line in lines or []:
            ax.axhline(
                y=line.value,
                color=line.color,
                linestyle=line.linestyle,
                linewidth=line.linewidth,
                label=line.label,
                zorder=5,
            )

        if has_lines:
            ax.legend(loc="upper left", frameon=False, fontsize=config.legend_fontsize)

        label_offset = max(y_max * 0.02, 0.02)
        for idx, value in enumerate(vals):
            ax.text(
                idx,
                value + label_offset,
                f"{value:.{config.value_label_decimals}f}" if isinstance(value, float) else str(value),
                ha="center",
                va="bottom",
                fontsize=10,
                fontweight="bold",
            )

        plt.tight_layout()

    out_path = None
    if config.save:
        out_path = os.path.join(config.output_dir, config.filename)
        save_figure(fig, out_path)
    if config.show:
        plt.show()

    plt.close(fig)
    return out_path