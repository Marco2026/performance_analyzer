from analyzer_app.logic.common.chart_theme import build_effective_theme
from analyzer_app.models import ChartCustomization, ChartThemePreference


class CustomizationManager:
    @staticmethod
    def get_effective_labels(job, chart_key: str) -> dict[str, str]:
        params = job.parameters or {}
        from_params = (params.get("chart_customizations") or {}).get(chart_key, {})

        persisted = {}
        row = ChartCustomization.objects.filter(job=job, chart_key=chart_key).first()
        if row:
            persisted = {
                "title": row.title,
                "xlabel": row.xlabel,
                "ylabel": row.ylabel,
            }

        return {
            "title": persisted.get("title") or from_params.get("title") or "",
            "xlabel": persisted.get("xlabel") or from_params.get("xlabel") or "",
            "ylabel": persisted.get("ylabel") or from_params.get("ylabel") or "",
        }

    @staticmethod
    def normalize_labels(raw_labels: dict | None) -> dict[str, str]:
        raw_labels = raw_labels or {}
        return {
            "title": str(raw_labels.get("title") or "").strip(),
            "xlabel": str(raw_labels.get("xlabel") or "").strip(),
            "ylabel": str(raw_labels.get("ylabel") or "").strip(),
        }

    @staticmethod
    def resolve_theme_for_owner(user=None, guest_session_key: str = "") -> dict:
        preference = None
        if user and getattr(user, "is_authenticated", False):
            preference = ChartThemePreference.objects.filter(user=user).first()
        elif guest_session_key:
            preference = ChartThemePreference.objects.filter(guest_session_key=guest_session_key).first()

        return build_effective_theme((preference.overrides or {}) if preference else {})

    @staticmethod
    def resolve_theme_for_request(request) -> dict:
        if request.user.is_authenticated:
            return CustomizationManager.resolve_theme_for_owner(user=request.user)
        guest_key = getattr(request, "guest_session_key", "") or request.session.get("guest_session_key", "")
        return CustomizationManager.resolve_theme_for_owner(guest_session_key=guest_key)

    @staticmethod
    def resolve_theme_for_job(job) -> dict:
        params = job.parameters or {}
        snapshot = params.get("chart_theme")
        if isinstance(snapshot, dict) and snapshot:
            return build_effective_theme(snapshot)

        if job.user_id:
            return CustomizationManager.resolve_theme_for_owner(user=job.user)
        return CustomizationManager.resolve_theme_for_owner(guest_session_key=job.guest_session_key)
