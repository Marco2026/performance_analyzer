from django import forms


class ClockifyRunForm(forms.Form):
    csv_file = forms.FileField(label="CSV de Clockify")
    weeks = forms.IntegerField(min_value=1, initial=5)
    names_file = forms.CharField(required=False, initial="clockify_names.yaml")
    ideal_hours_per_week = forms.FloatField(required=False, min_value=0)
    min_hours_per_week = forms.FloatField(required=False, min_value=0)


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


class AllRunForm(forms.Form):
    csv_file = forms.FileField(label="CSV de Clockify")
    weeks = forms.IntegerField(min_value=1, initial=5)
    clockify_names_file = forms.CharField(required=False, initial="clockify_names.yaml")
    ideal_hours_per_week = forms.FloatField(required=False, min_value=0)
    min_hours_per_week = forms.FloatField(required=False, min_value=0)

    token = forms.CharField(widget=forms.PasswordInput(render_value=False))
    owner = forms.CharField()
    repo = forms.CharField()
    start_date = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))
    end_date = forms.DateField(widget=forms.DateInput(attrs={"type": "date"}))
    github_names_file = forms.CharField(required=False, initial="github_names.yaml")

    def clean(self):
        cleaned = super().clean()
        start_date = cleaned.get("start_date")
        end_date = cleaned.get("end_date")
        if start_date and end_date and start_date > end_date:
            raise forms.ValidationError("La fecha de inicio no puede ser mayor que la fecha de fin.")
        return cleaned
