from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm

from analyzer_app.logic.common.chart_theme import DEFAULT_CHART_THEME


def _chart_customization_fields(prefix: str, label: str) -> dict[str, forms.Field]:
    return {
        f"{prefix}_title": forms.CharField(required=False, label=f"{label} - Titulo"),
        f"{prefix}_xlabel": forms.CharField(required=False, label=f"{label} - Eje X"),
        f"{prefix}_ylabel": forms.CharField(required=False, label=f"{label} - Eje Y"),
    }


class ClockifyRunForm(forms.Form):
    csv_file = forms.FileField(label="CSV de Clockify")
    weeks = forms.IntegerField(min_value=1, initial=5)
    names_yaml = forms.FileField(required=True, label="YAML de nombres")
    ideal_hours_per_week = forms.FloatField(required=False, min_value=0)
    min_hours_per_week = forms.FloatField(required=False, min_value=0)
    sort_alphabetically = forms.BooleanField(required=False, label="Ordenar alfabéticamente", initial=False)


for _field_name, _field in _chart_customization_fields(
    "clockify_total_hours", "Grafica Clockify total"
).items():
    ClockifyRunForm.base_fields[_field_name] = _field

for _field_name, _field in _chart_customization_fields(
    "clockify_weekly_avg", "Grafica Clockify media semanal"
).items():
    ClockifyRunForm.base_fields[_field_name] = _field

for _field_name, _field in _chart_customization_fields(
    "clockify_standard_deviation", "Grafica Clockify desviacion tipica"
).items():
    ClockifyRunForm.base_fields[_field_name] = _field


class GitHubTimeRunForm(forms.Form):
    token = forms.CharField(widget=forms.PasswordInput(render_value=False))
    owner = forms.CharField()
    repo = forms.CharField()
    start_date = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
    end_date = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
    names_yaml = forms.FileField(required=True, label="YAML de nombres")
    sort_alphabetically = forms.BooleanField(required=False, label="Ordenar alfabéticamente", initial=False)

    def clean(self):
        cleaned = super().clean()
        start_date = cleaned.get("start_date")
        end_date = cleaned.get("end_date")
        if start_date and end_date and start_date > end_date:
            raise forms.ValidationError("La fecha de inicio no puede ser mayor que la fecha de fin.")
        return cleaned


for _field_name, _field in _chart_customization_fields(
    "github_issues_per_user", "Grafica issues por persona"
).items():
    GitHubTimeRunForm.base_fields[_field_name] = _field

for _field_name, _field in _chart_customization_fields(
    "github_avg_lead_time_per_user", "Grafica Lead Time medio"
).items():
    GitHubTimeRunForm.base_fields[_field_name] = _field

for _field_name, _field in _chart_customization_fields(
    "github_avg_cycle_time_per_user", "Grafica Cycle Time medio"
).items():
    GitHubTimeRunForm.base_fields[_field_name] = _field


class GitHubStoryPointsRunForm(GitHubTimeRunForm):
    pass


class GitHubPerformanceRunForm(GitHubTimeRunForm):
    pass


for _field_name, _field in _chart_customization_fields(
    "github_performance_per_user", "Grafica rendimiento (SP por dia)"
).items():
    GitHubPerformanceRunForm.base_fields[_field_name] = _field

for _field_name, _field in _chart_customization_fields(
    "github_performance_quadrant_per_user", "Grafica cuadrante de rendimiento"
).items():
    GitHubPerformanceRunForm.base_fields[_field_name] = _field


for _field_name, _field in _chart_customization_fields(
    "github_story_points_assigned_per_user", "Grafica SP asignados"
).items():
    GitHubStoryPointsRunForm.base_fields[_field_name] = _field

for _field_name, _field in _chart_customization_fields(
    "github_story_points_completed_per_user", "Grafica SP completados"
).items():
    GitHubStoryPointsRunForm.base_fields[_field_name] = _field

for _field_name, _field in _chart_customization_fields(
    "github_story_points_assigned_vs_completed_per_user", "Grafica SP asignados vs completados"
).items():
    GitHubStoryPointsRunForm.base_fields[_field_name] = _field


class GitHubIssueViewerForm(forms.Form):
    token = forms.CharField(widget=forms.PasswordInput(render_value=False))
    owner = forms.CharField()
    repo = forms.CharField()
    opened_from = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
    closed_before = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
    status_filter = forms.ChoiceField(
        required=False,
        initial="all",
        choices=[
            ("all", "Todas"),
            ("open", "Open"),
            ("closed", "Closed"),
        ],
        label="Estado",
    )


