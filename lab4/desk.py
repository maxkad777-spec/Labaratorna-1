"""Спільні правила для файлу та вебінтерфейсу."""
import logging
from datetime import date
from decimal import Decimal

from models import Car, Owner, EngineMechanic, Electrician, RepairOrder, ServiceStation, text


class OrderError(ValueError):
    """Помилкові дані або недопустима дія над замовленням."""


class OrderNotFound(OrderError):
    pass


def describe(number, order):
    """Повертаємо лише прості значення, які можна записати у JSON."""
    return {
        "id": number,
        "car": f"{order.car.brand} {order.car.model}",
        "number": order.car.number,
        "problem": order.problem,
        "type": order.repair_type,
        "price": str(order.price),
        "mechanic": order.mechanic.name,
        "status": order.status,
    }


class RepairDesk:
    def __init__(self, station: ServiceStation, logger: logging.Logger):
        # Обидві залежності отримали ззовні.
        self.station = station
        self.logger = logger

    def create(self, data):
        if not isinstance(data, dict):
            raise OrderError("Заявка має бути об’єктом JSON.")
        try:
            plate = "".join(text(data["number"]).upper().split())
            if type(data["year"]) is not int or not 1886 <= data["year"] <= date.today().year + 1:
                raise ValueError("Перевірте рік випуску автомобіля.")
            if type(data["age"]) is not int or not 1 <= data["age"] <= 120:
                raise ValueError("Вкажіть вік власника від 1 до 120 років.")
            owner = Owner(data["owner"], data["phone"], data["age"])
            car = Car(data["brand"], data["model"], data["year"], plate)
            owner.add_car(car)
            order = RepairOrder(car, owner, data["problem"], data["price"], data["type"])
            if order.price > Decimal("9999999.99"):
                raise ValueError("Ціна перевищує ліміт 9 999 999,99 грн.")
        except KeyError as exc:
            raise OrderError(f"Бракує поля: {exc.args[0]}.") from exc
        except (ValueError, TypeError) as exc:
            raise OrderError(str(exc)) from exc

        # Два запити створять різні об’єкти Car навіть для одного номера.
        for previous in self.station.orders:
            if previous.car.number == plate and previous.status != RepairOrder.COMPLETED:
                raise OrderError("Для цього номера вже є активний ремонт.")
        if not any(master.can_repair(order) for master in self.station.mechanics):
            raise OrderError("Немає механіка потрібної спеціалізації.")
        self.station.add_order(order)
        master = self.station.assign_order(order)
        number = len(self.station.orders)
        self.logger.info("Заявка %d: призначено майстра %s.", number, master.name)
        return describe(number, order)

    def finish(self, number):
        orders = self.station.orders
        if type(number) is not int or not 1 <= number <= len(orders):
            raise OrderNotFound("Замовлення не знайдено.")
        order = orders[number - 1]
        try:
            order.mechanic.finish_order(order)
        except ValueError as exc:
            raise OrderError(str(exc)) from exc
        self.logger.info("Заявка %d: ремонт завершено.", number)
        return describe(number, order)

    def report(self):
        return {
            "orders": [describe(i, order) for i, order in enumerate(self.station.orders, 1)],
            "completed_total": str(self.station.completed_total),
        }


def make_desk(logger):
    station = ServiceStation("AutoFix", "м. Вінниця")
    station.add_mechanic(EngineMechanic("Олег", 7))
    station.add_mechanic(Electrician("Ірина", 5))
    return RepairDesk(station, logger)
