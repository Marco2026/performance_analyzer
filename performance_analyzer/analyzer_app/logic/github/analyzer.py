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


def _normalize_name_mapping(raw: dict | None) -> dict[str, str]:
    if not isinstance(raw, dict):
        return {}
    return {str(key): str(value) for key, value in raw.items()}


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
            self._processed = {"time": {}, "story_points": {}}
            return

        cfg = self.config["github"]
        mapping = _normalize_name_mapping(cfg.get("names_map"))
        if not mapping:
            mapping = _load_name_mapping(cfg.get("names_file"))

        if mapping:
            for issue in self._data:
                issue["assignees"] = [mapping.get(user, user) for user in issue["assignees"]]

        time_summary = selector.summary_per_user(self._data)
        story_points_summary = selector.story_points_per_user(self._data)

        if mapping:
            time_summary = {mapping.get(user, user): values for user, values in time_summary.items()}
            story_points_summary = {
                mapping.get(user, user): values for user, values in story_points_summary.items()
            }

        self._processed = {
            "time": time_summary,
            "story_points": story_points_summary,
        }

    def export(self) -> None:
        output_dir = self.config["output_dir"]
        os.makedirs(output_dir, exist_ok=True)

        detail_path = os.path.join(output_dir, "issues_detail.csv")
        with open(detail_path, "w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=["issue_number", "title", "assignees", "status", "story_points", "duration_days"],
            )
            writer.writeheader()
            for issue in self._data:
                writer.writerow(
                    {
                        "issue_number": issue["number"],
                        "title": issue["title"],
                        "assignees": ",".join(issue["assignees"]),
                        "status": issue["status"],
                        "story_points": issue.get("story_points", ""),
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
            for user, values in self._processed["time"].items():
                writer.writerow({"user": user, **values})

        story_summary_path = os.path.join(output_dir, "issues_story_points_summary_per_user.csv")
        with open(story_summary_path, "w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=["user", "assigned_story_points", "completed_story_points"],
            )
            writer.writeheader()
            for user, values in self._processed["story_points"].items():
                writer.writerow({"user": user, **values})

    def chart(self) -> None:
        if not self._processed or (not self._processed["time"] and not self._processed["story_points"]):
            return

        cfg = self.config["github"]
        chart_cfg = self.config.get("charts", {})
        custom_cfg = self.config.get("chart_customizations", {})
        output_dir = self.config["output_dir"]

        start = cfg.get("start_date", "")
        end = cfg.get("end_date", "")
        suffix = f" [{start} -> {end}]" if (start or end) else ""

        charts.plot_all(
            summary=self._processed["time"],
            story_points_summary=self._processed["story_points"],
            output_dir=output_dir,
            title_suffix=suffix,
            save=chart_cfg.get("save", True),
            show=chart_cfg.get("show", False),
            customizations=custom_cfg,
            theme=self.theme,
        )
