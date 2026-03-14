from django.db import models
from django.utils import timezone


class AnalysisJob(models.Model):
    TYPE_CLOCKIFY = "clockify"
    TYPE_GITHUB = "github"
    TYPE_ALL = "all"
    TYPE_CHOICES = [
        (TYPE_CLOCKIFY, "Clockify"),
        (TYPE_GITHUB, "GitHub"),
        (TYPE_ALL, "Clockify + GitHub"),
    ]

    STATUS_PENDING = "pending"
    STATUS_RUNNING = "running"
    STATUS_COMPLETED = "completed"
    STATUS_FAILED = "failed"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_RUNNING, "Running"),
        (STATUS_COMPLETED, "Completed"),
        (STATUS_FAILED, "Failed"),
    ]

    analysis_type = models.CharField(max_length=20, choices=TYPE_CHOICES)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)

    # Parameters that are safe to store (token is never persisted).
    parameters = models.JSONField(default=dict, blank=True)

    clockify_csv = models.FileField(upload_to="uploads/clockify/", null=True, blank=True)

    output_subdir = models.CharField(max_length=255, blank=True)
    output_files = models.JSONField(default=list, blank=True)

    error_message = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Job #{self.pk} ({self.analysis_type})"

    def mark_running(self) -> None:
        self.status = self.STATUS_RUNNING
        self.started_at = timezone.now()
        self.save(update_fields=["status", "started_at"])

    def mark_completed(self, files: list[dict]) -> None:
        self.status = self.STATUS_COMPLETED
        self.finished_at = timezone.now()
        self.output_files = files
        self.save(update_fields=["status", "finished_at", "output_files"])

    def mark_failed(self, message: str) -> None:
        self.status = self.STATUS_FAILED
        self.finished_at = timezone.now()
        self.error_message = message
        self.save(update_fields=["status", "finished_at", "error_message"])


class SavedChart(models.Model):
    SERVICE_CLOCKIFY = "clockify"
    SERVICE_GITHUB = "github"
    SERVICE_CHOICES = [
        (SERVICE_CLOCKIFY, "Clockify"),
        (SERVICE_GITHUB, "GitHub"),
    ]

    job = models.ForeignKey(AnalysisJob, on_delete=models.CASCADE, related_name="saved_charts")
    filename = models.CharField(max_length=255)
    relative_path = models.CharField(max_length=512)
    service = models.CharField(max_length=20, choices=SERVICE_CHOICES)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["service", "created_at"]
        constraints = [
            models.UniqueConstraint(fields=["job", "filename"], name="uniq_saved_chart_per_job"),
        ]

    def __str__(self) -> str:
        return f"Saved {self.filename} (job {self.job_id})"


class ChartCustomization(models.Model):
    job = models.ForeignKey(AnalysisJob, on_delete=models.CASCADE, related_name="chart_customizations")
    chart_key = models.CharField(max_length=100)
    title = models.CharField(max_length=255, blank=True)
    xlabel = models.CharField(max_length=255, blank=True)
    ylabel = models.CharField(max_length=255, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["job", "chart_key"], name="uniq_chart_customization_per_job"),
        ]

    def __str__(self) -> str:
        return f"Customization {self.chart_key} (job {self.job_id})"
