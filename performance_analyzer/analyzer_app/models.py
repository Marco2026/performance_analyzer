from django.db import models
from django.db.models import Q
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
    user = models.ForeignKey("auth.User", null=True, blank=True, on_delete=models.CASCADE)
    guest_session_key = models.CharField(max_length=64, blank=True, default="", db_index=True)
    guest_expires_at = models.DateTimeField(null=True, blank=True)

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
        indexes = [
            models.Index(fields=["user", "-created_at"]),
            models.Index(fields=["guest_session_key", "-created_at"]),
        ]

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


class GitHubIssueSearchState(models.Model):
    FILTER_ALL = "all"
    FILTER_OPEN = "open"
    FILTER_CLOSED = "closed"
    FILTER_CHOICES = [
        (FILTER_ALL, "Todas"),
        (FILTER_OPEN, "Open"),
        (FILTER_CLOSED, "Closed"),
    ]

    owner = models.CharField(max_length=255)
    repo = models.CharField(max_length=255)
    user = models.ForeignKey("auth.User", null=True, blank=True, on_delete=models.CASCADE)
    guest_session_key = models.CharField(max_length=64, blank=True, default="", db_index=True)
    guest_expires_at = models.DateTimeField(null=True, blank=True)
    opened_from = models.DateField(null=True, blank=True)
    closed_before = models.DateField(null=True, blank=True)
    status_filter = models.CharField(max_length=10, choices=FILTER_CHOICES, default=FILTER_ALL)
    rows = models.JSONField(default=list, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "guest_session_key", "owner", "repo"],
                name="uniq_issue_state_owner_repo",
            ),
        ]

    def __str__(self) -> str:
        return f"Issue state {self.owner}/{self.repo}"


class ChartThemePreference(models.Model):
    user = models.ForeignKey("auth.User", null=True, blank=True, on_delete=models.CASCADE)
    guest_session_key = models.CharField(max_length=64, blank=True, default="", db_index=True)
    overrides = models.JSONField(default=dict, blank=True)
    guest_expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(user__isnull=False) | ~Q(guest_session_key=""),
                name="theme_pref_owner_present",
            ),
            models.UniqueConstraint(
                fields=["user"],
                condition=Q(user__isnull=False),
                name="uniq_theme_pref_user",
            ),
            models.UniqueConstraint(
                fields=["guest_session_key"],
                condition=~Q(guest_session_key=""),
                name="uniq_theme_pref_guest",
            ),
        ]

    def __str__(self) -> str:
        if self.user_id:
            return f"Theme preference user={self.user_id}"
        return f"Theme preference guest={self.guest_session_key[:8]}"
