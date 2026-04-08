import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import seaborn as sns
import numpy as np
from matplotlib.path import Path
import matplotlib.patches as patches

DEFAULT_CHART_THEME = {
    "chart_bg_color": "#008080",
    "chart_text_color": "#daf0ee",
    "chart_grid_color": "#b0ccc9",
    "chart_accent_color": "#56dbc7",
    "chart_bar_radius": 0.3,
    "chart_deviation_completed_color": "#8FF594",
    "chart_deviation_failed_color": "#eb6f89",
    "chart_deviation_reference_color": "#daf0ee",
    "chart_threshold_ideal_color": "#8FF594",
    "chart_threshold_min_color": "#eb6f89",
    "chart_color_issues": "#daf0ee",
    "chart_color_lead_time": "#daf0ee",
    "chart_color_cycle_time": "#56dbc7",
    "chart_color_performance": "#56dbc7",
    "chart_color_sp_assigned": "#daf0ee",
    "chart_color_sp_completed": "#56dbc7",
}

CHART_BG_COLOR = DEFAULT_CHART_THEME["chart_bg_color"]
CHART_TEXT_COLOR = DEFAULT_CHART_THEME["chart_text_color"]
CHART_GRID_COLOR = DEFAULT_CHART_THEME["chart_grid_color"]
CHART_ACCENT_COLOR = DEFAULT_CHART_THEME["chart_accent_color"]
CHART_BAR_RADIUS = DEFAULT_CHART_THEME["chart_bar_radius"]
CHART_DEVIATION_COMPLETED_COLOR = DEFAULT_CHART_THEME["chart_deviation_completed_color"]
CHART_DEVIATION_FAILED_COLOR = DEFAULT_CHART_THEME["chart_deviation_failed_color"]
CHART_DEVIATION_REFERENCE_COLOR = DEFAULT_CHART_THEME["chart_deviation_reference_color"]
CHART_THRESHOLD_IDEAL_COLOR = DEFAULT_CHART_THEME["chart_threshold_ideal_color"]
CHART_THRESHOLD_MIN_COLOR = DEFAULT_CHART_THEME["chart_threshold_min_color"]
CHART_COLOR_ISSUES = DEFAULT_CHART_THEME["chart_color_issues"]
CHART_COLOR_LEAD_TIME = DEFAULT_CHART_THEME["chart_color_lead_time"]
CHART_COLOR_CYCLE_TIME = DEFAULT_CHART_THEME["chart_color_cycle_time"]
CHART_COLOR_PERFORMANCE = DEFAULT_CHART_THEME["chart_color_performance"]
CHART_COLOR_SP_ASSIGNED = DEFAULT_CHART_THEME["chart_color_sp_assigned"]
CHART_COLOR_SP_COMPLETED = DEFAULT_CHART_THEME["chart_color_sp_completed"]


def build_effective_theme(overrides: dict | None = None) -> dict:
    overrides = overrides or {}
    result = DEFAULT_CHART_THEME.copy()
    for key, value in overrides.items():
        if key not in result:
            continue
        if key == "chart_bar_radius":
            try:
                result[key] = float(value)
            except (TypeError, ValueError):
                continue
        elif isinstance(value, str) and value.strip():
            result[key] = value.strip()
    return result


def build_matplotlib_style(theme: dict | None = None) -> dict:
    effective = build_effective_theme(theme)
    return {
        "figure.facecolor": effective["chart_bg_color"],
        "axes.facecolor": effective["chart_bg_color"],
        "axes.labelcolor": effective["chart_text_color"],
        "xtick.color": effective["chart_text_color"],
        "ytick.color": effective["chart_text_color"],
        "text.color": effective["chart_text_color"],
        "font.family": ["DejaVu Sans"],
    }


CHART_STYLE = build_matplotlib_style()


