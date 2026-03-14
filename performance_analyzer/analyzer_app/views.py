from __future__ import annotations

import csv
from collections import defaultdict
from pathlib import Path

import pandas as pd
from django.conf import settings
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from analyzer_app.logic.clockify import charts as clockify_charts
from analyzer_app.logic.github import charts as github_charts

from .forms import ClockifyRunForm, GitHubRunForm
from .models import AnalysisJob, ChartCustomization, SavedChart
from .services import (
    CHART_REGISTRY,
    FILENAME_TO_CHART,
    build_saved_charts_zip,
    resolve_job_file,
    run_job,
    safe_media_path,
)


def _read_csv_preview(relative_path: str, max_rows: int = 25) -> dict:
    try:
        path = safe_media_path(relative_path)
    except ValueError:
        return {"headers": [], "rows": [], "error": "Ruta de archivo invalida"}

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


def _extract_form_customizations(cleaned_data: dict) -> dict[str, dict[str, str]]:
    customizations: dict[str, dict[str, str]] = {}
    for chart_key in CHART_REGISTRY:
        labels = {
            "title": cleaned_data.get(f"{chart_key}_title", "") or "",
            "xlabel": cleaned_data.get(f"{chart_key}_xlabel", "") or "",
            "ylabel": cleaned_data.get(f"{chart_key}_ylabel", "") or "",
        }
        if labels["title"] or labels["xlabel"] or labels["ylabel"]:
            customizations[chart_key] = labels
    return customizations


def _job_images(job: AnalysisJob) -> list[dict]:
    images = []
    for item in job.output_files or []:
        if item.get("kind") != "image":
            continue
        filename = item.get("name", "")
        chart_meta = FILENAME_TO_CHART.get(filename, {})
        chart_key = item.get("chart_key") or chart_meta.get("chart_key") or ""
        service = item.get("service") or chart_meta.get("service") or ""
        images.append(
            {
                **item,
                "chart_key": chart_key,
                "service": service,
            }
        )
    return images


def _chart_customization_map(job: AnalysisJob) -> dict[str, dict[str, str]]:
    values: dict[str, dict[str, str]] = {}
    for row in ChartCustomization.objects.filter(job=job):
        values[row.chart_key] = {
            "title": row.title,
            "xlabel": row.xlabel,
            "ylabel": row.ylabel,
        }
    return values


def _merge_effective_customization(job: AnalysisJob, chart_key: str) -> dict[str, str]:
    params = job.parameters or {}
    from_params = (params.get("chart_customizations") or {}).get(chart_key, {})
    persisted = _chart_customization_map(job).get(chart_key, {})
    return {
        "title": persisted.get("title") or from_params.get("title") or "",
        "xlabel": persisted.get("xlabel") or from_params.get("xlabel") or "",
        "ylabel": persisted.get("ylabel") or from_params.get("ylabel") or "",
    }


def _build_common_context(active_nav: str) -> dict:
    return {
        "active_nav": active_nav,
        "saved_chart_count": SavedChart.objects.count(),
    }


def index(request):
    return redirect("analyzer_app:clockify_page")


@require_GET
def clockify_page(request):
    jobs = AnalysisJob.objects.filter(analysis_type=AnalysisJob.TYPE_CLOCKIFY)[:10]
    gallery_ids = set(SavedChart.objects.values_list("job_id", "filename"))
    recent = []
    for job in jobs:
        images = []
        for image in _job_images(job):
            image["saved"] = (job.pk, image["name"]) in gallery_ids
            images.append(image)
        recent.append({"job": job, "images": images})

    context = {
        **_build_common_context("clockify"),
        "clockify_form": ClockifyRunForm(),
        "recent_jobs": recent,
    }
    return render(request, "analyzer_app/clockify.html", context)


@require_GET
def github_page(request):
    jobs = AnalysisJob.objects.filter(analysis_type=AnalysisJob.TYPE_GITHUB)[:10]
    gallery_ids = set(SavedChart.objects.values_list("job_id", "filename"))
    recent = []
    for job in jobs:
        images = []
        for image in _job_images(job):
            image["saved"] = (job.pk, image["name"]) in gallery_ids
            images.append(image)
        recent.append({"job": job, "images": images})

    context = {
        **_build_common_context("github"),
        "github_form": GitHubRunForm(),
        "recent_jobs": recent,
    }
    return render(request, "analyzer_app/github.html", context)


