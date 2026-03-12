from __future__ import annotations

import csv
from pathlib import Path

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from .forms import AllRunForm, ClockifyRunForm, GitHubRunForm
from .models import AnalysisJob
from .services import run_job


def _read_csv_preview(relative_path: str, max_rows: int = 25) -> dict:
    path = Path(settings.MEDIA_ROOT) / relative_path
    if not path.exists():
        return {"headers": [], "rows": [], "error": "Archivo no encontrado"}

    with open(path, newline="", encoding="utf-8") as handle:
        reader = csv.reader(handle)
        rows = list(reader)

    if not rows:
        return {"headers": [], "rows": [], "error": "CSV vacio"}

    return {
        "headers": rows[0],
        "rows": rows[1 : 1 + max_rows],
        "error": "",
    }


def _as_iso_date(value) -> str:
    if value is None:
        return ""
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def index(request):
    context = {
        "clockify_form": ClockifyRunForm(),
        "github_form": GitHubRunForm(),
        "all_form": AllRunForm(),
        "recent_jobs": AnalysisJob.objects.all()[:10],
    }
    return render(request, "analyzer_app/index.html", context)


@require_POST
def run_clockify(request):
    form = ClockifyRunForm(request.POST, request.FILES)
    if not form.is_valid():
        return render(
            request,
            "analyzer_app/index.html",
            {
                "clockify_form": form,
                "github_form": GitHubRunForm(),
                "all_form": AllRunForm(),
                "recent_jobs": AnalysisJob.objects.all()[:10],
            },
            status=400,
        )

    params = {
        "weeks": form.cleaned_data["weeks"],
        "names_file": form.cleaned_data.get("names_file", ""),
        "ideal_hours_per_week": form.cleaned_data.get("ideal_hours_per_week"),
        "min_hours_per_week": form.cleaned_data.get("min_hours_per_week"),
    }

    job = AnalysisJob.objects.create(
        analysis_type=AnalysisJob.TYPE_CLOCKIFY,
        parameters=params,
        clockify_csv=form.cleaned_data["csv_file"],
    )
    run_job(job)
    return redirect("analyzer_app:job_detail", job_id=job.pk)


@require_POST
def run_github(request):
    form = GitHubRunForm(request.POST)
    if not form.is_valid():
        return render(
            request,
            "analyzer_app/index.html",
            {
                "clockify_form": ClockifyRunForm(),
                "github_form": form,
                "all_form": AllRunForm(),
                "recent_jobs": AnalysisJob.objects.all()[:10],
            },
            status=400,
        )

    params = {
        "owner": form.cleaned_data["owner"],
        "repo": form.cleaned_data["repo"],
        "start_date": _as_iso_date(form.cleaned_data["start_date"]),
        "end_date": _as_iso_date(form.cleaned_data["end_date"]),
        "names_file": form.cleaned_data.get("names_file", ""),
    }

    job = AnalysisJob.objects.create(
        analysis_type=AnalysisJob.TYPE_GITHUB,
        parameters=params,
    )
    run_job(job, runtime_token=form.cleaned_data["token"])
    return redirect("analyzer_app:job_detail", job_id=job.pk)


@require_POST
def run_all(request):
    form = AllRunForm(request.POST, request.FILES)
    if not form.is_valid():
        return render(
            request,
            "analyzer_app/index.html",
            {
                "clockify_form": ClockifyRunForm(),
                "github_form": GitHubRunForm(),
                "all_form": form,
                "recent_jobs": AnalysisJob.objects.all()[:10],
            },
            status=400,
        )

    params = {
        "weeks": form.cleaned_data["weeks"],
        "clockify_names_file": form.cleaned_data.get("clockify_names_file", ""),
        "ideal_hours_per_week": form.cleaned_data.get("ideal_hours_per_week"),
        "min_hours_per_week": form.cleaned_data.get("min_hours_per_week"),
        "owner": form.cleaned_data["owner"],
        "repo": form.cleaned_data["repo"],
        "start_date": _as_iso_date(form.cleaned_data["start_date"]),
        "end_date": _as_iso_date(form.cleaned_data["end_date"]),
        "github_names_file": form.cleaned_data.get("github_names_file", ""),
    }

    job = AnalysisJob.objects.create(
        analysis_type=AnalysisJob.TYPE_ALL,
        parameters=params,
        clockify_csv=form.cleaned_data["csv_file"],
    )
    run_job(job, runtime_token=form.cleaned_data["token"])
    return redirect("analyzer_app:job_detail", job_id=job.pk)


@require_GET
def jobs_history(request):
    return render(request, "analyzer_app/jobs_history.html", {"jobs": AnalysisJob.objects.all()})


@require_GET
def job_detail(request, job_id: int):
    job = get_object_or_404(AnalysisJob, pk=job_id)
    files = job.output_files or []
    csv_previews = []
    images = []

    for item in files:
        if item.get("kind") == "csv":
            csv_previews.append(
                {
                    "name": item["name"],
                    "relative_path": item["relative_path"],
                    "preview": _read_csv_preview(item["relative_path"]),
                }
            )
        elif item.get("kind") == "image":
            images.append(item)

    return render(
        request,
        "analyzer_app/job_detail.html",
        {
            "job": job,
            "files": files,
            "csv_previews": csv_previews,
            "images": images,
        },
    )


@require_GET
def job_status(request, job_id: int):
    job = get_object_or_404(AnalysisJob, pk=job_id)
    return JsonResponse(
        {
            "id": job.pk,
            "analysis_type": job.analysis_type,
            "status": job.status,
            "error_message": job.error_message,
            "created_at": job.created_at.isoformat(),
            "started_at": job.started_at.isoformat() if job.started_at else None,
            "finished_at": job.finished_at.isoformat() if job.finished_at else None,
        }
    )
