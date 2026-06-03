from __future__ import annotations

import csv
from collections import defaultdict
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
import re

import markdown
import yaml
from django.conf import settings
from django.contrib.auth import login, logout
from django.forms import formset_factory
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone as dj_timezone
from django.views.decorators.http import require_GET, require_POST

from analyzer_app.logic.common.chart_regenerator import regenerate_chart
from analyzer_app.logic.common.customization_manager import CustomizationManager
from analyzer_app.logic.github import charts as github_charts
from analyzer_app.logic.github import fetcher as github_fetcher
from analyzer_app.logic.github import selector as github_selector

from .forms import (
    ClockifyRunForm,
    DeviationRowForm,
    GitHubDeviationBaseForm,
    GitHubIssueViewerForm,
    GitHubPerformanceRunForm,
    GitHubStoryPointsRunForm,
    GitHubTimeRunForm,
    RegistrationForm,
    ThemeCustomizationForm,
    UsernameAuthenticationForm,
)
from .models import AnalysisJob, ChartCustomization, ChartThemePreference, SavedChart
from .models import GitHubIssueSearchState
from .logic.common.chart_theme import DEFAULT_CHART_THEME
from .services import (
    CHART_REGISTRY,
    FILENAME_TO_CHART,
    build_saved_charts_zip,
    delete_all_jobs_with_cleanup,
    delete_job_with_cleanup,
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


def _merge_effective_customization(job: AnalysisJob, chart_key: str) -> dict[str, str]:
    return CustomizationManager.get_effective_labels(job, chart_key)


def _owner_q(request) -> Q:
    if request.user.is_authenticated:
        return Q(user=request.user)
    guest_key = getattr(request, "guest_session_key", "") or request.session.get("guest_session_key", "")
    if guest_key:
        return Q(user__isnull=True, guest_session_key=guest_key)
    return Q(pk__isnull=True)


def _assign_owner_values(request) -> dict:
    if request.user.is_authenticated:
        return {
            "user": request.user,
            "guest_session_key": "",
            "guest_expires_at": None,
        }

    guest_key = getattr(request, "guest_session_key", "") or request.session.get("guest_session_key", "")
    return {
        "user": None,
        "guest_session_key": guest_key,
        "guest_expires_at": dj_timezone.now() + timedelta(hours=24),
    }


def _job_for_request_or_404(request, job_id: int) -> AnalysisJob:
    return get_object_or_404(AnalysisJob.objects.filter(_owner_q(request)), pk=job_id)


def _migrate_guest_data_to_user(request, user) -> None:
    guest_key = request.session.get("guest_session_key", "")
    if not guest_key:
        return

    AnalysisJob.objects.filter(user__isnull=True, guest_session_key=guest_key).update(
        user=user,
        guest_session_key="",
        guest_expires_at=None,
    )
    GitHubIssueSearchState.objects.filter(user__isnull=True, guest_session_key=guest_key).update(
        user=user,
        guest_session_key="",
        guest_expires_at=None,
    )
    ChartThemePreference.objects.filter(user__isnull=True, guest_session_key=guest_key).update(
        user=user,
        guest_session_key="",
        guest_expires_at=None,
    )


def _theme_preference_for_request(request):
    if request.user.is_authenticated:
        return ChartThemePreference.objects.filter(user=request.user).first()
    guest_key = getattr(request, "guest_session_key", "") or request.session.get("guest_session_key", "")
    if not guest_key:
        return None
    return ChartThemePreference.objects.filter(guest_session_key=guest_key).first()


def _save_theme_preference_for_request(request, overrides: dict) -> None:
    if request.user.is_authenticated:
        ChartThemePreference.objects.update_or_create(
            user=request.user,
            defaults={
                "overrides": overrides,
                "guest_expires_at": None,
            },
        )
        return

    guest_key = getattr(request, "guest_session_key", "") or request.session.get("guest_session_key", "")
    if not guest_key:
        return
    ChartThemePreference.objects.update_or_create(
        guest_session_key=guest_key,
        defaults={
            "overrides": overrides,
            "guest_expires_at": dj_timezone.now() + timedelta(hours=24),
        },
    )


def _delete_theme_preference_for_request(request) -> None:
    if request.user.is_authenticated:
        ChartThemePreference.objects.filter(user=request.user).delete()
        return

    guest_key = getattr(request, "guest_session_key", "") or request.session.get("guest_session_key", "")
    if guest_key:
        ChartThemePreference.objects.filter(guest_session_key=guest_key).delete()


def _build_common_context(request, active_nav: str, active_github_sub: str = "") -> dict:
    return {
        "active_nav": active_nav,
        "active_github_sub": active_github_sub,
        "saved_chart_count": SavedChart.objects.filter(job__in=AnalysisJob.objects.filter(_owner_q(request))).count(),
    }


def _github_recent_jobs(request, chart_keys: set[str]) -> list[dict]:
    jobs = AnalysisJob.objects.filter(_owner_q(request), analysis_type=AnalysisJob.TYPE_GITHUB)[:10]
    gallery_ids = set(SavedChart.objects.filter(job__in=jobs).values_list("job_id", "filename"))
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


def _render_readme_html() -> tuple[str, str, str]:
    readme_path = settings.REPO_ROOT / "README.md"
    if not readme_path.exists():
        return "", "", f"No se encontro README.md en {readme_path}."

    try:
        content = readme_path.read_text(encoding="utf-8")
    except OSError as exc:
        return "", "", f"No se pudo leer el README: {exc}"

    content = _normalize_markdown_lists(content)

    parser = markdown.Markdown(extensions=["extra", "sane_lists", "toc"])
    html_content = parser.convert(content)
    toc_html = getattr(parser, "toc", "")
    return html_content, toc_html, ""


def _normalize_markdown_lists(content: str) -> str:
    lines = content.splitlines()
    normalized: list[str] = []
    in_fenced_code = False
    list_marker = re.compile(r"^\s*(?:[-*+]\s+|\d+\.\s+)")

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fenced_code = not in_fenced_code

        if (
            not in_fenced_code
            and list_marker.match(line)
            and normalized
            and normalized[-1].strip()
            and not list_marker.match(normalized[-1])
        ):
            normalized.append("")

        normalized.append(line)

    return "\n".join(normalized)


@require_GET
def instructions_page(request):
    readme_html, readme_toc, readme_error = _render_readme_html()
    return render(
        request,
        "analyzer_app/instructions.html",
        {
            **_build_common_context(request, "instructions"),
            "readme_html": readme_html,
            "readme_toc": readme_toc,
            "readme_error": readme_error,
        },
    )


@require_GET
def download_names_yaml_template(request):
    payload = '"nombre_de_usuario_en_app": "nombre_de_usuario_en_grafica"\n'
    response = HttpResponse(payload, content_type="application/x-yaml; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="plantilla_nombres.yaml"'
    return response


@require_GET
def theme_settings_page(request):
    preference = _theme_preference_for_request(request)
    effective_theme = DEFAULT_CHART_THEME.copy()
    if preference:
        effective_theme.update(preference.overrides or {})

    form = ThemeCustomizationForm(initial=effective_theme)
    return render(
        request,
        "analyzer_app/theme_settings.html",
        {
            **_build_common_context(request, "theme_settings"),
            "theme_form": form,
            "has_custom_theme": bool(preference),
        },
    )


@require_POST
def save_theme_settings(request):
    form = ThemeCustomizationForm(request.POST)
    if not form.is_valid():
        return render(
            request,
            "analyzer_app/theme_settings.html",
            {
                **_build_common_context(request, "theme_settings"),
                "theme_form": form,
                "has_custom_theme": bool(_theme_preference_for_request(request)),
            },
            status=400,
        )

    _save_theme_preference_for_request(request, form.to_overrides())
    messages.success(request, "Tema de gráficas guardado. Se aplicará en nuevas gráficas.")
    return redirect("analyzer_app:theme_settings_page")


@require_POST
def reset_theme_settings(request):
    _delete_theme_preference_for_request(request)
    messages.success(request, "Tema restablecido a los valores por defecto.")
    return redirect("analyzer_app:theme_settings_page")


@require_GET
def clockify_page(request):
    jobs = AnalysisJob.objects.filter(_owner_q(request), analysis_type=AnalysisJob.TYPE_CLOCKIFY)[:10]
    gallery_ids = set(SavedChart.objects.filter(job__in=jobs).values_list("job_id", "filename"))
    recent = []
    for job in jobs:
        images = []
        for image in _job_images(job):
            image["saved"] = (job.pk, image["name"]) in gallery_ids
            images.append(image)
        recent.append({"job": job, "images": images})

    context = {
        **_build_common_context(request, "clockify"),
        "clockify_form": ClockifyRunForm(),
        "recent_jobs": recent,
    }
    return render(request, "analyzer_app/clockify.html", context)


@require_GET
def github_time_page(request):
    context = {
        **_build_common_context(request, "github", "time"),
        "github_form": GitHubTimeRunForm(),
        "recent_jobs": _github_recent_jobs(
            request,
            {
                "github_issues_per_user",
                "github_avg_lead_time_per_user",
                "github_avg_cycle_time_per_user",
            },
        ),
    }
    return render(request, "analyzer_app/github_time.html", context)


@require_GET
def github_story_points_page(request):
    context = {
        **_build_common_context(request, "github", "story_points"),
        "story_form": GitHubStoryPointsRunForm(),
        "recent_jobs": _github_recent_jobs(
            request,
            {
                "github_story_points_assigned_per_user",
                "github_story_points_completed_per_user",
                "github_story_points_assigned_vs_completed_per_user",
            },
        ),
    }
    return render(request, "analyzer_app/github_story_points.html", context)


@require_GET
def github_performance_page(request):
    context = {
        **_build_common_context(request, "github", "performance"),
        "performance_form": GitHubPerformanceRunForm(),
        "recent_jobs": _github_recent_jobs(
            request,
            {
                "github_performance_per_user",
                "github_performance_quadrant_per_user",
            },
        ),
    }
    return render(request, "analyzer_app/github_performance.html", context)


@require_GET
def github_issues_page(request):
    latest_state = GitHubIssueSearchState.objects.filter(_owner_q(request)).first()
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
                user=request.user if request.user.is_authenticated else None,
                guest_session_key="" if request.user.is_authenticated else request.guest_session_key,
                defaults={
                    "opened_from": opened_from,
                    "closed_before": closed_before,
                    "status_filter": status_filter,
                    "rows": rows,
                    "guest_expires_at": None
                    if request.user.is_authenticated
                    else dj_timezone.now() + timedelta(hours=24),
                },
            )
        except Exception as exc:
            error_message = str(exc)
    elif not request.GET and latest_state:
        rows = latest_state.rows or []

    context = {
        **_build_common_context(request, "github", "issues"),
        "issues_form": form,
        "rows": rows,
        "error_message": error_message,
    }
    return render(request, "analyzer_app/github_issues.html", context)


@require_GET
def github_deviation_page(request):
    RowFormSet = formset_factory(DeviationRowForm, extra=0, min_num=1, validate_min=False)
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

                # Use the same effective theme for all new charts generated in this request.
                # This preserves visual consistency across the generated set.
                request_theme = CustomizationManager.resolve_theme_for_request(request)
                chart_payloads = [
                    {
                        "filename": "deviation_completed_vs_failed_pie.png",
                        "title": "Pie: Completed vs Failed",
                        "payload": github_charts.plot_deviation_status_pie(
                            completed_count,
                            failed_count,
                            theme=request_theme,
                        ),
                    },
                    {
                        "filename": "deviation_expected_vs_real_scatter.png",
                        "title": "Scatter: Fecha real vs fecha objetivo",
                        "payload": github_charts.plot_deviation_scatter(
                            points,
                            min_date=scatter_min_dt,
                            max_date=scatter_max_dt,
                            theme=request_theme,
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
                            theme=request_theme,
                        ),
                    },
                ]
                chart_payloads = [item for item in chart_payloads if item["payload"]]

                if chart_payloads:
                    chart_job = AnalysisJob.objects.create(
                        analysis_type=AnalysisJob.TYPE_GITHUB,
                        status=AnalysisJob.STATUS_COMPLETED,
                        **_assign_owner_values(request),
                        parameters={
                            "owner": base_form.cleaned_data["owner"],
                            "repo": base_form.cleaned_data["repo"],
                            "source": "github_deviation",
                            "chart_theme": request_theme,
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
        **_build_common_context(request, "github", "deviation"),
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
                **_build_common_context(request, "clockify"),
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
        "sort_alphabetically": form.cleaned_data.get("sort_alphabetically", False),
        "chart_customizations": _extract_form_customizations(
            form.cleaned_data,
            ["clockify_total_hours", "clockify_weekly_avg", "clockify_standard_deviation"],
        ),
    }

    job = AnalysisJob.objects.create(
        analysis_type=AnalysisJob.TYPE_CLOCKIFY,
        **_assign_owner_values(request),
        parameters=params,
        clockify_csv=form.cleaned_data["csv_file"],
    )
    run_job(job)
    return redirect("analyzer_app:job_detail", job_id=job.pk)


def _run_github_common(request, form, source: str):
    if not form.is_valid():
        if source == "time":
            template = "analyzer_app/github_time.html"
            context_key = "github_form"
            chart_keys = {
                "github_issues_per_user",
                "github_avg_lead_time_per_user",
                "github_avg_cycle_time_per_user",
            }
            active_sub = "time"
        elif source == "story_points":
            template = "analyzer_app/github_story_points.html"
            context_key = "story_form"
            chart_keys = {
                "github_story_points_assigned_per_user",
                "github_story_points_completed_per_user",
                "github_story_points_assigned_vs_completed_per_user",
            }
            active_sub = "story_points"
        else:
            template = "analyzer_app/github_performance.html"
            context_key = "performance_form"
            chart_keys = {
                "github_performance_per_user",
                "github_performance_quadrant_per_user",
            }
            active_sub = "performance"

        return render(
            request,
            template,
            {
                **_build_common_context(request, "github", active_sub),
                context_key: form,
                "recent_jobs": _github_recent_jobs(request, chart_keys),
            },
            status=400,
        )

    if source == "time":
        chart_keys = [
            "github_issues_per_user",
            "github_avg_lead_time_per_user",
            "github_avg_cycle_time_per_user",
        ]
    elif source == "story_points":
        chart_keys = [
            "github_story_points_assigned_per_user",
            "github_story_points_completed_per_user",
            "github_story_points_assigned_vs_completed_per_user",
        ]
    else:
        chart_keys = [
            "github_performance_per_user",
            "github_performance_quadrant_per_user",
        ]

    params = {
        "owner": form.cleaned_data["owner"],
        "repo": form.cleaned_data["repo"],
        "start_date": _as_iso_date(form.cleaned_data["start_date"]),
        "end_date": _as_iso_date(form.cleaned_data["end_date"]),
        "names_map": _parse_yaml_upload(form.cleaned_data.get("names_yaml")),
        "sort_alphabetically": form.cleaned_data.get("sort_alphabetically", False),
        "chart_customizations": _extract_form_customizations(form.cleaned_data, chart_keys),
    }

    job = AnalysisJob.objects.create(
        analysis_type=AnalysisJob.TYPE_GITHUB,
        **_assign_owner_values(request),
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


@require_POST
def run_github_performance(request):
    form = GitHubPerformanceRunForm(request.POST, request.FILES)
    return _run_github_common(request, form, "performance")


@require_GET
def jobs_history(request):
    owner_jobs = AnalysisJob.objects.filter(_owner_q(request))
    return render(
        request,
        "analyzer_app/jobs_history.html",
        {
            **_build_common_context(request, "history"),
            "jobs": owner_jobs,
            "has_running_jobs": owner_jobs.filter(status=AnalysisJob.STATUS_RUNNING).exists(),
        },
    )


@require_GET
def job_detail(request, job_id: int):
    job = _job_for_request_or_404(request, job_id)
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
            **_build_common_context(request, "history"),
            "job": job,
            "files": files,
            "csv_previews": csv_previews,
            "images": images,
        },
    )


@require_GET
def generated_charts(request):
    saved = SavedChart.objects.select_related("job").filter(job__in=AnalysisJob.objects.filter(_owner_q(request)))
    grouped: dict[str, list[SavedChart]] = defaultdict(list)
    for item in saved:
        grouped[item.service].append(item)

    return render(
        request,
        "analyzer_app/generated_charts.html",
        {
            **_build_common_context(request, "generated"),
            "clockify_saved": grouped.get("clockify", []),
            "github_saved": grouped.get("github", []),
            "has_saved": bool(saved),
        },
    )


@require_POST
def save_chart(request, job_id: int, filename: str):
    job = _job_for_request_or_404(request, job_id)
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
    saved = get_object_or_404(
        SavedChart.objects.select_related("job").filter(job__in=AnalysisJob.objects.filter(_owner_q(request))),
        pk=saved_chart_id,
    )
    saved.delete()
    return redirect(request.POST.get("next") or "analyzer_app:generated_charts")


@require_POST
def delete_job(request, job_id: int):
    job = _job_for_request_or_404(request, job_id)
    try:
        delete_job_with_cleanup(job)
        messages.success(request, f"Job #{job_id} eliminado")
    except ValueError as exc:
        messages.error(request, str(exc))
    return redirect(request.POST.get("next") or "analyzer_app:jobs_history")


@require_POST
def delete_all_jobs(request):
    try:
        deleted_count = delete_all_jobs_with_cleanup(jobs_queryset=AnalysisJob.objects.filter(_owner_q(request)))
        messages.success(request, f"Historial eliminado ({deleted_count} jobs)")
    except ValueError as exc:
        messages.error(request, str(exc))
    return redirect(request.POST.get("next") or "analyzer_app:jobs_history")


@require_GET
def download_chart(request, job_id: int, filename: str):
    job = _job_for_request_or_404(request, job_id)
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
        for item in SavedChart.objects.filter(job__in=AnalysisJob.objects.filter(_owner_q(request))).order_by(
            "service", "created_at"
        )
    ]
    zip_name, payload = build_saved_charts_zip(saved_items)
    response = HttpResponse(payload, content_type="application/zip")
    response["Content-Disposition"] = f'attachment; filename="{zip_name}"'
    return response


