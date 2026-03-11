"""
analyzer.py — Implementación de BaseAnalyzer para Clockify.

Pipeline (Template Method):
    load()    → carga y prepara el CSV con clockify.loader
    process() → los datos ya están preparados en load() (pass-through)
    export()  → guarda clockify_hours_per_user.csv en output_dir
    chart()   → genera horas totales + media semanal con clockify.charts
"""

import os

from core.base_analyzer import BaseAnalyzer
from clockify import loader, charts


class ClockifyAnalyzer(BaseAnalyzer):
    """
    Analiza un CSV de Clockify y produce:
      - clockify_hours_per_user.csv  — horas totales por miembro
      - clockify_total_hours.png     — gráfico de horas acumuladas
      - clockify_weekly_avg.png      — gráfico de media semanal
    """

    def load(self) -> None:
        cfg = self.config["clockify"]
        print(f"[*] Cargando CSV: {cfg['csv_path']}")
        self._data = loader.load_and_prepare(
            csv_path=cfg["csv_path"],
            names_file=cfg.get("names_file"),
        )
        print(f"[+] {len(self._data)} miembros encontrados.")

    def process(self) -> None:
        # El loader ya entrega los datos agregados y ordenados
        self._processed = self._data

    def export(self) -> None:
        output_dir = self.config["output_dir"]
        os.makedirs(output_dir, exist_ok=True)
        out_path = os.path.join(output_dir, "clockify_hours_per_user.csv")
        self._processed.to_csv(out_path, index=False)
        print(f"[i] CSV guardado: {out_path}")

    def chart(self) -> None:
        cfg = self.config["clockify"]
        chart_cfg = self.config.get("charts", {})
        output_dir = self.config["output_dir"]

        weeks = cfg.get("weeks", 1)
        raw_thresholds = cfg.get("thresholds", {})
        ideal_pw = raw_thresholds.get("ideal_hours_per_week")
        min_pw = raw_thresholds.get("min_hours_per_week")

        total_thresholds = {
            "ideal": ideal_pw * weeks if ideal_pw is not None else None,
            "min":   min_pw  * weeks if min_pw  is not None else None,
        }
        weekly_thresholds = {
            "ideal": ideal_pw,
            "min":   min_pw,
        }

        save = chart_cfg.get("save", True)
        show = chart_cfg.get("show", False)

        paths = []

        p = charts.plot_total_hours(
            df=self._processed,
            thresholds=total_thresholds,
            output_dir=output_dir,
            save=save,
            show=show,
        )
        if p:
            paths.append(p)

        p = charts.plot_weekly_avg(
            df=self._processed,
            weeks=weeks,
            thresholds=weekly_thresholds,
            output_dir=output_dir,
            save=save,
            show=show,
        )
        if p:
            paths.append(p)

        for path in paths:
            print(f"[+] Gráfico guardado: {path}")
