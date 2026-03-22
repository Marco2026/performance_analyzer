from __future__ import annotations

import csv
from collections import defaultdict
from datetime import datetime, time, timezone
from pathlib import Path

import pandas as pd
import yaml
from django.conf import settings
from django.forms import formset_factory
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone as dj_timezone
from django.views.decorators.http import require_GET, require_POST

from analyzer_app.logic.clockify import charts as clockify_charts
from analyzer_app.logic.github import charts as github_charts
from analyzer_app.logic.github import fetcher as github_fetcher
from analyzer_app.logic.github import selector as github_selector

from .forms import (
    ClockifyRunForm,
    DeviationRowForm,
    GitHubDeviationBaseForm,
    GitHubIssueViewerForm,
    GitHubStoryPointsRunForm,
    GitHubTimeRunForm,
)
from .models import AnalysisJob, ChartCustomization, SavedChart
from .models import GitHubIssueSearchState
from .services import (
    CHART_REGISTRY,
    FILENAME_TO_CHART,
    build_saved_charts_zip,
    resolve_job_file,
    run_job,
    safe_media_path,
)


def _parse_yaml_upload(upload) -> dict[str, str]:
    if not upload:
        return {}
    content = upload.read().decode("utf-8")
    parsed = yaml.safe_load(content) or {}
    if not isinstance(parsed, dict):
        return {}
    return {str(key): str(value) for key, value in parsed.items()}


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


def _extract_form_customizations(cleaned_data: dict, chart_keys: list[str]) -> dict[str, dict[str, str]]:
    customizations: dict[str, dict[str, str]] = {}
    for chart_key in chart_keys:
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


def _build_common_context(active_nav: str, active_github_sub: str = "") -> dict:
    return {
        "active_nav": active_nav,
        "active_github_sub": active_github_sub,
        "saved_chart_count": SavedChart.objects.count(),
    }


def _github_recent_jobs(chart_keys: set[str]) -> list[dict]:
    jobs = AnalysisJob.objects.filter(analysis_type=AnalysisJob.TYPE_GITHUB)[:10]
    gallery_ids = set(SavedChart.objects.values_list("job_id", "filename"))
    recent = []
    for job in jobs:
        images = []
        for image in _job_images(job):
            if image.get("chart_key") not in chart_keys:
                continue
            image["saved"] = (job.pk, image["name"]) in gallery_ids
            images.append(image)
        if images:
            recent.append({"job": job, "images": images})
    return recent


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
def github_time_page(request):
    context = {
        **_build_common_context("github", "time"),
        "github_form": GitHubTimeRunForm(),
        "recent_jobs": _github_recent_jobs({"github_issues_per_user", "github_avg_duration_per_user"}),
    }
    return render(request, "analyzer_app/github_time.html", context)


@require_GET
def github_story_points_page(request):
    context = {
        **_build_common_context("github", "story_points"),
        "story_form": GitHubStoryPointsRunForm(),
        "recent_jobs": _github_recent_jobs(
            {"github_story_points_assigned_per_user", "github_story_points_completed_per_user"}
        ),
    }
    return render(request, "analyzer_app/github_story_points.html", context)


