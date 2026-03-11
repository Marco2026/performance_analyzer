"""
base_analyzer.py — Clase base abstracta para todos los analizadores.

Patrón Template Method: run() define el esqueleto del pipeline;
las subclases implementan cada paso concreto.
"""

from abc import ABC, abstractmethod


class BaseAnalyzer(ABC):
    """
    Define el pipeline de análisis en cuatro pasos ordenados:
        load()    → carga datos brutos
        process() → transforma y agrega
        export()  → persiste resultados en disco
        chart()   → genera gráficos

    Las subclases implementan los cuatro métodos abstractos.
    run() los ejecuta en orden y no debe sobreescribirse.
    """

    def __init__(self, config: dict) -> None:
        self.config = config
        self._data = None        # datos brutos tras load()
        self._processed = None  # datos procesados tras process()

    @abstractmethod
    def load(self) -> None:
        """Carga los datos en crudo en self._data."""

    @abstractmethod
    def process(self) -> None:
        """Transforma self._data y guarda el resultado en self._processed."""

    @abstractmethod
    def export(self) -> None:
        """Persiste self._processed en disco (CSV, JSON, etc.)."""

    @abstractmethod
    def chart(self) -> None:
        """Genera y/o guarda gráficos a partir de self._processed."""

    def run(self) -> None:
        """Ejecuta el pipeline completo: load → process → export → chart."""
        self.load()
        self.process()
        self.export()
        self.chart()
