import csv
import os
from datetime import datetime, timezone
from pathlib import Path

import yaml

from analyzer_app.logic.common.base_analyzer import BaseAnalyzer
from analyzer_app.logic.github import charts, fetcher, selector


def _load_name_mapping(names_file: str | None) -> dict[str, str]:
    if not names_file:
        return {}
    path = Path(names_file)
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as handle:
        return yaml.safe_load(handle) or {}


def _parse_start_date(date_str: str | None) -> datetime | None:
    if not date_str:
        return None
    return datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)


def _parse_end_date(date_str: str | None) -> datetime | None:
    if not date_str:
        return None
    return datetime.strptime(date_str, "%Y-%m-%d").replace(hour=23, minute=59, second=59, tzinfo=timezone.utc)


class GitHubAnalyzer(BaseAnalyzer):
    def load(self) -> None:
        cfg = self.config["github"]
        self._data = fetcher.fetch_all_issues(
            token=cfg["token"],
            owner=cfg["owner"],
            repo=cfg["repo"],
            start_date=_parse_start_date(cfg.get("start_date")),
            end_date=_parse_end_date(cfg.get("end_date")),
        )

    def process(self) -> None:
        if not self._data:
            self._processed = {}
            return

        mapping = _load_name_mapping(self.config["github"].get("names_file"))

        if mapping:
            for issue in self._data:
                issue["assignees"] = [mapping.get(user, user) for user in issue["assignees"]]

        self._processed = selector.summary_per_user(self._data)

        if mapping:
            self._processed = {mapping.get(user, user): values for user, values in self._processed.items()}

    def export(self) -> None:
        output_dir = self.config["output_dir"]
        os.makedirs(output_dir, exist_ok=True)

        detail_path = os.path.join(output_dir, "issues_detail.csv")
        with open(detail_path, "w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=["issue_number", "title", "assignees", "status", "duration_days"],
            )
            writer.writeheader()
            for issue in self._data:
                writer.writerow(
                    {
                        "issue_number": issue["number"],
                        "title": issue["title"],
                        "assignees": ",".join(issue["assignees"]),
                        "status": issue["status"],
                        "duration_days": round(issue["duration_days"], 2),
                    }
                )

        summary_path = os.path.join(output_dir, "issues_summary_per_user.csv")
        with open(summary_path, "w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=["user", "num_issues", "avg_duration_days", "total_duration_days"],
            )
            writer.writeheader()
            for user, values in self._processed.items():
                writer.writerow({"user": user, **values})

    def chart(self) -> None:
        if not self._processed:
            return

        cfg = self.config["github"]
        chart_cfg = self.config.get("charts", {})
        custom_cfg = self.config.get("chart_customizations", {})
        output_dir = self.config["output_dir"]

        start = cfg.get("start_date", "")
        end = cfg.get("end_date", "")
        suffix = f" [{start} -> {end}]" if (start or end) else ""

        charts.plot_all(
            summary=self._processed,
            output_dir=output_dir,
            title_suffix=suffix,
            save=chart_cfg.get("save", True),
            show=chart_cfg.get("show", False),
            customizations=custom_cfg,
        )