@require_GET
def github_issues_page(request):
    latest_state = GitHubIssueSearchState.objects.first()
    if request.GET:
        form = GitHubIssueViewerForm(request.GET)
    elif latest_state:
        form = GitHubIssueViewerForm(
            initial={
                "owner": latest_state.owner,
                "repo": latest_state.repo,
                "opened_from": latest_state.opened_from,
                "closed_before": latest_state.closed_before,
                "status_filter": latest_state.status_filter,
            }
        )
    else:
        form = GitHubIssueViewerForm()

    rows: list[dict] = []
    error_message = ""

    if form.is_valid() and request.GET:
        try:
            all_issues = github_fetcher.fetch_all_issues(
                token=form.cleaned_data["token"],
                owner=form.cleaned_data["owner"],
                repo=form.cleaned_data["repo"],
                start_date=None,
                end_date=None,
            )
            opened_from = form.cleaned_data.get("opened_from")
            opened_from_dt = (
                datetime.combine(opened_from, time.min).replace(tzinfo=timezone.utc)
                if opened_from
                else None
            )
            closed_before = form.cleaned_data.get("closed_before")
            closed_before_dt = (
                datetime.combine(closed_before, time.max).replace(tzinfo=timezone.utc)
                if closed_before
                else None
            )
            status_filter = form.cleaned_data.get("status_filter") or "all"
            filtered = github_selector.filter_issues_for_viewer(
                all_issues,
                opened_from_dt,
                closed_before_dt,
                status_filter,
            )
            filtered = sorted(filtered, key=lambda value: value["created_at"], reverse=True)
            rows = [
                {
                    "issue_id": issue["number"],
                    "title": issue["title"],
                    "story_points": issue.get("story_points"),
                    "status": issue["status"],
                    "opened_at": issue["created_at"].date().isoformat(),
                    "closed_at": issue["closed_at"].date().isoformat() if issue.get("closed_at") else "",
                }
                for issue in filtered
            ]

            GitHubIssueSearchState.objects.update_or_create(
                owner=form.cleaned_data["owner"],
                repo=form.cleaned_data["repo"],
                defaults={
                    "opened_from": opened_from,
                    "closed_before": closed_before,
                    "status_filter": status_filter,
                    "rows": rows,
                },
            )
        except Exception as exc:
            error_message = str(exc)
    elif not request.GET and latest_state:
        rows = latest_state.rows or []

    context = {
        **_build_common_context("github", "issues"),
        "issues_form": form,
        "rows": rows,
        "error_message": error_message,
    }
    return render(request, "analyzer_app/github_issues.html", context)


