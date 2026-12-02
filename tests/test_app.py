import os
import tempfile
import unittest
from app.main import app


class PizzaWSBTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        os.environ["SQLITE_PATH"] = self.tmp.name
        os.environ["APP_VERSION"] = "1.0.0"
        os.environ["BANNER_MESSAGE"] = "Test Banner"
        self.client = app.test_client()

    def tearDown(self):
        if os.path.exists(self.tmp.name):
            os.remove(self.tmp.name)

    def test_healthz(self):
        resp = self.client.get("/healthz")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["status"], "ok")

    def test_api_info(self):
        resp = self.client.get("/api/info")
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["app"], "PizzaWSB")
        self.assertEqual(data["version"], "1.0.0")
        self.assertTrue(data["db_ok"])

    def test_pizzas_and_order_flow(self):
        resp = self.client.get("/api/pizzas")
        self.assertEqual(resp.status_code, 200)
        self.assertGreaterEqual(len(resp.get_json()["pizzas"]), 5)

        order_resp = self.client.post(
            "/order",
            data={"customer_name": "Anna Nowak", "pizza_name": "Margherita", "quantity": "2"},
        )
        self.assertEqual(order_resp.status_code, 302)

        page = self.client.get("/")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Anna Nowak", page.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
