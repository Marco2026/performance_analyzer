from __future__ import annotations

import io
import re
import shutil
import zipfile
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone

from analyzer_app.logic.clockify.analyzer import ClockifyAnalyzer
from analyzer_app.logic.common.customization_manager import CustomizationManager
from analyzer_app.logic.github.analyzer import GitHubAnalyzer

from .models import AnalysisJob, ChartThemePreference, GitHubIssueSearchState

CHART_REGISTRY = {
    "clockify_total_hours": {
        "filename": "clockify_total_hours.png",
        "service": "clockify",
    },
    "clockify_weekly_avg": {
        "filename": "clockify_weekly_avg.png",
        "service": "clockify",
    },
    "clockify_standard_deviation": {
        "filename": "clockify_standard_deviation.png",
        "service": "clockify",
    },
    "github_issues_per_user": {
        "filename": "issues_per_user.png",
        "service": "github",
    },
    "github_avg_lead_time_per_user": {
        "filename": "avg_lead_time_per_user.png",
        "service": "github",
    },
    "github_avg_cycle_time_per_user": {
        "filename": "avg_cycle_time_per_user.png",
        "service": "github",
    },
    "github_performance_per_user": {
        "filename": "performance_per_user.png",
        "service": "github",
    },
    "github_performance_quadrant_per_user": {
        "filename": "performance_quadrant_per_user.png",
        "service": "github",
    },
    "github_avg_duration_per_user": {
        "filename": "avg_duration_per_user.png",
        "service": "github",
    },
    "github_story_points_assigned_per_user": {
        "filename": "story_points_assigned_per_user.png",
        "service": "github",
    },
    "github_story_points_completed_per_user": {
        "filename": "story_points_completed_per_user.png",
        "service": "github",
    },
    "github_story_points_assigned_vs_completed_per_user": {
        "filename": "story_points_assigned_vs_completed_per_user.png",
        "service": "github",
    },
}

FILENAME_TO_CHART = {
    item["filename"]: {"chart_key": key, "service": item["service"]}
    for key, item in CHART_REGISTRY.items()
}


def _to_iso_date(value) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def _job_output_dir(job: AnalysisJob) -> Path:
    output_subdir = f"results/job_{job.pk}"
    output_dir = Path(settings.MEDIA_ROOT) / output_subdir
    output_dir.mkdir(parents=True, exist_ok=True)

    if job.output_subdir != output_subdir:
        job.output_subdir = output_subdir
        job.save(update_fields=["output_subdir"])

    return output_dir


def _collect_files(output_dir: Path, output_subdir: str) -> list[dict]:
    files = []
    for path in sorted(output_dir.iterdir()):
        if not path.is_file():
            continue
        ext = path.suffix.lower().lstrip(".")
        kind = "other"
        if ext == "csv":
            kind = "csv"
        elif ext in {"png", "jpg", "jpeg", "svg"}:
            kind = "image"

        item = {
            "name": path.name,
            "kind": kind,
            "relative_path": f"{output_subdir}/{path.name}",
        }
        if kind == "image":
            chart_meta = FILENAME_TO_CHART.get(path.name, {})
            item["service"] = chart_meta.get("service", _infer_service_from_name(path.name))
            item["chart_key"] = chart_meta.get("chart_key", "")
        files.append(item)
    return files


def _infer_service_from_name(filename: str) -> str:
    lower = filename.lower()
    if lower.startswith("clockify_"):
        return "clockify"
    if (
        "issues" in lower
        or "duration" in lower
        or "lead_time" in lower
        or "cycle_time" in lower
        or "story_points" in lower
        or "performance" in lower
    ):
        return "github"
    return ""


def _base_overrides() -> dict:
    return {
        "charts": {
            "save": True,
            "show": False,
        }
    }


def _resolve_optional_path(value: str | None) -> str | None:
    if not value:
        return None
    path = Path(value)
    if path.is_absolute():
        return str(path)
    candidate = settings.REPO_ROOT / path
    if candidate.exists():
        return str(candidate)
    return str(path)


def _run_clockify(config: dict) -> None:
    ClockifyAnalyzer(config).run()


