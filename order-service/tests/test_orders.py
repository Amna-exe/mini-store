"""product-service is faked here, so these tests check order-service alone."""
from unittest.mock import Mock, patch

import pytest
import requests

from app import create_app, db

GOOD_ORDER = {"customer": "Ali", "product_id": 1, "quantity": 2}


@pytest.fixture
def client(tmp_path):
    app = create_app(f"sqlite:///{tmp_path}/test.db")
    return app.test_client()


def fake_reply(status, body):
    return Mock(status_code=status, json=Mock(return_value=body))


def test_health(client):
    assert client.get("/health").status_code == 200


def test_ready_checks_database(client):
    assert client.get("/ready").status_code == 200


@patch("app.requests.post")
def test_order_is_saved_with_total(post, client):
    post.return_value = fake_reply(200, {"name": "Laptop", "price": 1200})
    response = client.post("/orders", json=GOOD_ORDER)
    assert response.status_code == 201
    assert response.get_json()["total"] == 2400
    assert client.get("/orders").get_json()[0]["customer"] == "Ali"


@patch("app.requests.post")
def test_out_of_stock_order_is_rejected(post, client):
    post.return_value = fake_reply(409, {"error": "Not enough stock"})
    response = client.post("/orders", json=GOOD_ORDER)
    assert response.status_code == 409
    assert client.get("/orders").get_json() == []


@patch("app.requests.post", side_effect=requests.ConnectionError)
def test_product_service_down_returns_503(post, client):
    assert client.post("/orders", json=GOOD_ORDER).status_code == 503


@patch("app.requests.post")
def test_stock_is_released_if_saving_fails(post, client):
    post.return_value = fake_reply(200, {"name": "Laptop", "price": 1200})
    with patch.object(db.session, "commit", side_effect=RuntimeError):
        response = client.post("/orders", json=GOOD_ORDER)
    assert response.status_code == 500
    assert post.call_args.args[0].endswith("/products/1/release")


@pytest.mark.parametrize("bad", [
    {"customer": ""}, {"customer": None}, {"product_id": "x"}, {"quantity": None},
])
def test_invalid_order_is_rejected(client, bad):
    assert client.post("/orders", json={**GOOD_ORDER, **bad}).status_code == 400


def test_metrics_are_exposed(client):
    client.get("/orders")
    assert b"flask_http_request" in client.get("/metrics").data
