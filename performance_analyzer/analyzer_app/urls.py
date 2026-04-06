from django.urls import path

from . import views

app_name = "analyzer_app"

urlpatterns = [
    path("", views.index, name="index"),
    path("templates/names-yaml/", views.download_names_yaml_template, name="download_names_yaml_template"),
    path("settings/theme/", views.theme_settings_page, name="theme_settings_page"),
    path("settings/theme/save/", views.save_theme_settings, name="save_theme_settings"),
    path("settings/theme/reset/", views.reset_theme_settings, name="reset_theme_settings"),
    path("auth/login/", views.login_page, name="login"),
    path("auth/register/", views.register_page, name="register"),
    path("auth/logout/", views.logout_page, name="logout"),
    path("clockify/", views.clockify_page, name="clockify_page"),
    path("github/tiempo/", views.github_time_page, name="github_time_page"),
    path("github/story-points/", views.github_story_points_page, name="github_story_points_page"),
    path("github/rendimiento/", views.github_performance_page, name="github_performance_page"),
    path("github/issues/", views.github_issues_page, name="github_issues_page"),
    path("github/desviacion/", views.github_deviation_page, name="github_deviation_page"),
    path("generated/", views.generated_charts, name="generated_charts"),
    path("instructions/", views.instructions_page, name="instructions_page"),
    path("run/clockify/", views.run_clockify, name="run_clockify"),
    path("run/github/tiempo/", views.run_github_time, name="run_github_time"),
    path("run/github/story-points/", views.run_github_story_points, name="run_github_story_points"),
    path("run/github/rendimiento/", views.run_github_performance, name="run_github_performance"),
    path("jobs/", views.jobs_history, name="jobs_history"),
    path("jobs/<int:job_id>/", views.job_detail, name="job_detail"),
    path("jobs/<int:job_id>/delete/", views.delete_job, name="delete_job"),
    path("jobs/delete-all/", views.delete_all_jobs, name="delete_all_jobs"),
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