@require_POST
def run_clockify(request):
    form = ClockifyRunForm(request.POST, request.FILES)
    if not form.is_valid():
        return render(
            request,
            "analyzer_app/clockify.html",
            {
                **_build_common_context("clockify"),
                "clockify_form": form,
                "recent_jobs": [],
            },
            status=400,
        )

    params = {
        "weeks": form.cleaned_data["weeks"],
        "names_file": form.cleaned_data.get("names_file", ""),
        "ideal_hours_per_week": form.cleaned_data.get("ideal_hours_per_week"),
        "min_hours_per_week": form.cleaned_data.get("min_hours_per_week"),
        "chart_customizations": _extract_form_customizations(form.cleaned_data),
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
            "analyzer_app/github.html",
            {
                **_build_common_context("github"),
                "github_form": form,
                "recent_jobs": [],
            },
            status=400,
        )

    params = {
        "owner": form.cleaned_data["owner"],
        "repo": form.cleaned_data["repo"],
        "start_date": _as_iso_date(form.cleaned_data["start_date"]),
        "end_date": _as_iso_date(form.cleaned_data["end_date"]),
        "names_file": form.cleaned_data.get("names_file", ""),
        "chart_customizations": _extract_form_customizations(form.cleaned_data),
    }

    job = AnalysisJob.objects.create(
        analysis_type=AnalysisJob.TYPE_GITHUB,
        parameters=params,
    )
    run_job(job, runtime_token=form.cleaned_data["token"])
    return redirect("analyzer_app:job_detail", job_id=job.pk)


@require_GET
def jobs_history(request):
    return render(
        request,
        "analyzer_app/jobs_history.html",
        {
            **_build_common_context("history"),
            "jobs": AnalysisJob.objects.all(),
        },
    )


@require_GET
def job_detail(request, job_id: int):
    job = get_object_or_404(AnalysisJob, pk=job_id)
    files = job.output_files or []
    csv_previews = []
    images = []
    gallery_ids = set(SavedChart.objects.filter(job=job).values_list("filename", flat=True))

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
            chart_meta = FILENAME_TO_CHART.get(item.get("name", ""), {})
            chart_key = item.get("chart_key") or chart_meta.get("chart_key") or ""
            image = {
                **item,
                "chart_key": chart_key,
                "saved": item.get("name") in gallery_ids,
                "customization": _merge_effective_customization(job, chart_key) if chart_key else {},
            }
            images.append(image)

    return render(
        request,
        "analyzer_app/job_detail.html",
        {
            **_build_common_context("history"),
            "job": job,
            "files": files,
            "csv_previews": csv_previews,
            "images": images,
        },
    )


@require_GET
def generated_charts(request):
    saved = SavedChart.objects.select_related("job").all()
    grouped: dict[str, list[SavedChart]] = defaultdict(list)
    for item in saved:
        grouped[item.service].append(item)

    return render(
        request,
        "analyzer_app/generated_charts.html",
        {
            **_build_common_context("generated"),
            "clockify_saved": grouped.get("clockify", []),
            "github_saved": grouped.get("github", []),
            "has_saved": bool(saved),
        },
    )


@require_POST
def save_chart(request, job_id: int, filename: str):
    job = get_object_or_404(AnalysisJob, pk=job_id)
    file_info = resolve_job_file(job, filename, kind="image")
    if not file_info:
        raise Http404("Grafica no encontrada")

    service = file_info.get("service") or FILENAME_TO_CHART.get(filename, {}).get("service") or ""
    if service not in {"clockify", "github"}:
        raise Http404("Servicio no soportado")

    SavedChart.objects.get_or_create(
        job=job,
        filename=filename,
        defaults={
            "relative_path": file_info["relative_path"],
            "service": service,
        },
    )

    return redirect(request.POST.get("next") or "analyzer_app:generated_charts")


@require_POST
def remove_saved_chart(request, saved_chart_id: int):
    saved = get_object_or_404(SavedChart, pk=saved_chart_id)
    saved.delete()
    return redirect(request.POST.get("next") or "analyzer_app:generated_charts")


@require_GET
def download_chart(request, job_id: int, filename: str):
    job = get_object_or_404(AnalysisJob, pk=job_id)
    file_info = resolve_job_file(job, filename, kind="image")
    if not file_info:
        raise Http404("Grafica no encontrada")

    path = safe_media_path(file_info["relative_path"])
    if not path.exists() or not path.is_file():
        raise Http404("Archivo no disponible")

    return FileResponse(path.open("rb"), as_attachment=True, filename=file_info["name"])


