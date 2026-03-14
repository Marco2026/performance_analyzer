import os

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns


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
    os.makedirs(output_dir, exist_ok=True)

    colors = sns.blend_palette(["#ffffff", "#008080"], n_colors=len(df))

    fig, ax = plt.subplots(figsize=(max(8, len(df) * 0.9), 6))
    sns.barplot(x="User", y="Duration (h)", data=df, palette=colors, edgecolor="black", ax=ax)

    ax.set_title(title, fontsize=14, fontweight="bold")
    ax.set_xlabel(xlabel, fontsize=12)
    ax.set_ylabel(ylabel, fontsize=12)
    plt.xticks(rotation=45, ha="right", fontsize=12, fontweight="bold")

    ideal = thresholds.get("ideal")
    min_hours = thresholds.get("min")
    if ideal is not None:
        ax.axhline(y=ideal, color="green", linestyle="-", linewidth=2, label=f"Compromiso ideal ({ideal:.0f}h)")
    if min_hours is not None:
        ax.axhline(y=min_hours, color="red", linestyle="-", linewidth=2, label=f"Compromiso minimo ({min_hours:.0f}h)")
    ax.legend(loc="upper left")

    for patch in ax.patches:
        height = patch.get_height()
        ax.text(
            patch.get_x() + patch.get_width() / 2.0,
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