@require_GET
def github_deviation_page(request):
    RowFormSet = formset_factory(DeviationRowForm, extra=1, min_num=1, validate_min=False)
    base_form = GitHubDeviationBaseForm(request.GET or None, prefix="base")
    rows_formset = RowFormSet(request.GET or None, prefix="rows")

    result_rows: list[dict] = []
    deviation_chart_item: dict | None = None
    error_message = ""
    has_query = bool(request.GET)

    if has_query and base_form.is_valid() and rows_formset.is_valid():
        try:
            targets: list[tuple[int, datetime]] = []
            for row in rows_formset.cleaned_data:
                if not row:
                    continue
                issue_id = row.get("issue_id")
                expected_close = row.get("expected_close")
                if not issue_id or not expected_close:
                    continue
                targets.append(
                    (
                        int(issue_id),
                        datetime.combine(expected_close, time.max).replace(tzinfo=timezone.utc),
                    )
                )

            issues_by_id = {
                issue_id: github_fetcher.fetch_issue_by_id(
                    token=base_form.cleaned_data["token"],
                    owner=base_form.cleaned_data["owner"],
                    repo=base_form.cleaned_data["repo"],
                    issue_id=issue_id,
                )
                for issue_id, _ in targets
            }
            result_rows = github_selector.deviation_rows(issues_by_id, targets)

            closed_rows = [
                row
                for row in result_rows
                if row.get("status") in {"completed", "failed"}
                and row.get("closed_at")
                and row.get("expected_close")
            ]
            if closed_rows:
                completed_count = sum(1 for row in closed_rows if row["status"] == "completed")
                failed_count = sum(1 for row in closed_rows if row["status"] == "failed")

                points = [
                    (row["expected_close"], row["closed_at"], row["status"])
                    for row in closed_rows
                ]

                scatter_min_date = base_form.cleaned_data.get("scatter_min_date")
                scatter_max_date = base_form.cleaned_data.get("scatter_max_date")
                scatter_min_dt = (
                    datetime.combine(scatter_min_date, time.min).replace(tzinfo=timezone.utc)
                    if scatter_min_date
                    else None
                )
                scatter_max_dt = (
                    datetime.combine(scatter_max_date, time.max).replace(tzinfo=timezone.utc)
                    if scatter_max_date
                    else None
                )

                chart_payloads = [
                    {
                        "filename": "deviation_completed_vs_failed_pie.png",
                        "title": "Pie: Completed vs Failed",
                        "payload": github_charts.plot_deviation_status_pie(completed_count, failed_count),
                    },
                    {
                        "filename": "deviation_expected_vs_real_scatter.png",
                        "title": "Scatter: Fecha real vs fecha objetivo",
                        "payload": github_charts.plot_deviation_scatter(
                            points,
                            min_date=scatter_min_dt,
                            max_date=scatter_max_dt,
                        ),
                    },
                    {
                        "filename": "deviation_combined.png",
                        "title": "Combinada: Pie + Scatter",
                        "payload": github_charts.plot_deviation_combined(
                            completed_count,
                            failed_count,
                            points,
                            min_date=scatter_min_dt,
                            max_date=scatter_max_dt,
                        ),
                    },
                ]
                chart_payloads = [item for item in chart_payloads if item["payload"]]

                if chart_payloads:
                    chart_job = AnalysisJob.objects.create(
                        analysis_type=AnalysisJob.TYPE_GITHUB,
                        status=AnalysisJob.STATUS_COMPLETED,
                        parameters={
                            "owner": base_form.cleaned_data["owner"],
                            "repo": base_form.cleaned_data["repo"],
                            "source": "github_deviation",
                        },
                        finished_at=dj_timezone.now(),
                    )

                    output_subdir = f"results/job_{chart_job.pk}"
                    output_dir = Path(settings.MEDIA_ROOT) / output_subdir
                    output_dir.mkdir(parents=True, exist_ok=True)

                    output_files = []
                    for item in chart_payloads:
                        file_path = output_dir / item["filename"]
                        file_path.write_bytes(item["payload"])
                        output_files.append(
                            {
                                "name": item["filename"],
                                "kind": "image",
                                "relative_path": f"{output_subdir}/{item['filename']}",
                                "service": "github",
                                "chart_key": "",
                            }
                        )

                    chart_job.output_subdir = output_subdir
                    chart_job.output_files = output_files
                    chart_job.save(update_fields=["output_subdir", "output_files"])

                    gallery_ids = set(SavedChart.objects.values_list("job_id", "filename"))
                    images = []
                    title_map = {item["filename"]: item["title"] for item in chart_payloads}
                    for image in output_files:
                        images.append(
                            {
                                **image,
                                "saved": (chart_job.pk, image["name"]) in gallery_ids,
                                "display_name": title_map.get(image["name"], image["name"]),
                            }
                        )

                    deviation_chart_item = {
                        "job": chart_job,
                        "images": images,
                    }
        except Exception as exc:
            error_message = str(exc)

    context = {
        **_build_common_context("github", "deviation"),
        "deviation_base_form": base_form,
        "deviation_rows_formset": rows_formset,
        "result_rows": result_rows,
        "deviation_chart_item": deviation_chart_item,
        "error_message": error_message,
    }
    return render(request, "analyzer_app/github_deviation.html", context)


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
        "names_map": _parse_yaml_upload(form.cleaned_data.get("names_yaml")),
        "ideal_hours_per_week": form.cleaned_data.get("ideal_hours_per_week"),
        "min_hours_per_week": form.cleaned_data.get("min_hours_per_week"),
        "chart_customizations": _extract_form_customizations(
            form.cleaned_data,
            ["clockify_total_hours", "clockify_weekly_avg"],
        ),
    }

    job = AnalysisJob.objects.create(
        analysis_type=AnalysisJob.TYPE_CLOCKIFY,
        parameters=params,
        clockify_csv=form.cleaned_data["csv_file"],
    )
    run_job(job)
    return redirect("analyzer_app:job_detail", job_id=job.pk)


