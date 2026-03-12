from django.contrib import admin

from .models import AnalysisJob


@admin.register(AnalysisJob)
class AnalysisJobAdmin(admin.ModelAdmin):
    list_display = ("id", "analysis_type", "status", "created_at", "finished_at")
    list_filter = ("analysis_type", "status")
    search_fields = ("id",)
    readonly_fields = ("created_at", "started_at", "finished_at")
