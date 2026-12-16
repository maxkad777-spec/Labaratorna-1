"""Навчальний автосервіс: чотири базові принципи ООП. Python 3.10+."""

from __future__ import annotations

from abc import ABC, abstractmethod
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from math import isfinite


def money(value) -> Decimal:
    """Перевіряє суму та округлює до копійок без використання float."""
    try:
        amount = Decimal(str(value))
        if not amount.is_finite() or amount < 0:
            raise ValueError
        return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError):
        raise ValueError("Ціна має бути скінченним невід'ємним числом.") from None


def text(value: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Текстове поле не може бути порожнім.")
    return value.strip()


class Car:
    def __init__(self, brand: str, model: str, year: int, number: str):
        if type(year) is not int or year <= 0:
            raise ValueError("Рік має бути додатним цілим числом.")
        self.brand = text(brand)
        self.model = text(model)
        self.year = year
        self.number = text(number)
        self.__is_repaired = True
        self.__active_order = None

    # Інкапсуляція: стан доступний для читання через property.
    @property
    def is_repaired(self) -> bool:
        return self.__is_repaired

    def _begin_repair(self, order: RepairOrder):
        if self.__active_order is not None:
            raise ValueError("Для автомобіля вже є незавершене замовлення.")
        self.__active_order = order
        self.__is_repaired = False

    def _finish_repair(self, order: RepairOrder):
        if self.__active_order is not order:
            raise ValueError("Це замовлення не відповідає поточному ремонту.")
        self.__active_order = None
        self.__is_repaired = True

    def get_info(self) -> str:
        return f"{self.brand} {self.model}, {self.year}, {self.number}"


class ElectricCar(Car):
    """Наслідування: електромобіль отримує поля та поведінку Car."""

    def __init__(self, brand, model, year, number, battery_capacity):
        super().__init__(brand, model, year, number)
        try:
            capacity = float(battery_capacity)
        except (TypeError, ValueError, OverflowError):
            raise ValueError("Місткість акумулятора має бути додатним числом.") from None
        if isinstance(battery_capacity, bool) or not isfinite(capacity) or capacity <= 0:
            raise ValueError("Місткість акумулятора має бути додатним числом.")
        self.__battery_capacity = capacity

    @property
    def battery_capacity(self) -> float:
        return self.__battery_capacity

    # Поліморфізм: однойменний метод повертає опис саме електромобіля.
    def get_info(self) -> str:
        return f"{super().get_info()}, акумулятор {self.battery_capacity:.2f} кВт·год"


class Owner:
    def __init__(self, name: str, phone: str, age: int):
        if type(age) is not int or age <= 0:
            raise ValueError("Вік має бути додатним цілим числом.")
        self.name = text(name)
        self.phone = text(phone)
        self.age = age
        self.__cars = []

    @property
    def cars(self) -> tuple[Car, ...]:
        # Незмінний знімок списку: зовнішній код не зможе виконати cars.clear().
        return tuple(self.__cars)

    def add_car(self, car: Car):
        if not isinstance(car, Car):
            raise TypeError("Очікується автомобіль Car або його нащадок.")
        if car in self.__cars:
            raise ValueError("Цей автомобіль уже додано власнику.")
        self.__cars.append(car)


class Mechanic(ABC):
    """Абстракція: спільна основа майстрів із різними спеціалізаціями."""

    def __init__(self, name: str, specialization: str, experience: int):
        if type(experience) is not int or experience < 0:
            raise ValueError("Стаж має бути невід'ємним цілим числом.")
        self.name = text(name)
        self.specialization = text(specialization)
        self.experience = experience
        self.__orders = []

    @property
    def orders(self) -> tuple[RepairOrder, ...]:
        return tuple(self.__orders)

    @abstractmethod
    def can_repair(self, order: RepairOrder) -> bool:
        """Кожен конкретний майстер визначає, які роботи він виконує."""
        pass

    def _remember_order(self, order: RepairOrder):
        self.__orders.append(order)

    def take_order(self, order: RepairOrder):
        order.start(self)

    def finish_order(self, order: RepairOrder):
        order.complete(self)

    def get_info(self) -> str:
        return f"{self.name}: {self.specialization}, стаж {self.experience} р."


class EngineMechanic(Mechanic):
    def __init__(self, name: str, experience: int):
        super().__init__(name, "Двигуни", experience)

    def can_repair(self, order: RepairOrder) -> bool:
        return order.repair_type == RepairOrder.ENGINE


class Electrician(Mechanic):
    def __init__(self, name: str, experience: int):
        super().__init__(name, "Електрика", experience)

    def can_repair(self, order: RepairOrder) -> bool:
        return order.repair_type == RepairOrder.ELECTRICAL


class RepairOrder:
    ENGINE = "engine"
    ELECTRICAL = "electrical"
    CREATED = "Створено"
    IN_PROGRESS = "В роботі"
    COMPLETED = "Завершено"

    def __init__(self, car, owner, problem, price, repair_type=ENGINE):
        if not isinstance(car, Car) or not isinstance(owner, Owner):
            raise TypeError("Замовлення потребує автомобіля та власника.")
        if car not in owner.cars:
            raise ValueError("Спочатку додайте автомобіль цьому власнику.")
        if repair_type not in (self.ENGINE, self.ELECTRICAL):
            raise ValueError("Невідомий тип ремонту.")
        self.__car = car
        self.__owner = owner
        self.problem = text(problem)
        self.__price = money(price)
        self.__repair_type = repair_type
        self.__status = self.CREATED
        self.__mechanic = None
        self.__service = None

    @property
    def car(self) -> Car:
        return self.__car

    @property
    def owner(self) -> Owner:
        return self.__owner

    @property
    def price(self) -> Decimal:
        return self.__price

    @property
    def repair_type(self) -> str:
        return self.__repair_type

    @property
    def status(self) -> str:
        return self.__status

    @property
    def mechanic(self) -> Mechanic | None:
        return self.__mechanic

    def _register(self, service: ServiceStation):
        if self.__service is not None:
            raise ValueError("Замовлення вже зареєстровано в автосервісі.")
        self.car._begin_repair(self)
        self.__service = service

    def start(self, mechanic: Mechanic):
        # Усі перевірки виконуються до зміни стану об'єктів.
        if self.__service is None:
            raise ValueError("Спочатку зареєструйте замовлення в автосервісі.")
        if self.status != self.CREATED:
            raise ValueError("У роботу можна взяти лише нове замовлення.")
        if mechanic not in self.__service.mechanics:
            raise ValueError("Цей механік не працює в даному автосервісі.")
        if not mechanic.can_repair(self):
            raise ValueError("Спеціалізація механіка не відповідає ремонту.")
        self.__mechanic = mechanic
        self.__status = self.IN_PROGRESS
        mechanic._remember_order(self)

    def complete(self, mechanic: Mechanic):
        if self.status != self.IN_PROGRESS:
            raise ValueError("Завершити можна лише замовлення в роботі.")
        if mechanic is not self.mechanic:
            raise ValueError("Завершити ремонт може лише призначений механік.")
        self.car._finish_repair(self)
        self.__status = self.COMPLETED

    def get_info(self) -> str:
        master = self.mechanic.name if self.mechanic else "не призначено"
        return (
            f"{self.car.brand} {self.car.model}: {self.problem}; "
            f"{self.price:.2f} грн; {self.status}; механік: {master}"
        )


class ServiceStation:
    def __init__(self, name: str, address: str):
        self.name = text(name)
        self.address = text(address)
        self.__mechanics = []
        self.__orders = []

    @property
    def mechanics(self) -> tuple[Mechanic, ...]:
        return tuple(self.__mechanics)

    @property
    def orders(self) -> tuple[RepairOrder, ...]:
        return tuple(self.__orders)

    @property
    def completed_total(self) -> Decimal:
        """Вартість завершених робіт; облік оплат у прикладі не ведеться."""
        return sum(
            (order.price for order in self.__orders
             if order.status == RepairOrder.COMPLETED),
            Decimal("0.00"),
        )

    def add_mechanic(self, mechanic: Mechanic):
        if not isinstance(mechanic, Mechanic):
            raise TypeError("Очікується конкретний нащадок Mechanic.")
        if mechanic in self.__mechanics:
            raise ValueError("Цей механік уже працює в автосервісі.")
        self.__mechanics.append(mechanic)

    def add_order(self, order: RepairOrder):
        if not isinstance(order, RepairOrder):
            raise TypeError("Очікується замовлення RepairOrder.")
        order._register(self)
        self.__orders.append(order)

    def assign_order(self, order: RepairOrder) -> Mechanic:
        if order not in self.__orders:
            raise ValueError("Замовлення не зареєстроване в цьому автосервісі.")
        if order.status != RepairOrder.CREATED:
            raise ValueError("Механіка можна призначити лише новому замовленню.")
        for mechanic in self.__mechanics:
            # Поліморфізм: однаковий виклик, різна реалізація can_repair().
            if mechanic.can_repair(order):
                mechanic.take_order(order)
                return mechanic
        raise ValueError("У сервісі немає механіка потрібної спеціалізації.")

    def show_orders(self):
        print(f"\nЗамовлення автосервісу «{self.name}»:")
        for order in self.__orders:
            print(f"  {order.get_info()}")


def main():
    owner = Owner("Іван", "0971234567", 30)
    car = Car("Toyota", "Camry", 2018, "AB1234CD")
    electric_car = ElectricCar("Nissan", "Leaf", 2020, "AB5678CD", 40)
    for vehicle in (car, electric_car):
        owner.add_car(vehicle)
        print(vehicle.get_info())  # Дві різні реалізації get_info().

    service = ServiceStation("AutoFix", "м. Вінниця")
    engine_mechanic = EngineMechanic("Олег", 7)
    electrician = Electrician("Ірина", 5)
    for mechanic in (engine_mechanic, electrician):
        service.add_mechanic(mechanic)

    engine_order = RepairOrder(car, owner, "Проблема з двигуном", 4500)
    electrical_order = RepairOrder(
        electric_car, owner, "Несправність зарядного порту", 2800,
        RepairOrder.ELECTRICAL,
    )
    for order in (engine_order, electrical_order):
        service.add_order(order)
    service.show_orders()

    print("\nПриклад перевірки спеціалізації:")
    try:
        electrician.take_order(engine_order)
    except ValueError as error:
        print(f"  Відмова: {error}")

    print("\nАвтоматичний підбір механіків:")
    for order in service.orders:
        mechanic = service.assign_order(order)
        print(f"  {order.car.brand} → {mechanic.get_info()}")
    service.show_orders()

    print("\nЗавершення ремонту:")
    engine_mechanic.finish_order(engine_order)
    electrician.finish_order(electrical_order)
    service.show_orders()
    print(f"Вартість завершених робіт: {service.completed_total:.2f} грн")
    for vehicle in owner.cars:
        print(f"{vehicle.brand}: ремонт завершено — {vehicle.is_repaired}")


if __name__ == "__main__":
    main()
