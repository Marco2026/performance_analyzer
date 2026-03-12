from django.urls import path

from . import views

app_name = "analyzer_app"

urlpatterns = [
    path("", views.index, name="index"),
    path("run/clockify/", views.run_clockify, name="run_clockify"),
    path("run/github/", views.run_github, name="run_github"),
    path("run/all/", views.run_all, name="run_all"),
    path("jobs/", views.jobs_history, name="jobs_history"),
    path("jobs/<int:job_id>/", views.job_detail, name="job_detail"),
    path("jobs/<int:job_id>/status/", views.job_status, name="job_status"),
]
