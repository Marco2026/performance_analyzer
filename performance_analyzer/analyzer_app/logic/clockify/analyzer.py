import os

from analyzer_app.logic.clockify import charts, loader
from analyzer_app.logic.common.base_analyzer import BaseAnalyzer


class ClockifyAnalyzer(BaseAnalyzer):
    def load(self) -> None:
        cfg = self.config["clockify"]
        self._data = loader.load_and_prepare(
            csv_path=cfg["csv_path"],
            names_file=cfg.get("names_file"),
            names_map=cfg.get("names_map"),
            sort_alphabetically=cfg.get("sort_alphabetically", False),
        )

    def process(self) -> None:
        self._processed = self._data

    def export(self) -> None:
        output_dir = self.config["output_dir"]
        os.makedirs(output_dir, exist_ok=True)
        out_path = os.path.join(output_dir, "clockify_hours_per_user.csv")
        self._processed.to_csv(out_path, index=False)

    def chart(self) -> None:
        cfg = self.config["clockify"]
        chart_cfg = self.config.get("charts", {})
        custom_cfg = self.config.get("chart_customizations", {})
        output_dir = self.config["output_dir"]

        weeks = cfg.get("weeks", 1)
        raw_thresholds = cfg.get("thresholds", {})
        ideal_pw = raw_thresholds.get("ideal_hours_per_week")
        min_pw = raw_thresholds.get("min_hours_per_week")

        total_thresholds = {
            "ideal": ideal_pw * weeks if ideal_pw is not None else None,
            "min": min_pw * weeks if min_pw is not None else None,
        }
        weekly_thresholds = {
            "ideal": ideal_pw,
            "min": min_pw,
        }

        save = chart_cfg.get("save", True)
        show = chart_cfg.get("show", False)

        charts.plot_total_hours(
            df=self._processed,
            thresholds=total_thresholds,
            output_dir=output_dir,
            save=save,
            show=show,
            labels=custom_cfg.get("clockify_total_hours"),
            theme=self.theme,
        )
        charts.plot_weekly_avg(
            df=self._processed,
            weeks=weeks,
            thresholds=weekly_thresholds,
            output_dir=output_dir,
            save=save,
            show=show,
            labels=custom_cfg.get("clockify_weekly_avg"),
            theme=self.theme,
        )
        charts.plot_standard_deviation(
            df=self._processed,
            output_dir=output_dir,
            save=save,
            show=show,
            labels=custom_cfg.get("clockify_standard_deviation"),
            theme=self.theme,
        )
