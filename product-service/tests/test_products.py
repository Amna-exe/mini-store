import pytest

from app import create_app


@pytest.fixture
def client(tmp_path):
    app = create_app(f"sqlite:///{tmp_path}/test.db")
    return app.test_client()


def test_health(client):
    assert client.get("/health").status_code == 200


def test_ready_checks_database(client):
    assert client.get("/ready").status_code == 200


def test_lists_sample_products(client):
    names = [p["name"] for p in client.get("/products").get_json()]
    assert names == ["Laptop", "Headphones", "Keyboard", "Rare Poster"]


def test_unknown_product_returns_404(client):
    assert client.get("/products/999").status_code == 404


def test_reserve_reduces_stock(client):
    response = client.post("/products/1/reserve", json={"quantity": 3})
    assert response.status_code == 200
    assert client.get("/products/1").get_json()["stock"] == 998


def test_cannot_reserve_out_of_stock_product(client):
    response = client.post("/products/4/reserve", json={"quantity": 1})
    assert response.status_code == 409
    assert client.get("/products/4").get_json()["stock"] == 0


@pytest.mark.parametrize("quantity", [0, -1, "two", None, True])
def test_reserve_rejects_bad_quantity(client, quantity):
    response = client.post("/products/1/reserve", json={"quantity": quantity})
    assert response.status_code == 400


def test_release_returns_stock(client):
    client.post("/products/1/reserve", json={"quantity": 5})
    client.post("/products/1/release", json={"quantity": 5})
    assert client.get("/products/1").get_json()["stock"] == 1000


def test_metrics_are_exposed(client):
    client.get("/products")
    assert b"flask_http_request" in client.get("/metrics").data
