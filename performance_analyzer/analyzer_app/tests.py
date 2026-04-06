from django.test import TestCase
from django.urls import reverse

from .models import AnalysisJob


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
