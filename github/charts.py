"""
charts.py — Gráficos de barras para métricas de GitHub Issues.

Funciones:
    plot_issues_per_user(data, output_dir, title_suffix, save, show)
    plot_avg_duration_per_user(data, output_dir, title_suffix, save, show)
    plot_total_duration_per_user(data, output_dir, title_suffix, save, show)
    plot_all(summary, output_dir, title_suffix, save, show) → list[str]
"""

import os
import statistics

import matplotlib.pyplot as plt
import seaborn as sns


def _bar_chart(
    values: dict[str, float | int],
    xlabel: str,
    ylabel: str,
    title: str,
    filename: str,
    output_dir: str,
    color: str = "#008080",
    save: bool = True,
    show: bool = False,
) -> str | None:
    os.makedirs(output_dir, exist_ok=True)

    sorted_items = sorted(values.items(), key=lambda v: v[1])
    users = [u for u, _ in sorted_items]
    vals  = [v for _, v in sorted_items]
    mean_val = statistics.mean(vals)

    fig, ax = plt.subplots(figsize=(max(8, len(users) * 0.9), 6))
    colors = sns.blend_palette(["#ffffff", color], n_colors=len(users))
    bars = ax.bar(users, vals, color=colors, edgecolor="black")

    ax.set_xlabel(xlabel, fontsize=12)
    ax.set_ylabel(ylabel, fontsize=12)
    ax.set_title(title, fontsize=14, fontweight="bold")
    ax.set_ylim(0, max(vals) + 1)

    plt.xticks(rotation=45, ha="right", fontsize=12, fontweight="bold")
    ax.axhline(y=mean_val, color="green", linestyle="-", linewidth=2, label="Media")
    ax.legend(loc="upper left")

    for bar, val in zip(bars, vals):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + max(vals) * 0.02,
            f"{val:.1f}" if isinstance(val, float) else str(val),
            ha="center",
            va="bottom",
            fontsize=10,
            fontweight="bold",
        )

    plt.tight_layout()

    out_path = None
    if save:
        out_path = os.path.join(output_dir, filename)
        plt.savefig(out_path, dpi=150)
    if show:
        plt.show()

    plt.close(fig)
    return out_path


def plot_issues_per_user(
    data: dict[str, int],
    output_dir: str = "output",
    title_suffix: str = "",
    save: bool = True,
    show: bool = False,
) -> str | None:
    return _bar_chart(
        values=data,
        xlabel="Usuario",
        ylabel="Nº issues",
        title=f"Número de issues por persona{title_suffix}",
        filename="issues_per_user.png",
        output_dir=output_dir,
        color="steelblue",
        save=save,
        show=show,
    )


def plot_avg_duration_per_user(
    data: dict[str, float],
    output_dir: str = "output",
    title_suffix: str = "",
    save: bool = True,
    show: bool = False,
) -> str | None:
    return _bar_chart(
        values=data,
        xlabel="Usuario",
        ylabel="Días (media)",
        title=f"Duración media de issues por persona (días){title_suffix}",
        filename="avg_duration_per_user.png",
        output_dir=output_dir,
        color="#008080",
        save=save,
        show=show,
    )


def plot_all(
    summary: dict[str, dict],
    output_dir: str = "output",
    title_suffix: str = "",
    save: bool = True,
    show: bool = False,
) -> list[str]:
    """Genera los tres gráficos y devuelve la lista de rutas guardadas."""
    num_issues   = {u: v["num_issues"]          for u, v in summary.items()}
    avg_duration = {u: v["avg_duration_days"]   for u, v in summary.items()}

    paths = []
    for p in [
        plot_issues_per_user(num_issues, output_dir, title_suffix, save, show),
        plot_avg_duration_per_user(avg_duration, output_dir, title_suffix, save, show),
    ]:
        if p:
            paths.append(p)
    return paths