def apply_common_axes_style(ax, with_y_grid: bool = False, theme: dict | None = None) -> None:
    effective = build_effective_theme(theme)
    ax.set_facecolor(effective["chart_bg_color"])
    if with_y_grid:
        ax.yaxis.grid(True, color=effective["chart_grid_color"], linewidth=0.7, linestyle="--", alpha=0.8)
    ax.set_axisbelow(True)
    for spine in ["top", "right"]:
        ax.spines[spine].set_visible(False)
    ax.spines["left"].set_color(effective["chart_grid_color"])
    ax.spines["bottom"].set_color(effective["chart_grid_color"])
    ax.tick_params(length=0)


def apply_date_axes_style(ax) -> None:
    locator = mdates.AutoDateLocator()
    formatter = mdates.ConciseDateFormatter(locator)
    ax.xaxis.set_major_locator(locator)
    ax.xaxis.set_major_formatter(formatter)
    ax.yaxis.set_major_locator(locator)
    ax.yaxis.set_major_formatter(formatter)


def style_legend_title(legend, *, fontsize: int = 11, theme: dict | None = None) -> None:
    effective = build_effective_theme(theme)
    if legend and legend.get_title():
        plt.setp(
            legend.get_title(),
            color=effective["chart_text_color"],
            fontsize=fontsize,
            fontweight="bold",
        )


def _rounded_top_bar_path(x, y_bottom, width, height, radius_x, radius_y):
    """Path con esquinas redondeadas solo arriba, rectas abajo."""
    l = x
    r = x + width
    t = y_bottom + height
    b = y_bottom

    rx = min(radius_x, width / 2)
    ry = min(radius_y, height)  # nunca mayor que la altura total

    # Control point offset para aproximar arco circular con bezier
    k = 0.5523

    verts = [
        (l,        b),           # esquina inf-izq
        (l,        t - ry),      # sube por la izquierda
        (l,        t - ry + k * ry),  # control bezier
        (l + rx - k * rx, t),   # control bezier
        (l + rx,   t),           # esquina sup-izq redondeada
        (r - rx,   t),           # parte superior plana
        (r - rx + k * rx, t),   # control bezier
        (r,        t - ry + k * ry),  # control bezier
        (r,        t - ry),      # esquina sup-der redondeada
        (r,        b),           # esquina inf-der
        (l,        b),           # cierra
    ]

    codes = [
        Path.MOVETO,
        Path.LINETO,
        Path.CURVE4, Path.CURVE4, Path.CURVE4,  # arco sup-izq
        Path.LINETO,
        Path.CURVE4, Path.CURVE4, Path.CURVE4,  # arco sup-der
        Path.LINETO,
        Path.CLOSEPOLY,
    ]

    return Path(verts, codes)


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

    ax.figure.canvas.draw()
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    bbox = ax.get_window_extent()

    x_span = max(abs(x1 - x0), 1e-6)
    y_span = max(abs(y1 - y0), 1e-6)
    x_pix = bbox.width / x_span
    y_pix = bbox.height / y_span

    # Radio fijo en píxeles para consistencia visual entre gráficas
    radius_px = radius * x_pix
    radius_x = radius_px / x_pix   # = radius (unidades datos X)
    radius_y = radius_px / y_pix   # convertido a unidades datos Y

    for idx, (value, bar_color) in enumerate(zip(values, colors)):
        bar_height = max(float(value), 0.0)
        x_left = idx - bar_width / 2

        # Limitar radio Y para que nunca supere la mitad de la altura de la barra
        ry = min(radius_y, bar_height * 0.499)
        rx = min(radius_x, bar_width / 2)

        path = _rounded_top_bar_path(x_left, 0, bar_width, bar_height, rx, ry)
        patch = patches.PathPatch(
            path,
            facecolor=bar_color,
            edgecolor=edgecolor,
            linewidth=linewidth,
            zorder=3,
        )
        ax.add_patch(patch)

    return x_positions

def build_bar_palette(end_color: str, count: int, *, start_color: str = "#ffffff"):
    return sns.blend_palette([start_color, end_color], n_colors=count)


def save_figure(fig, output_path: str, *, dpi: int = 150) -> None:
    fig.savefig(output_path, dpi=dpi, bbox_inches="tight", facecolor=fig.get_facecolor())