class DeviationRowForm(forms.Form):
    issue_id = forms.IntegerField(min_value=1, label="Issue ID")
    expected_close = forms.DateField(label="Fecha objetivo", widget=forms.DateInput(attrs={"type": "date"}))


class GitHubDeviationBaseForm(forms.Form):
    token = forms.CharField(widget=forms.PasswordInput(render_value=False))
    owner = forms.CharField()
    repo = forms.CharField()
    scatter_min_date = forms.DateField(
        required=False,
        label="Scatter - fecha minima",
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    scatter_max_date = forms.DateField(
        required=False,
        label="Scatter - fecha maxima",
        widget=forms.DateInput(attrs={"type": "date"}),
    )

    def clean(self):
        cleaned = super().clean()
        min_date = cleaned.get("scatter_min_date")
        max_date = cleaned.get("scatter_max_date")
        if min_date and max_date and min_date > max_date:
            raise forms.ValidationError(
                "La fecha minima del scatter no puede ser mayor que la fecha maxima."
            )
        return cleaned


class UsernameAuthenticationForm(AuthenticationForm):
    username = forms.CharField(label="Usuario")
    password = forms.CharField(label="Contraseña", widget=forms.PasswordInput(render_value=False))


class RegistrationForm(forms.Form):
    username = forms.CharField(min_length=3, max_length=150, label="Usuario")
    password1 = forms.CharField(min_length=8, label="Contraseña", widget=forms.PasswordInput(render_value=False))
    password2 = forms.CharField(label="Repetir contraseña", widget=forms.PasswordInput(render_value=False))

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if get_user_model().objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("Este usuario ya existe.")
        return username

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("password1") != cleaned.get("password2"):
            raise forms.ValidationError("Las contraseñas no coinciden.")
        return cleaned

    def save(self):
        user_model = get_user_model()
        return user_model.objects.create_user(
            username=self.cleaned_data["username"],
            password=self.cleaned_data["password1"],
        )


class ThemeCustomizationForm(forms.Form):
    chart_bg_color = forms.CharField(label="Fondo", widget=forms.TextInput(attrs={"type": "color"}))
    chart_text_color = forms.CharField(label="Texto", widget=forms.TextInput(attrs={"type": "color"}))
    chart_grid_color = forms.CharField(label="Rejilla", widget=forms.TextInput(attrs={"type": "color"}))
    chart_accent_color = forms.CharField(label="Acento", widget=forms.TextInput(attrs={"type": "color"}))
    chart_deviation_completed_color = forms.CharField(
        label="Desviación - Completed", widget=forms.TextInput(attrs={"type": "color"})
    )
    chart_deviation_failed_color = forms.CharField(
        label="Desviación - Failed", widget=forms.TextInput(attrs={"type": "color"})
    )
    chart_deviation_reference_color = forms.CharField(
        label="Desviación - Referencia", widget=forms.TextInput(attrs={"type": "color"})
    )
    chart_threshold_ideal_color = forms.CharField(
        label="Umbral ideal", widget=forms.TextInput(attrs={"type": "color"})
    )
    chart_threshold_min_color = forms.CharField(
        label="Umbral mínimo", widget=forms.TextInput(attrs={"type": "color"})
    )
    chart_color_issues = forms.CharField(label="Issues por usuario", widget=forms.TextInput(attrs={"type": "color"}))
    chart_color_lead_time = forms.CharField(label="Lead Time", widget=forms.TextInput(attrs={"type": "color"}))
    chart_color_cycle_time = forms.CharField(label="Cycle Time", widget=forms.TextInput(attrs={"type": "color"}))
    chart_color_performance = forms.CharField(label="Rendimiento", widget=forms.TextInput(attrs={"type": "color"}))
    chart_color_sp_assigned = forms.CharField(
        label="Story points asignados", widget=forms.TextInput(attrs={"type": "color"})
    )
    chart_color_sp_completed = forms.CharField(
        label="Story points completados", widget=forms.TextInput(attrs={"type": "color"})
    )
    chart_bar_radius = forms.FloatField(label="Radio de barras", min_value=0.0, max_value=1.0)

    def clean(self):
        cleaned = super().clean()
        for key, value in cleaned.items():
            if key == "chart_bar_radius":
                continue
            if not isinstance(value, str) or not value.startswith("#") or len(value) != 7:
                self.add_error(key, "Color invalido")
        return cleaned

    def to_overrides(self) -> dict:
        cleaned = self.cleaned_data
        overrides: dict = {}
        for key, default_value in DEFAULT_CHART_THEME.items():
            value = cleaned.get(key)
            if value is None:
                continue
            if key == "chart_bar_radius":
                value = float(value)
            if value != default_value:
                overrides[key] = value
        return overrides
