from abc import ABC, abstractmethod


class BaseAnalyzer(ABC):
    def __init__(self, config: dict) -> None:
        self.config = config
        self.theme = config.get("chart_theme", {})
        self._data = None
        self._processed = None

    @abstractmethod
    def load(self) -> None:
        pass

    @abstractmethod
    def process(self) -> None:
        pass

    @abstractmethod
    def export(self) -> None:
        pass

    @abstractmethod
    def chart(self) -> None:
        pass

    def run(self) -> None:
        self.load()
        self.process()
        self.export()
        self.chart()