@require_POST
def update_chart_customization(request, job_id: int, chart_key: str):
    if chart_key not in CHART_REGISTRY:
        raise Http404("Grafica no soportada")

    job = _job_for_request_or_404(request, job_id)
    labels = CustomizationManager.normalize_labels(
        {
            "title": request.POST.get("title"),
            "xlabel": request.POST.get("xlabel"),
            "ylabel": request.POST.get("ylabel"),
        }
    )

    ChartCustomization.objects.update_or_create(
        job=job,
        chart_key=chart_key,
        defaults=labels,
    )

    regenerate_chart(job, chart_key, labels)

    return redirect("analyzer_app:job_detail", job_id=job.pk)


@require_GET
def job_status(request, job_id: int):
    job = _job_for_request_or_404(request, job_id)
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


def login_page(request):
    if request.user.is_authenticated:
        return redirect("analyzer_app:index")

    form = UsernameAuthenticationForm(request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.get_user()
        _migrate_guest_data_to_user(request, user)
        login(request, user)
        messages.success(request, "Sesion iniciada correctamente.")
        return redirect(request.POST.get("next") or "analyzer_app:index")

    return render(
        request,
        "analyzer_app/login.html",
        {
            **_build_common_context(request, "login"),
            "form": form,
        },
    )


def register_page(request):
    if request.user.is_authenticated:
        return redirect("analyzer_app:index")

    form = RegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        _migrate_guest_data_to_user(request, user)
        login(request, user)
        messages.success(request, "Cuenta creada y sesion iniciada.")
        return redirect("analyzer_app:index")

    return render(
        request,
        "analyzer_app/register.html",
        {
            **_build_common_context(request, "register"),
            "form": form,
        },
    )


@require_POST
def logout_page(request):
    logout(request)
    messages.success(request, "Sesion cerrada.")
    return redirect("analyzer_app:index")
