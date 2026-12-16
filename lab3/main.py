"""Лабораторна №3. Запуск: python main.py"""
import json
import logging
from abc import ABC, abstractmethod
from pathlib import Path

from desk import OrderError, RepairDesk, make_desk

HERE = Path(__file__).resolve().parent


class OrderFiles(ABC):
    """Інтерфейс: звідки отримати заявки й куди записати результат."""

    @abstractmethod
    def read(self) -> list:
        pass

    @abstractmethod
    def write(self, report: dict) -> None:
        pass


class JsonFiles(OrderFiles):
    def __init__(self, folder: Path):
        self.folder = folder

    def read(self):
        source = self.folder / "orders.json"
        rows = json.loads(source.read_text(encoding="utf-8-sig"))
        if not isinstance(rows, list):
            raise ValueError("У файлі orders.json очікується список заявок.")
        return rows

    def write(self, report):
        result = self.folder / "result.json"
        data = json.dumps(report, ensure_ascii=False, indent=2)
        result.write_text(data + "\n", encoding="utf-8")


def process(files: OrderFiles, desk: RepairDesk):
    # Dependency Injection: замість жорсткої прив’язки до JsonFiles
    # отримуємо об’єкт, який уміє виконувати read() та write().
    errors = []
    try:
        rows = files.read()
    except (OSError, ValueError) as exc:
        desk.logger.error("Не вдалося прочитати заявки: %s", exc)
        rows = []
        errors.append({"row": None, "message": f"Помилка читання: {exc}"})

    for index, row in enumerate(rows, 1):
        try:
            done = row.get("completed", False) if isinstance(row, dict) else False
            if type(done) is not bool:
                raise OrderError("Поле completed має бути true або false.")
            result = desk.create(row)
            if done:
                desk.finish(result["id"])
        except OrderError as exc:
            desk.logger.warning("Заявка у рядку %d: %s", index, exc)
            errors.append({"row": index, "message": str(exc)})
    report = desk.report()
    report["errors"] = errors
    files.write(report)
    return report


def main():
    try:
        logging.basicConfig(
            filename=HERE / "service.log", encoding="utf-8", level=logging.INFO,
            format="%(asctime)s %(levelname)s %(message)s",
        )
    except OSError as exc:
        raise SystemExit(f"Не вдалося відкрити журнал: {exc}") from exc

    logger = logging.getLogger("autofix")
    try:
        process(JsonFiles(HERE), make_desk(logger))
    except OSError as exc:
        logger.error("Не вдалося записати звіт: %s", exc)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
