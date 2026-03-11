"""
charts.py — Gráficos de horas trabajadas para Clockify.

Funciones:
    plot_total_hours(df, thresholds, output_dir, save, show) → str | None
    plot_weekly_avg(df, weeks, thresholds, output_dir, save, show) → str | None

Las thresholds se pasan como dict con claves opcionales:
    {"ideal": float, "min": float}
"""

import os

import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd


def _bar_chart(
    df: pd.DataFrame,
    title: str,
    ylabel: str,
    thresholds: dict,
    output_dir: str,
    filename: str,
    save: bool,
    show: bool,
) -> str | None:
    os.makedirs(output_dir, exist_ok=True)

    colors = sns.blend_palette(["#ffffff", "#008080"], n_colors=len(df))

    fig, ax = plt.subplots(figsize=(max(8, len(df) * 0.9), 6))
    sns.barplot(x="User", y="Duration (h)", data=df, palette=colors, edgecolor="black", ax=ax)

    ax.set_title(title, fontsize=14, fontweight="bold")
    ax.set_xlabel("Miembro", fontsize=12)
    ax.set_ylabel(ylabel, fontsize=12)
    plt.xticks(rotation=45, ha="right", fontsize=12, fontweight="bold")

    ideal = thresholds.get("ideal")
    min_h = thresholds.get("min")
    if ideal is not None:
        ax.axhline(y=ideal, color="green", linestyle="-", linewidth=2,
                   label=f"Compromiso ideal ({ideal:.0f}h)")
    if min_h is not None:
        ax.axhline(y=min_h, color="red", linestyle="-", linewidth=2,
                   label=f"Compromiso mínimo ({min_h:.0f}h)")
    ax.legend(loc="upper left")

    for p in ax.patches:
        height = p.get_height()
        ax.text(
            p.get_x() + p.get_width() / 2.0,
            height + 0.2,
            f"{height:.1f}",
            ha="center",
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


def plot_total_hours(
    df: pd.DataFrame,
    thresholds: dict,
    output_dir: str = "output",
    save: bool = True,
    show: bool = False,
) -> str | None:
    """Gráfico de horas totales acumuladas por miembro."""
    return _bar_chart(
        df=df,
        title="Tiempo total (horas) trabajado por miembro",
        ylabel="Horas trabajadas",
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
    output_dir: str = "output",
    save: bool = True,
    show: bool = False,
) -> str | None:
    """Gráfico de media de horas semanales por miembro."""
    df_weekly = df.copy()
    df_weekly["Duration (h)"] = df_weekly["Duration (h)"] / weeks

    return _bar_chart(
        df=df_weekly,
        title="Tiempo medio semanal (horas) trabajado por miembro",
        ylabel="Horas / semana",
        thresholds=thresholds,
        output_dir=output_dir,
        filename="clockify_weekly_avg.png",
        save=save,
        show=show,
    )
