from pathlib import Path
import tempfile

from django.test import TestCase
from django.urls import reverse

from .models import AnalysisJob
from .logic.github import charts as github_charts


class AnalyzerViewsTests(TestCase):
    def test_index_page_loads(self):
        response = self.client.get(reverse("analyzer_app:index"))
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse("analyzer_app:clockify_page"))

    def test_history_page_loads(self):
        AnalysisJob.objects.create(
            analysis_type=AnalysisJob.TYPE_GITHUB,
            parameters={"owner": "org", "repo": "repo"},
        )
        response = self.client.get(reverse("analyzer_app:jobs_history"))
        self.assertEqual(response.status_code, 200)

    def test_job_status_returns_json(self):
        session = self.client.session
        session["guest_session_key"] = "guest-test-1"
        session.save()

        job = AnalysisJob.objects.create(
            analysis_type=AnalysisJob.TYPE_CLOCKIFY,
            guest_session_key="guest-test-1",
            parameters={"weeks": 5},
        )
        response = self.client.get(reverse("analyzer_app:job_status", args=[job.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["id"], job.pk)

    def test_github_performance_page_loads(self):
        response = self.client.get(reverse("analyzer_app:github_performance_page"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Rendimiento")

    def test_github_performance_page_contains_quadrant_customization_fields(self):
        response = self.client.get(reverse("analyzer_app:github_performance_page"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "github_performance_quadrant_per_user_title")
        self.assertContains(response, "github_performance_quadrant_per_user_xlabel")
        self.assertContains(response, "github_performance_quadrant_per_user_ylabel")

    def test_plot_performance_quadrant_per_user_creates_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = github_charts.plot_performance_quadrant_per_user(
                cycle_time_data={"Ana": 2.0, "Luis": 4.0},
                completed_story_points_data={"Ana": 8.0, "Luis": 3.0},
                output_dir=tmpdir,
                title_suffix="",
                save=True,
                show=False,
            )
            self.assertIsNotNone(out_path)
            self.assertTrue(Path(out_path).exists())

    def test_plot_performance_quadrant_per_user_filters_zero_completed_sp(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            out_path = github_charts.plot_performance_quadrant_per_user(
                cycle_time_data={"Ana": 2.0, "Luis": 4.0},
                completed_story_points_data={"Ana": 0.0, "Luis": 0.0},
                output_dir=tmpdir,
                title_suffix="",
                save=True,
                show=False,
            )
            self.assertIsNone(out_path)
