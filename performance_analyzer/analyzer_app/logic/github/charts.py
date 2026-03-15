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
    color: str,
    save: bool,
    show: bool,
) -> str | None:
    if not values:
        return None

    os.makedirs(output_dir, exist_ok=True)

    sorted_items = sorted(values.items(), key=lambda item: item[1])
    users = [user for user, _ in sorted_items]
    vals = [val for _, val in sorted_items]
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

    for bar, value in zip(bars, vals):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + max(vals) * 0.02,
            f"{value:.1f}" if isinstance(value, float) else str(value),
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
        color="steelblue",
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
        color="#008080",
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
        color="#c77920",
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
        color="#2a7f62",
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
