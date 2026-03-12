from __future__ import annotations

from pathlib import Path

from django.conf import settings

from analyzer_app.logic.clockify.analyzer import ClockifyAnalyzer
from analyzer_app.logic.github.analyzer import GitHubAnalyzer

from .models import AnalysisJob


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

        files.append(
            {
                "name": path.name,
                "kind": kind,
                "relative_path": f"{output_subdir}/{path.name}",
            }
        )
    return files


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


def run_job(job: AnalysisJob, runtime_token: str | None = None) -> AnalysisJob:
    output_dir = _job_output_dir(job)
    job.mark_running()

    try:
        params = job.parameters or {}
        config = _base_overrides()
        config["output_dir"] = str(output_dir)

        if job.analysis_type in {AnalysisJob.TYPE_CLOCKIFY, AnalysisJob.TYPE_ALL}:
            if not job.clockify_csv:
                raise ValueError("No hay CSV de Clockify cargado para esta ejecución.")
            clockify_cfg = {
                "csv_path": job.clockify_csv.path,
                "weeks": params.get("weeks"),
                "names_file": _resolve_optional_path(
                    params.get("clockify_names_file") or params.get("names_file")
                ),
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
            }
            config["github"] = github_cfg
            _run_github(config)

        files = _collect_files(output_dir, job.output_subdir)
        job.mark_completed(files)
        return job
    except Exception as exc:
        job.mark_failed(str(exc))
        return job