def _run_github(config: dict) -> None:
    GitHubAnalyzer(config).run()


def resolve_job_file(job: AnalysisJob, filename: str, kind: str | None = None) -> dict | None:
    for item in job.output_files or []:
        if item.get("name") != filename:
            continue
        if kind and item.get("kind") != kind:
            continue
        return item
    return None


def safe_media_path(relative_path: str) -> Path:
    candidate = (Path(settings.MEDIA_ROOT) / relative_path).resolve()
    media_root = Path(settings.MEDIA_ROOT).resolve()
    if candidate != media_root and media_root not in candidate.parents:
        raise ValueError("Ruta de archivo invalida")
    return candidate


def _extract_job_id_from_relative_path(relative_path: str) -> str:
    match = re.search(r"(?:^|/)job_(\d+)(?:/|$)", relative_path)
    return match.group(1) if match else ""


def _unique_zip_arcname(item: dict, used_names: set[str]) -> str:
    folder = item.get("service") or "otros"
    name = str(item.get("name") or "archivo")
    base_path = Path(name)
    stem = base_path.stem
    suffix = base_path.suffix

    candidate = f"{folder}/{name}"
    if candidate not in used_names:
        used_names.add(candidate)
        return candidate

    job_id = _extract_job_id_from_relative_path(str(item.get("relative_path") or ""))
    if job_id:
        candidate = f"{folder}/{stem}__job_{job_id}{suffix}"
        if candidate not in used_names:
            used_names.add(candidate)
            return candidate

    index = 2
    while True:
        candidate = f"{folder}/{stem}__{index}{suffix}"
        if candidate not in used_names:
            used_names.add(candidate)
            return candidate
        index += 1


def build_saved_charts_zip(saved_items: list[dict], zip_name: str = "charts_saved.zip") -> tuple[str, bytes]:
    buffer = io.BytesIO()
    used_names: set[str] = set()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for item in saved_items:
            file_path = safe_media_path(item["relative_path"])
            if not file_path.exists() or not file_path.is_file():
                continue
            arcname = _unique_zip_arcname(item, used_names)
            zf.write(file_path, arcname=arcname)
    return zip_name, buffer.getvalue()


def extract_chart_customizations(parameters: dict) -> dict[str, dict[str, str]]:
    customizations: dict[str, dict[str, str]] = {}
    raw = parameters.get("chart_customizations") or {}
    if not isinstance(raw, dict):
        return customizations

    for chart_key, labels in raw.items():
        if chart_key not in CHART_REGISTRY or not isinstance(labels, dict):
            continue
        customizations[chart_key] = {
            "title": str(labels.get("title") or ""),
            "xlabel": str(labels.get("xlabel") or ""),
            "ylabel": str(labels.get("ylabel") or ""),
        }
    return customizations


def run_job(job: AnalysisJob, runtime_token: str | None = None) -> AnalysisJob:
    params = dict(job.parameters or {})
    resolved_theme = CustomizationManager.resolve_theme_for_job(job)
    if params.get("chart_theme") != resolved_theme:
        params["chart_theme"] = resolved_theme
        job.parameters = params
        job.save(update_fields=["parameters"])

    output_dir = _job_output_dir(job)
    job.mark_running()

    try:
        config = _base_overrides()
        config["output_dir"] = str(output_dir)
        config["chart_customizations"] = extract_chart_customizations(params)
        config["chart_theme"] = resolved_theme

        if job.analysis_type in {AnalysisJob.TYPE_CLOCKIFY, AnalysisJob.TYPE_ALL}:
            if not job.clockify_csv:
                raise ValueError("No hay CSV de Clockify cargado para esta ejecución.")
            clockify_cfg = {
                "csv_path": job.clockify_csv.path,
                "weeks": params.get("weeks"),
                "names_file": _resolve_optional_path(
                    params.get("clockify_names_file") or params.get("names_file")
                ),
                "names_map": params.get("names_map") or {},
                "sort_alphabetically": params.get("sort_alphabetically", False),
                "thresholds": {
                    "ideal_hours_per_week": params.get("ideal_hours_per_week"),
                    "min_hours_per_week": params.get("min_hours_per_week"),
                },
            }
            config["clockify"] = clockify_cfg
            _run_clockify(config)

        if job.analysis_type in {AnalysisJob.TYPE_GITHUB, AnalysisJob.TYPE_ALL}:
            if not runtime_token:
                raise ValueError("El token de GitHub es obligatorio para ejecutar este análisis.")

            github_cfg = {
                "token": runtime_token,
                "owner": params.get("owner"),
                "repo": params.get("repo"),
                "start_date": _to_iso_date(params.get("start_date")),
                "end_date": _to_iso_date(params.get("end_date")),
                "names_file": _resolve_optional_path(
                    params.get("github_names_file") or params.get("names_file")
                ),
                "names_map": params.get("names_map") or {},
                "sort_alphabetically": params.get("sort_alphabetically", False),
            }
            config["github"] = github_cfg
            _run_github(config)

        files = _collect_files(output_dir, job.output_subdir)
        job.mark_completed(files)
        return job
    except Exception as exc:
        job.mark_failed(str(exc))
        return job


