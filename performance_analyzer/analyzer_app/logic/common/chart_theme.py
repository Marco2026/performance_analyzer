import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import seaborn as sns

CHART_BG_COLOR = "#daf0ee"
CHART_TEXT_COLOR = "#2d4a47"
CHART_GRID_COLOR = "#b0ccc9"
CHART_ACCENT_COLOR = "#56dbc7"
CHART_BAR_RADIUS = 0.3

CHART_DEVIATION_COMPLETED_COLOR = "#2ebfa5"
CHART_DEVIATION_FAILED_COLOR = "#eb6f89"
CHART_DEVIATION_REFERENCE_COLOR = "#597178"

CHART_THRESHOLD_IDEAL_COLOR = "#2ebfa5"
CHART_THRESHOLD_MIN_COLOR = "#eb6f89"

CHART_COLOR_ISSUES = "steelblue"
CHART_COLOR_DURATION = "#008080"
CHART_COLOR_SP_ASSIGNED = "#c77920"
CHART_COLOR_SP_COMPLETED = "#2a7f62"

CHART_STYLE = {
    "figure.facecolor": CHART_BG_COLOR,
    "axes.facecolor": CHART_BG_COLOR,
    "axes.labelcolor": CHART_TEXT_COLOR,
    "xtick.color": CHART_TEXT_COLOR,
    "ytick.color": CHART_TEXT_COLOR,
    "text.color": CHART_TEXT_COLOR,
    "font.family": ["Poppins", "Manrope", "DejaVu Sans"],
}


def apply_common_axes_style(ax, with_y_grid: bool = False) -> None:
    ax.set_facecolor(CHART_BG_COLOR)
    if with_y_grid:
        ax.yaxis.grid(True, color=CHART_GRID_COLOR, linewidth=0.7, linestyle="--", alpha=0.8)
    ax.set_axisbelow(True)
    for spine in ["top", "right"]:
        ax.spines[spine].set_visible(False)
    ax.spines["left"].set_color(CHART_GRID_COLOR)
    ax.spines["bottom"].set_color(CHART_GRID_COLOR)
    ax.tick_params(length=0)


def apply_date_axes_style(ax) -> None:
    locator = mdates.AutoDateLocator()
    formatter = mdates.ConciseDateFormatter(locator)
    ax.xaxis.set_major_locator(locator)
    ax.xaxis.set_major_formatter(formatter)
    ax.yaxis.set_major_locator(locator)
    ax.yaxis.set_major_formatter(formatter)


def style_legend_title(legend, *, fontsize: int = 11) -> None:
    if legend and legend.get_title():
        plt.setp(
            legend.get_title(),
            color=CHART_TEXT_COLOR,
            fontsize=fontsize,
            fontweight="bold",
        )


def add_rounded_bars(
    ax,
    values: list[float | int],
    colors,
    *,
    bar_width: float = 0.6,
    radius: float = 0.3,
    edgecolor: str = "white",
    linewidth: float = 0.8,
) -> list[int]:
    x_positions = list(range(len(values)))
    ax.bar(x_positions, values, color="none", edgecolor="none", width=bar_width)

    # Keep corner roundness visually consistent across charts with different y scales.
    ax.figure.canvas.draw()
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    bbox = ax.get_window_extent()
    x_span = max(abs(x1 - x0), 1e-6)
    y_span = max(abs(y1 - y0), 1e-6)
    x_pixels_per_data = bbox.width / x_span
    y_pixels_per_data = bbox.height / y_span
    mutation_aspect = x_pixels_per_data / max(y_pixels_per_data, 1e-6)
    mutation_aspect = min(max(mutation_aspect, 0.5), 8.0)

    for idx, (value, bar_color) in enumerate(zip(values, colors)):
        pad = radius * 0.15
        rounded_bar = mpatches.FancyBboxPatch(
            (idx - bar_width / 2 + pad, 0),
            bar_width - 2 * pad,
            value,
            boxstyle=f"round,pad=0,rounding_size={radius}",
            facecolor=bar_color,
            edgecolor=edgecolor,
            linewidth=linewidth,
            mutation_aspect=mutation_aspect,
            zorder=3,
        )
        ax.add_patch(rounded_bar)

    return x_positions


def build_bar_palette(end_color: str, count: int, *, start_color: str = "#ffffff"):
    return sns.blend_palette([start_color, end_color], n_colors=count)


def save_figure(fig, output_path: str, *, dpi: int = 150) -> None:
    fig.savefig(output_path, dpi=dpi, bbox_inches="tight", facecolor=fig.get_facecolor())
