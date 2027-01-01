from abc import ABC, abstractmethod
from pathlib import Path

import config
from models.alert import Alert


class INotificationService(ABC):
    @abstractmethod
    def send(self, alert: Alert) -> None:
        """Deliver one alert."""


class ConsoleNotificationService(INotificationService):
    def send(self, alert: Alert) -> None:
        print(f"[ALERT] {alert.message}")


class FileNotificationService(INotificationService):
    def __init__(self, path: Path | None = None) -> None:
        self._path = path or Path(config.DATA_DIR) / config.ALERT_LOG_FILE

    def send(self, alert: Alert) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self._path.open("a", encoding="utf-8") as file:
            file.write(
                f"{alert.alert_type.value} | {alert.entity} | {alert.message}\n")


class EmailSimulationService(INotificationService):
    def send(self, alert: Alert) -> None:
        print("--- Simulated email ---")
        print("To: it-admin@company.example")
        print(f"Subject: {alert.alert_type.value}: {alert.entity}")
        print(alert.message)
        print("-----------------------")


class MultiChannelNotificationService(INotificationService):
    def __init__(self, channels: list[INotificationService]) -> None:
        self._channels = channels

    def send(self, alert: Alert) -> None:
        for channel in self._channels:
            channel.send(alert)
