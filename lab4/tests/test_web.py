import logging
import unittest
from fastapi.testclient import TestClient
from desk import make_desk
from web import app, get_desk


class ApiTests(unittest.TestCase):
    def setUp(self):
        # Новий сервіс на кожен тест: попередні заявки не впливають на результат.
        desk = make_desk(logging.getLogger("test"))
        app.dependency_overrides[get_desk] = lambda: desk
        self.addCleanup(app.dependency_overrides.clear)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.row = dict(owner="Марія", phone="0000000001", age=25,
                        brand="Nissan", model="Leaf", number="AB5678CD", year=2020,
                        problem="Порт", price="2800.10", type="electrical")

    def test_create_assign_and_complete(self):
        create = self.client.post("/api/orders", json=self.row)
        self.assertEqual(create.status_code, 201)
        self.assertEqual(create.json()["mechanic"], "Ірина")
        self.assertNotIn("phone", create.json())
        self.assertEqual(self.client.get("/api/orders").json()["completed_total"], "0.00")
        self.assertEqual(self.client.post("/api/orders", json=self.row).status_code, 400)
        self.assertEqual(self.client.post("/api/orders/1/finish").status_code, 200)
        self.assertEqual(self.client.post("/api/orders/1/finish").status_code, 400)
        self.assertEqual(self.client.get("/api/orders").json()["completed_total"], "2800.10")

    def test_validate_input_and_handle_missing_order(self):
        for bad in [{"owner": "  "}, {"price": "-5"}, {"price": "NaN"}, {"type": "other"}]:
            response = self.client.post("/api/orders", json={**self.row, **bad})
            self.assertEqual(response.status_code, 422)
        self.assertEqual(self.client.post("/api/orders/99/finish").status_code, 404)
        self.assertEqual(self.client.get("/api/orders").json()["orders"], [])
