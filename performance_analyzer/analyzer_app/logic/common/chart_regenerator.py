from pathlib import Path

import pandas as pd
from django.conf import settings

from analyzer_app.logic.clockify import charts as clockify_charts
from analyzer_app.logic.common.chart_theme import build_effective_theme
from analyzer_app.logic.github import charts as github_charts
from analyzer_app.services import CHART_REGISTRY, safe_media_path


class ChartRegenerationError(ValueError):
    pass


def _job_output_dir(job) -> str:
    output_subdir = job.output_subdir
    if not output_subdir:
        raise ChartRegenerationError("Job sin directorio de salida")
    return str((Path(settings.MEDIA_ROOT) / output_subdir).resolve())


def _github_suffix(job) -> str:
    params = job.parameters or {}
    start = params.get("start_date", "")
    end = params.get("end_date", "")
    return f" [{start} -> {end}]" if (start or end) else ""


def _regenerate_clockify(job, chart_key: str, labels: dict[str, str]) -> None:
    output_subdir = job.output_subdir
    if not output_subdir:
        raise ChartRegenerationError("Job sin directorio de salida")

    csv_path = safe_media_path(f"{output_subdir}/clockify_hours_per_user.csv")
    if not csv_path.exists():
        raise ChartRegenerationError("No existe dataset de Clockify para regenerar")

    df = pd.read_csv(csv_path)
    params = job.parameters or {}
    theme = build_effective_theme(params.get("chart_theme") or {})
    weeks = int(params.get("weeks") or 1)
    ideal_pw = params.get("ideal_hours_per_week")
    min_pw = params.get("min_hours_per_week")
    output_dir = _job_output_dir(job)

    if chart_key == "clockify_total_hours":
        thresholds = {
            "ideal": ideal_pw * weeks if ideal_pw is not None else None,
            "min": min_pw * weeks if min_pw is not None else None,
        }
        clockify_charts.plot_total_hours(
            df=df,
            thresholds=thresholds,
            output_dir=output_dir,
            save=True,
            show=False,
            labels=labels,
            theme=theme,
        )
        return

    if chart_key == "clockify_weekly_avg":
        thresholds = {"ideal": ideal_pw, "min": min_pw}
        clockify_charts.plot_weekly_avg(
            df=df,
            weeks=weeks,
            thresholds=thresholds,
            output_dir=output_dir,
            save=True,
            show=False,
            labels=labels,
            theme=theme,
        )
        return

    if chart_key == "clockify_standard_deviation":
        clockify_charts.plot_standard_deviation(
            df=df,
            output_dir=output_dir,
            save=True,
            show=False,
            labels=labels,
            theme=theme,
        )
        return

    raise ChartRegenerationError("Grafica de Clockify no soportada")


