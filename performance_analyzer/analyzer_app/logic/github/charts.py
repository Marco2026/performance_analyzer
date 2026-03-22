from datetime import datetime, timedelta
import io
import os
import statistics

import matplotlib.pyplot as plt
import matplotlib.dates as mdates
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


def _fig_to_png_bytes(fig) -> bytes:
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", dpi=150)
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

    fig, ax = plt.subplots(figsize=(6, 6))
    labels = ["Completed", "Failed"]
    sizes = [completed_count, failed_count]
    colors = ["#34d399", "#fb7185"]

    wedges, _, _ = ax.pie(
        sizes,
        labels=None,
        colors=colors,
        autopct="%1.1f%%",
        startangle=90,
        wedgeprops={"edgecolor": "white", "linewidth": 1},
    )
    ax.legend(wedges, labels, title="Estado", loc="best")
    ax.set_title("Completed vs Failed")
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
    fig, ax = plt.subplots(figsize=(8, 6))

    completed_x = [expected for expected, _, status in points if status == "completed"]
    completed_y = [actual for _, actual, status in points if status == "completed"]
    failed_x = [expected for expected, _, status in points if status == "failed"]
    failed_y = [actual for _, actual, status in points if status == "failed"]

    if completed_x:
        ax.scatter(completed_x, completed_y, color="#34d399", label="Completed", alpha=0.85)
    if failed_x:
        ax.scatter(failed_x, failed_y, color="#fb7185", label="Failed", alpha=0.85)

    ax.plot([lower, upper], [lower, upper], linestyle="--", color="#64748b", label="y = x")
    ax.set_xlim(lower, upper)
    ax.set_ylim(lower, upper)
    ax.set_title("Fecha real vs fecha objetivo")
    ax.set_xlabel("Fecha objetivo")
    ax.set_ylabel("Fecha real de cierre")

    locator = mdates.AutoDateLocator()
    formatter = mdates.ConciseDateFormatter(locator)
    ax.xaxis.set_major_locator(locator)
    ax.xaxis.set_major_formatter(formatter)
    ax.yaxis.set_major_locator(locator)
    ax.yaxis.set_major_formatter(formatter)
    ax.legend(loc="best")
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
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 6))

    labels = ["Completed", "Failed"]
    sizes = [completed_count, failed_count]
    colors = ["#34d399", "#fb7185"]
    wedges, _, _ = ax1.pie(
        sizes,
        labels=None,
        colors=colors,
        autopct="%1.1f%%",
        startangle=90,
        wedgeprops={"edgecolor": "white", "linewidth": 1},
    )
    ax1.legend(wedges, labels, title="Estado", loc="best")
    ax1.set_title("Completed vs Failed")
    ax1.axis("equal")

    completed_x = [expected for expected, _, status in points if status == "completed"]
    completed_y = [actual for _, actual, status in points if status == "completed"]
    failed_x = [expected for expected, _, status in points if status == "failed"]
    failed_y = [actual for _, actual, status in points if status == "failed"]

    if completed_x:
        ax2.scatter(completed_x, completed_y, color="#34d399", label="Completed", alpha=0.85)
    if failed_x:
        ax2.scatter(failed_x, failed_y, color="#fb7185", label="Failed", alpha=0.85)

    ax2.plot([lower, upper], [lower, upper], linestyle="--", color="#64748b", label="y = x")
    ax2.set_xlim(lower, upper)
    ax2.set_ylim(lower, upper)
    ax2.set_title("Fecha real vs fecha objetivo")
    ax2.set_xlabel("Fecha objetivo")
    ax2.set_ylabel("Fecha real de cierre")
    locator = mdates.AutoDateLocator()
    formatter = mdates.ConciseDateFormatter(locator)
    ax2.xaxis.set_major_locator(locator)
    ax2.xaxis.set_major_formatter(formatter)
    ax2.yaxis.set_major_locator(locator)
    ax2.yaxis.set_major_formatter(formatter)
    ax2.legend(loc="best")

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
