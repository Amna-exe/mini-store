"""Locust load test: each simulated user browses the store and sometimes buys."""
from locust import HttpUser, between, task


class Shopper(HttpUser):
    wait_time = between(0.1, 0.5)

    @task(10)
    def view_products(self):
        self.client.get("/", name="View products")

    @task(3)
    def view_orders(self):
        self.client.get("/orders", name="View orders")

    @task(1)
    def buy(self):
        form = {"customer": "Locust", "product_id": 3, "quantity": 1}
        with self.client.post("/orders", data=form, name="Buy",
                              catch_response=True) as reply:
            if reply.status_code == 409:
                reply.success()  # sold out is a correct answer, not a fault