def _run_github_common(request, form, source: str):
    if not form.is_valid():
        template = "analyzer_app/github_time.html" if source == "time" else "analyzer_app/github_story_points.html"
        context_key = "github_form" if source == "time" else "story_form"
        chart_keys = (
            {"github_issues_per_user", "github_avg_duration_per_user"}
            if source == "time"
            else {"github_story_points_assigned_per_user", "github_story_points_completed_per_user"}
        )
        return render(
            request,
            template,
            {
                **_build_common_context("github", source if source != "story" else "story_points"),
                context_key: form,
                "recent_jobs": _github_recent_jobs(chart_keys),
            },
            status=400,
        )

    if source == "time":
        chart_keys = ["github_issues_per_user", "github_avg_duration_per_user"]
    else:
        chart_keys = ["github_story_points_assigned_per_user", "github_story_points_completed_per_user"]

    params = {
        "owner": form.cleaned_data["owner"],
        "repo": form.cleaned_data["repo"],
        "start_date": _as_iso_date(form.cleaned_data["start_date"]),
        "end_date": _as_iso_date(form.cleaned_data["end_date"]),
        "names_map": _parse_yaml_upload(form.cleaned_data.get("names_yaml")),
        "chart_customizations": _extract_form_customizations(form.cleaned_data, chart_keys),
    }

    job = AnalysisJob.objects.create(
        analysis_type=AnalysisJob.TYPE_GITHUB,
        parameters=params,
    )
    run_job(job, runtime_token=form.cleaned_data["token"])
    return redirect("analyzer_app:job_detail", job_id=job.pk)


@require_POST
def run_github_time(request):
    form = GitHubTimeRunForm(request.POST, request.FILES)
    return _run_github_common(request, form, "time")


@require_POST
def run_github_story_points(request):
    form = GitHubStoryPointsRunForm(request.POST, request.FILES)
    return _run_github_common(request, form, "story_points")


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
        )
        return

    raise ValueError("Grafica de Clockify no soportada")


def _regenerate_github_chart(job: AnalysisJob, chart_key: str, labels: dict[str, str]) -> None:
    output_subdir = job.output_subdir
    if not output_subdir:
        raise ValueError("Job sin directorio de salida")

    output_dir = str((Path(settings.MEDIA_ROOT) / output_subdir).resolve())
    params = job.parameters or {}
    start = params.get("start_date", "")
    end = params.get("end_date", "")
    suffix = f" [{start} -> {end}]" if (start or end) else ""

    if chart_key in {"github_issues_per_user", "github_avg_duration_per_user"}:
        summary_path = safe_media_path(f"{output_subdir}/issues_summary_per_user.csv")
        if not summary_path.exists():
            raise ValueError("No existe dataset de GitHub para regenerar")

        summary_df = pd.read_csv(summary_path)
        summary = {
            str(row["user"]): {
                "num_issues": int(row["num_issues"]),
                "avg_duration_days": float(row["avg_duration_days"]),
                "total_duration_days": float(row["total_duration_days"]),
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
            )
            return

        github_charts.plot_avg_duration_per_user(
            data={user: values["avg_duration_days"] for user, values in summary.items()},
            output_dir=output_dir,
            title_suffix=suffix,
            save=True,
            show=False,
            labels=labels,
        )
        return

    if chart_key in {"github_story_points_assigned_per_user", "github_story_points_completed_per_user"}:
        summary_path = safe_media_path(f"{output_subdir}/issues_story_points_summary_per_user.csv")
        if not summary_path.exists():
            raise ValueError("No existe dataset de story points para regenerar")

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
            )
            return

        github_charts.plot_story_points_completed(
            data={user: values["completed_story_points"] for user, values in summary.items()},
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
