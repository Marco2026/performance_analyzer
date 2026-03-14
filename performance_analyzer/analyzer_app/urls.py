from django.urls import path

from . import views

app_name = "analyzer_app"

urlpatterns = [
    path("", views.index, name="index"),
    path("clockify/", views.clockify_page, name="clockify_page"),
    path("github/", views.github_page, name="github_page"),
    path("generated/", views.generated_charts, name="generated_charts"),
    path("run/clockify/", views.run_clockify, name="run_clockify"),
    path("run/github/", views.run_github, name="run_github"),
    path("jobs/", views.jobs_history, name="jobs_history"),
    path("jobs/<int:job_id>/", views.job_detail, name="job_detail"),
    path("jobs/<int:job_id>/status/", views.job_status, name="job_status"),
    path("jobs/<int:job_id>/save/<str:filename>/", views.save_chart, name="save_chart"),
    path("saved/<int:saved_chart_id>/remove/", views.remove_saved_chart, name="remove_saved_chart"),
    path("jobs/<int:job_id>/download/<str:filename>/", views.download_chart, name="download_chart"),
    path("generated/download/", views.download_saved_charts, name="download_saved_charts"),
    path(
        "jobs/<int:job_id>/customize/<str:chart_key>/",
        views.update_chart_customization,
        name="update_chart_customization",
    ),
]
