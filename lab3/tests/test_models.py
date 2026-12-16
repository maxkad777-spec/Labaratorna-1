"""Перевірки поведінки автосервісу: запускати з кореня проєкту."""

import contextlib
import importlib.util
import io
from decimal import Decimal
from pathlib import Path
import unittest

from models import (
    Car, ElectricCar, Electrician, EngineMechanic, Mechanic,
    Owner, RepairOrder, ServiceStation,
)


class AutoServiceTests(unittest.TestCase):
    def setUp(self):
        self.owner = Owner("Іван", "0971234567", 30)
        self.car = Car("Toyota", "Camry", 2018, "AB1234CD")
        self.owner.add_car(self.car)
        self.engine = EngineMechanic("Олег", 7)
        self.electrician = Electrician("Ірина", 5)
        self.service = ServiceStation("AutoFix", "Вінниця")
        self.service.add_mechanic(self.engine)
        self.service.add_mechanic(self.electrician)

    def new_order(self, **changes):
        arguments = dict(
            car=self.car, owner=self.owner, problem="Двигун", price=4500,
            repair_type=RepairOrder.ENGINE,
        )
        arguments.update(changes)
        return RepairOrder(**arguments)

    def test_complete_workflow_and_total(self):
        order = self.new_order()
        self.assertTrue(self.car.is_repaired)
        self.service.add_order(order)
        self.assertFalse(self.car.is_repaired)
        self.assertEqual(self.service.completed_total, Decimal("0.00"))
        assigned = self.service.assign_order(order)
        self.assertIs(assigned, self.engine)
        self.assertEqual(order.status, RepairOrder.IN_PROGRESS)
        self.assertEqual(assigned.orders, (order,))
        assigned.finish_order(order)
        self.assertEqual(order.status, RepairOrder.COMPLETED)
        self.assertTrue(self.car.is_repaired)
        self.assertEqual(self.service.completed_total, Decimal("4500.00"))

    def test_abstract_mechanic_requires_a_concrete_specialization(self):
        with self.assertRaises(TypeError):
            Mechanic("Майстер", "Будь-яка", 1)

    def test_polymorphic_selection_of_electrician(self):
        order = self.new_order(repair_type=RepairOrder.ELECTRICAL)
        self.service.add_order(order)
        assigned = self.service.assign_order(order)
        self.assertIs(assigned, self.electrician)
        self.assertEqual(self.engine.orders, ())

    def test_wrong_specialization_keeps_order_unchanged(self):
        order = self.new_order()
        self.service.add_order(order)
        with self.assertRaises(ValueError):
            self.electrician.take_order(order)
        self.assertEqual(order.status, RepairOrder.CREATED)
        self.assertIsNone(order.mechanic)
        self.assertEqual(self.electrician.orders, ())
        self.assertFalse(self.car.is_repaired)

    def test_no_suitable_mechanic_keeps_order_waiting(self):
        station = ServiceStation("Двигуни", "Вінниця")
        station.add_mechanic(self.engine)
        order = self.new_order(repair_type=RepairOrder.ELECTRICAL)
        station.add_order(order)
        with self.assertRaises(ValueError):
            station.assign_order(order)
        self.assertEqual(order.status, RepairOrder.CREATED)
        self.assertIsNone(order.mechanic)

    def test_cannot_start_unregistered_order(self):
        order = self.new_order()
        with self.assertRaises(ValueError):
            self.engine.take_order(order)
        self.assertTrue(self.car.is_repaired)
        self.assertEqual(self.engine.orders, ())

    def test_mechanic_must_belong_to_station(self):
        outsider = EngineMechanic("Інший майстер", 3)
        order = self.new_order()
        self.service.add_order(order)
        with self.assertRaises(ValueError):
            outsider.take_order(order)
        self.assertIsNone(order.mechanic)
        self.assertEqual(outsider.orders, ())

    def test_only_assigned_mechanic_can_complete_order(self):
        other = EngineMechanic("Петро", 4)
        self.service.add_mechanic(other)
        order = self.new_order()
        self.service.add_order(order)
        self.engine.take_order(order)
        with self.assertRaises(ValueError):
            other.finish_order(order)
        self.assertEqual(order.status, RepairOrder.IN_PROGRESS)
        self.assertFalse(self.car.is_repaired)

    def test_forbidden_transitions_do_not_duplicate_work_or_total(self):
        order = self.new_order()
        self.service.add_order(order)
        with self.assertRaises(ValueError):
            self.engine.finish_order(order)
        self.engine.take_order(order)
        with self.assertRaises(ValueError):
            self.engine.take_order(order)
        self.assertEqual(self.engine.orders, (order,))
        self.engine.finish_order(order)
        with self.assertRaises(ValueError):
            self.engine.finish_order(order)
        with self.assertRaises(ValueError):
            self.service.assign_order(order)
        self.assertEqual(self.service.completed_total, Decimal("4500.00"))

    def test_single_active_order_per_car_and_later_repeat_visit(self):
        first = self.new_order()
        second = self.new_order(price=500)
        self.service.add_order(first)
        with self.assertRaises(ValueError):
            self.service.add_order(second)
        self.assertEqual(self.service.orders, (first,))
        self.engine.take_order(first)
        self.engine.finish_order(first)
        self.service.add_order(second)
        self.assertFalse(self.car.is_repaired)
        self.engine.take_order(second)
        self.engine.finish_order(second)
        self.assertEqual(self.service.completed_total, Decimal("5000.00"))

    def test_order_cannot_be_registered_twice_or_in_two_stations(self):
        order = self.new_order()
        other = ServiceStation("Інший", "Вінниця")
        self.service.add_order(order)
        with self.assertRaises(ValueError):
            self.service.add_order(order)
        with self.assertRaises(ValueError):
            other.add_order(order)
        self.assertEqual(self.service.orders, (order,))
        self.assertEqual(other.orders, ())

    def test_order_must_reference_owners_registered_car(self):
        stranger = Owner("Петро", "0500000000", 25)
        with self.assertRaises(ValueError):
            self.new_order(owner=stranger)

    def test_invalid_prices_and_half_up_rounding(self):
        for invalid in (-1, "NaN", "Infinity", "-Infinity", "abc", True, "1e999"):
            with self.subTest(price=invalid), self.assertRaises(ValueError):
                self.new_order(price=invalid)
        self.assertEqual(self.new_order(price="100.005").price, Decimal("100.01"))
        self.assertEqual(self.new_order(price=0).price, Decimal("0.00"))

    def test_repair_type_and_car_description_are_independent(self):
        electric_car = ElectricCar("Nissan", "Leaf", 2020, "AB5678CD", 40)
        self.owner.add_car(electric_car)
        order = self.new_order(car=electric_car, repair_type=RepairOrder.ELECTRICAL)
        self.service.add_order(order)
        self.assertIs(self.service.assign_order(order), self.electrician)
        descriptions = [vehicle.get_info() for vehicle in self.owner.cars]
        self.assertNotIn("акумулятор", descriptions[0])
        self.assertIn("40.00 кВт·год", descriptions[1])
        with self.assertRaises(ValueError):
            self.new_order(repair_type="невідомий")

    def test_read_only_state_and_collection_snapshots(self):
        order = self.new_order()
        for obj, field, value in (
            (order, "status", RepairOrder.COMPLETED),
            (order, "price", Decimal("-1")),
            (order, "car", Car("Ford", "Focus", 2010, "AA0000AA")),
            (self.car, "is_repaired", False),
        ):
            with self.subTest(field=field), self.assertRaises(AttributeError):
                setattr(obj, field, value)
        snapshot = self.owner.cars
        snapshot += (Car("Honda", "Civic", 2015, "AA1111AA"),)
        self.assertEqual(self.owner.cars, (self.car,))
        with self.assertRaises(ValueError):
            self.owner.add_car(self.car)
        with self.assertRaises(ValueError):
            self.service.add_mechanic(self.engine)

    def test_invalid_battery_capacity(self):
        for invalid in (0, -1, "NaN", "Infinity", "порожньо", True):
            with self.subTest(capacity=invalid), self.assertRaises(ValueError):
                ElectricCar("Nissan", "Leaf", 2020, "AB5678CD", invalid)

    def test_import_does_not_start_simulation(self):
        path = Path(__file__).resolve().parents[1] / "models.py"
        spec = importlib.util.spec_from_file_location("autoservice_import_check", path)
        module = importlib.util.module_from_spec(spec)
        with contextlib.redirect_stdout(io.StringIO()) as captured:
            spec.loader.exec_module(module)
        self.assertEqual(captured.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