def _delete_job_media_files(job: AnalysisJob) -> None:
    if job.output_subdir:
        output_dir = Path(settings.MEDIA_ROOT) / job.output_subdir
        if output_dir.exists() and output_dir.is_dir():
            shutil.rmtree(output_dir, ignore_errors=True)

    if job.clockify_csv:
        try:
            csv_path = Path(job.clockify_csv.path)
        except (ValueError, OSError):
            csv_path = None
        if csv_path and csv_path.exists() and csv_path.is_file():
            csv_path.unlink(missing_ok=True)


def delete_job_with_cleanup(job: AnalysisJob) -> None:
    if job.status == AnalysisJob.STATUS_RUNNING:
        raise ValueError("No se puede eliminar un job en ejecucion")

    _delete_job_media_files(job)
    job.delete()


def delete_all_jobs_with_cleanup(jobs_queryset=None) -> int:
    queryset = jobs_queryset if jobs_queryset is not None else AnalysisJob.objects.all()

    if queryset.filter(status=AnalysisJob.STATUS_RUNNING).exists():
        raise ValueError("No se puede eliminar el historial mientras haya jobs en ejecucion")

    jobs = list(queryset)
    deleted_count = len(jobs)
    table_name = AnalysisJob._meta.db_table

    with transaction.atomic():
        for job in jobs:
            _delete_job_media_files(job)

        queryset.delete()

        if connection.vendor == "sqlite" and jobs_queryset is None:
            with connection.cursor() as cursor:
                cursor.execute("DELETE FROM sqlite_sequence WHERE name = %s", [table_name])

    return deleted_count


def purge_expired_guest_data(now=None) -> dict[str, int]:
    """Delete guest-owned records expired beyond retention and clean media files.

    Guest browser sessions expire on close, but DB artifacts may remain.
    This keeps a server-side retention window bounded.
    """

    reference_time = now or timezone.now()
    job_cutoff = reference_time - timedelta(hours=24)

    expired_jobs_qs = AnalysisJob.objects.filter(
        user__isnull=True,
        guest_expires_at__isnull=False,
        guest_expires_at__lt=job_cutoff,
    )

    deleted_jobs = 0
    skipped_running = 0
    for job in expired_jobs_qs:
        if job.status == AnalysisJob.STATUS_RUNNING:
            skipped_running += 1
            continue
        delete_job_with_cleanup(job)
        deleted_jobs += 1

    deleted_issue_states, _ = GitHubIssueSearchState.objects.filter(
        user__isnull=True,
        guest_expires_at__isnull=False,
        guest_expires_at__lt=job_cutoff,
    ).delete()

    deleted_theme_preferences, _ = ChartThemePreference.objects.filter(
        user__isnull=True,
        guest_expires_at__isnull=False,
        guest_expires_at__lt=job_cutoff,
    ).delete()

    return {
        "deleted_jobs": deleted_jobs,
        "skipped_running_jobs": skipped_running,
        "deleted_issue_states": deleted_issue_states,
        "deleted_theme_preferences": deleted_theme_preferences,
    }
