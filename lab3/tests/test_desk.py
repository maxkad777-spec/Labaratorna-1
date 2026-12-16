import json
import logging
import tempfile
import unittest
from pathlib import Path

from main import OrderFiles, JsonFiles, process
from desk import OrderError, OrderNotFound, make_desk


SAMPLE = dict(owner="Іван", phone="0000000000", age=30,
              brand="Toyota", model="Camry", number="AB1234CD",
              year=2018, problem="Двигун", price="4500.00", type="engine")


class MemoryFiles(OrderFiles):
    """Інша реалізація інтерфейсу: тест працює без диска."""

    def __init__(self, rows):
        self.rows = rows
        self.result = None

    def read(self):
        return self.rows

    def write(self, report):
        self.result = report


class DeskTests(unittest.TestCase):
    def setUp(self):
        self.desk = make_desk(logging.getLogger("test"))

    def test_batch_continues_after_bad_price(self):
        files = MemoryFiles([dict(SAMPLE, price=-1), dict(SAMPLE, completed=True)])
        with self.assertLogs("test", level="WARNING"):
            process(files, self.desk)
        self.assertEqual(files.result["errors"][0]["row"], 1)
        self.assertEqual(len(files.result["orders"]), 1)
        self.assertEqual(files.result["completed_total"], "4500.00")

    def test_same_car_cannot_have_two_active_orders(self):
        self.desk.create(SAMPLE)
        with self.assertRaises(OrderError):
            self.desk.create(dict(SAMPLE, number=" ab 1234 cd "))
        self.assertEqual(len(self.desk.report()["orders"]), 1)
        self.desk.finish(1)
        self.assertEqual(self.desk.create(SAMPLE)["id"], 2)

    def test_unknown_number_does_not_finish_latest_order(self):
        self.desk.create(SAMPLE)
        with self.assertRaises(OrderNotFound):
            self.desk.finish(0)
        self.assertEqual(self.desk.report()["completed_total"], "0.00")

    def test_invalid_records_do_not_create_orders(self):
        files = MemoryFiles([None, {}, dict(SAMPLE, completed="false"), dict(SAMPLE, type="oil")])
        with self.assertLogs("test", level="WARNING"):
            process(files, self.desk)
        self.assertFalse(files.result["orders"])
        self.assertEqual(len(files.result["errors"]), 4)

    def test_unreadable_input_reports_error_in_json(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            for content in [None, "{broken", "{}"]:
                if content is not None:
                    (path / "orders.json").write_text(content, encoding="utf-8")
                with self.assertLogs("test", level="ERROR"):
                    process(JsonFiles(path), self.desk)
                result = json.loads((path / "result.json").read_text(encoding="utf-8"))
                self.assertTrue(result["errors"])
                self.assertEqual(result["orders"], [])