def _regenerate_github(job, chart_key: str, labels: dict[str, str]) -> None:
    output_subdir = job.output_subdir
    if not output_subdir:
        raise ChartRegenerationError("Job sin directorio de salida")

    output_dir = _job_output_dir(job)
    suffix = _github_suffix(job)
    params = job.parameters or {}
    theme = build_effective_theme(params.get("chart_theme") or {})

    if chart_key in {
        "github_issues_per_user",
        "github_avg_duration_per_user",
        "github_avg_lead_time_per_user",
        "github_avg_cycle_time_per_user",
    }:
        summary_path = safe_media_path(f"{output_subdir}/issues_summary_per_user.csv")
        if not summary_path.exists():
            raise ChartRegenerationError("No existe dataset de GitHub para regenerar")

        summary_df = pd.read_csv(summary_path)

        def _lead_value(row):
            if "avg_lead_time_days" in row:
                return float(row["avg_lead_time_days"])
            return float(row.get("avg_duration_days", 0.0))

        def _total_lead_value(row):
            if "total_lead_time_days" in row:
                return float(row["total_lead_time_days"])
            return float(row.get("total_duration_days", 0.0))

        def _cycle_value(row):
            return float(row.get("avg_cycle_time_days", 0.0))

        def _total_cycle_value(row):
            return float(row.get("total_cycle_time_days", 0.0))

        summary = {
            str(row["user"]): {
                "num_issues": int(row["num_issues"]),
                "avg_lead_time_days": _lead_value(row),
                "total_lead_time_days": _total_lead_value(row),
                "avg_cycle_time_days": _cycle_value(row),
                "total_cycle_time_days": _total_cycle_value(row),
            }
            for _, row in summary_df.iterrows()
        }

        if chart_key == "github_issues_per_user":
            github_charts.plot_issues_per_user(
                data={user: values["num_issues"] for user, values in summary.items()},
                output_dir=output_dir,
                title_suffix=suffix,
                save=True,
                show=False,
                labels=labels,
                theme=theme,
            )
            return

        if chart_key == "github_avg_cycle_time_per_user":
            github_charts.plot_avg_cycle_time_per_user(
                data={user: values["avg_cycle_time_days"] for user, values in summary.items()},
                output_dir=output_dir,
                title_suffix=suffix,
                save=True,
                show=False,
                labels=labels,
                theme=theme,
            )
            return

        if chart_key == "github_avg_duration_per_user":
            github_charts.plot_avg_duration_per_user(
                data={user: values["avg_lead_time_days"] for user, values in summary.items()},
                output_dir=output_dir,
                title_suffix=suffix,
                save=True,
                show=False,
                labels=labels,
                theme=theme,
            )
            return

        github_charts.plot_avg_lead_time_per_user(
            data={user: values["avg_lead_time_days"] for user, values in summary.items()},
            output_dir=output_dir,
            title_suffix=suffix,
            save=True,
            show=False,
            labels=labels,
            theme=theme,
        )
        return

    if chart_key == "github_performance_per_user":
        summary_path = safe_media_path(f"{output_subdir}/issues_performance_summary_per_user.csv")
        if not summary_path.exists():
            raise ChartRegenerationError("No existe dataset de rendimiento para regenerar")

        summary_df = pd.read_csv(summary_path)
        github_charts.plot_performance_per_user(
            data={
                str(row["user"]): float(row["performance_sp_per_day"])
                for _, row in summary_df.iterrows()
            },
            output_dir=output_dir,
            title_suffix=suffix,
            save=True,
            show=False,
            labels=labels,
            theme=theme,
        )
        return

    if chart_key == "github_performance_quadrant_per_user":
        summary_path = safe_media_path(f"{output_subdir}/issues_summary_per_user.csv")
        if not summary_path.exists():
            raise ChartRegenerationError("No existe dataset de GitHub para regenerar")

        story_points_path = safe_media_path(f"{output_subdir}/issues_story_points_summary_per_user.csv")
        if not story_points_path.exists():
            raise ChartRegenerationError("No existe dataset de story points para regenerar")

        summary_df = pd.read_csv(summary_path)
        story_points_df = pd.read_csv(story_points_path)

        cycle_time_data = {
            str(row["user"]): float(row.get("avg_cycle_time_days", 0.0))
            for _, row in summary_df.iterrows()
        }
        completed_story_points_data = {
            str(row["user"]): float(row.get("completed_story_points", 0.0))
            for _, row in story_points_df.iterrows()
        }

        github_charts.plot_performance_quadrant_per_user(
            cycle_time_data=cycle_time_data,
            completed_story_points_data=completed_story_points_data,
            output_dir=output_dir,
            title_suffix=suffix,
            save=True,
            show=False,
            labels=labels,
            theme=theme,
        )
        return

    if chart_key in {"github_story_points_assigned_per_user", "github_story_points_completed_per_user"}:
        summary_path = safe_media_path(f"{output_subdir}/issues_story_points_summary_per_user.csv")
        if not summary_path.exists():
            raise ChartRegenerationError("No existe dataset de story points para regenerar")

        summary_df = pd.read_csv(summary_path)
        summary = {
            str(row["user"]): {
                "assigned_story_points": float(row["assigned_story_points"]),
                "completed_story_points": float(row["completed_story_points"]),
            }
            for _, row in summary_df.iterrows()
        }

        if chart_key == "github_story_points_assigned_per_user":
            github_charts.plot_story_points_assigned(
                data={user: values["assigned_story_points"] for user, values in summary.items()},
                output_dir=output_dir,
                title_suffix=suffix,
                save=True,
                show=False,
                labels=labels,
                theme=theme,
            )
            return

        github_charts.plot_story_points_completed(
            data={user: values["completed_story_points"] for user, values in summary.items()},
            output_dir=output_dir,
            title_suffix=suffix,
            save=True,
            show=False,
            labels=labels,
            theme=theme,
        )
        return

    raise ChartRegenerationError("Grafica de GitHub no soportada")


_REGEN_BY_SERVICE = {
    "clockify": _regenerate_clockify,
    "github": _regenerate_github,
}


def regenerate_chart(job, chart_key: str, labels: dict[str, str]) -> None:
    if chart_key not in CHART_REGISTRY:
        raise ChartRegenerationError("Grafica no soportada")

    service = CHART_REGISTRY[chart_key]["service"]
    strategy = _REGEN_BY_SERVICE.get(service)
    if not strategy:
        raise ChartRegenerationError("Servicio no soportado")

    strategy(job, chart_key, labels)
