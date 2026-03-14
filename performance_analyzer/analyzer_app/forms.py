from django import forms


def _chart_customization_fields(prefix: str, label: str) -> dict[str, forms.Field]:
    return {
        f"{prefix}_title": forms.CharField(required=False, label=f"{label} - Titulo"),
        f"{prefix}_xlabel": forms.CharField(required=False, label=f"{label} - Eje X"),
        f"{prefix}_ylabel": forms.CharField(required=False, label=f"{label} - Eje Y"),
    }


class ClockifyRunForm(forms.Form):
    csv_file = forms.FileField(label="CSV de Clockify")
    weeks = forms.IntegerField(min_value=1, initial=5)
    names_file = forms.CharField(required=False, initial="clockify_names.yaml")
    ideal_hours_per_week = forms.FloatField(required=False, min_value=0)
    min_hours_per_week = forms.FloatField(required=False, min_value=0)


for _field_name, _field in _chart_customization_fields(
    "clockify_total_hours", "Clockify total"
).items():
    ClockifyRunForm.base_fields[_field_name] = _field

for _field_name, _field in _chart_customization_fields(
    "clockify_weekly_avg", "Clockify media semanal"
).items():
    ClockifyRunForm.base_fields[_field_name] = _field


class GitHubRunForm(forms.Form):
    token = forms.CharField(widget=forms.PasswordInput(render_value=False))
    owner = forms.CharField()
    repo = forms.CharField()
    start_date = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))
    end_date = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))
    names_file = forms.CharField(required=False, initial="github_names.yaml")

    def clean(self):
        cleaned = super().clean()
        start_date = cleaned.get("start_date")
        end_date = cleaned.get("end_date")
        if start_date and end_date and start_date > end_date:
            raise forms.ValidationError("La fecha de inicio no puede ser mayor que la fecha de fin.")
        return cleaned


for _field_name, _field in _chart_customization_fields(
    "github_issues_per_user", "GitHub issues"
).items():
    GitHubRunForm.base_fields[_field_name] = _field

for _field_name, _field in _chart_customization_fields(
    "github_avg_duration_per_user", "GitHub duracion media"
).items():
    GitHubRunForm.base_fields[_field_name] = _field
