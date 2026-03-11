"""
analyzer.py — Implementación de BaseAnalyzer para GitHub Issues.

Pipeline (Template Method):
    load()    → descarga issues cerradas + abiertas con github.fetcher
    process() → agrega métricas por usuario con github.selector
    export()  → guarda issues_detail.csv e issues_summary_per_user.csv
    chart()   → genera 3 gráficos con github.charts
"""

import csv
import os
import yaml
from pathlib import Path
from datetime import datetime, timezone

from core.base_analyzer import BaseAnalyzer
from github import fetcher, selector, charts


def _load_name_mapping(names_file: str | None) -> dict[str, str]:
    if not names_file:
        return {}
    path = Path(names_file)
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _parse_start_date(date_str: str | None) -> datetime | None:
    if not date_str:
        return None
    return datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)


def _parse_end_date(date_str: str | None) -> datetime | None:
    if not date_str:
        return None
    return datetime.strptime(date_str, "%Y-%m-%d").replace(
        hour=23, minute=59, second=59, tzinfo=timezone.utc
    )


class GitHubAnalyzer(BaseAnalyzer):
    """
    Analiza issues de un repositorio GitHub y produce:
      - issues_detail.csv              — detalle de cada issue
      - issues_summary_per_user.csv    — métricas agregadas por usuario
      - issues_per_user.png
      - avg_duration_per_user.png
      - total_duration_per_user.png
    """

    def load(self) -> None:
        cfg = self.config["github"]
        start = _parse_start_date(cfg.get("start_date") or None)
        end   = _parse_end_date(cfg.get("end_date") or None)

        print(f"[*] Repositorio : {cfg['owner']}/{cfg['repo']}")
        print(f"[*] Rango fechas: {cfg.get('start_date') or '(sin límite)'}"
              f" → {cfg.get('end_date') or '(sin límite)'}")
        print("[*] Descargando issues (cerradas + abiertas)…")

        self._data = fetcher.fetch_all_issues(
            token=cfg["token"],
            owner=cfg["owner"],
            repo=cfg["repo"],
            start_date=start,
            end_date=end,
        )

        closed = sum(1 for i in self._data if i["status"] == "closed")
        open_  = sum(1 for i in self._data if i["status"] == "open")
        print(f"[+] {closed} cerradas + {open_} abiertas = {len(self._data)} en total.")

    def process(self) -> None:
        if not self._data:
            print("[!] Sin datos para el rango indicado.")
            self._processed = {}
            return

        mapping = _load_name_mapping(self.config["github"].get("names_file"))

        # Renombrar assignees en los issues (afecta al CSV de detalle)
        if mapping:
            for issue in self._data:
                issue["assignees"] = [mapping.get(u, u) for u in issue["assignees"]]

        self._processed = selector.summary_per_user(self._data)

        # Renombrar claves del summary (afecta a CSVs y gráficos)
        if mapping:
            self._processed = {
                mapping.get(user, user): metrics
                for user, metrics in self._processed.items()
            }

    def export(self) -> None:
        output_dir = self.config["output_dir"]
        os.makedirs(output_dir, exist_ok=True)

        # issues_detail.csv
        detail_path = os.path.join(output_dir, "issues_detail.csv")
        with open(detail_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(
                f, fieldnames=["issue_number", "title", "assignees", "status", "duration_days"]
            )
            writer.writeheader()
            for issue in self._data:
                writer.writerow({
                    "issue_number":  issue["number"],
                    "title":         issue["title"],
                    "assignees":     ",".join(issue["assignees"]),
                    "status":        issue["status"],
                    "duration_days": round(issue["duration_days"], 2),
                })

        # issues_summary_per_user.csv
        summary_path = os.path.join(output_dir, "issues_summary_per_user.csv")
        with open(summary_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(
                f, fieldnames=["user", "num_issues", "avg_duration_days", "total_duration_days"]
            )
            writer.writeheader()
            for user, metrics in self._processed.items():
                writer.writerow({"user": user, **metrics})

        print(f"[i] CSVs guardados en '{output_dir}/'")

    def chart(self) -> None:
        if not self._processed:
            return

        cfg = self.config["github"]
        chart_cfg = self.config.get("charts", {})
        output_dir = self.config["output_dir"]

        start = cfg.get("start_date", "")
        end   = cfg.get("end_date", "")
        title_suffix = f" [{start} → {end}]" if (start or end) else ""

        paths = charts.plot_all(
            summary=self._processed,
            output_dir=output_dir,
            title_suffix=title_suffix,
            save=chart_cfg.get("save", True),
            show=chart_cfg.get("show", False),
        )
        for path in paths:
            print(f"[+] Gráfico guardado: {path}")
