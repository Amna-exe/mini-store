"""The other two services are faked here, so these tests check frontend alone."""
from unittest.mock import Mock, patch

import pytest
import requests
from prometheus_client import CollectorRegistry

from app import create_app

LAPTOP = {"id": 1, "name": "Laptop", "price": 1200, "stock": 5}
FORM = {"customer": "Ali", "product_id": "1", "quantity": "2"}


@pytest.fixture
def client():
    return create_app(CollectorRegistry()).test_client()


def fake_reply(status, body):
    return Mock(status_code=status, json=Mock(return_value=body))


def test_health(client):
    assert client.get("/health").status_code == 200


@patch("app.requests.get")
def test_home_shows_products(get, client):
    get.return_value = fake_reply(200, [LAPTOP])
    assert b"Laptop" in client.get("/").data


@patch("app.requests.get", side_effect=requests.ConnectionError)
def test_home_handles_product_service_down(get, client):
    response = client.get("/")
    assert response.status_code == 503
    assert b"unavailable" in response.data


@patch("app.requests.post")
def test_successful_order_redirects_to_orders(post, client):
    post.return_value = fake_reply(201, {"id": 7})
    response = client.post("/orders", data=FORM)
    assert response.status_code == 302
    assert response.location == "/orders?placed=7"


@patch("app.requests.post")
def test_failed_order_shows_reason(post, client):
    post.return_value = fake_reply(409, {"error": "Not enough stock"})
    response = client.post("/orders", data=FORM)
    assert response.status_code == 409
    assert b"Not enough stock" in response.data


def test_bad_quantity_is_rejected(client):
    response = client.post("/orders", data={**FORM, "quantity": "abc"})
    assert response.status_code == 400


def test_metrics_are_exposed(client):
    client.get("/health")
    assert b"flask_http_request" in client.get("/metrics").data