@require_GET
def download_saved_charts(request):
    saved_items = [
        {
            "relative_path": item.relative_path,
            "name": item.filename,
            "service": item.service,
        }
        for item in SavedChart.objects.order_by("service", "created_at")
    ]
    zip_name, payload = build_saved_charts_zip(saved_items)
    response = HttpResponse(payload, content_type="application/zip")
    response["Content-Disposition"] = f'attachment; filename="{zip_name}"'
    return response


def _regenerate_clockify_chart(job: AnalysisJob, chart_key: str, labels: dict[str, str]) -> None:
    file_map = {
        "clockify_total_hours": "clockify_total_hours.png",
        "clockify_weekly_avg": "clockify_weekly_avg.png",
    }
    filename = file_map.get(chart_key)
    if not filename:
        raise ValueError("Grafica de Clockify no soportada")

    output_subdir = job.output_subdir
    if not output_subdir:
        raise ValueError("Job sin directorio de salida")

    csv_path = safe_media_path(f"{output_subdir}/clockify_hours_per_user.csv")
    if not csv_path.exists():
        raise ValueError("No existe dataset de Clockify para regenerar")

    df = pd.read_csv(csv_path)
    params = job.parameters or {}
    weeks = int(params.get("weeks") or 1)
    ideal_pw = params.get("ideal_hours_per_week")
    min_pw = params.get("min_hours_per_week")
    output_dir = str((Path(settings.MEDIA_ROOT) / output_subdir).resolve())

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
        )
        return

    thresholds = {
        "ideal": ideal_pw,
        "min": min_pw,
    }
    clockify_charts.plot_weekly_avg(
        df=df,
        weeks=weeks,
        thresholds=thresholds,
        output_dir=output_dir,
        save=True,
        show=False,
        labels=labels,
    )


def _regenerate_github_chart(job: AnalysisJob, chart_key: str, labels: dict[str, str]) -> None:
    output_subdir = job.output_subdir
    if not output_subdir:
        raise ValueError("Job sin directorio de salida")

    summary_path = safe_media_path(f"{output_subdir}/issues_summary_per_user.csv")
    if not summary_path.exists():
        raise ValueError("No existe dataset de GitHub para regenerar")

    summary_df = pd.read_csv(summary_path)
    summary = {}
    for _, row in summary_df.iterrows():
        summary[str(row["user"])] = {
            "num_issues": int(row["num_issues"]),
            "avg_duration_days": float(row["avg_duration_days"]),
            "total_duration_days": float(row["total_duration_days"]),
        }

    if not summary:
        raise ValueError("No hay datos para regenerar")

    params = job.parameters or {}
    start = params.get("start_date", "")
    end = params.get("end_date", "")
    suffix = f" [{start} -> {end}]" if (start or end) else ""
    output_dir = str((Path(settings.MEDIA_ROOT) / output_subdir).resolve())

    if chart_key == "github_issues_per_user":
        num_issues = {user: values["num_issues"] for user, values in summary.items()}
        github_charts.plot_issues_per_user(
            data=num_issues,
            output_dir=output_dir,
            title_suffix=suffix,
            save=True,
            show=False,
            labels=labels,
        )
        return

    if chart_key == "github_avg_duration_per_user":
        avg_duration = {user: values["avg_duration_days"] for user, values in summary.items()}
        github_charts.plot_avg_duration_per_user(
            data=avg_duration,
            output_dir=output_dir,
            title_suffix=suffix,
            save=True,
            show=False,
            labels=labels,
        )
        return

    raise ValueError("Grafica de GitHub no soportada")


@require_POST
def update_chart_customization(request, job_id: int, chart_key: str):
    if chart_key not in CHART_REGISTRY:
        raise Http404("Grafica no soportada")

    job = get_object_or_404(AnalysisJob, pk=job_id)
    labels = {
        "title": request.POST.get("title", "").strip(),
        "xlabel": request.POST.get("xlabel", "").strip(),
        "ylabel": request.POST.get("ylabel", "").strip(),
    }

    ChartCustomization.objects.update_or_create(
        job=job,
        chart_key=chart_key,
        defaults=labels,
    )

    service = CHART_REGISTRY[chart_key]["service"]
    if service == "clockify":
        _regenerate_clockify_chart(job, chart_key, labels)
    else:
        _regenerate_github_chart(job, chart_key, labels)

    return redirect("analyzer_app:job_detail", job_id=job.pk)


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
