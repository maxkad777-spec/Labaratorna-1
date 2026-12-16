"""Запуск у папці lab4: python -m uvicorn web:app --reload"""
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from threading import Lock
from typing import Literal

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from desk import OrderError, OrderNotFound, RepairDesk, make_desk

HERE = Path(__file__).resolve().parent
STATIC = HERE / "static"
app = FastAPI(title="AutoFix")
app.mount("/static", StaticFiles(directory=STATIC), name="static")

logger = logging.getLogger("autofix.web")
logger.setLevel(logging.INFO)
if not logger.handlers:
    handler = RotatingFileHandler(HERE / "web.log", maxBytes=500000, backupCount=2,
                                  encoding="utf-8", delay=True)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)

# Один екземпляр на весь час роботи сервера, спільний для запитів.
workshop = make_desk(logger)
lock = Lock()


def get_desk() -> RepairDesk:
    return workshop


class NewOrder(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid", strict=True)
    owner: str = Field(min_length=1, max_length=60)
    phone: str = Field(pattern=r"^\+?[0-9]{10,15}$")
    age: int = Field(ge=1, le=120)
    brand: str = Field(min_length=1, max_length=40)
    model: str = Field(min_length=1, max_length=40)
    number: str = Field(min_length=2, max_length=16)
    year: int
    problem: str = Field(min_length=1, max_length=300)
    type: Literal["engine", "electrical"]
    # Рядок зберігає десяткові знаки під час передавання через JSON.
    price: str = Field(pattern=r"^[0-9]{1,7}(\.[0-9]{1,2})?$")


@app.exception_handler(RequestValidationError)
async def bad_input(request: Request, exc: RequestValidationError):
    labels = {"owner": "ім’я", "phone": "телефон", "age": "вік", "type": "тип ремонту",
              "brand": "марка", "model": "модель", "number": "номер",
              "year": "рік", "problem": "опис", "price": "вартість"}
    field = labels.get(exc.errors()[0]["loc"][-1], "дані запиту")
    logger.warning("Некоректні дані: %s", field)
    return JSONResponse(status_code=422, content={"detail": f"Перевірте поле: {field}."})


@app.exception_handler(OrderError)
async def order_error(request: Request, exc: OrderError):
    status = 404 if isinstance(exc, OrderNotFound) else 400
    logger.warning("Відмова %s: %s", status, exc)
    return JSONResponse(status_code=status, content={"detail": str(exc)})


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/api/orders")
def list_orders(desk: RepairDesk = Depends(get_desk)):
    with lock:
        return desk.report()


@app.post("/api/orders", status_code=201)
def create_order(order: NewOrder, desk: RepairDesk = Depends(get_desk)):
    with lock:
        return desk.create(order.model_dump())


@app.post("/api/orders/{order_id}/finish")
def finish_order(order_id: int, desk: RepairDesk = Depends(get_desk)):
    with lock:
        return desk.finish(order_id)
