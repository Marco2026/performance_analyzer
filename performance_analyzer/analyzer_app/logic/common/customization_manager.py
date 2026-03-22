from analyzer_app.models import ChartCustomization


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
